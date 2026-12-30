"""Precios de la hacienda gorda de INAC: una categoría, mes a mes.

La serie es mensual y en dólares corrientes por kilo. «En pie», «en 4ta balanza» y «en gancho» no son
comparables entre sí, así que cada precio conserva el nombre de su columna. Una serie que todavía no
había empezado es `None`, no cero.
"""

from __future__ import annotations

from datetime import date
from typing import Literal, Optional

# En Python < 3.12, pydantic no arma el esquema de un `typing.TypedDict`: el SDK se queda sin
# esquema de salida y la respuesta sin `structuredContent`. Medido en el CI de 3.10 y 3.11.
from typing_extensions import NotRequired, TypedDict
from uydatos import camara_raciones, inac_hacienda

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
    (AAAA-MM), el rango inclusivo, de hasta 120 meses. Con un solo extremo, el que falta se completa
    con el inicio o el fin de la serie publicada."""
    if categoria not in ("novillo", "vaca", "vaquillona", "ovinos"):
        raise ValueError(f"categoria {categoria!r}: se espera novillo, vaca, vaquillona u ovinos")
    inicio, fin = desde.strip(), hasta.strip()
    d = _mes(inicio, "desde") if inicio else None
    h = _mes(fin, "hasta") if fin else None
    if d is not None and h is not None:
        _orden(d, h)
        cuantos = (h.year - d.year) * 12 + h.month - d.month + 1
        if cuantos > MAX_MESES_HACIENDA:
            raise ValueError(f"{cuantos} meses: hasta {MAX_MESES_HACIENDA} por consulta")
    meses, ruta = cache.archivo(
        cache.directorio() / "inac" / "hacienda.xlsx",
        inac_hacienda.descargar,
        inac_hacienda.leer,
        cache.DIA,
        url=inac_hacienda.PAGINA,
    )
    if d is None and h is None:
        elegidos = meses[-12:]
    else:
        primero, ultimo = meses[0]["mes"], meses[-1]["mes"]
        ini = d.strftime("%Y-%m") if d is not None else primero
        fin_ = h.strftime("%Y-%m") if h is not None else ultimo
        if ini < primero or ini > ultimo or fin_ < primero or fin_ > ultimo:
            raise ValueError(f"sin datos entre {ini} y {fin_}: la serie va de {primero} a {ultimo}")
        dd = d if d is not None else _mes(ini, "desde")
        hh = h if h is not None else _mes(fin_, "hasta")
        cuantos = (hh.year - dd.year) * 12 + hh.month - dd.month + 1
        if cuantos > MAX_MESES_HACIENDA:
            raise ValueError(f"{cuantos} meses: hasta {MAX_MESES_HACIENDA} por consulta")
        inicio, fin = dd.strftime("%Y-%m"), hh.strftime("%Y-%m")
        elegidos = [m for m in meses if inicio <= m["mes"] <= fin]
        if not elegidos:
            raise ValueError(f"sin datos entre {inicio} y {fin}: la serie va de {primero} a {ultimo}")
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


FUENTE_RACION = "Cámara Mercantil de Productos del País, alimentos balanceados, camaramercantil.com.uy"
NOTA_RACION = (
    "USD/kg a retirar de planta, para criadero. La celda viene como texto «USD 0.492»; un USD 0.000 es cero "
    "publicado, no un vacío, y no se interpola. Solo se lee la hoja ESPAÑOL. No es el precio de la hacienda "
    "ni de los granos. La Cámara no declara licencia. El GET del XLSX puede devolver HTML de WAF."
)


class LineaRacion(TypedDict):
    producto: str
    estado: str
    precio_usd_kg: Optional[float]


class PrecioRacion(cache.Procedencia, TypedDict):
    """La respuesta de `precio_racion()`."""

    fecha: str
    unidad: str
    raciones: list[LineaRacion]
    condicion: str
    nota: str
    fuente: str
    bajado: str
    copia_vencida: NotRequired[bool]
    aviso: NotRequired[str]


def precio_racion(fecha: str = "", producto: str = "") -> PrecioRacion:
    """USD/kg de ración a retirar de planta. Sin `fecha`, la última de la planilla; `producto` filtra
    por nombre (sin distinguir mayúsculas)."""
    dia = fecha.strip()
    if dia:
        try:
            date.fromisoformat(dia)
        except ValueError:
            raise ValueError(f"fecha {dia!r}: se espera AAAA-MM-DD") from None
    filas, ruta = cache.archivo(
        cache.directorio() / "camara" / "raciones.xlsx",
        camara_raciones.descargar,
        camara_raciones.leer,
        cache.DIA,
        url=camara_raciones.PAGINA,
    )
    fechas = sorted({f["fecha"] for f in filas})
    elegido = dia or fechas[-1]
    del_dia = [f for f in filas if f["fecha"] == elegido]
    if not del_dia:
        raise ValueError(f"sin datos en {elegido}: la planilla va de {fechas[0]} a {fechas[-1]}")
    filtro = producto.strip().casefold()
    if filtro:
        del_dia = [f for f in del_dia if filtro in f["producto"].casefold()]
        if not del_dia:
            raise ValueError(f"ningún producto coincide con {producto!r} en {elegido}")
    return {
        "fecha": elegido,
        "unidad": "USD corrientes por kilo, a retirar de planta",
        "raciones": [
            {"producto": f["producto"], "estado": f["estado"], "precio_usd_kg": f["precio_usd_kg"]} for f in del_dia
        ],
        "condicion": del_dia[0]["condicion"],
        "nota": NOTA_RACION,
        "fuente": FUENTE_RACION,
        "bajado": cache.sello(ruta),
    }
