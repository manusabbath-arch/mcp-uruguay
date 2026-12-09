"""Impuestos: el calendario de vencimientos de la DGI."""

from __future__ import annotations

from datetime import date
from typing import Literal, Optional

# En Python < 3.12, pydantic no arma el esquema de un `typing.TypedDict`: el SDK se queda sin
# esquema de salida y la respuesta sin `structuredContent`. Medido en el CI de 3.10 y 3.11.
from typing_extensions import NotRequired, TypedDict
from uydatos import dgi_vencimientos

from mcp_uruguay import cache
from mcp_uruguay.herramientas.comun import _mes

FUENTE_DGI = "DGI, calendario general de vencimientos, gub.uy/direccion-general-impositiva"

#: La DGI prorroga fechas por resolución a lo largo del año: unas horas bastan para verlas el día que salen.
TTL_DGI = 6 * 60 * 60

#: grupo -> ordinal del calendario general en que están sus fechas mensuales
GRUPOS = {"entes": 1, "cede": 2, "no_cede": 3}
Grupo = Literal["entes", "cede", "no_cede"]


class Vencimiento(TypedDict):
    grupo: str
    mes: str
    fecha: str
    texto: str
    resolucion: Optional[str]
    dias_para_vencer: int
    vencido: bool


class CeldaDgi(TypedDict):
    columna: Optional[str]
    texto: str
    fecha: Optional[str]
    resolucion: Optional[str]


class FilaDgi(TypedDict):
    etiqueta: Optional[str]
    celdas: list[CeldaDgi]


class TablaDgi(TypedDict):
    caption: str
    filas: list[FilaDgi]


class OrdinalDgi(TypedDict):
    ordinal: int
    titulo: str
    tablas: list[TablaDgi]
    notas: list[str]


class VencimientosDgi(cache.Procedencia, TypedDict):
    """La respuesta de `vencimientos_dgi()`: un vencimiento (`grupo` y `mes`) o un ordinal entero (`ordinal`)."""

    anio: int
    hoy: str
    vencimiento: Optional[Vencimiento]
    seccion: Optional[OrdinalDgi]
    ordinales: list[str]
    nota: str
    fuente: str
    bajado: str
    copia_vencida: NotRequired[bool]
    aviso: NotRequired[str]


_NOTA = (
    "El calendario es el general de la DGI: el mes es el del vencimiento y la página no dice a qué períodos "
    "corresponde cada columna (lo fija la norma de cada impuesto). Una fecha con `resolucion` está prorrogada por esa "
    "resolución y la página no dice cuál era la original. Vale desde `bajado`: la DGI prorroga por resolución durante "
    "el año. Los rangos y cuotas salen como texto, sin fecha. Esto no reemplaza la consulta a la DGI."
)


def _seccion(datos: dict, ordinal: int) -> dict:
    s = next((s for s in datos["secciones"] if s["ordinal"] == ordinal), None)
    if s is None:
        todos = ", ".join(f"{x['ordinal']}. {x['titulo'][:40]}" for x in datos["secciones"])
        raise ValueError(f"ordinal {ordinal}: el calendario trae estos: {todos}")
    return s


def _recortada(s: dict) -> OrdinalDgi:
    return {
        "ordinal": s["ordinal"],
        "titulo": s["titulo"],
        "tablas": [
            {
                "caption": t["caption"],
                "filas": [
                    {
                        "etiqueta": f["etiqueta"],
                        "celdas": [{k: c[k] for k in ("columna", "texto", "fecha", "resolucion")} for c in f["celdas"]],
                    }
                    for f in t["filas"]
                ],
            }
            for t in s["tablas"]
        ],
        "notas": s["notas"],
    }


def vencimientos_dgi(
    mes: str = "", grupo: Grupo = "no_cede", ordinal: int = 0, hoy: Optional[date] = None
) -> VencimientosDgi:
    hoy_ = hoy or cache.hoy()
    if grupo not in GRUPOS:
        raise ValueError(f"grupo {grupo!r}: se espera cede, no_cede o entes")
    if ordinal < 0:
        raise ValueError(f"ordinal {ordinal}: se espera un número del calendario (1 en adelante)")
    if ordinal and mes:
        raise ValueError("ordinal trae el ordinal entero: no se combina con `mes`")
    datos, ruta = cache.archivo(
        cache.directorio() / "dgi" / "vencimientos.html",
        dgi_vencimientos.descargar,
        dgi_vencimientos.leer,
        TTL_DGI,
        url=dgi_vencimientos.URL,
    )
    base = {
        "anio": datos["anio"],
        "hoy": hoy_.isoformat(),
        "ordinales": [f"{s['ordinal']}. {s['titulo']}" for s in datos["secciones"]],
        "nota": _NOTA,
        "fuente": FUENTE_DGI,
        "bajado": cache.sello(ruta),
    }
    if ordinal:
        return {**base, "vencimiento": None, "seccion": _recortada(_seccion(datos, ordinal))}  # type: ignore[typeddict-item]
    m = _mes(mes, "mes") if mes else date(hoy_.year, hoy_.month, 1)
    if m.year != datos["anio"]:
        raise ValueError(f"mes {m:%Y-%m}: el calendario publicado es el de {datos['anio']}")
    fila = _seccion(datos, GRUPOS[grupo])["tablas"][0]["filas"][0]
    celda = next(c for c in fila["celdas"] if c["mes"] == m.month)
    fecha = date.fromisoformat(celda["fecha"])
    return {
        **base,  # type: ignore[typeddict-item]
        "vencimiento": {
            "grupo": grupo,
            "mes": f"{m:%Y-%m}",
            "fecha": celda["fecha"],
            "texto": celda["texto"],
            "resolucion": celda["resolucion"],
            "dias_para_vencer": (fecha - hoy_).days,
            "vencido": fecha < hoy_,
        },
        "seccion": None,
    }
