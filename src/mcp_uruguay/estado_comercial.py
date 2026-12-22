"""Estado acotado de respuestas comerciales, sin consultar fuentes ni inventar vigencia."""

from __future__ import annotations

from copy import deepcopy
from datetime import date, datetime
from threading import Lock
from typing import Any

from mcp.server.mcpserver import MCPServer
from mcp.types import CallToolResult
from typing_extensions import TypedDict

from mcp_uruguay.comercial import HERRAMIENTAS, NOTAS


class Periodo(TypedDict):
    desde: str
    hasta: str
    precision: str


class Cobertura(TypedDict):
    coleccion: str
    registros: int
    valores_nulos: int | None


class Resumen(TypedDict):
    periodo_respuesta: Periodo | None
    ultimo_dato_fuente: None
    descargas_declaradas: list[str]
    cobertura: Cobertura | None
    copia_vencida: bool
    advertencias: list[str]
    faltantes: dict[str, str]


class EstadoFuncion(TypedDict):
    funcion: str
    proveedor: str
    estado: str
    ultima_respuesta: Resumen | None


class EstadoComercial(TypedDict):
    alcance: str
    nota: str
    funciones: list[EstadoFuncion]


def _etiqueta(valor: Any) -> tuple[str, str] | None:
    """Solo etiquetas temporales; nunca conservar texto libre de una respuesta."""
    if not isinstance(valor, (str, int)) or isinstance(valor, bool):
        return None
    texto = str(valor)
    try:
        if len(texto) == 4 and texto.isdigit():
            date(int(texto), 1, 1)
            return texto, "anio"
        if len(texto) == 7 and texto[4:6] == "-T" and texto[-1] in "1234":
            date(int(texto[:4]), 1, 1)
            return texto, "trimestre"
        if len(texto) == 7 and texto[4] == "-":
            date.fromisoformat(texto + "-01")
            return texto, "mes"
        if len(texto) == 10:
            date.fromisoformat(texto)
            return texto, "dia"
    except ValueError:
        pass
    return None


def _filas(nombre: str, respuesta: dict) -> tuple[str, list, str, list[str]]:
    if nombre == "balance_hidrico":
        return "meses", respuesta.get("meses", []), "mes", ["promedio", "decadas"]
    if nombre == "precio_tierra":
        return "anios", respuesta.get("anios", []), "anio", ["precio_usd_ha"]
    if nombre == "calidad_agua":
        return "trimestres", respuesta.get("trimestres", []), "trimestre", []
    if nombre == "observaciones_inumet":
        return "series.dias", [d for s in respuesta.get("series", []) for d in s["dias"]], "fecha", ["valor"]
    if isinstance(respuesta.get("dias"), list):
        return "dias", respuesta["dias"], "fecha", ["tmax", "tmin", "lluvia_mm"]
    return "periodos", respuesta.get("periodos", []), "periodo", ["lluvia_mm", "tmax_media", "tmin_media"]


def resumir(nombre: str, respuesta: dict) -> Resumen:
    coleccion, filas, clave, columnas = _filas(nombre, respuesta)
    etiquetas = [p for fila in filas if (p := _etiqueta(fila.get(clave))) is not None]
    periodo: Periodo | None = None
    if etiquetas and len({p[1] for p in etiquetas}) == 1:
        periodo = {
            "desde": min(p[0] for p in etiquetas),
            "hasta": max(p[0] for p in etiquetas),
            "precision": etiquetas[0][1],
        }
    # La tendencia declara un intervalo, no filas diarias; no equiparar su conteo a días completos.
    if periodo is None and nombre == "clima" and isinstance(respuesta.get("periodo"), str):
        extremos = respuesta["periodo"].split(" a ")
        if len(extremos) == 2:
            primero, ultimo = (_etiqueta(p) for p in extremos)
            if primero is not None and ultimo is not None and primero[1] == ultimo[1] and primero[0] <= ultimo[0]:
                periodo = {"desde": primero[0], "hasta": ultimo[0], "precision": primero[1]}
    valores = []
    for fila in filas:
        for columna in columnas:
            if columna in fila:
                valor = fila[columna]
                valores.extend(valor if isinstance(valor, list) else [valor])
    cobertura: Cobertura | None = None
    if filas:
        cobertura = {
            "coleccion": coleccion,
            "registros": len(filas),
            "valores_nulos": sum(v is None for v in valores) if valores else None,
        }
    descargas = []
    candidatas = [respuesta.get("bajado"), *(p.get("descargado") for p in respuesta.get("procedencia", []))]
    for valor in candidatas:
        if not isinstance(valor, str) or len(valor) > 40:
            continue
        try:
            instante = datetime.fromisoformat(valor)
        except ValueError:
            continue
        if instante.tzinfo is not None and valor not in descargas:
            descargas.append(valor)
    faltantes = {"ultimo_dato_fuente": "Una respuesta no prueba el último dato disponible en toda la fuente."}
    if periodo is None:
        faltantes["periodo_respuesta"] = "La respuesta no declara filas con período ni un intervalo verificable."
    if cobertura is None:
        faltantes["cobertura"] = "La respuesta no contiene filas temporales; no se presume completitud."
    elif cobertura["valores_nulos"] is None:
        faltantes["cobertura.valores_nulos"] = "No se infieren muestras ausentes a partir de estadísticas o catálogos."
    if not descargas:
        faltantes["descargas_declaradas"] = "No se declaró un instante de descarga con zona horaria."
    advertencias = ["Alcance limitado a la última respuesta: no prueba actualidad ni cobertura completa de la fuente."]
    if respuesta.get("copia_vencida") is True:
        advertencias.append("La respuesta declaró copia_vencida; se sirvió una copia anterior.")
    if cobertura and cobertura["valores_nulos"]:
        advertencias.append("La respuesta contiene valores sin dato; no equivalen a cero.")
    return {
        "periodo_respuesta": periodo,
        "ultimo_dato_fuente": None,
        "descargas_declaradas": descargas,
        "cobertura": cobertura,
        "copia_vencida": respuesta.get("copia_vencida") is True,
        "advertencias": advertencias,
        "faltantes": faltantes,
    }


class RegistroEstado:
    """Como máximo cinco resúmenes; no guarda argumentos, filas, ubicaciones ni mensajes libres."""

    def __init__(self) -> None:
        self._respuestas: dict[str, Resumen] = {}
        self._candado = Lock()

    def anotar(self, nombre: str, respuesta: dict) -> None:
        if nombre not in HERRAMIENTAS:
            return
        resumen = resumir(nombre, respuesta)
        with self._candado:
            self._respuestas[nombre] = resumen

    def leer(self) -> EstadoComercial:
        with self._candado:
            respuestas = deepcopy(self._respuestas)
        return {
            "alcance": "ultima_respuesta_del_proceso",
            "nota": "No consulta fuentes ni examina la caché. Solo respuestas comerciales validadas por el SDK; "
            "se pierde al reiniciar, no comunica fallos posteriores ni garantiza lo último publicado. "
            "Leer las notas y la procedencia completas en cada respuesta original.",
            "funciones": [
                {
                    "funcion": nombre,
                    "proveedor": NOTAS[nombre]["proveedor"],
                    "estado": "respuesta_observada" if nombre in respuestas else "sin_observaciones",
                    "ultima_respuesta": respuestas.get(nombre),
                }
                for nombre in sorted(HERRAMIENTAS)
            ],
        }


class ServidorComercial(MCPServer):
    """Observa después de validar/convertir la salida, tanto en MCP como en el puente JSON."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.estado_datos = RegistroEstado()

    async def call_tool(self, name: str, arguments: dict[str, Any], context: Any = None) -> Any:
        resultado = await super().call_tool(name, arguments, context)
        if (
            isinstance(resultado, CallToolResult)
            and not resultado.is_error
            and resultado.structured_content is not None
        ):
            self.estado_datos.anotar(name, resultado.structured_content)
        return resultado
