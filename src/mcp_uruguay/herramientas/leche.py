"""Remisión de leche a plantas industriales (INALE): litros, sólidos, grasa y proteína, mes a mes.

La serie arranca en 2002 y la planilla cambia de URL cada mes: la resuelve `uydatos` al bajar, así que la
respuesta no repite una dirección que se rompería. Grasa y proteína se devuelven como **fracciones**,
que es como las publica la fuente (0,0352 es 3,52 %); el encabezado de la planilla dice «(%)» y no lo es.
La remisión no es la producción total de leche: es lo que los tambos mandan a las plantas.
"""

from __future__ import annotations

from typing_extensions import NotRequired, TypedDict
from uydatos import inale_leche, inale_poder_compra, inale_precio_industria

from mcp_uruguay import cache
from mcp_uruguay.herramientas.comun import _meses_elegidos, _rango_meses

FUENTE_INALE = "INALE, remisión de leche a plantas y composición, planilla del sitio de INALE"

NOTA = (
    "Remisión es la leche cruda que los tambos mandan a las plantas: no es la producción total (deja afuera "
    "lo que se consume o industrializa en el establecimiento). Grasa y proteína son fracciones, no "
    "porcentajes: 0,0352 es 3,52 %. Los kilos de sólidos son una cuenta de la planilla (litros × 1,03 × "
    "(grasa + proteína)), no una medición aparte. La fuente declara que una parte de la serie es estimada "
    "pero no dice qué meses: no se marcan como estimados. Un valor repetido en dos meses es de la fuente."
)


class MesLeche(TypedDict):
    """Un mes de la serie. `grasa` y `proteina` son fracciones (0,0352 = 3,52 %)."""

    mes: str
    litros: float
    solidos_kg: float
    grasa: float
    proteina: float


class RemisionLeche(cache.Procedencia, TypedDict):
    """La respuesta de `remision_leche()`."""

    meses: list[MesLeche]
    nota: str
    fuente: str
    bajado: str
    copia_vencida: NotRequired[bool]
    aviso: NotRequired[str]


def remision_leche(desde: str = "", hasta: str = "") -> RemisionLeche:
    """Litros de leche remitidos a plantas y su composición, mes a mes, según INALE.

    Sin fechas, los últimos 13 meses; con `desde` y `hasta` (AAAA-MM), el rango inclusivo de hasta 240
    meses. Con un solo extremo, el que falta se completa con el inicio o el fin de la serie publicada.
    La serie va de 2002-01 al último mes publicado."""
    rango = _rango_meses(desde, hasta)
    filas, ruta = cache.archivo(
        cache.directorio() / "inale" / "remision.xls",
        inale_leche.descargar,
        inale_leche.leer,
        cache.DIA,
    )
    por_mes = {f["mes"]: f for f in filas}
    meses = _meses_elegidos(por_mes, rango, "de INALE")
    return {
        "meses": [
            {
                "mes": m,
                "litros": por_mes[m]["litros"],
                "solidos_kg": por_mes[m]["solidos_kg"],
                "grasa": por_mes[m]["grasa"],
                "proteina": por_mes[m]["proteina"],
            }
            for m in meses
        ],
        "nota": NOTA,
        "fuente": FUENTE_INALE,
        "bajado": cache.sello(ruta),
    }


FUENTE_INALE_PODER_COMPRA = "INALE, índice de poder de compra de la leche, planilla del sitio de INALE"
FUENTE_INALE_INDUSTRIA = (
    "INALE, precio de venta de la industria por litro de leche equivalente, planilla del sitio de INALE"
)

NOTA_PODER_COMPRA = (
    "Son números índice, no pesos ni dólares: valen 100 en marzo de 2014 (campos _2014) o en marzo de 2024 "
    "(campos _2024). Los bloques en pesos y en dólares de la planilla son casi iguales pero no en todos los meses."
)

NOTA_INDUSTRIA = (
    "Es el precio de venta de la industria por litro de leche equivalente: no es el precio pagado al productor "
    "ni un margen. Los pesos son los que publica la planilla y en algunos meses no coinciden con dólares por "
    "tipo de cambio: no se recalculan."
)


class MesPoderCompra(TypedDict):
    """Un mes del índice. Base marzo 2014 o marzo 2024 = 100."""

    mes: str
    poder_compra_pesos_2014: float
    poder_compra_pesos_2024: float
    poder_compra_usd_2014: float
    poder_compra_usd_2024: float


class PoderCompraLeche(cache.Procedencia, TypedDict):
    """La respuesta de `poder_compra_leche()`."""

    meses: list[MesPoderCompra]
    nota: str
    fuente: str
    bajado: str
    copia_vencida: NotRequired[bool]
    aviso: NotRequired[str]


class MesPrecioIndustria(TypedDict):
    """Un mes de precios de venta de la industria, por litro de leche equivalente."""

    mes: str
    tipo_cambio: float
    promedio_usd: float
    promedio_pesos: float
    interno_usd: float
    interno_pesos: float
    exportacion_usd: float
    exportacion_pesos: float


class PrecioIndustriaLactea(cache.Procedencia, TypedDict):
    """La respuesta de `precio_industria_lactea()`."""

    meses: list[MesPrecioIndustria]
    nota: str
    fuente: str
    bajado: str
    copia_vencida: NotRequired[bool]
    aviso: NotRequired[str]


def poder_compra_leche(desde: str = "", hasta: str = "") -> PoderCompraLeche:
    """Índice de poder de compra de la leche de INALE, mes a mes.

    Sin fechas, los últimos 13 meses; con `desde` y `hasta` (AAAA-MM), el rango inclusivo. Con un
    solo extremo, el que falta se completa con el inicio o el fin de la serie publicada."""
    rango = _rango_meses(desde, hasta)
    filas, ruta = cache.archivo(
        cache.directorio() / "inale_poder_compra" / "poder_compra.xlsx",
        inale_poder_compra.descargar,
        inale_poder_compra.leer,
        cache.DIA,
    )
    por_mes = {f["mes"]: f for f in filas}
    return {
        "meses": [por_mes[m] for m in _meses_elegidos(por_mes, rango, "de INALE")],
        "nota": NOTA_PODER_COMPRA,
        "fuente": FUENTE_INALE_PODER_COMPRA,
        "bajado": cache.sello(ruta),
    }


def precio_industria_lactea(desde: str = "", hasta: str = "") -> PrecioIndustriaLactea:
    """Precio de venta de la industria láctea por destino, mes a mes, según INALE.

    Sin fechas, los últimos 13 meses; con `desde` y `hasta` (AAAA-MM), el rango inclusivo. Con un
    solo extremo, el que falta se completa con el inicio o el fin de la serie publicada."""
    rango = _rango_meses(desde, hasta)
    filas, ruta = cache.archivo(
        cache.directorio() / "inale_industria" / "precio_industria.xlsx",
        inale_precio_industria.descargar,
        inale_precio_industria.leer,
        cache.DIA,
    )
    por_mes = {f["mes"]: f for f in filas}
    return {
        "meses": [por_mes[m] for m in _meses_elegidos(por_mes, rango, "de INALE")],
        "nota": NOTA_INDUSTRIA,
        "fuente": FUENTE_INALE_INDUSTRIA,
        "bajado": cache.sello(ruta),
    }
