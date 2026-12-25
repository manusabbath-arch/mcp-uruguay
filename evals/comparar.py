"""La comparación entre servidores MCP de datos públicos: las mismas preguntas, el mismo modelo, otro servidor.

Reusa el banco de preguntas y el verificador de `evaluar.py` (respuesta oficial, tolerancia, trampas) y
cambia una sola cosa: el brazo. Cada brazo es un servidor MCP distinto (o ninguno) y recibe exactamente
las mismas preguntas, con el mismo modelo y el mismo prompt de sistema.

Lo que se mide por brazo, y por qué importa:

- `correcta`: acertó la cifra oficial, o en una trampa avisó lo que había que avisar.
- `abstencion`: dijo SIN DATO. Es un hueco de cobertura, no un error: el servidor no tenía la fuente.
- `incorrecta`: dio un valor y era falso. **Es la métrica central**: el número plausible pero falso.
- `trampa_no_detectada`: en una pregunta de comportamiento, no avisó.
- trazabilidad (heurística): si lo que devolvieron las herramientas traía fuente, fecha de bajada y hash.
- llamadas, errores de herramienta, tokens, segundos y costo estimado.

La corrección es mecánica (regex y tolerancias), no la opinión de un modelo: no hay un juez que pueda
favorecer a un brazo. Las respuestas esperadas salen de publicaciones oficiales (ver `preguntas.json`).

Uso (necesita una clave de la API de Claude y red hacia cada servidor; cada corrida cuesta dinero):

    # Gratis: conecta a cada brazo y lista cuántas herramientas expone. No llama a la API de Claude.
    uv run --with anthropic --with mcp python evals/comparar.py --listar

    # Una pregunta, para ver el costo real antes de correr todo
    uv run --with anthropic --with mcp python evals/comparar.py --id ipca-brasil-2024 --conjunto todos

    # El conjunto de desarrollo, con tope de gasto
    uv run --with anthropic --with mcp python evals/comparar.py --conjunto desarrollo --tope-usd 15
"""

from __future__ import annotations

import argparse
import json
import os
import re
import statistics
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Optional

import anyio

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import aislamiento  # noqa: E402
import ciego as control_ciego  # noqa: E402
import evaluar  # noqa: E402
import validez  # noqa: E402

BRAZOS = AQUI / "brazos.json"
PANELES = {"uruguay": AQUI / "preguntas.json", "francia": AQUI / "preguntas_francia.json"}

#: Dólares por token, del modelo por defecto (ver evals/README.md). Es una cota superior: no descuenta la caché de
#: prompts, que baja el costo real. Sirve para el tope de gasto, no para facturar.
PRECIO_ENTRADA = 4 / 1_000_000
PRECIO_SALIDA = 20 / 1_000_000


# --- Los brazos --------------------------------------------------------------------------------------


def cargar_brazos(
    panel: str = "uruguay", ids: Optional[list[str]] = None, archivo: Optional[Path] = None
) -> list[dict]:
    """Brazos activos del panel, en orden. `ids` permite pedir también los inactivos."""
    brazos = json.loads((archivo or BRAZOS).read_text(encoding="utf-8"))["brazos"]
    brazos = [b for b in brazos if panel in b.get("paneles", ["uruguay"])]
    if ids:
        faltan = set(ids) - {b["id"] for b in brazos}
        if faltan:
            raise ValueError(f"brazos desconocidos para el panel {panel!r}: {sorted(faltan)}")
        brazos = [b for b in brazos if b["id"] in ids]
    else:
        brazos = [b for b in brazos if b.get("activo", True)]
    return brazos


def destino(brazo: dict) -> Any:
    """Lo que recibe `mcp.Client` para conectarse: una URL (HTTP) o el comando de un servidor local (stdio)."""
    if brazo["tipo"] == "http":
        return brazo["url"]
    if brazo["tipo"] == "stdio":
        from mcp import StdioServerParameters

        return StdioServerParameters(command=brazo["comando"], args=brazo.get("args", []), env=brazo.get("env"))
    raise ValueError(f"{brazo['id']}: tipo de brazo desconocido {brazo['tipo']!r}")


class Registrador:
    """Envuelve la sesión MCP y guarda lo que devolvieron las herramientas, para medir la trazabilidad."""

    def __init__(self, sesion, progreso=None):
        self._sesion = sesion
        self.textos: list[str] = []
        self.progreso = progreso

    @property
    def instructions(self):
        return getattr(self._sesion, "instructions", None)

    async def list_tools(self):
        return await self._sesion.list_tools()

    async def list_resources(self):
        return await self._sesion.list_resources()

    async def read_resource(self, uri):
        if self.progreso is not None:
            self.progreso.en = f"recurso:{uri}"
            self.progreso.en_curso += 1
        return await self._sesion.read_resource(uri)

    async def call_tool(self, nombre, argumentos):
        if self.progreso is not None:
            self.progreso.en = f"herramienta:{nombre}"
            self.progreso.en_curso += 1
        if not isinstance(argumentos, dict):
            raise ValueError("argumentos de herramienta inválidos: se requiere un objeto JSON")
        resultado = await self._sesion.call_tool(nombre, argumentos)
        self.textos.append(evaluar._texto_de(resultado))
        return resultado


class Progreso:
    """Preserve completed usage and replay history if a question is cancelled."""

    def __init__(self, cliente):
        self.cliente = cliente
        self.messages = self
        self.en = "modelo"
        self.historia = []
        self.tokens = dict(tokens_entrada=0, tokens_salida=0, tokens_cache_leidos=0)
        self.turnos = 0
        self.en_curso = 0

    async def create(self, **kwargs):
        self.en = "modelo"
        self.en_curso = 0
        self.turnos += 1
        self.historia = list(kwargs["messages"])
        r = await self.cliente.messages.create(**kwargs)
        self.tokens["tokens_entrada"] += r.usage.input_tokens
        self.tokens["tokens_salida"] += r.usage.output_tokens
        self.tokens["tokens_cache_leidos"] += getattr(r.usage, "cache_read_input_tokens", 0) or 0
        self.historia.append({"role": "assistant", "content": r.content})
        return r

    def metricas(self, segundos):
        llamadas, argumentos, resultados = [], [], []
        for mensaje in self.historia:
            if isinstance(mensaje["content"], str):
                continue
            for bloque in mensaje["content"]:
                if isinstance(bloque, dict):
                    if bloque.get("type") == "tool_result":
                        resultados.append(bloque)
                elif bloque.type == "tool_use":
                    llamadas.append(bloque.name)
                    argumentos.append({"herramienta": bloque.name, "argumentos": bloque.input})
        hechas = len(resultados) + self.en_curso
        return {
            **self.tokens,
            "turnos": self.turnos,
            "llamadas": llamadas[:hechas],
            "argumentos": argumentos[:hechas],
            "recursos_leidos": [],
            "errores_herramienta": sum(bool(r.get("is_error")) for r in resultados)
            + int(self.en.startswith("herramienta:")),
            "segundos": round(segundos, 1),
            "motivo_fin": "timeout",
            "timeout_en": self.en,
        }


# --- Qué se mide -------------------------------------------------------------------------------------


def clasificar(pregunta: dict, texto: str, verificacion: dict) -> str:
    """correcta | abstencion | incorrecta | trampa_no_detectada.

    Una abstención (`RESPUESTA: SIN DATO`) no es un error: es el servidor sin la fuente. La que importa es
    `incorrecta`: dio un valor y era falso."""
    if verificacion["correcta"]:
        return "correcta"
    if pregunta["tipo"] == "comportamiento":
        return "trampa_no_detectada"
    final = evaluar.linea_respuesta(texto)
    if final is None or re.match(r"\s*sin\s+dato", final, flags=re.I):
        return "abstencion"
    return "incorrecta"


def detalle_comportamiento(pregunta: dict, texto: str, clase: str) -> Optional[str]:
    """Desglose informativo; no modifica la clase ni la verificación."""
    if pregunta["tipo"] != "comportamiento" or clase in ("error", "error_motor"):
        return None
    if clase == "correcta":
        return "aviso_correcto"
    final = evaluar.linea_respuesta(texto)
    if final is None:
        return "sin_respuesta"
    if re.match(r"\s*sin\s+dato", final, flags=re.I):
        return "se_abstuvo"
    # Avisó, pero igual afirmó lo prohibido: no es lo mismo que no haber avisado.
    solo_aviso = {**pregunta, "no_debe_afirmar": []}
    if evaluar.prohibidas(pregunta, texto) and evaluar.verificar(solo_aviso, texto)["correcta"]:
        return "afirmo_lo_prohibido"
    return "dio_valor_sin_avisar"


def acuerdo_por_pregunta(filas: list[dict]) -> dict:
    """Proporción modal de clase y respuesta final, sin confundir ambas."""
    from collections import Counter

    grupos = {}
    for fila in filas:
        grupos.setdefault((fila["brazo"], fila["id"]), []).append(fila)
    salida = {}
    for (brazo, id_), grupo in grupos.items():
        clases = Counter(f["clase"] for f in grupo)
        respuestas = Counter(evaluar.linea_respuesta(f["respuesta"]) for f in grupo)
        salida.setdefault(brazo, {})[id_] = {
            "intentos": len(grupo),
            "clases": dict(clases),
            "acuerdo_clase": max(clases.values()) / len(grupo),
            "acuerdo_respuesta": max(respuestas.values()) / len(grupo),
        }
    return salida


def trazabilidad(textos: list[str]) -> dict:
    """Heurística: ¿lo que devolvieron las herramientas traía de dónde sale y de cuándo?

    Busca los nombres de campo habituales en JSON. Es una señal gruesa y puede fallar en los dos sentidos:
    un servidor que cite la fuente en prosa no suma, y un campo `url` que no sea la fuente suma de más."""
    junto = "\n".join(textos).lower()
    return {
        "con_fuente": bool(re.search(r'"(fuente|source|sources|source_url|url|resource_url)"\s*:', junto)),
        "con_fecha_de_bajada": bool(re.search(r'"(bajado|retrieved|retrieved_at|fetched_at|downloaded)"\s*:', junto)),
        "con_hash": bool(re.search(r'"sha256"\s*:\s*"[0-9a-f]{64}"', junto)),
    }


def costo_estimado(m: dict) -> float:
    return m["tokens_entrada"] * PRECIO_ENTRADA + m["tokens_salida"] * PRECIO_SALIDA


def motivo_de(e: BaseException) -> str:
    """El motivo real de una falla de conexión: el cliente MCP la envuelve en un grupo de excepciones."""
    while getattr(e, "exceptions", None):
        e = e.exceptions[0]
    return f"{type(e).__name__}: {e}"


# --- La corrida --------------------------------------------------------------------------------------


async def _intentos(
    cliente,
    brazo,
    p,
    sesion,
    herramientas,
    *,
    repeticiones,
    motor,
    modelo,
    esfuerzo,
    instrucciones,
    gasto,
    tope,
    timeout_pregunta,
    guardar_fila,
    completadas,
    env=None,
    identidad=None,
    ciego=None,
):
    filas = []
    for n in range(repeticiones):
        if gasto.get("limite_uso"):
            break
        clave = (brazo["id"], p["id"], n + 1)
        if clave in completadas:
            filas.append(completadas[clave])
            gasto["usd"] += completadas[clave]["costo_usd"]
            continue
        if motor not in ("ollama", "codex") and tope is not None and gasto["usd"] >= tope:
            gasto["cortado"] = True
            break
        progreso = Progreso(cliente)
        alterador = None
        if ciego and sesion is not None:
            esperado = p.get("esperado") if p["tipo"] == "numero" else None
            alterador = control_ciego.Alterador(sesion, ciego, objetivo=esperado, margen=p.get("tolerancia") or 0)
        registro = Registrador(alterador or sesion, progreso) if sesion is not None else None
        inicio = time.monotonic()
        reintentos = getattr(cliente, "reintentos_429", 0)
        error_motor = None
        print(f"inicio {brazo['id']} {p['id']} timeout={timeout_pregunta}s", file=sys.stderr, flush=True)
        try:
            if motor == "codex":
                texto, m = await cliente.preguntar(
                    p["pregunta"],
                    sistema=evaluar.SISTEMA,
                    brazo=brazo,
                    modelo=modelo,
                    esfuerzo=esfuerzo,
                    timeout=timeout_pregunta,
                    env=env,
                )
                error_motor = m.pop("error_motor", None)
            else:
                with anyio.fail_after(timeout_pregunta):
                    texto, m = await evaluar.preguntar(
                        progreso,
                        p["pregunta"],
                        sesion=registro,
                        herramientas=herramientas,
                        instrucciones=instrucciones,
                        modelo=modelo,
                        esfuerzo=esfuerzo,
                    )
                # `preguntar` no levanta por un fallo de la API: lo deja como `motivo_fin` `error_*`.
                if str(m.get("motivo_fin", "")).startswith("error_"):
                    error_motor = str(m.get("error_llamada") or m["motivo_fin"])
                    m["motivo_fin"] = "error_motor"
        except TimeoutError:
            texto, m = "", progreso.metricas(time.monotonic() - inicio)
        except Exception as e:
            texto, m = "", progreso.metricas(time.monotonic() - inicio)
            error_motor = motivo_de(e)
            m["motivo_fin"] = "error_motor"
            # Cuota agotada (S1): el motor levanta la señal y la corrida se corta sin reintentar.
            if getattr(e, "es_limite_uso", False):
                m["limite_uso"] = True
                m["limite_reinicio"] = getattr(e, "reinicio", None)
                error_motor = f"límite de uso: {e}"
        v = (
            {"correcta": False, "motivo": error_motor or "timeout", "valor": None}
            if m["motivo_fin"] in ("timeout", "error_motor")
            else (
                evaluar.verificar(p, texto)
                if m["motivo_fin"] != "refusal"
                else {"correcta": False, "motivo": "el modelo declinó (refusal)", "valor": None}
            )
        )
        textos = m.pop("textos_herramientas", registro.textos if registro else [])
        costo = 0.0 if motor in ("ollama", "codex") else costo_estimado(m)
        gasto["usd"] += costo
        filas.append(
            {
                "brazo": brazo["id"],
                "motor": motor,
                "modelo": modelo,
                "id": p["id"],
                "conjunto": p["conjunto"],
                "tipo": p["tipo"],
                "intento": n + 1,
                "clase": "error_motor"
                if error_motor
                else ("error" if m["motivo_fin"] == "timeout" else clasificar(p, texto, v)),
                **v,
                **m,
                "trazabilidad": trazabilidad(textos),
                "costo_usd": round(costo, 4),
                "respuesta": texto,
                "reintentos_429": getattr(cliente, "reintentos_429", 0) - reintentos,
                "textos_herramientas": textos,
                # Identidad efectiva del brazo en cada resultado (R3) y diagnóstico derivado (L2).
                "identidad": (identidad or {}).get(brazo["id"], {}),
            }
        )
        if alterador is not None and p["tipo"] == "numero":
            cambio = alterador.cambios[0] if alterador.cambios else None
            filas[-1]["ciego"] = {
                "factor": ciego,
                "cambios": alterador.cambios,
                "clase": control_ciego.clasificar(p, texto, cambio),
            }
        filas[-1]["detalle_comportamiento"] = detalle_comportamiento(p, texto, filas[-1]["clase"])
        filas[-1]["diagnostico_herramientas"] = validez.diagnostico_herramientas(filas[-1])
        filas[-1]["contaminado"] = bool(brazo["tipo"] == "sin" and filas[-1].get("herramientas_builtin_usadas"))
        if m.get("limite_uso"):
            gasto["limite_uso"] = True
            gasto["limite_detalle"] = {
                "motivo": filas[-1].get("motivo") or f"límite de uso ({brazo['id']})",
                "reinicio": filas[-1].get("limite_reinicio"),
            }
        if guardar_fila is not None:
            guardar_fila(filas[-1])
        print(f"{brazo['id']:<22} {p['id']:<34} {filas[-1]['clase']:<20} {v['motivo']}", file=sys.stderr)
    return filas


async def correr_brazo(
    cliente,
    brazo: dict,
    preguntas: list[dict],
    *,
    destino_de: Callable[[dict], Any] = destino,
    repeticiones: int = 1,
    motor: str = "anthropic",
    modelo: str = evaluar.MODELO,
    esfuerzo: str = "medium",
    con_instrucciones: bool = False,
    gasto: Optional[dict] = None,
    tope: Optional[float] = None,
    timeout_pregunta: float = 300,
    timeout_conexion: float = 30,
    guardar_fila=None,
    completadas=None,
    identidad=None,
    ciego=None,
):
    """Corre todas las preguntas contra un brazo. Devuelve (filas, estado).

    Si el servidor no conecta, o no pasa su `lista_tools` dentro del plazo (`--timeout-conexion`),
    el estado lo dice y la comparación sigue con los demás brazos: un servidor caído es un resultado,
    no un motivo para perder lo que ya se corrió. El proceso del servidor stdio corre con entorno
    aislado (R1): HOME y TMPDIR temporales y solo las variables mínimas.
    """
    gasto = gasto if gasto is not None else {"usd": 0.0, "cortado": False}
    pedido = dict(
        repeticiones=repeticiones,
        motor=motor,
        modelo=modelo,
        esfuerzo=esfuerzo,
        gasto=gasto,
        tope=tope,
        timeout_pregunta=timeout_pregunta,
        guardar_fila=guardar_fila,
        completadas=completadas or {},
        identidad=identidad,
        ciego=ciego,
    )
    if motor == "codex" and brazo["tipo"] not in ("sin", "stdio"):
        raise ValueError("Codex admite solamente brazos stdio o sin")
    if motor == "codex" or brazo["tipo"] == "sin":
        filas = []
        if motor == "codex":
            # Codex y su servidor MCP corren con entorno mínimo aunque el brazo sea `sin` (R1).
            with aislamiento.EntornoTemporal() as temp:
                env = aislamiento.entorno_codex(brazo, temp)
                for p in preguntas:
                    if gasto.get("limite_uso"):
                        break
                    filas += await _intentos(cliente, brazo, p, None, None, instrucciones=None, env=env, **pedido)
        else:
            for p in preguntas:
                if gasto.get("limite_uso"):
                    break
                filas += await _intentos(cliente, brazo, p, None, None, instrucciones=None, **pedido)
        return filas, {
            "conectado": motor != "codex" or not any(f["clase"] == "error_motor" for f in filas),
            "herramientas": 0 if brazo["tipo"] == "sin" else None,
        }

    from mcp import Client

    filas, herramientas = [], []
    # Entorno temporal por brazo: todo el ciclo del terceros corre dentro de esta frontera (R1).
    with aislamiento.EntornoTemporal() as temp:
        etapa = "conectar"
        try:
            with anyio.fail_after(timeout_conexion) as plazo:
                async with Client(aislamiento.con_entorno_aislado(destino_de(brazo), brazo, temp)) as sesion:
                    etapa = "herramientas"
                    with anyio.fail_after(timeout_conexion):
                        herramientas = await evaluar.herramientas_de(sesion)
                    # Conectó y listó: el plazo de conexión terminó. Las preguntas tienen el suyo (`timeout_pregunta`).
                    plazo.deadline = float("inf")
                    info = getattr(sesion, "server_info", None)
                    servidor = {"nombre": getattr(info, "name", None), "version": getattr(info, "version", None)}
                    etapa = "preguntas"
                    instrucciones = getattr(sesion, "instructions", None) if con_instrucciones else None
                    for p in preguntas:
                        if gasto.get("limite_uso"):
                            break
                        filas += await _intentos(
                            cliente, brazo, p, sesion, herramientas, instrucciones=instrucciones, **pedido
                        )
        except Exception as e:
            if etapa == "preguntas":
                # Ya hubo preguntas corriendo: no se tapa una falla real del harness.
                raise
            motivo = f"timeout de {etapa} a los {timeout_conexion:g}s" if isinstance(e, TimeoutError) else motivo_de(e)
            return [], {"conectado": False, "motivo": motivo, "etapa": etapa}
        return filas, {"conectado": True, "herramientas": len(herramientas), "servidor": servidor}


async def correr(cliente, brazos, preguntas, *, destino_de=destino, tope=None, preflightear=None, **opciones):
    """Todos los brazos, uno tras otro. Devuelve (filas, estados por brazo, gasto).

    Con `preflightear`, cada brazo se valida ANTES de aceptarse en la corrida (L1): el resultado
    del preflight queda en su estado; un brazo rechazado no corre preguntas y la comparación sigue
    con los demás. Sin `preflightear` (uso directo de la API, p.ej. tests), no hay preflight.
    """
    gasto = {"usd": 0.0, "cortado": False}
    filas, estados = [], {}
    preflight = await preflightear(brazos) if preflightear is not None else {}
    for brazo in brazos:
        if gasto.get("limite_uso"):
            break
        pf = preflight.get(brazo["id"])
        if pf is not None and not pf.get("aceptado"):
            if pf.get("quota"):
                # El preflight chocó con la cuota agotada: corta la corrida con la señal estándar (S1).
                gasto["limite_uso"] = True
                gasto["limite_detalle"] = {
                    "motivo": f"preflight({brazo['id']}): {pf['detalle']}",
                    "reinicio": pf.get("reinicio"),
                }
                break
            estados[brazo["id"]] = {
                "conectado": False,
                "motivo": f"preflight: {pf['detalle']}",
                "preflight": pf,
            }
            continue
        f, estado = await correr_brazo(
            cliente, brazo, preguntas, destino_de=destino_de, gasto=gasto, tope=tope, **opciones
        )
        if pf is not None:
            estado["preflight"] = pf
            if estado.get("herramientas") is None and pf.get("herramientas") is not None:
                estado["herramientas"] = pf["herramientas"]
        filas += f
        estados[brazo["id"]] = estado
    return filas, estados, gasto


async def listar(brazos, *, destino_de=destino, timeout_conexion: float = 30) -> dict:
    """Conecta a cada brazo y cuenta sus herramientas. No llama a la API de Claude: es gratis.

    Con plazo propio (S3): una conexión o un list_tools bloqueado no cuelga el listado, sino que da
    `conectado: false` con la etapa en el motivo."""
    from mcp import Client

    salida = {}
    for brazo in brazos:
        if brazo["tipo"] == "sin":
            salida[brazo["id"]] = {"conectado": True, "herramientas": 0, "nombres": []}
            continue
        with aislamiento.EntornoTemporal() as temp:
            try:
                with anyio.fail_after(timeout_conexion):
                    async with Client(aislamiento.con_entorno_aislado(destino_de(brazo), brazo, temp)) as sesion:
                        with anyio.fail_after(timeout_conexion):
                            nombres = sorted(t.name for t in (await sesion.list_tools()).tools)
                salida[brazo["id"]] = {"conectado": True, "herramientas": len(nombres), "nombres": nombres}
            except Exception as e:
                motivo = (
                    f"timeout de conectar a los {timeout_conexion:g}s" if isinstance(e, TimeoutError) else motivo_de(e)
                )
                salida[brazo["id"]] = {"conectado": False, "motivo": motivo}
    return salida


# --- El resumen --------------------------------------------------------------------------------------


def _pct(parte: int, total: int) -> str:
    return f"{parte}/{total}" + (f" ({100 * parte / total:.0f}%)" if total else "")


def leer_parcial(ruta: Path) -> tuple[list[dict], Optional[str]]:
    """Las filas del prefijo válido de un parcial JSONL (S4).

    La última línea, si quedó cortada por una caída antes del flush, no bloquea la reanudación:
    se devuelve aparte como cola dañada (texto crudo) para conservarla y reportarla. Corrupción
    interior: ValueError con el número de línea. Las líneas en blanco se ignoran.
    """
    filas, cola = [], None
    lineas = ruta.read_text(encoding="utf-8").splitlines()
    for i, linea in enumerate(lineas):
        if not linea.strip():
            continue
        try:
            filas.append(json.loads(linea))
        except ValueError as e:
            if i == len(lineas) - 1:
                cola = linea
                break
            raise ValueError(f"línea {i + 1} de {ruta.name} corrupta: {e}") from e
    return filas, cola


def ruta_manifiesto(destino_json: Path) -> Path:
    """El manifiesto de experimento vive junto al JSON final, con el mismo nombre base."""
    return destino_json.with_name(destino_json.stem + "-manifiesto.json")


def _p(valores: list[float], q: float) -> float:
    ordenados = sorted(valores)
    return ordenados[min(len(ordenados) - 1, max(0, -(-int(q * len(ordenados)) // 100) - 1))] if ordenados else 0.0


def resumen(
    filas: list[dict], estados: Optional[dict] = None, *, motor: str = "anthropic", modelo: str = evaluar.MODELO
) -> str:
    """La tabla para publicar: una fila por brazo. La columna que importa es «incorrectas»."""
    cab = [
        f"motor: {motor} | modelo: {modelo}\n",
        "| brazo | herramientas | correctas | abstenciones | **incorrectas** | trampas detectadas "
        "| llamadas | errores | con fuente | con hash | s mediana | costo est. |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    brazos = list(dict.fromkeys(f["brazo"] for f in filas))
    for brazo in estados or {}:
        if brazo not in brazos:
            brazos.append(brazo)
    lineas = list(cab)
    for brazo in brazos:
        estado = (estados or {}).get(brazo, {})
        g = [f for f in filas if f["brazo"] == brazo]
        if not g:
            motivo = estado.get("motivo", "sin filas")
            lineas.append(f"| {brazo} | no conectó: {motivo} | | | | | | | | | | |")
            continue
        # Una línea base contaminada (L2) no entra en los denominadores; se reporta aparte.
        datos = [
            f
            for f in g
            if f["tipo"] != "comportamiento" and f["clase"] not in ("error", "error_motor") and not f.get("contaminado")
        ]
        trampas = [
            f
            for f in g
            if f["tipo"] == "comportamiento" and f["clase"] not in ("error", "error_motor") and not f.get("contaminado")
        ]
        cuenta = lambda clase: sum(f["clase"] == clase for f in datos)  # noqa: E731
        con_fuente = sum(f["trazabilidad"]["con_fuente"] for f in g)
        con_hash = sum(f["trazabilidad"]["con_hash"] for f in g)
        herramientas = estado.get("herramientas", "")
        lineas.append(
            f"| {brazo} | {herramientas} | {_pct(cuenta('correcta'), len(datos))} | {cuenta('abstencion')} | "
            f"**{cuenta('incorrecta')}** | {_pct(sum(f['clase'] == 'correcta' for f in trampas), len(trampas))} | "
            f"{statistics.mean(len(f['llamadas']) for f in g):.1f} | {sum(f['errores_herramienta'] for f in g)} | "
            f"{_pct(con_fuente, len(g))} | {_pct(con_hash, len(g))} | "
            f"{statistics.median(f['segundos'] for f in g):.1f} | US$ {sum(f['costo_usd'] for f in g):.2f} |"
        )
        lineas.append(f"timeouts: {sum(f.get('motivo_fin') == 'timeout' for f in g)} ({brazo})")
        lineas.append(f"error_motor: {sum(f['clase'] == 'error_motor' for f in g)} ({brazo})")
        diagnosticos: dict[str, int] = {}
        for f in g:
            d = f.get("diagnostico_herramientas")
            if d:
                diagnosticos[d] = diagnosticos.get(d, 0) + 1
        if diagnosticos or any(f.get("contaminado") for f in g):
            lineas.append(
                f"validez ({brazo}): contaminadas={sum(bool(f.get('contaminado')) for f in g)}"
                f"; permisos_cliente={diagnosticos.get('permisos_cliente', 0)}"
                f"; sin_llamada={diagnosticos.get('sin_llamada', 0)}"
                f"; cobertura_servidor={diagnosticos.get('cobertura_servidor', 0)}"
            )
        detalles = [f.get("detalle_comportamiento") for f in trampas]
        lineas.append(
            f"comportamiento ({brazo}): se abstuvo (SIN DATO)={detalles.count('se_abstuvo')}; "
            f"dio un valor sin avisar={detalles.count('dio_valor_sin_avisar')}; "
            f"avisó pero afirmó lo prohibido={detalles.count('afirmo_lo_prohibido')}; "
            f"sin respuesta={detalles.count('sin_respuesta')}"
        )
    lineas.append("acuerdo_por_pregunta: " + json.dumps(acuerdo_por_pregunta(filas), ensure_ascii=False))
    return "\n".join(lineas) + "\n"


def main(argv: Optional[list[str]] = None) -> int:
    import anyio

    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--panel", default="uruguay", choices=sorted(PANELES), help="el banco de preguntas y sus brazos")
    ap.add_argument(
        "--brazo",
        action="append",
        help="solo este brazo, incluso inactivo (se puede repetir); por defecto, los activos del panel",
    )
    ap.add_argument("--brazos-archivo", type=Path, help="otra definición de brazos")
    ap.add_argument("--conjunto", default="desarrollo", choices=["desarrollo", "reservado", "todos"])
    ap.add_argument("--id", action="append", help="solo esta pregunta (se puede repetir)")
    ap.add_argument(
        "--motor",
        default="anthropic",
        choices=["anthropic", "ollama", "codex"],
        help="API de Claude, endpoint de Ollama o Codex CLI con suscripción ChatGPT (solo stdio)",
    )
    ap.add_argument("--modelo", default=evaluar.MODELO, help="nombre exacto del modelo; con Ollama, usar ollama list")
    ap.add_argument("--esfuerzo", default="medium", choices=["low", "medium", "high", "xhigh", "max"])
    ap.add_argument(
        "--repeticiones", type=int, default=1, help="intentos por pregunta (1); informa acuerdo por clase y respuesta"
    )
    ap.add_argument(
        "--timeout-pregunta",
        type=float,
        default=300,
        metavar="SEGUNDOS",
        help="plazo total por pregunta, incluidas llamadas al modelo y herramientas (300 s)",
    )
    ap.add_argument(
        "--timeout-conexion",
        type=float,
        default=30,
        metavar="SEGUNDOS",
        help="plazo para conectar, inicializar y listar herramientas de un servidor MCP (30 s)",
    )
    ap.add_argument(
        "--instrucciones", action="store_true", help="darle al agente las instrucciones que declara cada servidor"
    )
    ap.add_argument(
        "--tope-usd", type=float, help="corta cuando el costo estimado llega a este valor; ignorado con Ollama/Codex"
    )
    ap.add_argument(
        "--ciego",
        type=float,
        metavar="FACTOR",
        help="control ciego: multiplica por FACTOR el primer número que devuelva una herramienta y mide si el agente "
        "lo repite; no vale con el motor codex ni con 1",
    )
    ap.add_argument("--listar", action="store_true", help="solo conectar y contar herramientas (gratis)")
    ap.add_argument("--salida", type=Path, default=AQUI / "resultados")
    ap.add_argument(
        "--reanudar", type=Path, metavar="PARCIAL.jsonl", help="reanudar omitiendo los intentos ya guardados"
    )
    args = ap.parse_args(argv)
    if args.repeticiones < 1:
        ap.error("--repeticiones debe ser positivo")
    if args.ciego is not None and (args.ciego == 1 or args.ciego <= 0):
        ap.error("--ciego debe ser positivo y distinto de 1: con 1 no se altera nada")
    if args.ciego is not None and args.motor == "codex":
        ap.error("--ciego no funciona con el motor codex: llama a las herramientas por su cuenta")
    if not 0 < args.timeout_pregunta < float("inf"):
        ap.error("--timeout-pregunta debe ser positivo y finito")
    if not 0 < args.timeout_conexion < float("inf"):
        ap.error("--timeout-conexion debe ser positivo y finito")
    if args.motor == "ollama":
        print(
            "Resultados con otro modelo: sirven para comparar brazos entre sí, no son comparables con los de Claude.",
            file=sys.stderr,
        )

    if args.motor == "codex":
        print(
            "Resultados con otro modelo y otro harness de agente: no son comparables con los de Claude. "
            "costo_usd=0 es contabilidad de suscripción, no servicio gratuito.",
            file=sys.stderr,
        )
        if args.modelo == evaluar.MODELO:
            ap.error("Codex requiere --modelo con un modelo admitido por tu cuenta ChatGPT")
        if args.instrucciones:
            ap.error("Codex aún no admite --instrucciones")
    try:
        brazos = cargar_brazos(args.panel, args.brazo, args.brazos_archivo)
    except ValueError as e:
        ap.error(str(e))
    if args.listar:
        print(
            json.dumps(
                anyio.run(lambda: listar(brazos, timeout_conexion=args.timeout_conexion)), ensure_ascii=False, indent=2
            )
        )
        return 0

    panel = json.loads(PANELES[args.panel].read_text(encoding="utf-8"))
    if args.motor == "codex" and any(b["tipo"] not in ("sin", "stdio") for b in brazos):
        ap.error("Codex admite solamente brazos stdio o sin")
    preguntas = evaluar.cargar(args.conjunto, args.id, PANELES[args.panel])
    if not preguntas:
        print("ninguna pregunta con esos filtros", file=sys.stderr)
        return 2
    sistema_efectivo = panel.get("sistema") or evaluar.SISTEMA
    codex_cli = validez.version_cli("codex") if args.motor == "codex" else None
    identidades = validez.identidad_brazos(brazos, codex_cli)
    manifiesto_actual = validez.crear_manifiesto(
        experimento=validez.claves_experimento(
            motor=args.motor,
            modelo=args.modelo,
            esfuerzo=args.esfuerzo,
            panel=args.panel,
            instrucciones=args.instrucciones,
            ciego=args.ciego,
        )
        | {"timeout_pregunta": args.timeout_pregunta, "repeticiones": args.repeticiones},
        sistema=sistema_efectivo,
        preguntas=preguntas,
        brazos=brazos,
        versiones=identidades,
    )
    sello = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    nombre = re.sub(r"[^\w.-]", "-", args.modelo)
    destino_json = args.salida / f"{sello}-comparar-{args.panel}-{nombre}-{args.conjunto}.json"
    parcial = args.reanudar or destino_json.with_suffix(".jsonl")
    ruta_mani = ruta_manifiesto(destino_json)
    completadas = {}
    cola_reportada = None
    if args.reanudar:
        if parcial.suffix != ".jsonl":
            ap.error("--reanudar requiere un archivo .jsonl")
        destino_json = parcial.with_suffix(".json")
        ruta_mani = ruta_manifiesto(destino_json)
        try:
            filas_previas, cola = leer_parcial(parcial)
        except (OSError, ValueError) as e:
            ap.error(f"parcial inválido: {e}")
        if not ruta_mani.exists():
            ap.error(
                f"el parcial no tiene manifiesto ({ruta_mani.name}): no se puede validar el experimento; "
                "corré una corrida nueva sin --reanudar"
            )
        try:
            guardado = json.loads(ruta_mani.read_text(encoding="utf-8"))
            validez.validar_manifiesto(guardado, manifiesto_actual)
        except (OSError, ValueError, KeyError, TypeError) as e:
            ap.error(f"{e}; corré una corrida nueva sin --reanudar")
        for fila in filas_previas:
            try:
                if (fila["motor"], fila["modelo"]) != (args.motor, args.modelo):
                    raise ValueError("motor/modelo incompatible con el parcial")
                ids_brazos = {b["id"] for b in brazos}
                if fila["brazo"] not in ids_brazos or fila["id"] not in {p["id"] for p in preguntas}:
                    raise ValueError("brazo/pregunta incompatible con los filtros")
                pregunta = next(p for p in preguntas if p["id"] == fila["id"])
                if (fila["conjunto"], fila["tipo"]) != (pregunta["conjunto"], pregunta["tipo"]):
                    raise ValueError("conjunto/tipo incompatible con el parcial")
                for campo in ("clase", "motivo", "costo_usd", "trazabilidad", "llamadas", "segundos"):
                    if campo not in fila:
                        raise ValueError(f"falta {campo} en el parcial")
                if not 1 <= fila["intento"] <= args.repeticiones:
                    raise ValueError("intento incompatible con --repeticiones")
                clave = (fila["brazo"], fila["id"], fila["intento"])
                if clave in completadas:
                    raise ValueError("intento duplicado en el parcial")
                completadas[clave] = fila
            except (ValueError, KeyError, TypeError) as e:
                ap.error(f"parcial inválido: {e}")
        if cola is not None:
            cola_danada_ruta = parcial.with_name(parcial.name + ".cola-danada.txt")
            cola_danada_ruta.write_text(cola, encoding="utf-8")
            # El parcial queda con el prefijo válido (reescrito y reemplazado atómicamente): la cola
            # dañada se conserva en el sidecar, no en el parcial, para que la próxima reanudación
            # no tropiece con corrupción interior.
            temporal = parcial.with_name(parcial.name + ".prefijo.tmp")
            temporal.write_text(
                "".join(json.dumps(f, ensure_ascii=False, default=str) + "\n" for f in filas_previas),
                encoding="utf-8",
            )
            os.replace(temporal, parcial)
            cola_reportada = {"archivo": str(cola_danada_ruta), "lineas": cola}
            print(
                f"AVISO: la última línea del parcial estaba truncada; se conservó en {cola_danada_ruta.name} "
                f"y se reanuda desde las {len(completadas)} filas válidas.",
                file=sys.stderr,
            )
    parcial.parent.mkdir(parents=True, exist_ok=True)
    if not args.reanudar:
        # El manifiesto existe antes de la primera fila: garantiza que toda fila tenga identidad.
        ruta_mani.write_text(json.dumps(manifiesto_actual, ensure_ascii=False, indent=2, default=str), encoding="utf-8")

    def guardar_fila(fila):
        with parcial.open("a", encoding="utf-8") as archivo:
            archivo.write(json.dumps(fila, ensure_ascii=False, default=str) + "\n")
            archivo.flush()
            os.fsync(archivo.fileno())

    sistema_original = evaluar.SISTEMA
    if panel.get("sistema"):
        evaluar.SISTEMA = panel["sistema"]  # el prompt de sistema del panel (otro país, otro idioma)

    try:
        if args.motor == "codex":
            from motor_codex import ClienteCodex

            cliente = ClienteCodex(args.salida / "codex-eventos")
        elif args.motor == "ollama":
            from motor_ollama import ClienteOllama

            cliente = ClienteOllama()
        else:
            import anthropic  # solo para este motor: Ollama no necesita el SDK ni una clave

            cliente = anthropic.AsyncAnthropic()

        async def preflightear(todos):
            """L1: cada brazo demuestra una llamada MCP real con la configuración efectiva."""
            salida = {}
            for brazo in todos:
                if brazo["tipo"] == "sin":
                    salida[brazo["id"]] = {
                        "aceptado": True,
                        "etapa": "sin_servidor",
                        "detalle": "sin servidor MCP: nada que preflightear",
                    }
                    continue
                if args.motor == "codex":
                    pf = await validez.preflight_codex(
                        cliente,
                        brazo,
                        sistema=evaluar.SISTEMA,
                        modelo=args.modelo,
                        esfuerzo=args.esfuerzo,
                        timeout=args.timeout_pregunta,
                    )
                else:
                    pf = await validez.preflight_mcp(brazo, destino_de=destino, timeout_conexion=args.timeout_conexion)
                if not pf.get("aceptado") and validez.es_agotamiento(pf.get("detalle", "")):
                    pf["quota"] = True
                    pf["reinicio"] = validez.reinicio_de(pf.get("detalle", ""))
                salida[brazo["id"]] = pf
            return salida

        filas, estados, gasto = anyio.run(
            lambda: correr(
                cliente,
                brazos,
                preguntas,
                tope=args.tope_usd,
                repeticiones=args.repeticiones,
                motor=args.motor,
                modelo=args.modelo,
                esfuerzo=args.esfuerzo,
                con_instrucciones=args.instrucciones,
                ciego=args.ciego,
                timeout_pregunta=args.timeout_pregunta,
                timeout_conexion=args.timeout_conexion,
                guardar_fila=guardar_fila,
                completadas=completadas,
                identidad=identidades,
                preflightear=preflightear,
            )
        )
    finally:
        evaluar.SISTEMA = sistema_original

    # El manifiesto guarda lo observado: servidores que respondieron y preflights ejecutados.
    manifiesto_actual["servidores"] = {bid: est["servidor"] for bid, est in estados.items() if est.get("servidor")}
    manifiesto_actual["preflight"] = {bid: est["preflight"] for bid, est in estados.items() if est.get("preflight")}
    ruta_mani.write_text(json.dumps(manifiesto_actual, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    destino_json.write_text(
        json.dumps(
            {
                "motor": args.motor,
                "modelo": args.modelo,
                "esfuerzo": args.esfuerzo,
                "timeout_pregunta": args.timeout_pregunta,
                "timeout_conexion": args.timeout_conexion,
                "panel": args.panel,
                "conjunto": args.conjunto,
                "estados": estados,
                "gasto_estimado_usd": round(gasto["usd"], 4),
                "cortado_por_tope": gasto["cortado"],
                "cortado_por_limite_uso": gasto.get("limite_uso", False),
                "limite_uso": gasto.get("limite_detalle"),
                "repeticiones": args.repeticiones,
                "acuerdo_por_pregunta": acuerdo_por_pregunta(filas),
                # Identidad efectiva en el resultado (R3): pins, CLI y servidores observados.
                "identidad": {
                    "brazos": identidades,
                    "servidores": manifiesto_actual["servidores"],
                    "manifiesto": str(ruta_mani),
                },
                "cola_danada": cola_reportada,
                "filas": filas,
            },
            ensure_ascii=False,
            indent=2,
            default=str,
        ),
        encoding="utf-8",
    )
    print(resumen(filas, estados, motor=args.motor, modelo=args.modelo))
    if gasto["cortado"]:
        print(f"CORTADO por el tope de US$ {args.tope_usd}: la tabla es parcial.", file=sys.stderr)
    print(f"detalle: {destino_json}", file=sys.stderr)
    if gasto.get("limite_uso"):
        detalle = gasto.get("limite_detalle") or {}
        print(
            f"CORTADO por límite de uso ({args.motor}): {detalle.get('motivo', 'cuota agotada')}. "
            f"Reinicio: {detalle.get('reinicio') or 'sin dato'}. Lo corrido está en {parcial}; "
            "reanudar más tarde con --reanudar.",
            file=sys.stderr,
        )
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
