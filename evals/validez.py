"""Validez de la comparación: identidad efectiva, manifiesto de experimento, preflight y diagnóstico
de filas (revisión R3, S1, L1, L2, L5).

Todo lo que decide si un resultado se puede creer:
- identidad del brazo: qué paquete, en qué versión, qué servidor respondió y con qué CLI corrió;
- manifiesto del experimento: hash del prompt, del banco de preguntas y de las definiciones de
  brazos, para que `--reanudar` no mezcle corridas con condiciones distintas;
- preflight: una llamada MCP real y exitosa con la configuración efectiva antes de aceptar un brazo;
- diagnóstico derivado de cada fila: si una herramienta se rechazó por permisos del cliente, o si la
  abstención viene de cobertura del servidor, más la marca de lineas base contaminadas.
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

PATRONES_PERMISO = (
    r"requires approval",
    r"approval policy",
    r"permission",
    r"not approved",
    r"unauthorized",
    r"access denied",
)
_PATRONES_PERMISO = tuple(re.compile(p, re.I) for p in PATRONES_PERMISO)

_PATRON_REINICIO = re.compile(r"(?:try again (?:at|in) |resets? (?:at|on) |limit resets )([^,.;|]+)", re.I)


def es_agotamiento(texto: str) -> bool:
    """¿El texto de un 429 o de un motor dice que la cuota se agotó (no un throttle pasajero)?"""
    return any(p.search(texto) for p in _PATRONES_AGOTADO)


def es_permiso(texto: str) -> bool:
    """¿El error de herramienta es un rechazo de permisos del cliente (p.ej. approval policy never)?"""
    return any(p.search(texto or "") for p in _PATRONES_PERMISO)


def reinicio_de(texto: str) -> str | None:
    """La hora o plazo de reinicio que el proveedor menciona (`try again at 22:16`), o None."""
    m = _PATRON_REINICIO.search(texto or "")
    return m.group(1).strip() if m else None


def diagnostico_herramientas(fila: dict) -> str | None:
    """Campo derivado: separa rechazo por permisos del cliente de lo que no cubrió el servidor.

    Nunca cambia `clase`: es una lectura que solo añade evidencia. Valores:
    `permisos_cliente` (un error de herramienta fue un rechazo de permisos), `sin_llamada` (se abstuvo
    sin llamar ninguna herramienta, no prueba cobertura del servidor), `cobertura_servidor` (se
    abstuvo con llamadas: el hueco es del servidor), None en los demás casos. El brazo `sin` no tiene
    herramientas por definición: su abstención no es evidencia de nada y queda en None.
    """
    if fila.get("clase") in ("error", "error_motor"):
        return None
    detalles = [d.get("texto", "") for d in fila.get("errores_herramienta_detalle", []) if isinstance(d, dict)]
    if es_permiso(" ".join(detalles)) or es_permiso(fila.get("motivo", "")):
        return "permisos_cliente"
    if fila.get("clase") == "abstencion":
        if (fila.get("identidad") or {}).get("tipo") == "sin":
            return None
        return "sin_llamada" if not fila.get("llamadas") else "cobertura_servidor"
    return None


# --- Identidad efectiva (R3) ------------------------------------------------------------------------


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


# --- Manifiesto de experimento (L5) -----------------------------------------------------------------


def _hash_canonico(objeto: Any) -> str:
    texto = json.dumps(objeto, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


def claves_experimento(*, motor, modelo, esfuerzo, panel, instrucciones, ciego=None) -> dict:
    """Lo que define el experimento más allá de los hashes: condiciones que no se pueden mezclar."""
    return {
        "motor": motor,
        "modelo": modelo,
        "esfuerzo": esfuerzo,
        "panel": panel,
        "instrucciones": bool(instrucciones),
        "ciego": ciego,  # el factor del control ciego: una corrida con dato alterado no se mezcla con una normal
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
    ("experimento", "ciego"),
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


# --- Preflight (L1) ---------------------------------------------------------------------------------


def pregunta_preflight(sonda: dict) -> str:
    """La instrucción de preflight para un motor de agente: exige una llamada real a la sonda."""
    nombre = sonda["herramienta"]
    argumentos = json.dumps(sonda.get("argumentos", {}), ensure_ascii=False)
    return (
        f"Preflight de permisos: llamá exactamente a la herramienta `brazo.{nombre}` del servidor `brazo` "
        f"con los argumentos {argumentos} y terminá con una última línea `RESPUESTA: PREFLIGHT`."
    )


async def preflight_mcp(brazo: dict, *, destino_de, timeout_conexion: float) -> dict:
    """Preflight de un brazo stdio/http: conectar, listar y ejecutar la sonda real.

    La sonda es `brazo["sonda"] = {"herramienta": ..., "argumentos": ...}`: una llamada barata y de
    solo lectura. Devuelve el dict de preflight; `aceptado` es False si no hubo una llamada exitosa.
    """
    sonda = brazo.get("sonda") or {}
    if not sonda.get("herramienta"):
        return {"aceptado": False, "etapa": "llamada", "sonda": None, "detalle": "brazo sin sonda declarada"}
    import anyio
    import evaluar
    from mcp import Client

    detalle_base = {"brazo": brazo["id"], "etapa": "conectar", "sonda": sonda["herramienta"]}
    try:
        with anyio.fail_after(timeout_conexion):
            async with Client(destino_de(brazo)) as sesion:
                with anyio.fail_after(timeout_conexion):
                    herramientas = await evaluar.herramientas_de(sesion)
                    info = getattr(sesion, "server_info", None)
                    servidor = {"nombre": getattr(info, "name", None), "version": getattr(info, "version", None)}
                    resultado = await sesion.call_tool(sonda["herramienta"], sonda.get("argumentos", {}))
    except Exception as e:
        motivo = str(getattr(e, "message", "") or e)
        return {**detalle_base, "aceptado": False, "detalle": f"{type(e).__name__}: {motivo}"}
    es_error = bool(getattr(resultado, "is_error", False))
    texto = evaluar._texto_de(resultado).strip()
    if es_error or not texto:
        return {
            **detalle_base,
            "etapa": "llamada",
            "aceptado": False,
            "detalle": "la llamada sonda devolvió error" if es_error else "la llamada sonda devolvió vacío",
        }
    return {
        **detalle_base,
        "etapa": "llamada",
        "aceptado": True,
        "herramientas": len(herramientas),
        "servidor": servidor,
        "detalle": f"sonda {sonda['herramienta']} ejecutó ok",
    }


async def preflight_codex(cliente, brazo: dict, *, sistema: str, modelo: str, esfuerzo: str, timeout: float) -> dict:
    """Preflight de un brazo stdio por Codex: la llamada real atraviesa `codex exec` con la config efectiva.

    No basta conectar ni listar: los permisos de aprobación solo se comprueban ejecutando la sonda a
    través de Codex. Sin una llamada exitosa del servidor brazo, el brazo queda rechazado.
    """
    detalle_base = {"brazo": brazo["id"], "etapa": "codex", "sonda": (brazo.get("sonda") or {}).get("herramienta")}
    texto, m = await cliente.preguntar(
        pregunta_preflight(brazo.get("sonda") or {}),
        sistema=sistema,
        brazo=brazo,
        modelo=modelo,
        esfuerzo=esfuerzo,
        timeout=timeout,
    )
    # El dict de Codex no mapea error por llamada: cuenta las del servidor brazo y resta las fallas.
    error_motor = m.get("error_motor")
    llamadas = [n for n in m.get("llamadas", []) if isinstance(n, str) and n.startswith("brazo.")]
    fallas = [d["herramienta"] for d in m.get("errores_herramienta_detalle", []) if isinstance(d, dict)]
    exitosas = [n for n in llamadas if n not in fallas]
    if exitosas:
        return {**detalle_base, "aceptado": True, "herramientas": None, "detalle": f"sonda ejecutó: {exitosas[0]}"}
    detalle = "; ".join(d.get("texto", "") for d in m.get("errores_herramienta_detalle", []) if isinstance(d, dict))
    detalle = (
        detalle or error_motor or (f"sin llamadas al servidor brazo {llamadas}" if llamadas else "no llamó al servidor")
    )
    return {**detalle_base, "aceptado": False, "detalle": detalle}
