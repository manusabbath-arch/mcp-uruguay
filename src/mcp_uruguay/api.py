"""API JSON de agua y agro: el transporte reutiliza validación y ejecución MCP."""

from __future__ import annotations

import json
import math
from typing import Any

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError, UnexpectedToolError
from mcp.types import CallToolResult, InputRequiredResult, Tool
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

from mcp_uruguay import __version__, errores
from mcp_uruguay.superficie import AGUA_AGRO


def _json(contenido: Any, estado: int = 200) -> JSONResponse:
    return JSONResponse(contenido, status_code=estado, headers={"Cache-Control": "no-store"})


def _error(estado: int, codigo: str, mensaje: str, *, sobre: dict[str, Any] | None = None) -> JSONResponse:
    datos = dict(sobre or {})
    datos.setdefault("error", codigo)
    datos.setdefault("mensaje", mensaje)
    return _json(datos, estado)


def _referencias(nodo: Any, raiz: str) -> Any:
    """Ancla los $defs locales al componente propio, sin colisiones entre herramientas."""
    if isinstance(nodo, dict):
        return {
            k: raiz + v[1:]
            if k == "$ref" and isinstance(v, str) and v.startswith("#/$defs/")
            else _referencias(v, raiz)
            for k, v in nodo.items()
        }
    if isinstance(nodo, list):
        return [_referencias(v, raiz) for v in nodo]
    return nodo


def _openapi(fichas: dict[str, Tool], *, comercial: bool = False) -> dict[str, Any]:
    caminos = {}
    esquemas = {}
    error = {
        "type": "object",
        "required": ["error", "mensaje"],
        "properties": {
            "error": {"type": "string"},
            "mensaje": {"type": "string"},
            "codigo": {"type": "string"},
            "sugerencia": {"type": ["string", "null"]},
            "fuente": {"type": ["string", "null"]},
            "url_fallida": {"type": ["string", "null"]},
            "ultimo_intento": {"type": ["string", "null"]},
            "reintentar_en": {"type": ["integer", "null"]},
            "detalle_tecnico": {"type": ["string", "null"]},
        },
    }
    for nombre, ficha in sorted(fichas.items()):
        entrada = f"{nombre}_entrada"
        salida = f"{nombre}_salida"
        esquema = _referencias(ficha.input_schema, f"#/components/schemas/{entrada}")
        esquemas[entrada] = esquema
        esquemas[salida] = _referencias(ficha.output_schema, f"#/components/schemas/{salida}")
        respuestas: dict[str, Any] = {
            "200": {
                "description": "Resultado MCP con su procedencia, sin envoltorio JSON-RPC.",
                "content": {
                    "application/json": {"schema": {"$ref": f"#/components/schemas/{salida}"}},
                },
            },
        }
        if comercial:
            respuestas["200"]["headers"] = {
                "Link": {"description": "Nota de origen completa en /v1/origen.json.", "schema": {"type": "string"}}
            }
        for estado, descripcion in {
            "400": "Argumentos inválidos o consulta rechazada por el lector o la fuente; leer mensaje.",
            "421": "Host no permitido.",
            "429": "Límite por IP; esperar Retry-After segundos.",
            "500": "Error interno; no se publican detalles del servidor.",
        }.items():
            respuestas[estado] = {"description": descripcion, "content": {"application/json": {"schema": error}}}
        respuestas["429"]["headers"] = {
            "Retry-After": {
                "description": "Segundos de espera.",
                "schema": {"type": "integer", "minimum": 1},
            }
        }
        caminos[f"/v1/{nombre}"] = {
            "get": {
                "operationId": nombre,
                "summary": ficha.title or nombre,
                "description": ficha.description or "",
                "parameters": [
                    {"name": clave, "in": "query", "required": clave in esquema.get("required", []), "schema": valor}
                    for clave, valor in esquema.get("properties", {}).items()
                ],
                "responses": respuestas,
            }
        }
    return {
        "openapi": "3.1.0",
        "info": {
            "title": "Uruguay: agua y agro",
            "version": __version__,
            "description": (
                ("Cinco" if comercial else "Quince")
                + " consultas públicas de solo lectura. Parámetros y resultados del servidor MCP. "
                "Cada respuesta conserva fuente, bajado y procedencia; null no equivale a cero. "
                "Caché y cupos compartidos con /mcp: dos llamadas a la vez; la primera puede tardar. "
                "Límite por IP configurable (por defecto 30/minuto, ráfaga 5). "
                "Consultar la licencia de cada fuente en procedencia; no se supone una licencia global."
            ),
        },
        "servers": [{"url": "/"}],
        "externalDocs": {"url": "https://github.com/manusabbath-arch/mcp-uruguay/blob/main/docs/api-agua-agro.md"},
        "paths": caminos,
        "components": {"schemas": esquemas},
    }


def _argumentos(request: Request, ficha: Tool) -> dict[str, Any]:
    propiedades = ficha.input_schema.get("properties", {})
    argumentos: dict[str, Any] = {}
    for clave, valor in request.query_params.multi_items():
        if clave not in propiedades:
            raise ValueError(f"Argumento desconocido: {clave}")
        if clave in argumentos:
            raise ValueError(f"Argumento repetido: {clave}")
        esquema = propiedades[clave]
        tipos = {esquema.get("type")} | {opcion.get("type") for opcion in esquema.get("anyOf", [])}
        if "integer" in tipos:
            try:
                convertido = int(valor)
            except ValueError:
                raise ValueError(f"{clave}: se requiere un entero") from None
        elif "number" in tipos:
            try:
                convertido = float(valor)
            except ValueError:
                raise ValueError(f"{clave}: se requiere un número finito") from None
            if not math.isfinite(convertido):
                raise ValueError(f"{clave}: se requiere un número finito")
        else:
            convertido = valor
        argumentos[clave] = convertido
    # El SDK valida obligatorios, enums, rangos y tipos; no se duplica el modelo.
    return argumentos


class APIAguaAgro:
    """Un catálogo por app; siempre llama al servidor piloto, nunca a funciones crudas."""

    def __init__(self, servidor: MCPServer, *, notas: dict[str, Any] | None = None) -> None:
        self.servidor = servidor
        self.notas = notas
        self.fichas: dict[str, Tool] | None = None
        self.documento: dict[str, Any] | None = None

    async def _catalogo(self) -> dict[str, Tool]:
        if self.fichas is None:
            fichas = {t.name: t for t in await self.servidor.list_tools() if t.name in AGUA_AGRO}
            self.documento = _openapi(fichas, comercial=self.notas is not None)
            self.fichas = fichas
        return self.fichas

    async def openapi(self, request: Request) -> JSONResponse:
        await self._catalogo()
        return _json(self.documento)

    async def consultar(self, request: Request) -> JSONResponse:
        nombre = request.path_params["nombre"]
        fichas = await self._catalogo()
        if nombre not in fichas:
            return _error(404, "funcion_no_publicada", "Esta función no forma parte de la API de agua y agro.")
        try:
            argumentos = _argumentos(request, fichas[nombre])
        except ValueError as e:
            sobre = errores.sobre(
                errores.PARAMETRO_INVALIDO,
                str(e),
                sugerencia="Corregir el argumento indicado en el mensaje. No reintentar igual.",
                fuente=nombre,
            )
            return _error(400, "argumentos_invalidos", str(e), sobre=sobre)
        try:
            resultado = await self.servidor.call_tool(nombre, argumentos)
            if not isinstance(resultado, CallToolResult) or resultado.structured_content is None:
                return _error(500, "error_interno", "La herramienta no devolvió un resultado JSON.")
            if resultado.is_error:
                texto = "".join(item.text for item in resultado.content if getattr(item, "text", None))
                sobre = errores.parsear(texto) or errores.sobre(
                    errores.PARAMETRO_INVALIDO,
                    "La consulta no pudo completarse.",
                    fuente=nombre,
                )
                return _error(400, "consulta_rechazada", sobre["mensaje"], sobre=sobre)
            respuesta = _json(resultado.structured_content)
            if self.notas is not None:
                respuesta.headers["Link"] = '</v1/origen.json>; rel="describedby"'
            return respuesta
        except UnexpectedToolError:
            return _error(500, "error_interno", "La consulta no pudo completarse por un error interno.")
        except ToolError as e:
            sobre = errores.parsear(str(e)) or errores.parsear(str(e.__cause__ or ""))
            if sobre is not None:
                return _error(400, "consulta_rechazada", sobre["mensaje"], sobre=sobre)
            return _error(400, "consulta_rechazada", str(e))
        except Exception:
            return _error(500, "error_interno", "La consulta no pudo completarse por un error interno.")

    async def origen(self, request: Request) -> JSONResponse:
        return _json(self.notas)

    async def estado_datos(self, request: Request) -> JSONResponse:
        try:
            contenidos = await self.servidor.read_resource("uru://estado-comercial")
            if isinstance(contenidos, InputRequiredResult):
                return _error(500, "error_interno", "El estado no admite interacción.")
            contenido = next(iter(contenidos))
            return _json(json.loads(contenido.content))
        except Exception:
            return _error(500, "error_interno", "No se pudo leer el estado observado.")

    def rutas(self) -> list[Route]:
        rutas = [Route("/v1/openapi.json", self.openapi, methods=["GET"])]
        if self.notas is not None:
            rutas.append(Route("/v1/origen.json", self.origen, methods=["GET"]))
            rutas.append(Route("/v1/estado-datos.json", self.estado_datos, methods=["GET"]))
        rutas.append(Route("/v1/{nombre}", self.consultar, methods=["GET"]))
        return rutas
