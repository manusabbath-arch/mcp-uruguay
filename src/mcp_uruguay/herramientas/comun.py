"""Lo que comparten las herramientas: tipos de respuesta, fuentes citadas y ayudantes de fechas."""

from __future__ import annotations

import unicodedata
from datetime import date
from typing import Union

# En Python < 3.12, pydantic no arma el esquema de un `typing.TypedDict`: el SDK se queda sin
# esquema de salida y la respuesta sin `structuredContent`. Medido en el CI de 3.10 y 3.11.
from typing_extensions import NotRequired, TypedDict

from mcp_uruguay import cache


def _fecha(texto: str, campo: str) -> date:
    try:
        return date.fromisoformat(texto.strip())
    except ValueError:
        raise ValueError(f"{campo}: {texto!r} no es una fecha AAAA-MM-DD") from None


def _mes(texto: str, campo: str) -> date:
    try:
        anio, mes = texto.strip().split("-")
        return date(int(anio), int(mes), 1)
    except ValueError:
        raise ValueError(f"{campo}: {texto!r} no es un mes AAAA-MM") from None


def _orden(desde: date, hasta: date, campos: tuple[str, str] = ("desde", "hasta")) -> None:
    """Un rango invertido se rechaza: filtrarlo devolvería una lista vacía que parece «no hay datos»."""
    if desde > hasta:
        raise ValueError(f"{campos[0]} {desde} es posterior a {campos[1]} {hasta}: el rango está invertido")


def _cantidad(valor: int, maximo: int, campo: str = "cantidad", minimo: int = 1) -> int:
    """Una cantidad fuera de rango se rechaza con el rango, en vez de cambiarla en silencio."""
    if not minimo <= valor <= maximo:
        raise ValueError(f"{campo} {valor}: tiene que ir de {minimo} a {maximo}")
    return valor


def _coordenadas(lat: float, lon: float) -> None:
    if not -90 <= lat <= 90 or not -180 <= lon <= 180:
        raise ValueError(
            f"latitud {lat} / longitud {lon}: coordenadas imposibles (se esperan grados decimales, latitud "
            "entre -90 y 90 primero; Uruguay está cerca de -33, -56)"
        )


class VariacionReal(cache.Procedencia, TypedDict):
    """La respuesta de `variacion_real()`. `indice` trae el valor de cada mes y su descripción."""

    variacion_nominal_pct: float
    inflacion_del_periodo_pct: float
    variacion_real_pct: float
    monto_inicial_en_moneda_final: float
    moneda: str
    indice: dict[str, Union[float, str]]
    nota: str
    fuente: str
    bajado: str
    copia_vencida: NotRequired[bool]
    aviso: NotRequired[str]


def _sin_tildes(texto: str) -> str:
    return unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode().upper().strip()


#: Lo que se escribe cuando el mes no se sabe: el que la fuente tenga publicado.
ULTIMO = ("ultimo", "último")

#: Las partículas que van en minúscula dentro de un nombre propio del interior.
_PARTICULAS = frozenset({"de", "del", "la", "las", "los", "y"})


def _pide_ultimo(periodo: str) -> bool:
    """«ultimo» (con o sin tilde) es el mes final que no se sabe: lo resuelve cada herramienta."""
    return periodo.strip().lower() in ULTIMO


def _nombre_propio(texto: str) -> str:
    """Un nombre de lugar como se escribe, no como lo guarda la capa.

    Las capas del INE traen `PAYSANDU` y `SAN JOSE DE MAYO` en mayúsculas: un nombre propio no se lee así.
    Solo se cambia la caja, no las tildes, que la fuente no tiene y no se adivinan.
    """
    palabras = texto.strip().split()
    return " ".join(
        palabra.lower() if i and palabra.lower() in _PARTICULAS else palabra.capitalize()
        for i, palabra in enumerate(palabras)
    )
