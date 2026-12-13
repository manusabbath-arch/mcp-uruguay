"""Precios de la hacienda gorda de INAC: una categoría, mes a mes.

La serie es mensual y en dólares corrientes por kilo. «En pie», «en 4ta balanza» y «en gancho» no son
comparables entre sí, así que cada precio conserva el nombre de su columna. Una serie que todavía no
había empezado es `None`, no cero.
"""

from __future__ import annotations

from typing import Literal, Optional

# En Python < 3.12, pydantic no arma el esquema de un `typing.TypedDict`: el SDK se queda sin
# esquema de salida y la respuesta sin `structuredContent`. Medido en el CI de 3.10 y 3.11.
from typing_extensions import NotRequired, TypedDict
from uydatos import inac_hacienda

from mcp_uruguay import cache
from mcp_uruguay.herramientas.comun import _mes, _orden

FUENTE_HACIENDA = "INAC, serie mensual de precios de hacienda, inac.uy"
MAX_MESES_HACIENDA = 120
CategoriaHacienda = Literal["novillo", "vaca", "vaquillona", "ovinos"]

NOTA = (
    "Promedio mensual, contado, puesto en frigorífico. «En pie», «4ta balanza» y «en gancho» son bases "
    "distintas y no se comparan entre sí. Son dólares corrientes: no son pesos ni descuentan inflación. "
    "Un precio nulo es que la fuente no lo publica para ese mes, no cero. No hay precio semanal acá."
)


class MesHacienda(TypedDict):
    mes: str
    precios: dict[str, Optional[float]]


class PrecioHacienda(cache.Procedencia, TypedDict):
    """La respuesta de `precio_hacienda()`."""

    categoria: str
    unidad: str
    meses: list[MesHacienda]
    nota: str
    fuente: str
    bajado: str
    copia_vencida: NotRequired[bool]
    aviso: NotRequired[str]


def _columnas(categoria: str) -> dict[str, str]:
    """clave del lector -> nombre corto en la respuesta."""
    claves = [clave for clave, _, _ in inac_hacienda.COLUMNAS.values()]
    if categoria == "ovinos":
        return {c: c for c in claves if c.startswith(("cordero_", "oveja_"))}
    return {c: c.removeprefix(f"{categoria}_") for c in claves if c.startswith(f"{categoria}_")}


def precio_hacienda(categoria: str = "novillo", desde: str = "", hasta: str = "") -> PrecioHacienda:
    """USD/kg por mes de una categoría. Sin fechas, los últimos 12 meses; con `desde` y `hasta`
    (AAAA-MM), el rango inclusivo, de hasta 120 meses."""
    if categoria not in ("novillo", "vaca", "vaquillona", "ovinos"):
        raise ValueError(f"categoria {categoria!r}: se espera novillo, vaca, vaquillona u ovinos")
    inicio, fin = desde.strip(), hasta.strip()
    if bool(inicio) != bool(fin):
        raise ValueError("se piden los dos extremos, `desde` y `hasta`, o ninguno (para los últimos 12 meses)")
    if inicio:
        d, h = _mes(inicio, "desde"), _mes(fin, "hasta")
        _orden(d, h)
        cuantos = (h.year - d.year) * 12 + h.month - d.month + 1
        if cuantos > MAX_MESES_HACIENDA:
            raise ValueError(f"{cuantos} meses: hasta {MAX_MESES_HACIENDA} por consulta")
        inicio, fin = d.strftime("%Y-%m"), h.strftime("%Y-%m")
    meses, ruta = cache.archivo(
        cache.directorio() / "inac" / "hacienda.xlsx",
        inac_hacienda.descargar,
        inac_hacienda.leer,
        cache.DIA,
        url=inac_hacienda.PAGINA,
    )
    if inicio:
        elegidos = [m for m in meses if inicio <= m["mes"] <= fin]
        if not elegidos:
            raise ValueError(f"sin datos entre {inicio} y {fin}: la serie va de {meses[0]['mes']} a {meses[-1]['mes']}")
    else:
        elegidos = meses[-12:]
    columnas = _columnas(categoria)
    return {
        "categoria": categoria,
        "unidad": "USD corrientes por kilo",
        "meses": [
            {"mes": m["mes"], "precios": {corto: m["precios"][clave] for clave, corto in columnas.items()}}
            for m in elegidos
        ],
        "nota": NOTA,
        "fuente": FUENTE_HACIENDA,
        "bajado": cache.sello(ruta),
    }
