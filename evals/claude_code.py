"""Corre el banco de preguntas con el CLI de Claude Code en vez de la API.

    uv run --no-project python evals/claude_code.py --superficie completa,nucleo --conjunto desarrollo

`evaluar.py` habla con la Messages API y controla el ciclo del agente; éste le pide a `claude -p` que
lo haga con su propio arnés y los mismos `SISTEMA` y banco de preguntas. Sirve para una pregunta
distinta: cómo responde el servidor **tal como lo instala un cliente real**, con la búsqueda nativa de
herramientas de Claude Code. Por eso **los números no son comparables** con los modos `con`/`sin` de
`evaluar.py`: acá arriba hay un sistema de ~45.000 tokens del cliente y allá no.

Lo que sí se mide igual: la respuesta (`verificar`), la elección de herramienta (`eleccion`, que
desanida `usar_herramienta`) y los tokens. El costo que informa el CLI es a precio de lista; contra la
suscripción lo que se gasta es cuota, y la ventana de cinco horas se informa al final.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Optional

sys.path.insert(0, str(Path(__file__).resolve().parent))
import evaluar  # noqa: E402

AQUI = Path(__file__).resolve().parent
#: El nombre con el que el servidor entra en el `--mcp-config`; fija el prefijo de las herramientas.
SERVIDOR = "uruguay"
PREFIJO = f"mcp__{SERVIDOR}__"
#: El vecino del INE, que corre por HTTP: otro servidor y otro prefijo. No es una superficie local.
SERVIDOR_EXTERNO = "ine"
PREFIJO_EXTERNO = f"mcp__{SERVIDOR_EXTERNO}__"
INE_URL = "https://mcp.cambio-uruguay.com/mcp/ine"
#: Plazo de una pregunta, en segundos: una herramienta en frío tarda hasta ~78 s y después el modelo piensa.
PLAZO = 900


def config_mcp(superficie: str, python: Optional[str] = None) -> dict:
    """El `--mcp-config` que lanza el servidor con la superficie pedida."""
    return {
        "mcpServers": {
            SERVIDOR: {
                "command": python or sys.executable,
                "args": ["-m", "mcp_uruguay"],
                "env": {"MCP_URUGUAY_SUPERFICIE": superficie},
            }
        }
    }


def config_mcp_http(url: str = INE_URL, servidor: str = SERVIDOR_EXTERNO) -> dict:
    """El `--mcp-config` del vecino por HTTP.

    Es otro servidor, con sus instrucciones y sus herramientas tal como las publica: no se disfraza
    de superficie de `mcp-uruguay` ni se le inyecta `MCP_URUGUAY_SUPERFICIE`.
    """
    return {"mcpServers": {servidor: {"type": "http", "url": url}}}


def leer_eventos(lineas, prefijo: str = PREFIJO) -> dict:
    """Las métricas de una corrida a partir del `stream-json` del CLI.

    Los nombres de herramienta llegan como `mcp__<servidor>__<herramienta>`; se quita solo el
    `prefijo` que se pide. El nombre completo original queda en `nombres_originales`, así el brazo
    externo conserva el nombre tal como lo publica el vecino. En la superficie `nucleo` la elegida de
    verdad viaja dentro de `usar_herramienta`, igual que en `evaluar.py`.
    """
    m = {
        "llamadas": [],
        "nombres_originales": [],
        "usadas": [],
        "errores_herramienta": 0,
        "tokens_entrada": 0,
        "tokens_salida": 0,
        "tokens_cache_leidos": 0,
        "costo_usd": 0.0,
        "ventana_5h": None,
        "motivo_fin": "",
    }
    texto = ""
    #: El mismo id puede aparecer en dos eventos (`assistant` y su repetición con metadatos).
    vistos = set()
    for linea in lineas:
        linea = linea.strip()
        if not linea:
            continue
        try:
            evento = json.loads(linea)
        except ValueError:  # una línea que no es JSON (un aviso del CLI) no corta la lectura
            continue
        tipo = evento.get("type")
        if tipo == "assistant":
            for bloque in evento.get("message", {}).get("content", []):
                if bloque.get("type") != "tool_use":
                    continue
                original = bloque.get("name", "")
                if not original.startswith(prefijo) or bloque.get("id") in vistos:
                    continue
                vistos.add(bloque.get("id"))
                nombre = original[len(prefijo) :]
                m["llamadas"].append(nombre)
                m["nombres_originales"].append(original)
                entrada = bloque.get("input") or {}
                if nombre == evaluar.USAR and isinstance(entrada.get("nombre"), str):
                    m["usadas"].append(entrada["nombre"])
        elif tipo == "user":
            for bloque in evento.get("message", {}).get("content", []):
                if bloque.get("type") == "tool_result" and bloque.get("is_error"):
                    m["errores_herramienta"] += 1
        elif tipo == "rate_limit_event":
            ventana = ((evento.get("rate_limit_info") or {}).get("unifiedWindows") or {}).get("five_hour")
            if ventana:
                m["ventana_5h"] = ventana.get("utilization")
        elif tipo == "result":
            texto = evento.get("result") or ""
            m["motivo_fin"] = evento.get("terminal_reason") or evento.get("subtype") or ""
            uso = evento.get("usage") or {}
            # Lo que se cacheó primero también se paga como entrada, a otra tarifa.
            m["tokens_entrada"] += uso.get("input_tokens", 0) + uso.get("cache_creation_input_tokens", 0)
            m["tokens_salida"] += uso.get("output_tokens", 0)
            m["tokens_cache_leidos"] += uso.get("cache_read_input_tokens", 0)
            m["costo_usd"] += evento.get("total_cost_usd") or 0.0
            if evento.get("is_error"):
                m["motivo_fin"] = "error_cli"
    return {"texto": texto, **m}


def _comando(pregunta: str, config: Path, modelo: str) -> list[str]:
    return [
        "claude",
        "-p",
        pregunta,
        "--output-format",
        "stream-json",
        "--verbose",
        # Sin herramientas propias: la única vía es este servidor, así que no puede buscar en la web.
        "--tools",
        "",
        "--strict-mcp-config",
        "--mcp-config",
        str(config),
        "--append-system-prompt",
        evaluar.SISTEMA,
        # No hay herramientas locales que puedan hacer daño; pedir permiso por cada llamada no tiene sentido.
        "--permission-mode",
        "bypassPermissions",
        "--model",
        modelo,
    ]


def _preguntar(pregunta: str, config: dict, modelo: str, prefijo: str) -> dict:
    """Una pregunta con el CLI y una configuración MCP: las métricas y el texto final."""
    inicio = time.monotonic()
    with tempfile.TemporaryDirectory(prefix="mcp-uruguay-eval-") as carpeta:
        ruta = Path(carpeta) / "mcp.json"
        ruta.write_text(json.dumps(config, ensure_ascii=False), encoding="utf-8")
        proceso = subprocess.run(
            _comando(pregunta, ruta, modelo),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=PLAZO,
        )
    if proceso.returncode != 0 and not proceso.stdout.strip():
        return {
            "texto": "",
            "llamadas": [],
            "nombres_originales": [],
            "usadas": [],
            "errores_herramienta": 0,
            "tokens_entrada": 0,
            "tokens_salida": 0,
            "tokens_cache_leidos": 0,
            "costo_usd": 0.0,
            "ventana_5h": None,
            "motivo_fin": f"error_cli_{proceso.returncode}",
            "segundos": round(time.monotonic() - inicio, 1),
        }
    m = leer_eventos(proceso.stdout.splitlines(), prefijo)
    m["segundos"] = round(time.monotonic() - inicio, 1)
    return m


def preguntar(pregunta: str, superficie: str, modelo: str, python: Optional[str] = None) -> dict:
    """Una pregunta contra `mcp-uruguay` con la superficie pedida."""
    return _preguntar(pregunta, config_mcp(superficie, python), modelo, PREFIJO)


def preguntar_externo(
    pregunta: str, url: str = INE_URL, modelo: Optional[str] = None, servidor: str = SERVIDOR_EXTERNO
) -> dict:
    """Una pregunta contra el vecino por HTTP, con su prefijo y sin tocar su configuración."""
    return _preguntar(
        pregunta,
        config_mcp_http(url, servidor),
        modelo or evaluar.MODELO,
        f"mcp__{servidor}__",
    )


def correr(preguntas: list[dict], superficies: list[str], *, modelo: str, python: Optional[str] = None) -> list[dict]:
    filas = []
    for p in preguntas:
        for superficie in superficies:
            m = preguntar(p["pregunta"], superficie, modelo, python)
            v = (
                {"correcta": False, "motivo": m["motivo_fin"], "valor": None}
                if m["motivo_fin"].startswith("error_")
                else evaluar.verificar(p, m["texto"])
            )
            fila = {
                "id": p["id"],
                "conjunto": p["conjunto"],
                "tipo": p["tipo"],
                "modo": superficie,
                "categoria": p.get("categoria"),
                **evaluar.eleccion(p, [*m["llamadas"], *m["usadas"]]),
                **v,
                **{k: valor for k, valor in m.items() if k != "texto"},
                "respuesta": m["texto"],
            }
            filas.append(fila)
            print(
                f"{p['id']:<34} {superficie:<9} {'OK' if v['correcta'] else '--'}  "
                f"{m['segundos']:5.1f}s  {m['costo_usd']:.2f} USD  {v['motivo']}",
                file=sys.stderr,
            )
    return filas


def correr_externo(
    preguntas: list[dict], url: str = INE_URL, *, modelo: str, servidor: str = SERVIDOR_EXTERNO
) -> list[dict]:
    """El brazo del vecino: respuesta y métricas, sin puntuar la elección contra nombres locales.

    El vecino publica sus propias herramientas: comparar su elección con `herramientas_esperadas`
    de este servidor mediría otra cosa. La elección se deja afuera; las llamadas quedan completas.
    """
    filas = []
    for p in preguntas:
        m = preguntar_externo(p["pregunta"], url, modelo, servidor)
        v = (
            {"correcta": False, "motivo": m["motivo_fin"], "valor": None}
            if m["motivo_fin"].startswith("error_")
            else evaluar.verificar(p, m["texto"])
        )
        fila = {
            "id": p["id"],
            "conjunto": p["conjunto"],
            "tipo": p["tipo"],
            "modo": servidor,
            "categoria": p.get("categoria"),
            **v,
            **{k: valor for k, valor in m.items() if k != "texto"},
            "respuesta": m["texto"],
        }
        filas.append(fila)
        print(
            f"{p['id']:<34} {servidor:<9} {'OK' if v['correcta'] else '--'}  "
            f"{m['segundos']:5.1f}s  {m['costo_usd']:.2f} USD  {v['motivo']}",
            file=sys.stderr,
        )
    return filas


def main(argv: Optional[list[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--brazo", default="local", choices=["local", "ine", "ambos"], help="qué servidor corre")
    ap.add_argument("--superficie", default="completa", help="completa, nucleo o las dos separadas por coma")
    ap.add_argument("--ine-url", default=INE_URL, help="el endpoint HTTP del vecino del INE")
    ap.add_argument("--conjunto", default="desarrollo", choices=["desarrollo", "reservado", "todos"])
    ap.add_argument("--archivo", type=Path, help="banco de preguntas aparte del conjunto habitual")
    ap.add_argument("--id", action="append", help="solo esta pregunta (se puede repetir)")
    ap.add_argument("--modelo", default=evaluar.MODELO)
    ap.add_argument("--python", help="intérprete para el servidor; por defecto, el que corre este script")
    ap.add_argument("--salida", type=Path, default=AQUI / "resultados")
    args = ap.parse_args(argv)

    if not shutil.which("claude"):
        ap.error("no está `claude` en el PATH: es el CLI de Claude Code, con la sesión iniciada")
    superficies = [s.strip() for s in args.superficie.split(",") if s.strip()]
    if args.brazo != "ine" and (not superficies or set(superficies) - {"completa", "nucleo"}):
        ap.error(f"--superficie {args.superficie!r}: las válidas son completa, nucleo")

    preguntas = evaluar.cargar(args.conjunto, args.id, args.archivo)
    if not preguntas:
        print("ninguna pregunta con esos filtros", file=sys.stderr)
        return 2
    filas = []
    if args.brazo in ("local", "ambos"):
        filas += correr(preguntas, superficies, modelo=args.modelo, python=args.python)
    if args.brazo in ("ine", "ambos"):
        filas += correr_externo(preguntas, args.ine_url, modelo=args.modelo)

    args.salida.mkdir(parents=True, exist_ok=True)
    if args.brazo == "local":
        nombre = f"claude-code-{'-'.join(superficies)}-{args.conjunto}.json"
    elif args.brazo == "ine":
        nombre = f"claude-code-ine-{args.conjunto}.json"
    else:
        nombre = f"claude-code-{'-'.join(superficies)}+ine-{args.conjunto}.json"
    (args.salida / nombre).write_text(
        json.dumps(
            {"modelo": args.modelo, "brazo": args.brazo, "superficies": superficies, "filas": filas},
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    print(evaluar.resumen(filas))
    costo = sum(f["costo_usd"] for f in filas)
    ventanas = [f["ventana_5h"] for f in filas if f["ventana_5h"] is not None]
    print(f"costo a precio de lista: {costo:.2f} USD", end="")
    if ventanas:
        print(f" · ventana de 5 h al {100 * max(ventanas):.0f} %")
    else:
        print()
    print("escrito", args.salida / nombre)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
