"""Desempleo del INE: la tasa por área geográfica de ECH0013, en una llamada.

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
from typing_extensions import NotRequired, TypedDict
from uydatos import ine_ech

from mcp_uruguay import cache
from mcp_uruguay.herramientas.comun import _mes, _orden

FUENTE_DESEMPLEO_INE = "INE, Tasa de desempleo por área geográfica (ECH0013), planilla del sitio del INE"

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
