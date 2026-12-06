"""Async Anthropic-shaped client backed by Ollama's local /api/chat endpoint.

Only the standard library is needed. Cloud models use the same local endpoint;
Ollama owns their authentication. No credentials are read by this adapter.
"""

from __future__ import annotations

import asyncio
import json
import os
from types import SimpleNamespace as NS
from urllib.request import Request, urlopen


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

    def _post(self, payload: dict) -> dict:
        request = Request(
            f"{self.host}/api/chat",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(request, timeout=self.timeout) as response:
            result = json.loads(response.read())
        if result.get("error"):
            raise RuntimeError(f"Ollama: {result['error']}")
        return result

    async def create(self, *, model, messages, system="", tools=None, max_tokens=16000, **_ignored):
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
        result = await asyncio.to_thread(self._post, payload)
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
