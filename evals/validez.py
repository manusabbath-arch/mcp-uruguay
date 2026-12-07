"""Validez de la comparación: identidad efectiva del brazo, manifiesto de experimento y clasificación
de límites de cuota.

Lo que hace auditables los resultados: qué paquete, en qué versión, con qué CLI y con qué
configuración corrió cada brazo (R3); el manifiesto de la corrida con hashes del prompt, del banco
de preguntas y de las definiciones de brazos, para no mezclar experimentos al reanudar; y la
distinción entre cuota agotada (que no se reintenta, S1) y throttling pasajero (que sí).
"""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
from typing import Any

PATRONES_AGOTADO = (
    r"usage limit",
    r"usage_limit",
    r"weekly limit",
    r"monthly limit",
    r"quota (exceeded|exhausted|reached)",
    r"insufficient_quota",
    r"limit (has been )?reached",
    r"try again (at|in) ",
    r"resets? (at|on) ",
)
_PATRONES_AGOTADO = tuple(re.compile(p, re.I) for p in PATRONES_AGOTADO)

_PATRON_REINICIO = re.compile(r"(?:try again (?:at|in) |resets? (?:at|on) |limit resets )([^,.;|]+)", re.I)


def es_agotamiento(texto: str) -> bool:
    """¿El texto de un 429 o de un motor dice que la cuota se agotó (no un throttle pasajero)?"""
    return any(p.search(texto) for p in _PATRONES_AGOTADO)


def reinicio_de(texto: str) -> str | None:
    """La hora o plazo de reinicio que el proveedor menciona (`try again at 22:16`), o None."""
    m = _PATRON_REINICIO.search(texto or "")
    return m.group(1).strip() if m else None


def pin_de(brazo: dict) -> dict | None:
    """El paquete pineado de un brazo stdio, desde un argumento `paquete==version`."""
    for a in brazo.get("args", []):
        m = re.fullmatch(r"([A-Za-z0-9_.-]+)==([0-9][A-Za-z0-9._-]*)", a)
        if m:
            return {"paquete": m.group(1), "version": m.group(2)}
    return None


def version_cli(comando: str) -> str | None:
    """Versión observable de un CLI (`codex --version`), o None si no lo hay o no responde."""
    try:
        r = subprocess.run([comando, "--version"], capture_output=True, text=True, timeout=15, check=False)
    except (OSError, subprocess.SubprocessError):
        return None
    if r.returncode != 0:
        return None
    salida = (r.stdout or r.stderr).strip().splitlines()
    return salida[0] if salida else None


def identidad_brazos(brazos: list[dict], codex_cli: str | None = None) -> dict:
    """La identidad declarada de cada brazo: pin (paquete, versión) o el tipo sin servidor."""
    salida = {}
    for brazo in brazos:
        if brazo["tipo"] == "sin":
            salida[brazo["id"]] = {"tipo": "sin", "paquete": None}
        elif brazo["tipo"] == "stdio":
            salida[brazo["id"]] = {"tipo": "stdio", **(pin_de(brazo) or {})}
        else:
            salida[brazo["id"]] = {"tipo": brazo["tipo"], "url": brazo.get("url")}
    if codex_cli is not None:
        for v in salida.values():
            v["codex_cli"] = codex_cli
    return salida


# --- Manifiesto de experimento ----------------------------------------------------------------------


def _hash_canonico(objeto: Any) -> str:
    texto = json.dumps(objeto, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


def claves_experimento(*, motor, modelo, esfuerzo, panel, instrucciones) -> dict:
    """Lo que define el experimento más allá de los hashes: condiciones que no se pueden mezclar."""
    return {
        "motor": motor,
        "modelo": modelo,
        "esfuerzo": esfuerzo,
        "panel": panel,
        "instrucciones": bool(instrucciones),
    }


def crear_manifiesto(
    *, experimento: dict, sistema: str, preguntas: list[dict], brazos: list[dict], versiones: dict
) -> dict:
    """El manifiesto de la corrida: condiciones + hashes + identidad declarada de brazos y CLI."""
    return {
        "experimento": experimento,
        "hashes": {
            "sistema_prompt": _hash_canonico(sistema),
            "preguntas": _hash_canonico(preguntas),
            "brazos": _hash_canonico(brazos),
        },
        "brazos": brazos,
        "versiones": versiones,
    }


DIFERENCIAS_CLAVE = (
    ("experimento", "motor"),
    ("experimento", "modelo"),
    ("experimento", "esfuerzo"),
    ("experimento", "panel"),
    ("experimento", "instrucciones"),
)


def validar_manifiesto(guardado: dict, actual: dict) -> None:
    """Rechaza un parcial cuyo experimento no coincide. Levanta ValueError con las diferencias."""
    if guardado.get("hashes") is None:
        raise ValueError("el parcial no tiene manifiesto con hashes: no se puede validar el experimento")
    diferencias = [f"{a}.{b}: {g} != {n}" for a, b in DIFERENCIAS_CLAVE for g, n in _pares(guardado, actual, a, b)]
    for nombre in ("sistema_prompt", "preguntas", "brazos"):
        g, n = guardado["hashes"].get(nombre), actual["hashes"].get(nombre)
        if g != n:
            diferencias.append(f"hashes.{nombre}: distinto")
    if diferencias:
        raise ValueError("experimento incompatible: " + "; ".join(diferencias))


def _pares(guardado: dict, actual: dict, seccion: str, campo: str):
    g, n = guardado.get(seccion, {}).get(campo), actual.get(seccion, {}).get(campo)
    if g != n:
        return [(g, n)]
    return []
