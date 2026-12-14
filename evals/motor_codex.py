"""Subscription-backed Codex subprocess engine; credentials stay inside Codex."""

from __future__ import annotations

import asyncio
import json
import os
import re
import signal
import tempfile
import time
from pathlib import Path
from typing import Any
from uuid import uuid4

import aislamiento
import validez


class ClienteCodex:
    def __init__(self, eventos=None):
        self.eventos = Path(eventos) if eventos else Path(tempfile.gettempdir()) / "comparar-codex-eventos"

    async def preguntar(self, pregunta, *, sistema, brazo, modelo, esfuerzo, timeout, env=None):
        """Un turno de pregunta contra `codex exec`, siempre con entorno aislado (R1).

        `env` es el entorno completo del proceso que maneja la corrida del brazo
        (`aislamiento.entorno_codex`); sin él, esta llamada aísla por su cuenta y descarta el
        temporal al terminar.
        """
        if brazo["tipo"] not in ("sin", "stdio"):
            raise ValueError("Codex admite solamente brazos stdio o sin")
        if env is None:
            with aislamiento.EntornoTemporal() as temp:
                return await self._preguntar(
                    pregunta,
                    sistema=sistema,
                    brazo=brazo,
                    modelo=modelo,
                    esfuerzo=esfuerzo,
                    timeout=timeout,
                    env=aislamiento.entorno_codex(brazo, temp),
                )
        return await self._preguntar(
            pregunta,
            sistema=sistema,
            brazo=brazo,
            modelo=modelo,
            esfuerzo=esfuerzo,
            timeout=timeout,
            env=env,
        )

    async def _preguntar(self, pregunta, *, sistema, brazo, modelo, esfuerzo, timeout, env):
        if brazo["tipo"] not in ("sin", "stdio"):
            raise ValueError("Codex admite solamente brazos stdio o sin")
        self.eventos.mkdir(parents=True, exist_ok=True)
        archivo = self.eventos / f"{uuid4().hex}.jsonl"
        m: dict[str, Any] = dict(
            llamadas=[],
            argumentos=[],
            recursos_leidos=[],
            errores_herramienta=0,
            tokens_entrada=0,
            tokens_salida=0,
            tokens_cache_leidos=0,
            turnos=0,
            motivo_fin="error_motor",
            eventos_archivo=str(archivo.resolve()),
            herramientas_nativas=[],
            herramientas_builtin_usadas=[],
            errores_herramienta_detalle=[],
            textos_herramientas=[],
        )
        inicio = time.monotonic()
        configuracion = {
            "approval_policy": "never",
            "web_search": "disabled",
            "instructions": "",
            "model_reasoning_effort": esfuerzo,
            "project_doc_max_bytes": 0,
            "features.shell_tool": False,
            "features.unified_exec": False,
            "features.code_mode": False,
            "features.code_mode_host": True,
            "features.code_mode_only": False,
            "skills.include_instructions": False,
            "include_environment_context": False,
            "include_apps_instructions": False,
            "include_collaboration_mode_instructions": False,
            "include_permissions_instructions": False,
            "agents.enabled": False,
            "features.apps": False,
            "features.browser_use": False,
            "features.browser_use_external": False,
            "features.computer_use": False,
            "features.multi_agent": False,
            "features.multi_agent_v2": False,
            "features.view_image": False,
            "features.image_generation": False,
            "features.hooks": False,
            "features.plugins": False,
            "features.memories": False,
            "features.skill_search": False,
        }
        if brazo["tipo"] == "stdio":
            configuracion.update(
                {
                    "mcp_servers.brazo.command": brazo["comando"],
                    "mcp_servers.brazo.args": brazo.get("args", []),
                    "mcp_servers.brazo.required": True,
                    # Only this injected server is pre-approved; global approval stays never.
                    "mcp_servers.brazo.default_tools_approval_mode": "approve",
                }
            )
            env_brazo = brazo.get("env") or {}
            if env_brazo:
                # R2: los valores viajan como variables de entorno de este proceso (no en argv); la
                # config declara los NOMBRES y Codex decide pasarlos al servidor vía env_vars.
                configuracion["mcp_servers.brazo.env_vars"] = sorted(env_brazo)
        comando = [
            "codex",
            "exec",
            "--strict-config",
            "--ignore-user-config",
            "--ignore-rules",
            "--ephemeral",
            "--skip-git-repo-check",
            "--sandbox",
            "read-only",
            "--json",
            "-m",
            modelo,
        ]
        for key, value in configuracion.items():
            comando += ["-c", f"{key}={json.dumps(value, ensure_ascii=False)}"]
        comando += ["-"]
        texto, items, errores = "", {}, []
        # Never run in the repository: questions, expected answers and project rules are not context.
        with tempfile.TemporaryDirectory(prefix="comparar-codex-") as cwd:
            instrucciones = Path(cwd) / "system.txt"
            instrucciones.write_text(sistema, encoding="utf-8")
            comando[2:2] = ["-c", f"model_instructions_file={json.dumps(str(instrucciones))}"]
            with archivo.open("w", encoding="utf-8") as log, tempfile.TemporaryFile() as stderr:
                proceso = await asyncio.create_subprocess_exec(
                    *comando,
                    cwd=cwd,
                    env=env,
                    stdin=asyncio.subprocess.PIPE,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=stderr,
                    start_new_session=True,
                    limit=16 * 1024 * 1024,
                )

                async def consumir():
                    assert proceso.stdin is not None and proceso.stdout is not None
                    proceso.stdin.write(pregunta.encode())
                    await proceso.stdin.drain()
                    proceso.stdin.close()
                    async for linea in proceso.stdout:
                        log.write(linea.decode(errors="replace"))
                        log.flush()
                    await proceso.wait()

                try:
                    await asyncio.wait_for(consumir(), timeout)
                except BaseException as exc:
                    try:
                        os.killpg(proceso.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    await proceso.wait()
                    # En 3.10 `asyncio.TimeoutError` no es el `TimeoutError` incorporado: con la
                    # comparación sola, el timeout del motor subía y la corrida se cortaba.
                    if not isinstance(exc, (TimeoutError, asyncio.TimeoutError)):
                        raise
                    m["motivo_fin"] = "timeout"
                    m["timeout_en"] = "codex"
                stderr.seek(0)
                diagnostico = stderr.read().decode(errors="replace")
            for linea in archivo.read_text(encoding="utf-8").splitlines():
                try:
                    evento = json.loads(linea)
                except ValueError:
                    errores.append("invalid Codex JSON event")
                    continue
                tipo = evento.get("type")
                if tipo in ("item.started", "item.updated", "item.completed"):
                    item = evento.get("item", {})
                    items[item.get("id", str(len(items)))] = item
                    if item.get("type") == "agent_message":
                        texto = item.get("text", "")
                    if item.get("type") == "error":
                        errores.append(item.get("message", "Codex item error"))
                if tipo == "turn.started":
                    m["turnos"] += 1
                if tipo == "turn.completed":
                    uso = evento.get("usage", {})
                    cache = uso.get("cached_input_tokens", 0)
                    m["tokens_cache_leidos"] += cache
                    m["tokens_entrada"] += uso.get("input_tokens", 0) - cache
                    m["tokens_salida"] += uso.get("output_tokens", 0)
                    if m["motivo_fin"] != "timeout":
                        m["motivo_fin"] = "end_turn"
                if tipo in ("turn.failed", "error"):
                    errores.append(str(evento.get("error", evento.get("message", "Codex error"))))
            for item in items.values():
                tipo = item.get("type", "")
                if tipo == "mcp_tool_call":
                    nombre = f"{item.get('server', '')}.{item.get('tool', '')}"
                    if item.get("server") != "brazo":
                        m["herramientas_nativas"].append(nombre)
                    if item.get("tool") == "read_mcp_resource":
                        m["recursos_leidos"].append(item.get("arguments", {}).get("uri"))
                    m["llamadas"].append(nombre)
                    m["argumentos"].append({"herramienta": nombre, "argumentos": item.get("arguments", {})})
                    resultado = item.get("result") or {}
                    es_error = bool(
                        item.get("error")
                        or item.get("status") == "failed"
                        or resultado.get("isError")
                        or resultado.get("is_error")
                    )
                    m["errores_herramienta"] += int(es_error)
                    if es_error:
                        error = item.get("error") or resultado
                        mensaje = error.get("message") if isinstance(error, dict) else error
                        m["errores_herramienta_detalle"].append(
                            {"herramienta": nombre, "texto": mensaje or json.dumps(error, ensure_ascii=False)}
                        )
                    if resultado:
                        m["textos_herramientas"].append(json.dumps(resultado, ensure_ascii=False))
                elif tipo not in ("agent_message", "reasoning", "error", "todo_list"):
                    # Fail visibly on future native tool kinds rather than silently blessing the baseline.
                    m["herramientas_nativas"].append(tipo)
                    m["llamadas"].append(tipo)
                    m["argumentos"].append({"herramienta": tipo, "argumentos": item})
                    m["errores_herramienta"] += int(bool(item.get("error") or item.get("exit_code")))
            if m["motivo_fin"] != "timeout" and (proceso.returncode or errores or not texto):
                m["motivo_fin"] = "error_motor"
                m["error_motor"] = "; ".join(errores) or diagnostico[-2000:] or "Codex returned no final answer"
        m["segundos"] = round(time.monotonic() - inicio, 1)
        m["herramientas_builtin_usadas"] = list(m["herramientas_nativas"])
        limitado = (m.get("error_motor", "") + " " + texto).lower()
        m["limite_uso"] = bool(
            re.search(r"usage limit|usage credits|usage_limit|quota exceeded|insufficient_quota", limitado)
            or ("limit" in limitado and "resets" in limitado)
            or validez.es_agotamiento(limitado)
        )
        if m["limite_uso"]:
            m["limite_reinicio"] = validez.reinicio_de(limitado)
        return texto, m
