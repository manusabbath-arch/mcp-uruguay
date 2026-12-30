"""API JSON de agua y agro: el transporte reutiliza validación y ejecución MCP."""

from __future__ import annotations

import json
import math
import os
from datetime import datetime
from pathlib import Path
from typing import Any

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError, UnexpectedToolError
from mcp.types import CallToolResult, InputRequiredResult, Tool
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

from mcp_uruguay import __version__, errores
from mcp_uruguay.api_documentacion import DETALLE, OPERACIONES, PARAMETROS, PROCEDENCIA
from mcp_uruguay.contrato import LICENCIAS_VERIFICADAS
from mcp_uruguay.superficie import AGUA_AGRO

_TEMAS = {
    "Water": (
        "calidad_agua",
        "estaciones_cercanas",
        "nivel_rio",
        "nivel_rio_comparado",
        "nivel_rio_ina",
        "rios_del_pais",
    ),
    "Weather": ("avisos_inumet", "clima", "observaciones_inumet"),
    "Agriculture": (
        "balance_hidrico",
        "stock_ganadero",
        "precio_tierra",
        "remision_leche",
        "poder_compra_leche",
        "precio_industria_lactea",
    ),
}
_TEMA_POR_OPERACION = {nombre: tema for tema, nombres in _TEMAS.items() for nombre in nombres}
_DIRECTORIO_EJEMPLOS = Path(__file__).with_name("ejemplos_v1")
_URL_LICENCIA_ABIERTA = (
    "https://www.gub.uy/agencia-gobierno-electronico-sociedad-informacion-conocimiento/sites/"
    "agencia-gobierno-electronico-sociedad-informacion-conocimiento/files/documentos/publicaciones/"
    "licencia_de_datos_abiertos_0.pdf"
)
_URL_LICENCIA_POR_NOMBRE = {
    LICENCIAS_VERIFICADAS["dag-uy"]: _URL_LICENCIA_ABIERTA,
    LICENCIAS_VERIFICADAS["odc-uy"]: _URL_LICENCIA_ABIERTA,
}
_PROPIEDADES_ATRIBUCION_HTTP = {
    "attribution": {
        "type": ["string", "null"],
        "description": "Required attribution from the primary procedencia entry; never invents a licence.",
    },
    "licence_url": {
        "type": ["string", "null"],
        "description": "Official licence URL when the primary source licence is verified; otherwise null.",
    },
    "source_url": {
        "type": ["string", "null"],
        "description": "Upstream URL from the primary procedencia entry, or null when unavailable.",
    },
    "observed_at_ms": {
        "type": ["integer", "null"],
        "description": "Top-level bajado as Unix epoch milliseconds, or null when unavailable.",
    },
}


def _json(contenido: Any, estado: int = 200) -> JSONResponse:
    return JSONResponse(contenido, status_code=estado, headers={"Cache-Control": "no-store"})


def _error(estado: int, codigo: str, mensaje: str, *, sobre: dict[str, Any] | None = None) -> JSONResponse:
    datos = dict(sobre or {})
    datos.setdefault("error", codigo)
    datos.setdefault("mensaje", mensaje)
    return _json(datos, estado)


def _atribucion(resultado: dict[str, Any]) -> dict[str, Any]:
    """Resume la fuente principal para clientes HTTP; el detalle queda en procedencia."""
    bloques = resultado.get("procedencia")
    principal = bloques[0] if isinstance(bloques, list) and bloques and isinstance(bloques[0], dict) else {}
    attribution = principal.get("fuente") or resultado.get("fuente")
    if not isinstance(attribution, str) or not attribution:
        attribution = None
    url = principal.get("url")
    source_url = url if isinstance(url, str) and url else None
    licence_url = _URL_LICENCIA_POR_NOMBRE.get(principal.get("licencia"))
    observed_at_ms = None
    bajado = resultado.get("bajado")
    if isinstance(bajado, str):
        try:
            fecha = datetime.fromisoformat(bajado)
        except ValueError:
            pass
        else:
            if fecha.tzinfo is not None:
                observed_at_ms = int(fecha.timestamp() * 1000)
    return {
        "attribution": attribution,
        "licence_url": licence_url,
        "source_url": source_url,
        "observed_at_ms": observed_at_ms,
    }


def _ejemplo(nombre: str) -> dict[str, Any] | None:
    ruta = _DIRECTORIO_EJEMPLOS / f"{nombre}.json"
    if not ruta.is_file():
        return None
    ejemplo = json.loads(ruta.read_text(encoding="utf-8"))
    if not isinstance(ejemplo, dict) or not ejemplo.get("bajado"):
        raise ValueError(f"El ejemplo versionado de {nombre} debe ser un objeto con bajado")
    return ejemplo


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
        titulo, descripcion = OPERACIONES[nombre]
        parametros = {**PARAMETROS[nombre], "detalle": DETALLE}
        entrada = f"{nombre}_entrada"
        salida = f"{nombre}_salida"
        esquema = _referencias(ficha.input_schema, f"#/components/schemas/{entrada}")
        esquemas[entrada] = esquema
        esquemas[salida] = _referencias(ficha.output_schema, f"#/components/schemas/{salida}")
        esquema_200: dict[str, Any] = {"$ref": f"#/components/schemas/{salida}"}
        if not comercial:
            esquema_200 = {
                "allOf": [
                    esquema_200,
                    {
                        "type": "object",
                        "required": list(_PROPIEDADES_ATRIBUCION_HTTP),
                        "properties": _PROPIEDADES_ATRIBUCION_HTTP,
                    },
                ]
            }
        contenido_200: dict[str, Any] = {"schema": esquema_200}
        ejemplo = _ejemplo(nombre)
        if ejemplo is not None:
            if comercial:
                ejemplo = {k: v for k, v in ejemplo.items() if k not in _PROPIEDADES_ATRIBUCION_HTTP}
            contenido_200["example"] = ejemplo
        respuestas: dict[str, Any] = {
            "200": {
                "description": (
                    "HTTP result with full procedencia; attribution details are linked in /v1/origen.json and the "
                    "body schema is unchanged."
                    if comercial
                    else "HTTP result with full procedencia and top-level attribution fields derived from its "
                    "primary (first) source entry; the JSON-RPC envelope is omitted."
                ),
                "content": {"application/json": contenido_200},
            },
        }
        if comercial:
            respuestas["200"]["headers"] = {
                "Link": {"description": "Nota de origen completa en /v1/origen.json.", "schema": {"type": "string"}}
            }
        for estado, motivo in {
            "400": "Invalid arguments or request rejected by the reader or upstream source; read mensaje.",
            "404": "The requested function is not part of the water and agriculture API.",
            "421": "The request Host is not allowed.",
            "429": "Per-IP rate limit exceeded; wait Retry-After seconds before retrying.",
            "500": "Internal error; server details are not disclosed.",
        }.items():
            respuestas[estado] = {"description": motivo, "content": {"application/json": {"schema": error}}}
        respuestas["429"]["headers"] = {
            "Retry-After": {
                "description": "Seconds to wait before retrying.",
                "schema": {"type": "integer", "minimum": 1},
            }
        }
        caminos[f"/v1/{nombre}"] = {
            "get": {
                "operationId": nombre,
                "tags": [_TEMA_POR_OPERACION[nombre]],
                "summary": titulo,
                "description": descripcion + PROCEDENCIA,
                "parameters": [
                    {
                        "name": clave,
                        "in": "query",
                        "required": clave in esquema.get("required", []),
                        "schema": valor,
                        "description": parametros[clave][0],
                        "example": parametros[clave][1],
                    }
                    for clave, valor in esquema.get("properties", {}).items()
                ],
                "responses": respuestas,
            }
        }
    return {
        "openapi": "3.1.0",
        "info": {
            "title": "Uruguay Water and Agriculture API",
            "version": __version__,
            "contact": {"name": "MCP Uruguay", "url": "https://github.com/manusabbath-arch/mcp-uruguay/issues"},
            "license": {"name": "MIT (software only)", "identifier": "MIT"},
            "description": (
                f"Read-only access to {len(fichas)} water, weather and agriculture operations from primary sources "
                "in Uruguay and the Uruguay River basin. Each result includes provenance and source licence status; "
                + (
                    "full commercial attribution is linked at /v1/origen.json. "
                    if comercial
                    else "the MIT licence applies to code only. "
                )
                + "Missing measurements are never zero."
            ),
        },
        "servers": [{"url": os.getenv("MCP_URUGUAY_API_URL") or "https://mcp.cuantocuestauruguay.com"}],
        "tags": [{"name": tema} for tema in _TEMAS],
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
            contenido = resultado.structured_content
            if self.notas is None:
                contenido = {**contenido, **_atribucion(contenido)}
            respuesta = _json(contenido)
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
