"""El Observatorio del BPS («BPS en Cifras»): menú, paneles e indicadores de seguridad social."""

from __future__ import annotations

from typing import Any, Optional

from typing_extensions import NotRequired, TypedDict
from uydatos import bps_observatorio

from mcp_uruguay import cache

FUENTE_BPS_OBSERVATORIO = "BPS, Observatorio «BPS en Cifras», observatorio.bps.gub.uy (API JSON del tablero)"

#: El tablero se actualiza con cada subida de planilla: un día alcanza para verla.
TTL_BPS_OBSERVATORIO = cache.DIA

_NOTA_MENU = (
    "El menú del tablero: nodos con id, padre, orden y nombre (algunos con path). Trae días conmemorativos y "
    "nodos de prueba: no se filtran. Los nombres son del sitio, no un índice de indicadores; los indicadores "
    "se consultan por bloque con `bps_indicador`."
)

_NOTA_PANELES = (
    "Los paneles del tablero con sus bloques (ids enteros). La mayoría de esos bloques no publica datos: "
    "`bps_indicador` lo dice con encontrado=false y no inventa filas."
)

_NOTA_INDICADOR = (
    "El indicador de un bloque, tal como lo publica el tablero: nombre, descripción, columnas y filas sin "
    "convertir (los valores son heterogéneos: enteros, texto y None en la misma tabla), la fecha de subida "
    "del archivo fuente y los filtros que ofrece. Una lista vacía no es un error: es un bloque sin datos "
    "(medido el 13/12/2026: 16 de los 118 bloques de los paneles responden). `pagina` no siempre pagina: "
    "la 2 del bloque 2 también viene vacía."
)


class NodoBps(TypedDict):
    id: int
    padre: int
    orden: int
    nombre: str
    path: NotRequired[str]


class MenuBps(cache.Procedencia, TypedDict):
    """La respuesta de `bps_menu()`."""

    nodos: list[NodoBps]
    nota: str
    fuente: str
    bajado: str
    copia_vencida: NotRequired[bool]
    aviso: NotRequired[str]


class PanelBps(TypedDict):
    id: int
    nombre: str
    bloques: list[int]


class PanelesBps(cache.Procedencia, TypedDict):
    """La respuesta de `bps_paneles()`."""

    paneles: list[PanelBps]
    nota: str
    fuente: str
    bajado: str
    copia_vencida: NotRequired[bool]
    aviso: NotRequired[str]


class ArchivoBps(TypedDict):
    nombre: str
    fecha: str
    tamanio: Optional[int]


class IndicadorBps(cache.Procedencia, TypedDict):
    """La respuesta de `bps_indicador()`."""

    bloque: int
    encontrado: bool
    nombre: Optional[str]
    descripcion: Optional[str]
    columnas: list[str]
    filas: list[dict[str, Any]]
    fecha_upload: Optional[str]
    archivos: list[ArchivoBps]
    filtro_sexo: bool
    filtro_departamento: bool
    nota: str
    fuente: str
    bajado: str
    copia_vencida: NotRequired[bool]
    aviso: NotRequired[str]


def bps_menu() -> MenuBps:
    hits, ruta = cache.archivo(
        cache.directorio() / "bps_observatorio" / "menu.json",
        lambda destino: bps_observatorio.descargar(destino, "menu"),
        bps_observatorio.leer,
        TTL_BPS_OBSERVATORIO,
    )
    return {
        "nodos": bps_observatorio.menu(hits),
        "nota": _NOTA_MENU,
        "fuente": FUENTE_BPS_OBSERVATORIO,
        "bajado": cache.sello(ruta),
    }


def bps_paneles() -> PanelesBps:
    hits, ruta = cache.archivo(
        cache.directorio() / "bps_observatorio" / "paneles.json",
        lambda destino: bps_observatorio.descargar(destino, "panel"),
        bps_observatorio.leer,
        TTL_BPS_OBSERVATORIO,
    )
    return {
        "paneles": bps_observatorio.paneles(hits),
        "nota": _NOTA_PANELES,
        "fuente": FUENTE_BPS_OBSERVATORIO,
        "bajado": cache.sello(ruta),
    }


def bps_indicador(bloque: int, pagina: int = 1) -> IndicadorBps:
    if isinstance(bloque, bool) or not isinstance(bloque, int) or bloque < 0:
        raise ValueError(f"bloque {bloque!r}: se espera un entero de 0 en adelante")
    if isinstance(pagina, bool) or not isinstance(pagina, int) or pagina < 1:
        raise ValueError(f"pagina {pagina!r}: se espera un entero desde 1")
    datos, ruta = cache.archivo(
        cache.directorio() / "bps_observatorio" / f"bloque_{bloque}_{pagina}.json",
        lambda destino: bps_observatorio.descargar(destino, "instancia_de_indicador", bloque=bloque, pagina=pagina),
        bps_observatorio.leer,
        TTL_BPS_OBSERVATORIO,
    )
    base = {
        "bloque": bloque,
        "nota": _NOTA_INDICADOR,
        "fuente": FUENTE_BPS_OBSERVATORIO,
        "bajado": cache.sello(ruta),
    }
    indicador = bps_observatorio.indicador(datos)
    if indicador is None:
        return {
            **base,
            "encontrado": False,
            "nombre": None,
            "descripcion": None,
            "columnas": [],
            "filas": [],
            "fecha_upload": None,
            "archivos": [],
            "filtro_sexo": False,
            "filtro_departamento": False,
        }
    if indicador.get("fecha_upload"):
        base["nota"] += (
            f" El BPS subió este dato el {indicador['fecha_upload']} (`fecha_upload`): `bajado` es cuándo se copió, "
            "no de cuándo es el dato."
        )
    return {**base, "encontrado": True, **indicador}
