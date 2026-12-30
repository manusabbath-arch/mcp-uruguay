"""Los índices del INE: desempleo por área (ECH0013), costo de la construcción (ICCV) y salarios (IMS).

Tres planillas del mismo sitio, cada una con su trampa medida: la ECH apila cinco áreas y tres
frecuencias, el ICCV tiene tres series que no cubren los mismos años, y el IMS es nominal y llega
como `.xls` con fechas seriales. Acá se devuelve una sola serie por llamada, la que se pide.

Desempleo del INE: la tasa por área geográfica de ECH0013, en una llamada.

La planilla trae cinco áreas y tres frecuencias apiladas (mensual, trimestral y anual). Esta
herramienta devuelve una sola serie, la que se pide: nunca mezcla el mes con el trimestre ni con el
total anual. La trimestral y la anual son promedios que publica el INE a partir de las estimaciones
mensuales sin redondear; no se recalculan con los meses redondeados de la planilla.

Un período con la etiqueta y sin valor —noviembre y diciembre de 2026, el cuarto trimestre y el total
2026 en la copia medida— no se interpola: queda fuera de `puntos`.
"""

from __future__ import annotations

import re

# En Python < 3.12, pydantic no arma el esquema de un `typing.TypedDict`: el SDK se queda sin
# esquema de salida y la respuesta sin `structuredContent`. Medido en el CI de 3.10 y 3.11.
from typing import Optional

from typing_extensions import NotRequired, TypedDict
from uydatos import ine_ech, ine_icc, ine_ims

from mcp_uruguay import cache
from mcp_uruguay.herramientas.comun import (
    _mes,
    _meses_elegidos,
    _orden,
    _rango_en_serie,
    _rango_meses,
)

FUENTE_DESEMPLEO_INE = "INE, Tasa de desempleo por área geográfica (ECH0013), planilla del sitio del INE"
FUENTE_ICC_INE = "INE, Índice del Costo de la Construcción de Vivienda (ICCV), planilla del sitio del INE"
FUENTE_IMS_INE = "INE, Índice Medio de Salarios (IMS) general, planilla del sitio del INE"

#: El nombre que se pide -> la serie de la planilla.
SERIES_ICC = {"general": "iccv", "publica": "iccv_pu", "privada": "iccv_pr"}

_TRIMESTRE = re.compile(r"^(\d{4})-T([1-4])$")
_ANIO = re.compile(r"^(\d{4})$")

NOTA = (
    "Es una tasa (porcentaje de la población económicamente activa), no un conteo. La frecuencia pedida "
    "es la única que se devuelve: la trimestral y la anual son promedios publicados por el INE de las "
    "estimaciones mensuales sin redondear, así que no se recalculan con los meses redondeados. Los "
    "períodos con etiqueta y sin valor no se interpolan."
)


class PuntoDesempleo(TypedDict):
    """Un período de la serie. En la trimestral se conserva la etiqueta original de la planilla."""

    periodo: str
    valor: float
    etiqueta: NotRequired[str]


class DesempleoIne(cache.Procedencia, TypedDict):
    """La respuesta de `desempleo_ine()`."""

    serie: str
    zona: str
    zona_etiqueta: str
    periodicidad: str
    puntos: list[PuntoDesempleo]
    notas: list[str]
    nota: str
    fuente: str
    bajado: str
    copia_vencida: NotRequired[bool]
    aviso: NotRequired[str]


def _rango(periodicidad: str, desde: str, hasta: str) -> tuple[object, object, Optional[str], Optional[str]]:
    """Los extremos ya validados en la forma de la frecuencia, y su forma canónica.

    Un extremo vacío queda en `None`: quien llama lo completa con el primer o el último período
    publicado de esa zona y periodicidad.
    """
    d_txt, h_txt = desde.strip(), hasta.strip()
    if periodicidad == "mensual":
        d = _mes(d_txt, "desde") if d_txt else None
        h = _mes(h_txt, "hasta") if h_txt else None
        if d is not None and h is not None:
            _orden(d, h)
        return (
            d.strftime("%Y-%m") if d else None,
            h.strftime("%Y-%m") if h else None,
            d.strftime("%Y-%m") if d else None,
            h.strftime("%Y-%m") if h else None,
        )
    if periodicidad == "trimestral":
        d = h = None
        if d_txt:
            md = _TRIMESTRE.match(d_txt)
            if md is None:
                raise ValueError(f"desde: {desde!r} no es un trimestre AAAA-T1")
            d = (int(md.group(1)), int(md.group(2)))
        if h_txt:
            mh = _TRIMESTRE.match(h_txt)
            if mh is None:
                raise ValueError(f"hasta: {hasta!r} no es un trimestre AAAA-T1")
            h = (int(mh.group(1)), int(mh.group(2)))
        if d is not None and h is not None and d > h:
            raise ValueError(f"desde {desde} es posterior a hasta {hasta}: el rango está invertido")
        return d, h, d_txt if d_txt else None, h_txt if h_txt else None
    d = h = None
    if d_txt:
        md = _ANIO.match(d_txt)
        if md is None:
            raise ValueError(f"desde: {desde!r} no es un año AAAA")
        d = int(md.group(1))
    if h_txt:
        mh = _ANIO.match(h_txt)
        if mh is None:
            raise ValueError(f"hasta: {hasta!r} no es un año AAAA")
        h = int(mh.group(1))
    if d is not None and h is not None and d > h:
        raise ValueError(f"desde {desde} es posterior a hasta {hasta}: el rango está invertido")
    return d, h, str(d) if d is not None else None, str(h) if h is not None else None


def _clave(periodo: str, periodicidad: str) -> object:
    if periodicidad == "mensual":
        return periodo
    if periodicidad == "trimestral":
        m = _TRIMESTRE.match(periodo)
        return (int(m.group(1)), int(m.group(2)))
    return int(periodo)


def desempleo_ine(
    zona: str = "total_pais", periodicidad: str = "mensual", desde: str = "", hasta: str = ""
) -> DesempleoIne:
    """La tasa de desempleo de ECH0013 para un área y una frecuencia.

    `zona`: total_pais, montevideo, interior, localidades_5000_o_mas o localidades_pequenas_rurales.
    `periodicidad`: mensual, trimestral o anual. Sin fechas, el último período publicado; con `desde`
    y `hasta`, el rango inclusivo con la forma de esa frecuencia (AAAA-MM, AAAA-T# o AAAA). Con un
    solo extremo, el que falta se completa con el primer o el último período publicado de esa zona y
    periodicidad."""
    if zona not in ine_ech.ZONAS:
        raise ValueError(f"zona {zona!r}: se espera una de {', '.join(ine_ech.ZONAS)}")
    if periodicidad not in ine_ech.FRECUENCIAS:
        raise ValueError(f"periodicidad {periodicidad!r}: se espera una de {', '.join(ine_ech.FRECUENCIAS)}")
    inicio, fin = desde.strip(), hasta.strip()
    con_rango = bool(inicio or fin)
    if con_rango:
        clave_desde, clave_hasta, canon_desde, canon_hasta = _rango(periodicidad, inicio, fin)
    else:
        clave_desde = clave_hasta = None
        canon_desde = canon_hasta = None
    datos, ruta = cache.archivo(
        cache.directorio() / "ine" / "ech.xlsx", ine_ech.descargar, ine_ech.leer, cache.DIA, url=ine_ech.URL
    )
    serie = next(s for s in datos["series"] if s["zona"] == zona and s["frecuencia"] == periodicidad)
    puntos = serie["puntos"]
    # por clave y no por posición: la planilla puede traer los períodos desordenados
    ultimo_punto = max(puntos, key=lambda p: _clave(p["periodo"], periodicidad))
    primero = min(puntos, key=lambda p: _clave(p["periodo"], periodicidad))["periodo"]
    ultimo = ultimo_punto["periodo"]
    if not con_rango:
        elegidos = [ultimo_punto]
    else:
        if clave_desde is None:
            clave_desde, canon_desde = _clave(primero, periodicidad), primero
        if clave_hasta is None:
            clave_hasta, canon_hasta = _clave(ultimo, periodicidad), ultimo
        if (
            clave_desde > clave_hasta
            or clave_hasta < _clave(primero, periodicidad)
            or clave_desde > _clave(ultimo, periodicidad)
        ):
            raise ValueError(
                f"sin datos de {zona}/{periodicidad} entre {canon_desde} y {canon_hasta}: la serie va de "
                f"{primero} a {ultimo}. No se estiman períodos."
            )
        elegidos = [p for p in puntos if clave_desde <= _clave(p["periodo"], periodicidad) <= clave_hasta]
        if not elegidos:
            raise ValueError(
                f"sin datos de {zona}/{periodicidad} entre {canon_desde} y {canon_hasta}: la serie va de "
                f"{primero} a {ultimo}. No se estiman períodos."
            )
    return {
        "serie": f"Tasa de desempleo, {serie['zona_etiqueta']}, {periodicidad}",
        "zona": zona,
        "zona_etiqueta": serie["zona_etiqueta"],
        "periodicidad": periodicidad,
        "puntos": elegidos,
        "notas": datos["notas"],
        "nota": NOTA
        + (
            f" La serie publicada arranca en {primero}: lo anterior no está."
            if con_rango and clave_desde < _clave(primero, periodicidad)
            else ""
        )
        + (
            f" La serie publicada llega a {ultimo}: lo posterior no está."
            if con_rango and _clave(ultimo, periodicidad) < clave_hasta
            else ""
        ),
        "fuente": FUENTE_DESEMPLEO_INE,
        "bajado": cache.sello(ruta),
    }


NOTA_ICC = (
    "Las tres series tienen la base junio 2023 = 100: el índice sirve para cocientes entre dos meses, no "
    "para leerse solo. `general` y `privada` empiezan en junio de 2023; la única que llega a 1976 es "
    "`publica`, la de las viviendas con participación del sector público: antes de 2023 no hay ICCV "
    "general. Los meses con (1) o (2) en la planilla traen en `corregidos` la nota de la fuente: su índice "
    "no es el que se publicó primero. La variación mensual es la que publica el INE."
)

NOTA_IMS = (
    "Índice de salarios nominales: no descuenta la inflación; el índice real es otra planilla del INE. "
    "Base julio 2008 = 100 para toda la serie: sirve para cocientes entre dos meses, no para leerse solo. "
    "El último mes es el último cerrado, que el INE publica semanas después. La variación mensual es la "
    "que publica el INE."
)


class PuntoIndiceIne(TypedDict):
    """Un mes de la serie. `variacion_mensual` es la publicada, en %, o `None` si la fuente no la trae."""

    mes: str
    indice: float
    variacion_mensual: Optional[float]


class CostoConstruccion(cache.Procedencia, TypedDict):
    """La respuesta de `costo_construccion()`."""

    serie: str
    base: str
    meses: list[PuntoIndiceIne]
    factor: NotRequired[float]
    variacion_pct: NotRequired[float]
    corregidos: dict[str, str]
    nota: str
    fuente: str
    bajado: str
    copia_vencida: NotRequired[bool]
    aviso: NotRequired[str]


class IndiceSalarios(cache.Procedencia, TypedDict):
    """La respuesta de `indice_salarios()`."""

    base: str
    meses: list[PuntoIndiceIne]
    factor: NotRequired[float]
    variacion_pct: NotRequired[float]
    nota: str
    fuente: str
    bajado: str
    copia_vencida: NotRequired[bool]
    aviso: NotRequired[str]


def costo_construccion(serie: str = "general", desde: str = "", hasta: str = "") -> CostoConstruccion:
    """El Índice del Costo de la Construcción de Vivienda (ICCV) del INE, mes a mes.

    `serie`: general, publica o privada. Sin fechas, los últimos 13 meses; con `desde` y `hasta`
    (AAAA-MM), el rango inclusivo de hasta 240 meses, con `factor` y `variacion_pct` entre los dos
    extremos. Con un solo extremo, el que falta se completa con el inicio o el fin de la serie
    publicada. `publica` es la única serie que llega a 1976."""
    if serie not in SERIES_ICC:
        raise ValueError(f"serie {serie!r}: se espera general, publica o privada")
    rango = _rango_meses(desde, hasta)
    datos, ruta = cache.archivo(
        cache.directorio() / "ine" / "icc.xlsx", ine_icc.descargar, ine_icc.leer, cache.DIA, url=ine_icc.URL
    )
    nombre = SERIES_ICC[serie]
    indice = datos["series"][nombre]
    variaciones = datos["variacion_mensual"][nombre]
    resuelto = _rango_en_serie(indice, rango, serie) if rango is not None else None
    meses = _meses_elegidos(indice, rango, serie)
    salida: CostoConstruccion = {
        "serie": serie,
        "base": datos["base"],
        "meses": [{"mes": m, "indice": indice[m], "variacion_mensual": variaciones.get(m)} for m in meses],
        "corregidos": {m: datos["corregidos"][m] for m in meses if m in datos["corregidos"]},
        "nota": NOTA_ICC,
        "fuente": FUENTE_ICC_INE,
        "bajado": cache.sello(ruta),
    }
    if resuelto is not None:
        factor = ine_icc.cociente(indice, resuelto[1], resuelto[0])
        salida["factor"] = round(factor, 6)
        salida["variacion_pct"] = round((factor - 1) * 100, 4)
    return salida


def indice_salarios(desde: str = "", hasta: str = "") -> IndiceSalarios:
    """El Índice Medio de Salarios (IMS) general del INE, mes a mes.

    Sin fechas, los últimos 13 meses; con `desde` y `hasta` (AAAA-MM), el rango inclusivo de hasta 240
    meses, con `factor` y `variacion_pct` entre los dos extremos. Con un solo extremo, el que falta
    se completa con el inicio o el fin de la serie publicada. Son salarios nominales: no descuenta
    la inflación."""
    rango = _rango_meses(desde, hasta)
    datos, ruta = cache.archivo(
        cache.directorio() / "ine" / "ims.xls", ine_ims.descargar, ine_ims.leer, cache.DIA, url=ine_ims.URL
    )
    indice = datos["indice"]
    resuelto = _rango_en_serie(indice, rango, "del IMS") if rango is not None else None
    meses = _meses_elegidos(indice, rango, "del IMS")
    salida: IndiceSalarios = {
        "base": datos["base"],
        "meses": [
            {"mes": m, "indice": indice[m], "variacion_mensual": datos["variacion_mensual"].get(m)} for m in meses
        ],
        "nota": NOTA_IMS,
        "fuente": FUENTE_IMS_INE,
        "bajado": cache.sello(ruta),
    }
    if resuelto is not None:
        factor = ine_ims.cociente(indice, resuelto[1], resuelto[0])
        salida["factor"] = round(factor, 6)
        salida["variacion_pct"] = round((factor - 1) * 100, 4)
    return salida
