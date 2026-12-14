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
from mcp_uruguay.herramientas.comun import _mes, _orden

FUENTE_DESEMPLEO_INE = "INE, Tasa de desempleo por área geográfica (ECH0013), planilla del sitio del INE"
FUENTE_ICC_INE = "INE, Índice del Costo de la Construcción de Vivienda (ICCV), planilla del sitio del INE"
FUENTE_IMS_INE = "INE, Índice Medio de Salarios (IMS) general, planilla del sitio del INE"

#: El nombre que se pide -> la serie de la planilla.
SERIES_ICC = {"general": "iccv", "publica": "iccv_pu", "privada": "iccv_pr"}
#: Veinte años de meses en una consulta: alcanza para un ajuste y para mirar una serie larga.
MAX_MESES_INDICE = 240
#: Doce meses más el actual: lo que se mira de un índice cuando no se piden fechas.
MESES_POR_DEFECTO = 13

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


def _rango(periodicidad: str, desde: str, hasta: str) -> tuple[object, object, str, str]:
    """Los extremos ya validados en la forma de la frecuencia, y su forma canónica."""
    if periodicidad == "mensual":
        d, h = _mes(desde, "desde"), _mes(hasta, "hasta")
        _orden(d, h)
        return d.strftime("%Y-%m"), h.strftime("%Y-%m"), d.strftime("%Y-%m"), h.strftime("%Y-%m")
    if periodicidad == "trimestral":
        md, mh = _TRIMESTRE.match(desde.strip()), _TRIMESTRE.match(hasta.strip())
        if md is None:
            raise ValueError(f"desde: {desde!r} no es un trimestre AAAA-T1")
        if mh is None:
            raise ValueError(f"hasta: {hasta!r} no es un trimestre AAAA-T1")
        d, h = (int(md.group(1)), int(md.group(2))), (int(mh.group(1)), int(mh.group(2)))
        if d > h:
            raise ValueError(f"desde {desde} es posterior a hasta {hasta}: el rango está invertido")
        return d, h, desde.strip(), hasta.strip()
    md, mh = _ANIO.match(desde.strip()), _ANIO.match(hasta.strip())
    if md is None:
        raise ValueError(f"desde: {desde!r} no es un año AAAA")
    if mh is None:
        raise ValueError(f"hasta: {hasta!r} no es un año AAAA")
    d, h = int(md.group(1)), int(mh.group(1))
    if d > h:
        raise ValueError(f"desde {desde} es posterior a hasta {hasta}: el rango está invertido")
    return d, h, str(d), str(h)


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
    y `hasta`, el rango inclusivo con la forma de esa frecuencia (AAAA-MM, AAAA-T# o AAAA)."""
    if zona not in ine_ech.ZONAS:
        raise ValueError(f"zona {zona!r}: se espera una de {', '.join(ine_ech.ZONAS)}")
    if periodicidad not in ine_ech.FRECUENCIAS:
        raise ValueError(f"periodicidad {periodicidad!r}: se espera una de {', '.join(ine_ech.FRECUENCIAS)}")
    inicio, fin = desde.strip(), hasta.strip()
    if bool(inicio) != bool(fin):
        vacio = "desde" if not inicio else "hasta"
        raise ValueError(f"{vacio} vacío: se piden los dos extremos o ninguno (para el último período)")
    if inicio:
        clave_desde, clave_hasta, canon_desde, canon_hasta = _rango(periodicidad, inicio, fin)
    datos, ruta = cache.archivo(
        cache.directorio() / "ine" / "ech.xlsx", ine_ech.descargar, ine_ech.leer, cache.DIA, url=ine_ech.URL
    )
    serie = next(s for s in datos["series"] if s["zona"] == zona and s["frecuencia"] == periodicidad)
    puntos = serie["puntos"]
    if not inicio:
        elegidos = puntos[-1:]
    else:
        elegidos = [p for p in puntos if clave_desde <= _clave(p["periodo"], periodicidad) <= clave_hasta]
        if not elegidos:
            raise ValueError(
                f"sin datos de {zona}/{periodicidad} entre {canon_desde} y {canon_hasta}: la serie va de "
                f"{puntos[0]['periodo']} a {puntos[-1]['periodo']}. No se estiman períodos."
            )
    return {
        "serie": f"Tasa de desempleo, {serie['zona_etiqueta']}, {periodicidad}",
        "zona": zona,
        "zona_etiqueta": serie["zona_etiqueta"],
        "periodicidad": periodicidad,
        "puntos": elegidos,
        "notas": datos["notas"],
        "nota": NOTA,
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


def _fechas_indice(desde: str, hasta: str) -> Optional[tuple[str, str]]:
    """Los dos extremos (AAAA-MM), o `None` si no se piden fechas: se piden los dos o ninguno."""
    inicio, fin = desde.strip(), hasta.strip()
    if bool(inicio) != bool(fin):
        vacio = "desde" if not inicio else "hasta"
        raise ValueError(f"{vacio} vacío: se piden los dos extremos o ninguno (para los últimos meses)")
    if not inicio:
        return None
    d, h = _mes(inicio, "desde"), _mes(fin, "hasta")
    _orden(d, h)
    cuantos = (h.year - d.year) * 12 + h.month - d.month + 1
    if cuantos > MAX_MESES_INDICE:
        raise ValueError(f"{cuantos} meses: hasta {MAX_MESES_INDICE} por consulta")
    return d.strftime("%Y-%m"), h.strftime("%Y-%m")


def _elegidos(indice: dict[str, float], rango: Optional[tuple[str, str]], nombre: str) -> list[str]:
    """Los meses pedidos, o los últimos por defecto.

    Un extremo fuera de la serie se rechaza en vez de recortarlo: devolver 2023-06 cuando se pidió
    1976 haría pasar la serie corta del ICCV por la larga.
    """
    meses = sorted(indice)
    if rango is None:
        return meses[-MESES_POR_DEFECTO:]
    desde, hasta = rango
    if desde < meses[0] or hasta > meses[-1]:
        raise ValueError(
            f"la serie {nombre} va de {meses[0]} a {meses[-1]}: fuera de ese rango la fuente no publica y no se estima"
        )
    return [m for m in meses if desde <= m <= hasta]


def costo_construccion(serie: str = "general", desde: str = "", hasta: str = "") -> CostoConstruccion:
    """El Índice del Costo de la Construcción de Vivienda (ICCV) del INE, mes a mes.

    `serie`: general, publica o privada. Sin fechas, los últimos 13 meses; con `desde` y `hasta`
    (AAAA-MM), el rango inclusivo de hasta 240 meses, con `factor` y `variacion_pct` entre los dos
    extremos. `publica` es la única serie que llega a 1976."""
    if serie not in SERIES_ICC:
        raise ValueError(f"serie {serie!r}: se espera general, publica o privada")
    rango = _fechas_indice(desde, hasta)
    datos, ruta = cache.archivo(
        cache.directorio() / "ine" / "icc.xlsx", ine_icc.descargar, ine_icc.leer, cache.DIA, url=ine_icc.URL
    )
    nombre = SERIES_ICC[serie]
    indice = datos["series"][nombre]
    variaciones = datos["variacion_mensual"][nombre]
    meses = _elegidos(indice, rango, serie)
    salida: CostoConstruccion = {
        "serie": serie,
        "base": datos["base"],
        "meses": [{"mes": m, "indice": indice[m], "variacion_mensual": variaciones.get(m)} for m in meses],
        "corregidos": {m: datos["corregidos"][m] for m in meses if m in datos["corregidos"]},
        "nota": NOTA_ICC,
        "fuente": FUENTE_ICC_INE,
        "bajado": cache.sello(ruta),
    }
    if rango is not None:
        factor = ine_icc.cociente(indice, rango[1], rango[0])
        salida["factor"] = round(factor, 6)
        salida["variacion_pct"] = round((factor - 1) * 100, 4)
    return salida


def indice_salarios(desde: str = "", hasta: str = "") -> IndiceSalarios:
    """El Índice Medio de Salarios (IMS) general del INE, mes a mes.

    Sin fechas, los últimos 13 meses; con `desde` y `hasta` (AAAA-MM), el rango inclusivo de hasta 240
    meses, con `factor` y `variacion_pct` entre los dos extremos. Son salarios nominales: no descuenta
    la inflación."""
    rango = _fechas_indice(desde, hasta)
    datos, ruta = cache.archivo(
        cache.directorio() / "ine" / "ims.xls", ine_ims.descargar, ine_ims.leer, cache.DIA, url=ine_ims.URL
    )
    indice = datos["indice"]
    meses = _elegidos(indice, rango, "del IMS")
    salida: IndiceSalarios = {
        "base": datos["base"],
        "meses": [
            {"mes": m, "indice": indice[m], "variacion_mensual": datos["variacion_mensual"].get(m)} for m in meses
        ],
        "nota": NOTA_IMS,
        "fuente": FUENTE_IMS_INE,
        "bajado": cache.sello(ruta),
    }
    if rango is not None:
        factor = ine_ims.cociente(indice, rango[1], rango[0])
        salida["factor"] = round(factor, 6)
        salida["variacion_pct"] = round((factor - 1) * 100, 4)
    return salida
