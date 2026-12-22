"""Sobre común de errores: el mismo para todas las herramientas.

Un error no es un texto suelto: dice qué falló (`codigo`), en castellano para quien llama
(`mensaje`), qué puede hacer (`sugerencia`), de qué fuente y URL se hablaba, desde cuándo no se
puede consultar, cuándo conviene reintentar y, aparte, el detalle técnico que sirve para depurar
(código SOAP, nombre de archivo interno) y que no deben confundirse con el motivo.

El valor de `detalle_tecnico` puede ser `None` cuando quien responde es un servidor HTTP: una ruta
local o el cuerpo de un XML no se publican a internet.
"""

from __future__ import annotations

import json
import re
from typing import Any, Optional

from mcp_uruguay import cache

#: Los códigos que puede devolver un error. No se agregan valores sin cambiar este contrato.
VALIDACION = "VALIDACION"
SIN_DATOS = "SIN_DATOS"
FUENTE_CAIDA = "FUENTE_CAIDA"
SIN_CACHE = "SIN_CACHE"
PARAMETRO_INVALIDO = "PARAMETRO_INVALIDO"

CODIGOS = (VALIDACION, SIN_DATOS, FUENTE_CAIDA, SIN_CACHE, PARAMETRO_INVALIDO)

_URL = re.compile(r"https?://[^\s\"'<>]+")


def url_del_error(texto: str) -> Optional[str]:
    """La URL que aparece en el mensaje de un error de red, si la hay, sin signos de puntuación finales."""
    encontrada = _URL.search(texto or "")
    if not encontrada:
        return None
    return encontrada.group(0).rstrip(".,;:)]}")


def sobre(
    codigo: str,
    mensaje: str,
    *,
    sugerencia: Optional[str] = None,
    fuente: Optional[str] = None,
    url_fallida: Optional[str] = None,
    detalle_tecnico: Optional[str] = None,
    reintentar_en: Optional[int] = None,
) -> dict[str, Any]:
    """El sobre de error con los campos mínimos, siempre los mismos."""
    if codigo not in CODIGOS:
        raise ValueError(f"código de error desconocido: {codigo!r}")
    return {
        "codigo": codigo,
        "mensaje": mensaje,
        "sugerencia": sugerencia,
        "fuente": fuente,
        "url_fallida": url_fallida,
        "ultimo_intento": cache.ahora().isoformat(timespec="seconds"),
        "reintentar_en": reintentar_en,
        "detalle_tecnico": detalle_tecnico,
    }


def como_texto(datos: dict[str, Any]) -> str:
    """El sobre tal como viaja en el texto de un `ToolError`: JSON compacto y legible por máquina."""
    return json.dumps(datos, ensure_ascii=False, separators=(",", ":"))


def para_red(
    herramienta: str,
    mensaje: str,
    err: BaseException,
    *,
    reintentar: bool,
    con_detalle: bool,
    codigo_http: Optional[int] = None,
) -> str:
    """El texto de un `ToolError` cuando la fuente no respondió.

    `mensaje` conserva la frase de siempre («No se pudo consultar la fuente… Probar de nuevo más
    tarde» o «La fuente rechazó el pedido… No se arregla reintentando»); el resto del sobre va en
    campos separados. El texto crudo del error solo entra en `detalle_tecnico` y solo si
    `con_detalle` es verdadero (stdio); por HTTP se omite.
    """
    detalle = str(err) if con_detalle else (f"HTTP {codigo_http}" if codigo_http else None)
    datos = sobre(
        FUENTE_CAIDA,
        mensaje,
        sugerencia=(
            "Reintentar en 60 s. Si sigue igual, consultar `estado_fuentes` o `diagnostico`."
            if reintentar
            else "No reintentar: la fuente rechazó el pedido. Revisar argumentos o la URL de la fuente."
        ),
        fuente=herramienta,
        url_fallida=url_del_error(str(err)),
        detalle_tecnico=detalle,
        reintentar_en=60 if reintentar else None,
    )
    return como_texto(datos)


def para_valor(
    herramienta: str,
    err: ValueError,
    *,
    codigo: str = PARAMETRO_INVALIDO,
    con_detalle: bool = True,
) -> str:
    """El texto de un `ToolError` para un rechazo escrito por un lector o una validación."""
    detalle = getattr(err, "detalle_tecnico", None)
    datos = sobre(
        codigo,
        str(err),
        sugerencia=(
            "Corregir el argumento indicado en el mensaje. No reintentar igual."
            if codigo == PARAMETRO_INVALIDO
            else "Revisar la combinación de argumentos: se pide uno u otro, no los dos. No reintentar igual."
            if codigo == VALIDACION
            else "El dato no existe en esa fuente o período: no es una falla de red."
        ),
        fuente=herramienta,
        url_fallida=url_del_error(str(err)),
        detalle_tecnico=str(detalle) if con_detalle and detalle else None,
        reintentar_en=None,
    )
    return como_texto(datos)


def parsear(texto: str) -> Optional[dict[str, Any]]:
    """Extrae el sobre JSON que el SDK envuelve en el texto de un ToolError; None si no lo hay."""
    if not isinstance(texto, str):
        return None
    inicio, fin = texto.find("{"), texto.rfind("}")
    if inicio < 0 or fin <= inicio:
        return None
    try:
        datos = json.loads(texto[inicio : fin + 1])
    except ValueError:
        return None
    return datos if isinstance(datos, dict) and "codigo" in datos else None


_PATRONES_VALIDACION = (
    "se piden los dos",
    "se piden los dos extremos",
    "no los dos ni ninguno",
    "va sola",
    "van juntos",
    "va también",
    "y al revés",
    "o `anio`, o",
    "o van las dos fechas",
)


def codigo_de_valor(mensaje: str) -> str:
    """Distingue una combinación de argumentos inválida (`VALIDACION`) de un valor inválido."""
    return VALIDACION if any(p in mensaje for p in _PATRONES_VALIDACION) else PARAMETRO_INVALIDO
