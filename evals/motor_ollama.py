"""Async Anthropic-shaped client backed by Ollama's local /api/chat endpoint.

Only the standard library is needed. Cloud models use the same local endpoint;
Ollama owns their authentication. No credentials are read by this adapter.

Reintenta solo lo pasajero: 5xx, conexiones reiniciadas y 429 con texto de throttle. Un 429 (o una
respuesta de error) que dice que la cuota se agotó (`usage limit`, `weekly limit`, `try again at`)
levanta `LimiteUso` de una: no se reintentan cinco veces ni por la pregunta siguiente (S1). Y la
petición corre sobre `http.client` con la conexión registrada: al vencer el plazo de la pregunta se
cierra el socket y el hilo despierta, así que la cancelación es real y vuelve rápido (S2).
"""

from __future__ import annotations

import asyncio
import http.client
import json
import os
import socket
import ssl
import sys
import time
from email.utils import parsedate_to_datetime
from types import SimpleNamespace as NS
from urllib.parse import urlsplit

import validez


class LimiteUso(Exception):
    """La cuota del proveedor está agotada (semanal, mensual o de créditos): no se reintenta (S1)."""

    def __init__(self, motivo: str, reinicio: str | None = None):
        super().__init__(motivo)
        self.motivo = motivo
        self.reinicio = reinicio
        self.es_limite_uso = True


class _PeticionHTTP:
    """Una POST cuya conexión queda bajo control: se puede cerrar desde el hilo del evento (S2)."""

    def __init__(self, url: str, cuerpo: bytes, timeout: float):
        parse = urlsplit(url)
        self.ruta = parse.path or "/"
        if parse.query:
            self.ruta += "?" + parse.query
        self.cuerpo = cuerpo
        contexto = ssl.create_default_context() if parse.scheme == "https" else None
        hospedaje = parse.hostname or ""
        self.conexion = (
            http.client.HTTPSConnection(hospedaje, parse.port, timeout=timeout, context=contexto)
            if parse.scheme == "https"
            else http.client.HTTPConnection(hospedaje, parse.port, timeout=timeout)
        )

    def ejecutar(self):
        """Bloquea hasta la respuesta completa: corre en su propio hilo."""
        self.conexion.request("POST", self.ruta, body=self.cuerpo, headers={"Content-Type": "application/json"})
        respuesta = self.conexion.getresponse()
        datos = respuesta.read()
        return respuesta.status, respuesta.headers, datos

    def cerrar(self):
        """Cierra la conexión real: shutdown despierta la lectura bloqueada, close cierra el fd.

        En Linux, solo `close()` no garantiza despertar un recv bloqueado en otro hilo; el
        `shutdown(SHUT_RDWR)` sí la despierta con un error y el hilo termina en seguida (S2).
        """
        sock = getattr(self.conexion, "sock", None)
        if sock is not None:
            try:
                sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
        try:
            self.conexion.close()
        except OSError:
            pass


def _field(block, name, default=None):
    return block.get(name, default) if isinstance(block, dict) else getattr(block, name, default)


def _messages(messages: list[dict], system: str) -> list[dict]:
    translated = [{"role": "system", "content": system}] if system else []
    names = {}
    for message in messages:
        content = message["content"]
        if isinstance(content, str):
            translated.append({"role": message["role"], "content": content})
            continue
        text, calls = [], []
        for block in content:
            kind = _field(block, "type")
            if kind == "text":
                text.append(_field(block, "text", ""))
            elif kind == "tool_use":
                name = _field(block, "name")
                names[_field(block, "id")] = name
                arguments = _field(block, "input")
                # Invalid input has already produced a tool error in preguntar.
                # Ollama requires an object in the replayed assistant tool call.
                calls.append(
                    {"function": {"name": name, "arguments": arguments if isinstance(arguments, dict) else {}}}
                )
            elif kind == "tool_result":
                translated.append(
                    {
                        "role": "tool",
                        "tool_name": names[_field(block, "tool_use_id")],
                        "content": _field(block, "content", ""),
                    }
                )
        if text or calls:
            result = {"role": message["role"], "content": "\n".join(text)}
            if calls:
                result["tool_calls"] = calls
            translated.append(result)
    return translated


class ClienteOllama:
    """The messages.create subset used by evaluar.preguntar, without an SDK."""

    def __init__(self, host: str | None = None, timeout: float = 180):
        self.host = (host or os.environ.get("OLLAMA_HOST", "http://localhost:11434")).rstrip("/")
        self.timeout = timeout
        self.messages = self
        self._counter = 0
        self._ids: set[str] = set()
        self.reintentos_429 = 0
        self._limite: LimiteUso | None = None

    def _nueva_peticion(self, cuerpo: bytes) -> _PeticionHTTP:
        return _PeticionHTTP(f"{self.host}/api/chat", cuerpo, self.timeout)

    async def _ejecutar(self, peticion: _PeticionHTTP):
        """Corre la petición en un hilo propio; al cancelar cierra la conexión real (S2)."""
        tarea = asyncio.create_task(asyncio.to_thread(peticion.ejecutar))
        try:
            return await asyncio.shield(tarea)
        except asyncio.CancelledError:
            # Cancelar el await no cancela el socket: cerrarlo despierta al hilo bloqueado y espera
            # que termine (acotado) antes de propagar la cancelación.
            peticion.cerrar()
            try:
                await asyncio.wait_for(asyncio.shield(tarea), 5)
            except Exception:
                pass
            raise
        finally:
            if tarea.done():
                peticion.cerrar()

    async def _request(self, payload: dict):
        if self._limite is not None:
            raise self._limite
        delays = (5, 15, 45, 90)
        cuerpo = json.dumps(payload).encode("utf-8")
        for intento in range(5):
            peticion = self._nueva_peticion(cuerpo)
            try:
                status, headers, datos = await self._ejecutar(peticion)
            except OSError as error:
                # URLError envuelve la causa real (p.ej. una conexión reiniciada): clasificarla a ella.
                razon = getattr(error, "reason", error)
                if isinstance(razon, TimeoutError):
                    raise RuntimeError(f"Ollama failed after {intento + 1} attempts: {error!r}") from error
                if not isinstance(razon, ConnectionError) or intento == 4:
                    raise RuntimeError(f"Ollama failed after {intento + 1} attempts: {error!r}") from error
                delay = delays[min(intento, 3)]
                print(f"Ollama retry {intento + 1}/4 in {delay}s: {error!r}", file=sys.stderr, flush=True)
                await asyncio.sleep(delay)
                continue
            if status >= 400:
                texto = datos.decode("utf-8", errors="replace")
                if validez.es_agotamiento(texto):
                    raise self._marcar_agotamiento(f"HTTP {status}: {texto}")
                detail = f"HTTP {status} {http.client.responses.get(status, '')}: {texto}"
                retryable = status == 429 or 500 <= status < 600
                delay = delays[min(intento, 3)]
                header = headers.get("Retry-After") if headers else None
                if header:
                    try:
                        wait = float(header)
                    except ValueError:
                        try:
                            wait = parsedate_to_datetime(header).timestamp() - time.time()
                        except (ValueError, TypeError, OverflowError):
                            wait = 0
                    if 0 <= wait < float("inf"):
                        delay = max(delay, wait)
                if not retryable or intento == 4:
                    raise RuntimeError(f"Ollama failed after {intento + 1} attempts: {detail}")
                if status == 429:
                    self.reintentos_429 += 1
                print(f"Ollama retry {intento + 1}/4 in {delay}s: {detail}", file=sys.stderr, flush=True)
                await asyncio.sleep(delay)
                continue
            try:
                result = json.loads(datos)
            except ValueError as e:
                raise RuntimeError(f"Ollama: la respuesta no es JSON ({datos[:200]!r}): {e}") from e
            error = result.get("error")
            if error:
                if validez.es_agotamiento(str(error)):
                    raise self._marcar_agotamiento(f"Ollama: {error}")
                raise RuntimeError(f"Ollama: {error}")
            return result
        raise RuntimeError("Ollama failed after 5 attempts: agotó los reintentos sin respuesta")

    def _marcar_agotamiento(self, motivo: str) -> LimiteUso:
        # Motor detenido (S1): después de esto, toda `create` falla sin tocar la red.
        self._limite = LimiteUso(motivo, validez.reinicio_de(motivo))
        return self._limite

    async def create(self, *, model, messages, system="", tools=None, max_tokens=16000, **_ignored):
        if self._limite is not None:
            raise self._limite
        payload = {
            "model": model,
            "messages": _messages(messages, system),
            "stream": False,
            "options": {"num_predict": max_tokens},
        }
        if tools:
            payload["tools"] = [
                {
                    "type": "function",
                    "function": {
                        "name": tool["name"],
                        "description": tool.get("description", ""),
                        "parameters": tool["input_schema"],
                    },
                }
                for tool in tools
            ]
        result = await self._request(payload)
        message = result["message"]
        content = [NS(type="text", text=message["content"])] if message.get("content") else []
        calls = message.get("tool_calls") or []
        self._ids.update(call["id"] for call in calls if call.get("id"))
        for call in calls:
            function = call["function"]
            arguments = function.get("arguments")
            if isinstance(arguments, str):
                try:
                    arguments = json.loads(arguments)
                except ValueError:
                    pass  # Leave invalid input intact for Registrador to reject as a tool error.
            call_id = call.get("id")
            if not call_id:
                while True:
                    self._counter += 1
                    call_id = f"call_{self._counter}"
                    if call_id not in self._ids:
                        break
                self._ids.add(call_id)
            content.append(NS(type="tool_use", id=call_id, name=function["name"], input=arguments))
        return NS(
            content=content,
            stop_reason="tool_use" if calls else "end_turn",
            usage=NS(input_tokens=result.get("prompt_eval_count", 0), output_tokens=result.get("eval_count", 0)),
        )
