"""Lo que comparten las herramientas: tipos de respuesta, fuentes citadas y ayudantes de fechas."""

from __future__ import annotations

import re
import unicodedata
from datetime import date, timedelta
from typing import Optional, Union

# En Python < 3.12, pydantic no arma el esquema de un `typing.TypedDict`: el SDK se queda sin
# esquema de salida y la respuesta sin `structuredContent`. Medido en el CI de 3.10 y 3.11.
from typing_extensions import NotRequired, TypedDict
from uydatos import feriados as _feriados

from mcp_uruguay import cache


def _fecha(texto: str, campo: str) -> date:
    limpio = texto.strip()
    try:
        return date.fromisoformat(limpio)
    except ValueError:
        pass
    # «14/12/2026» es como se escribe una fecha en Uruguay; se acepta para no obligar a recordar el ISO.
    partes = limpio.split("/")
    if len(partes) == 3 and all(p.isdigit() for p in partes):
        dia, mes, anio = (int(p) for p in partes)
        try:
            return date(anio, mes, dia)
        except ValueError:
            pass
    raise ValueError(f"{campo}: {texto!r} no es una fecha AAAA-MM-DD ni DD/MM/AAAA") from None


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


def _sin_archivo(motivo: object) -> str:
    """El motivo de un lector sin el nombre del archivo con que empieza: en la caché es un temporal
    (`.x.html.aed45719.nuevo`), que no le dice nada a quien pregunta y no se expone."""
    texto = str(motivo)
    cabeza, sep, resto = texto.partition(": ")
    return resto if sep and re.search(r"\.(html|xml|csv|json|xlsx?)(\.|$)", cabeza) else texto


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


#: Veinte años de meses en una consulta: alcanza para un ajuste y para mirar una serie larga.
MAX_MESES_RANGO = 240
#: Doce meses más el actual: lo que se mira de una serie mensual cuando no se piden fechas.
MESES_POR_DEFECTO = 13


def _rango_meses(desde: str, hasta: str) -> Optional[tuple[Optional[str], Optional[str]]]:
    """Los extremos pedidos (AAAA-MM), o `None` si no se piden fechas.

    Un extremo solo se completa en `_rango_en_serie` con el inicio o el fin publicado de la serie;
    el rango invertido y el tope se rechazan cuando los dos vienen, y al completar el que falta.
    """
    inicio, fin = desde.strip(), hasta.strip()
    if not inicio and not fin:
        return None
    d = _mes(inicio, "desde") if inicio else None
    h = _mes(fin, "hasta") if fin else None
    if d is not None and h is not None:
        _orden(d, h)
        _tope_meses(d, h)
    return (d.strftime("%Y-%m") if d else None, h.strftime("%Y-%m") if h else None)


def _tope_meses(d: date, h: date) -> None:
    cuantos = (h.year - d.year) * 12 + h.month - d.month + 1
    if cuantos > MAX_MESES_RANGO:
        raise ValueError(f"{cuantos} meses: hasta {MAX_MESES_RANGO} por consulta")


def _rango_en_serie(serie: dict, rango: tuple[Optional[str], Optional[str]], nombre: str) -> tuple[str, str]:
    """El rango pedido con el extremo que falta completado por la serie, validado y sin recortar.

    Un extremo fuera de la serie se rechaza en vez de recortarlo: devolver 2023-06 cuando se pidió
    1976 haría pasar una serie corta por la larga.
    """
    meses = sorted(serie)
    if not meses:
        raise ValueError(f"la serie {nombre} llegó vacía")
    desde, hasta = rango
    ini = desde if desde is not None else meses[0]
    fin = hasta if hasta is not None else meses[-1]
    if ini < meses[0] or ini > meses[-1] or fin < meses[0] or fin > meses[-1]:
        raise ValueError(
            f"la serie {nombre} va de {meses[0]} a {meses[-1]}: fuera de ese rango la fuente no publica y no se estima"
        )
    d, h = _mes(ini, "desde"), _mes(fin, "hasta")
    _orden(d, h)
    _tope_meses(d, h)
    return d.strftime("%Y-%m"), h.strftime("%Y-%m")


def _meses_elegidos(serie: dict, rango: Optional[tuple[Optional[str], Optional[str]]], nombre: str) -> list[str]:
    """Los meses pedidos de una serie mensual, o los últimos por defecto.

    Un extremo fuera de la serie se rechaza en vez de recortarlo: devolver 2023-06 cuando se pidió
    1976 haría pasar una serie corta por la larga.
    """
    meses = sorted(serie)
    if rango is None:
        return meses[-MESES_POR_DEFECTO:]
    desde, hasta = _rango_en_serie(serie, rango, nombre)
    return [m for m in meses if desde <= m <= hasta]


#: Palabras que se aceptan en lugar de una fecha: se resuelven contra el calendario uruguayo, nunca
#: contra el reloj de la máquina.
RELATIVAS = ("hoy", "ayer", "ultimo", "último", "ultimo_habil", "último hábil")


def _fecha_relativa(texto: str, campo: str, *, hoy: Optional[date] = None, ultimo: Optional[date] = None) -> date:
    """Una fecha AAAA-MM-DD, DD/MM/AAAA o una palabra relativa (`hoy`, `ayer`, `ultimo`, `ultimo_habil`).

    `ultimo` necesita que quien llama sepa cuál es el último dato real (`ultimo=`); sin ese dato se
    rechaza en vez de inventar una fecha. `ultimo_habil` resta fines de semana y feriados nacionales.
    """
    limpio = texto.strip().lower()
    hoy_ = hoy or cache.hoy()
    if limpio == "hoy":
        return hoy_
    if limpio == "ayer":
        return hoy_ - timedelta(days=1)
    if limpio in ("ultimo", "último"):
        if ultimo is None:
            raise ValueError(
                f"{campo}: 'ultimo' no se puede resolver acá sin el último dato de la serie; pasar una fecha"
            )
        return ultimo
    if limpio in ("ultimo_habil", "último hábil"):
        d = hoy_
        for _ in range(20):
            try:
                feriado = bool(_feriados.feriados_de(d))
            except ValueError:  # antes de 2002 la ley modelada no aplica: solo se miran los fines de semana
                feriado = False
            if d.weekday() < 5 and not feriado:
                return d
            d -= timedelta(days=1)
        raise ValueError(f"{campo}: no se encontró un día hábil en los 20 días anteriores a {hoy_}")
    return _fecha(texto, campo)


def _rango_abierto(
    desde: str,
    hasta: str,
    primero: date,
    ultimo: date,
    *,
    hoy: Optional[date] = None,
    campos: tuple[str, str] = ("desde", "hasta"),
) -> tuple[date, date]:
    """Un rango con un extremo o los dos: el que falta se completa con el inicio o el fin de la serie.

    `desde` solo llega hasta el último dato; `hasta` solo empieza en el primero. Los dos vacíos no
    se resuelven acá: cada herramienta decide qué significa pedir sin fechas.
    """
    ini = _fecha_relativa(desde, campos[0], hoy=hoy, ultimo=ultimo) if desde.strip() else primero
    fin = _fecha_relativa(hasta, campos[1], hoy=hoy, ultimo=ultimo) if hasta.strip() else ultimo
    _orden(ini, fin, campos)
    return ini, fin
