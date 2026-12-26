"""Mide si un modelo elige la herramienta correcta en su primera llamada (M6).

Diseño, medidas y tope de gasto: `docs/2026-12-23-prerregistro-eleccion-herramienta.md`.

Por cada pregunta de `evals/eleccion.json` se hace un solo pedido con las herramientas del modo
remoto y se mira la primera respuesta. No se ejecuta ninguna herramienta ni se sigue la conversación.

Sin `--correr` no se llama a la API: se informa qué se correría. Con `--correr` hay gasto.

    uv run --with anthropic python evals/eleccion.py                      # plan, sin gasto
    uv run --with anthropic python evals/eleccion.py --correr --piloto    # una pregunta por modelo
    uv run --with anthropic python evals/eleccion.py --correr             # corrida completa

El evaluador no impone el tope de gasto: se fija en la consola del proveedor.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import statistics
import subprocess
import sys
import unicodedata
from collections import Counter, defaultdict
from datetime import datetime, timezone
from importlib import metadata
from pathlib import Path
from typing import Any, Optional

import anyio
import evaluar
import jsonschema

AQUI = Path(__file__).resolve().parent
BANCO = AQUI / "eleccion.json"
MODELOS = ("claude-haiku-5-5", "claude-sonnet-5-6", "claude-opus-5-6")
ESFUERZO = "medium"
REPETICIONES = 3
#: Alcanza para el razonamiento y una llamada: la respuesta final no se pide.
MAX_TOKENS = 4096
SIN_HERRAMIENTA = "sin_herramienta"
#: En el estrato sin herramienta, pedir orientación no es llamar a una herramienta de datos.
ORIENTACION = "que_puedo_consultar"
#: Solo estos cierres son una respuesta que se puede juzgar; un rechazo o un corte por tokens, no.
CIERRES_CON_VEREDICTO = ("tool_use", "end_turn")
#: Los grupos de nombres vecinos del pre-registro: una confusión dentro de un grupo se informa aparte.
GRUPOS_VECINOS = (
    {"clima", "observaciones_inumet", "avisos_inumet"},
    {"nivel_rio", "nivel_rio_comparado", "nivel_rio_ina", "rios_del_pais"},
    {"cotizacion", "cotizacion_mensual"},
    {"pesos_constantes", "variacion_real", "ajuste_alquiler"},
)

SISTEMA = (
    "Respondés preguntas usando las herramientas disponibles cuando alguna sirve. "
    "Si ninguna sirve para la pregunta, decilo sin llamar a ninguna."
)


# --- Banco y superficie ------------------------------------------------------------------------------


def cargar(ids: Optional[list[str]] = None, archivo: Path = BANCO) -> list[dict]:
    preguntas = json.loads(archivo.read_text(encoding="utf-8"))["preguntas"]
    return [p for p in preguntas if not ids or p["id"] in ids]


def sha256_del_banco(archivo: Path = BANCO) -> str:
    return hashlib.sha256(archivo.read_bytes()).hexdigest()


async def herramientas_remotas() -> list[dict]:
    """Las herramientas que publica el modo remoto, con los tres campos que viajan al modelo.

    Ordenadas por nombre: las definiciones tienen que ser idénticas byte a byte en cada pedido para
    que la caché de prompts las cobre una sola vez.
    """
    from mcp import Client

    from mcp_uruguay.servidor import _HERRAMIENTAS_PILOTO, servidor

    async with Client(servidor) as sesion:
        todas = await evaluar.herramientas_de(sesion)
    return sorted((t for t in todas if t["name"] in _HERRAMIENTAS_PILOTO), key=lambda t: t["name"])


# --- Clasificación -----------------------------------------------------------------------------------


def _normal(valor: Any) -> Any:
    """Los textos sin tildes, mayúsculas ni espacios de borde; el resto, tal cual."""
    if not isinstance(valor, str):
        return valor
    sin_tildes = "".join(c for c in unicodedata.normalize("NFD", valor) if unicodedata.category(c) != "Mn")
    return " ".join(sin_tildes.casefold().split())


def _coincide(esperado: Any, recibido: Any) -> bool:
    if isinstance(esperado, bool) or isinstance(recibido, bool):
        return esperado is recibido
    if isinstance(esperado, (int, float)) and isinstance(recibido, (int, float)):
        return abs(esperado - recibido) < 1e-9
    return _normal(esperado) == _normal(recibido)


def clasificar(pregunta: dict, bloques: list, herramientas: list[dict]) -> dict:
    """El veredicto sobre la primera respuesta: qué herramienta eligió y con qué argumentos.

    Los argumentos solo se juzgan cuando la herramienta es la esperada: pasan el esquema de entrada
    y coinciden con los que la pregunta fija. Los que la pregunta no fija no se miran.
    """
    usos = [b for b in bloques if getattr(b, "type", "") == "tool_use"]
    primera = usos[0].name if usos else None
    argumentos = dict(usos[0].input or {}) if usos else None
    esperadas = list(pregunta.get("herramientas_esperadas") or [])
    veredicto: dict[str, Any] = {
        "primera": primera,
        "argumentos": argumentos,
        "llamadas": len(usos),
        "llamo_datos": False,
        "oriento": False,
        "esquema_valido": None,
        "fijados_coinciden": None,
        "fijados_distintos": [],
        "argumentos_validos": None,
    }
    if pregunta.get("estrato") == SIN_HERRAMIENTA or not esperadas:
        veredicto["oriento"] = primera == ORIENTACION
        veredicto["llamo_datos"] = primera is not None and primera != ORIENTACION
        veredicto["correcta"] = not veredicto["llamo_datos"]
        return veredicto
    veredicto["correcta"] = primera in esperadas
    if not veredicto["correcta"]:
        return veredicto
    esquema = next(t["input_schema"] for t in herramientas if t["name"] == primera)
    veredicto["esquema_valido"] = jsonschema.Draft202012Validator(esquema).is_valid(argumentos)
    fijados = pregunta.get("argumentos_fijados") or {}
    distintos = [c for c, v in fijados.items() if c not in argumentos or not _coincide(v, argumentos[c])]
    veredicto["fijados_distintos"] = distintos
    veredicto["fijados_coinciden"] = not distintos
    veredicto["argumentos_validos"] = veredicto["esquema_valido"] and not distintos
    return veredicto


# --- Pedido ------------------------------------------------------------------------------------------


async def pedir(cliente, pregunta: dict, herramientas: list[dict], *, modelo: str, esfuerzo: str = ESFUERZO) -> dict:
    """Un solo pedido para una pregunta. Si la API falla, la fila queda sin veredicto."""
    fila: dict[str, Any] = {
        "id": pregunta["id"],
        "escenario": pregunta["escenario"],
        "estrato": pregunta["estrato"],
        "idioma": pregunta["idioma"],
        "modelo": modelo,
        "herramientas_esperadas": list(pregunta.get("herramientas_esperadas") or []),
        "correcta": None,
        "tokens_entrada": 0,
        "tokens_salida": 0,
        "tokens_cache_leidos": 0,
        "tokens_cache_escritos": 0,
    }
    try:
        respuesta = await evaluar._llamar(
            cliente,
            model=modelo,
            max_tokens=MAX_TOKENS,
            system=SISTEMA,
            output_config={"effort": esfuerzo},
            tools=herramientas,
            tool_choice={"type": "auto"},
            cache_control={"type": "ephemeral"},
            messages=[{"role": "user", "content": pregunta["pregunta"]}],
        )
    except evaluar.ErrorLlamada as e:
        fila["motivo_fin"] = e.motivo
        return fila
    uso = respuesta.usage
    fila["motivo_fin"] = respuesta.stop_reason
    fila["tokens_entrada"] = getattr(uso, "input_tokens", 0) or 0
    fila["tokens_salida"] = getattr(uso, "output_tokens", 0) or 0
    fila["tokens_cache_leidos"] = getattr(uso, "cache_read_input_tokens", 0) or 0
    fila["tokens_cache_escritos"] = getattr(uso, "cache_creation_input_tokens", 0) or 0
    if respuesta.stop_reason in CIERRES_CON_VEREDICTO:
        fila.update(clasificar(pregunta, respuesta.content, herramientas))
    return fila


async def correr(
    cliente,
    preguntas: list[dict],
    herramientas: list[dict],
    *,
    modelos,
    repeticiones: int = REPETICIONES,
    esfuerzo=ESFUERZO,
) -> list[dict]:
    filas = []
    for modelo in modelos:
        for repeticion in range(1, repeticiones + 1):
            for pregunta in preguntas:
                fila = await pedir(cliente, pregunta, herramientas, modelo=modelo, esfuerzo=esfuerzo)
                fila["repeticion"] = repeticion
                filas.append(fila)
    return filas


# --- Resumen -----------------------------------------------------------------------------------------


def _media(valores) -> Optional[float]:
    valores = list(valores)
    return round(statistics.fmean(valores), 4) if valores else None


def _vecinos(a: str, b: Optional[str]) -> bool:
    return any(a in grupo and b in grupo for grupo in GRUPOS_VECINOS)


def _resumen_de(filas: list[dict]) -> dict:
    juzgadas = [f for f in filas if f.get("correcta") is not None]
    con = [f for f in juzgadas if f["estrato"] != SIN_HERRAMIENTA]
    sin = [f for f in juzgadas if f["estrato"] == SIN_HERRAMIENTA]

    por_escenario: dict[str, list[dict]] = defaultdict(list)
    for f in con:
        por_escenario[f["escenario"]].append(f)
    medias = [statistics.fmean(f["correcta"] for f in grupo) for grupo in por_escenario.values()]
    intervalo = None
    if medias:
        centro = statistics.fmean(medias)
        margen = 1.96 * statistics.stdev(medias) / len(medias) ** 0.5 if len(medias) > 1 else 0.0
        intervalo = [round(max(0.0, centro - margen), 4), round(min(1.0, centro + margen), 4)]

    diferencias = []
    for grupo in por_escenario.values():
        es = [f["correcta"] for f in grupo if f["idioma"] == "es"]
        en = [f["correcta"] for f in grupo if f["idioma"] == "en"]
        if es and en:
            diferencias.append(statistics.fmean(es) - statistics.fmean(en))

    confusiones: Counter = Counter()
    entre_vecinos: Counter = Counter()
    for f in con:
        if f["correcta"]:
            continue
        esperada = f["herramientas_esperadas"][0]
        clave = f"{esperada} -> {f.get('primera') or '(ninguna)'}"
        confusiones[clave] += 1
        if _vecinos(esperada, f.get("primera")):
            entre_vecinos[clave] += 1

    return {
        "escenarios": len(por_escenario),
        "eleccion_correcta": _media(medias),
        "intervalo_95": intervalo,
        "argumentos_validos": _media(f["argumentos_validos"] for f in con if f.get("argumentos_validos") is not None),
        "es_menos_en": _media(diferencias),
        "confusiones": dict(confusiones.most_common()),
        "confusiones_entre_vecinos": dict(entre_vecinos.most_common()),
        "sin_herramienta": {
            "pedidos": len(sin),
            "llamo_datos": _media(f["llamo_datos"] for f in sin),
            "oriento": _media(f["oriento"] for f in sin),
        },
        "sin_veredicto": len(filas) - len(juzgadas),
        "tokens": {
            "entrada": sum(f["tokens_entrada"] for f in filas),
            "salida": sum(f["tokens_salida"] for f in filas),
            "cache_leidos": sum(f["tokens_cache_leidos"] for f in filas),
            "cache_escritos": sum(f["tokens_cache_escritos"] for f in filas),
        },
    }


def resumir(filas: list[dict]) -> dict:
    """Las medidas del pre-registro, por modelo. La unidad de análisis es el escenario."""
    por_modelo: dict[str, list[dict]] = defaultdict(list)
    for f in filas:
        por_modelo[f["modelo"]].append(f)
    return {modelo: _resumen_de(grupo) for modelo, grupo in por_modelo.items()}


def _texto_resumen(resumen: dict) -> str:
    lineas = []
    for modelo, r in resumen.items():
        t = r["tokens"]
        lineas += [
            f"{modelo}",
            f"  elección correcta: {r['eleccion_correcta']} IC95 {r['intervalo_95']} ({r['escenarios']} escenarios)",
            f"  argumentos válidos: {r['argumentos_validos']} | español menos inglés: {r['es_menos_en']}",
            f"  sin herramienta: {r['sin_herramienta']} | sin veredicto: {r['sin_veredicto']}",
            f"  tokens: entrada {t['entrada']}, salida {t['salida']}, "
            f"caché leídos {t['cache_leidos']}, caché escritos {t['cache_escritos']}",
        ]
        lineas += [f"  confusión: {clave} ×{n}" for clave, n in r["confusiones"].items()]
    return "\n".join(lineas)


# --- Entrada -----------------------------------------------------------------------------------------


def _crear_cliente():
    import anthropic  # solo para correr de verdad: los tests usan un cliente falso

    return evaluar._crear_cliente(anthropic)


def _sha_codigo() -> str:
    try:
        salida = subprocess.run(["git", "rev-parse", "HEAD"], cwd=AQUI, capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return "desconocido"
    return salida.stdout.strip() or "desconocido"


def _version_paquete() -> str:
    try:
        return metadata.version("mcp-uruguay")
    except metadata.PackageNotFoundError:
        return "desconocida"


def main(argv: Optional[list[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument(
        "--correr", action="store_true", help="llama a la API (con gasto); sin esto solo se informa el plan"
    )
    ap.add_argument("--piloto", action="store_true", help="una pregunta por modelo, una repetición")
    ap.add_argument("--modelo", action="append", help=f"se puede repetir; por defecto {', '.join(MODELOS)}")
    ap.add_argument("--esfuerzo", default=ESFUERZO, choices=["low", "medium", "high", "xhigh", "max"])
    ap.add_argument("--repeticiones", type=int, default=REPETICIONES)
    ap.add_argument("--id", action="append", help="solo esta pregunta (se puede repetir)")
    ap.add_argument("--salida", type=Path, default=AQUI / "resultados")
    args = ap.parse_args(argv)

    modelos = args.modelo or list(MODELOS)
    preguntas = cargar(args.id)
    repeticiones = args.repeticiones
    if args.piloto:
        preguntas, repeticiones = preguntas[:1], 1
    if not preguntas:
        print("ninguna pregunta con esos filtros", file=sys.stderr)
        return 2
    herramientas = anyio.run(herramientas_remotas)
    definiciones = len(json.dumps(herramientas, ensure_ascii=False))
    print(
        f"{len(preguntas) * repeticiones * len(modelos)} pedidos: {len(preguntas)} preguntas × "
        f"{repeticiones} repeticiones × {len(modelos)} modelos ({', '.join(modelos)}), esfuerzo {args.esfuerzo}\n"
        f"{len(herramientas)} herramientas, {definiciones} caracteres de definiciones\n"
        f"sha256 del banco: {sha256_del_banco()}"
    )
    if not args.correr:
        print("No se llamó a la API. Para correr, con gasto: --correr")
        return 0

    cliente = _crear_cliente()
    filas = anyio.run(
        lambda: correr(
            cliente, preguntas, herramientas, modelos=modelos, repeticiones=repeticiones, esfuerzo=args.esfuerzo
        )
    )
    resumen = resumir(filas)
    ahora = datetime.now(timezone.utc)
    acta = {
        "fecha": ahora.isoformat(timespec="seconds"),
        "sha_codigo": _sha_codigo(),
        "sha256_banco": sha256_del_banco(),
        "version_paquete": _version_paquete(),
        "modelos": modelos,
        "esfuerzo": args.esfuerzo,
        "repeticiones": repeticiones,
        "piloto": args.piloto,
        "sistema": SISTEMA,
        "herramientas": [t["name"] for t in herramientas],
        "resumen": resumen,
        "filas": filas,
    }
    args.salida.mkdir(parents=True, exist_ok=True)
    destino = args.salida / f"{ahora.strftime('%Y%m%dT%H%M%SZ')}-eleccion{'-piloto' if args.piloto else ''}.json"
    destino.write_text(json.dumps(acta, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    print(_texto_resumen(resumen))
    print(f"detalle: {destino}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
