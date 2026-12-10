"""Alquileres: cuánto ajusta un alquiler entre dos meses según el CRA, el IPC, la UR o la URA."""

from __future__ import annotations

import math
from datetime import date
from pathlib import Path
from typing import Literal, Optional

# En Python < 3.12, pydantic no arma el esquema de un `typing.TypedDict`: el SDK se queda sin
# esquema de salida y la respuesta sin `structuredContent`. Medido en el CI de 3.10 y 3.11.
from typing_extensions import NotRequired, TypedDict
from uydatos import impo_valores, ine_ipc

from mcp_uruguay import cache
from mcp_uruguay.herramientas.comun import _mes

FUENTE_IMPO = "IMPO, valores de la UR, la URA y el CRA fijados por decreto, impo.com.uy/valores"
FUENTE_IPC = "INE, IPC del total del país (base octubre 2022 = 100), planilla del sitio del INE"

#: Los valores se fijan una vez por mes: unas horas alcanzan para ver el decreto nuevo el día que sale.
TTL_IMPO = 6 * 60 * 60
#: El INE publica el IPC a principios de mes.
TTL_IPC = cache.DIA

Indice = Literal["cra", "ipc", "ur", "ura"]

_CAMPO = {"cra": "cra", "ur": "ur", "ura": "ura"}


class ValorDelIndice(TypedDict):
    mes: str
    valor: float
    moneda: NotRequired[str]
    decretos: NotRequired[list[str]]


class AjusteAlquiler(cache.Procedencia, TypedDict):
    """La respuesta de `ajuste_alquiler()`."""

    indice: str
    desde: str
    hasta: str
    monto: float
    factor: float
    variacion_pct: float
    monto_ajustado: float
    valor_inicial: Optional[ValorDelIndice]
    valor_final: ValorDelIndice
    formula: str
    nota: str
    fuente: str
    bajado: str
    copia_vencida: NotRequired[bool]
    aviso: NotRequired[str]


def _meses_entre(a: date, b: date) -> int:
    return (b.year - a.year) * 12 + b.month - a.month


def _fila(filas: list[dict], mes: str) -> Optional[dict]:
    return next((f for f in filas if f["mes"] == mes), None)


#: Lo que se escribe cuando el mes no se sabe: el que la fuente tenga publicado.
_ULTIMO = ("ultimo", "último")


def _pide_ultimo(periodo: str) -> bool:
    return periodo.strip().lower() in _ULTIMO


def _datos(indice: Indice) -> tuple[dict, Path]:
    """El archivo del índice, de la caché o de la red. Sin él no se sabe qué mes es el último."""
    if indice == "ipc":
        return cache.archivo(
            cache.directorio() / "ine" / "ipc.xlsx", ine_ipc.descargar, ine_ipc.leer, TTL_IPC, url=ine_ipc.URL
        )
    return cache.archivo(
        cache.directorio() / "impo" / "valores.html",
        impo_valores.descargar,
        impo_valores.leer,
        TTL_IMPO,
        url=impo_valores.URL,
    )


def _ultimo_publicado(indice: Indice) -> date:
    """El último mes con el valor de ese índice: la UR llega más lejos que la URA y cada una tiene el suyo."""
    datos, _ = _datos(indice)
    if indice == "ipc":
        publicado = max(datos["indice"])
    else:
        campo = _CAMPO[indice]
        publicado = max((f["mes"] for f in datos["filas"] if f.get(campo) is not None), default=None)
        if publicado is None:
            raise ValueError(f"IMPO no tiene ningún mes publicado de {campo.upper()}")
    return _mes(publicado, "hasta")


def _valor(datos: dict, mes: str, campo: str) -> tuple[float, Optional[str], list[str]]:
    """El valor publicado de un mes, o un error que dice por qué no hay."""
    fila = _fila(datos["filas"], mes)
    ultimo = max((f["mes"] for f in datos["filas"] if f.get(campo) is not None), default=None)
    if fila is None or fila.get(campo) is None:
        typo = next((a for a in datos["anomalias"] if (a["mes"], a["campo"]) == (mes, campo)), None)
        if typo:
            raise ValueError(
                f"{mes}: la fuente tiene un error de tipeo en {campo.upper()} ({typo['crudo']!r}) y no se adivina el "
                "número; usar otro índice o el decreto de ese mes"
            )
        raise ValueError(f"{mes}: IMPO no publicó {campo.upper()} para ese mes (el último que publicó es {ultimo})")
    moneda = fila.get(f"{campo}_moneda")
    decretos = fila["decreto_ura"] if campo == "ura" else fila["decreto_ur"]
    return fila[campo], moneda, decretos


def _con_valor(v: float, mes: str, moneda: Optional[str], decretos: list[str]) -> ValorDelIndice:
    salida: ValorDelIndice = {"mes": mes, "valor": v}
    if moneda:
        salida["moneda"] = moneda
    if decretos:
        salida["decretos"] = decretos
    return salida


def ajuste_alquiler(monto: float, desde: str, hasta: str, indice: Indice = "cra") -> AjusteAlquiler:
    if not isinstance(monto, (int, float)) or isinstance(monto, bool) or not math.isfinite(monto) or monto <= 0:
        raise ValueError(f"monto {monto!r}: se espera un monto positivo en pesos")
    if indice not in ("cra", "ipc", "ur", "ura"):
        raise ValueError(f"indice {indice!r}: se espera cra, ipc, ur o ura")
    d = _mes(desde, "desde")
    pedido_ultimo = _pide_ultimo(hasta)
    h = _ultimo_publicado(indice) if pedido_ultimo else _mes(hasta, "hasta")
    if d >= h:
        raise ValueError(f"desde {desde} tiene que ser anterior a hasta {hasta}")
    mes_d, mes_h = d.strftime("%Y-%m"), h.strftime("%Y-%m")
    if indice == "cra" and _meses_entre(d, h) != 12:
        raise ValueError(
            "el CRA es un coeficiente anual: `desde` tiene que ser doce meses antes de `hasta` "
            f"({mes_d} a {mes_h} son {_meses_entre(d, h)}). Para otro período, ipc, ur o ura"
        )
    if indice == "ipc":
        datos, ruta = _datos(indice)
        serie = datos["indice"]
        for mes in (mes_d, mes_h):
            if mes not in serie:
                raise ValueError(f"{mes}: el INE no publicó el IPC de ese mes (va de {min(serie)} a {max(serie)})")
        factor = ine_ipc.cociente(serie, mes_h, mes_d)
        inicial = _con_valor(serie[mes_d], mes_d, None, [])
        final = _con_valor(serie[mes_h], mes_h, None, [])
        formula = f"IPC({mes_h}) / IPC({mes_d}), índice base octubre 2022 = 100"
        nota = (
            "Cociente de los índices de los dos meses nombrados. Cada contrato dice qué meses del IPC toma "
            "(el del mes del ajuste, el anterior...) y esta herramienta no lo decide: pedir los meses que "
            "dice el contrato. No es el CRA oficial ni lo reemplaza."
        )
        fuente = FUENTE_IPC
    else:
        datos, ruta = _datos(indice)
        campo = _CAMPO[indice]
        if indice == "cra":
            factor, _, decretos = _valor(datos, mes_h, "cra")
            inicial = None
            final = _con_valor(factor, mes_h, None, decretos)
            formula = f"CRA publicado para {mes_h}"
            nota = (
                "El CRA es el coeficiente que IMPO publica para los alquileres que se ajustan en ese mes; se "
                "devuelve tal cual y no se recalcula con el IPC (desde febrero de 2023 coinciden; antes, no siempre). "
                "Aplica si el contrato se ajusta por CRA: otros contratos usan UR, URA, IPC o UI."
            )
        else:
            v_d, mon_d, dec_d = _valor(datos, mes_d, campo)
            v_h, mon_h, dec_h = _valor(datos, mes_h, campo)
            if mon_d != mon_h:
                raise ValueError(
                    f"{mes_d} está en {mon_d} y {mes_h} en {mon_h}: antes de marzo de 1993 los valores están en "
                    "nuevos pesos (N$) y la fuente no declara la equivalencia"
                )
            factor = v_h / v_d
            inicial = _con_valor(v_d, mes_d, mon_d, dec_d)
            final = _con_valor(v_h, mes_h, mon_h, dec_h)
            formula = f"{indice.upper()}({mes_h}) / {indice.upper()}({mes_d})"
            nota = (
                f"Cociente de los valores de la {indice.upper()} de los dos meses, tal como IMPO los publica "
                "(el valor de un mes es el de su mes de vigencia). Aplica si el contrato se ajusta por "
                f"{indice.upper()}; el decreto de la URA va corrido un mes del de la UR."
            )
        fuente = FUENTE_IMPO
    if pedido_ultimo:
        nota = f"{nota} Se pidió el último mes publicado y se usó {mes_h}."
    return {
        "indice": indice,
        "desde": mes_d,
        "hasta": mes_h,
        "monto": monto,
        "factor": round(factor, 6),
        "variacion_pct": round((factor - 1) * 100, 4),
        "monto_ajustado": round(monto * factor, 2),
        "valor_inicial": inicial,
        "valor_final": final,
        "formula": formula,
        "nota": nota,
        "fuente": fuente,
        "bajado": cache.sello(ruta),
    }
