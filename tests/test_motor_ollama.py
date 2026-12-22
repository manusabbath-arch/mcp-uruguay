"""Offline coverage of the Ollama/Anthropic compatibility boundary."""

from __future__ import annotations

import builtins
import json
import sys
from pathlib import Path
from types import SimpleNamespace as NS

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "evals"))
import comparar  # noqa: E402
import evaluar  # noqa: E402

pytestmark = pytest.mark.anyio
TOOLS = [{"name": "ipca", "description": "Inflation", "input_schema": {"type": "object"}}]


def client_with(monkeypatch, replies):
    """Parcha la petición HTTP al nivel nuevo (`_PeticionHTTP`): respuestas en orden, sin red."""
    import motor_ollama

    requests = []
    replies = iter(replies)

    class Peticion:
        def __init__(self, url, cuerpo, timeout):
            requests.append({"url": url, "timeout": timeout, "cuerpo": json.loads(cuerpo)})

        def ejecutar(self):
            return 200, None, json.dumps(next(replies)).encode()

        def cerrar(self):
            pass

    monkeypatch.setattr(motor_ollama, "_PeticionHTTP", Peticion)
    monkeypatch.setenv("OLLAMA_HOST", "http://localhost:12345/")
    return motor_ollama.ClienteOllama(), requests


def reply(calls=None, text="", **usage):
    return {"message": {"role": "assistant", "content": text, "tool_calls": calls or []}, **usage}


async def test_translation_round_trip_and_usage(monkeypatch):
    client, requests = client_with(
        monkeypatch,
        [
            reply(
                [{"function": {"name": "ipca", "arguments": '{"year": 2024}'}}],
                text="Checking",
                prompt_eval_count=42,
                eval_count=7,
            ),
            reply(text="RESPUESTA: 4.83", prompt_eval_count=70, eval_count=10),
        ],
    )
    messages = [{"role": "user", "content": "Question"}]
    first = await client.messages.create(
        model="deepseek-v4-flash:cloud", system="System", messages=messages, tools=TOOLS, max_tokens=16000
    )
    assert first.stop_reason == "tool_use"
    assert first.content[0].text == "Checking"
    call = first.content[1]
    assert (call.id, call.name, call.input) == ("call_1", "ipca", {"year": 2024})
    assert (first.usage.input_tokens, first.usage.output_tokens) == (42, 7)
    messages += [
        {"role": "assistant", "content": first.content},
        {"role": "user", "content": [{"type": "tool_result", "tool_use_id": call.id, "content": "4.83"}]},
    ]
    final = await client.messages.create(model="deepseek-v4-flash:cloud", system="System", messages=messages)
    assert final.stop_reason == "end_turn" and final.content[0].text == "RESPUESTA: 4.83"
    assert (final.usage.input_tokens, final.usage.output_tokens) == (70, 10)
    first_request = requests[0]
    assert first_request["url"] == "http://localhost:12345/api/chat" and first_request["timeout"] > 0
    body = first_request["cuerpo"]
    assert body["model"] == "deepseek-v4-flash:cloud" and body["stream"] is False
    assert body["options"]["num_predict"] == 16000
    assert body["tools"] == [
        {"type": "function", "function": {"name": "ipca", "description": "Inflation", "parameters": {"type": "object"}}}
    ]
    assert body["messages"] == [{"role": "system", "content": "System"}, {"role": "user", "content": "Question"}]
    history = requests[1]["cuerpo"]["messages"]
    assert history[2]["tool_calls"][0]["function"] == {"name": "ipca", "arguments": {"year": 2024}}
    assert history[3] == {"role": "tool", "tool_name": "ipca", "content": "4.83"}


@pytest.mark.parametrize("arguments", ["{broken", "[]", "null", 12])
async def test_invalid_arguments_are_tool_errors_not_mcp_calls(monkeypatch, arguments):
    client, requests = client_with(
        monkeypatch,
        [reply([{"function": {"name": "ipca", "arguments": arguments}}]), reply(text="RESPUESTA: SIN DATO")],
    )
    calls = []

    class Session:
        async def call_tool(self, name, args):
            calls.append((name, args))
            return NS(content=[], is_error=False)

    _, metrics = await evaluar.preguntar(client, "Question", sesion=comparar.Registrador(Session()), herramientas=TOOLS)
    assert metrics["errores_herramienta"] == 1 and metrics["llamadas"] == ["ipca"]
    assert not calls
    tool_result = requests[1]["cuerpo"]["messages"][-1]
    assert tool_result["role"] == "tool" and "ValueError" in tool_result["content"]
    assert requests[1]["cuerpo"]["messages"][-2]["tool_calls"][0]["function"]["arguments"] == {}


async def test_unknown_tool_and_parallel_ids(monkeypatch):
    client, requests = client_with(
        monkeypatch,
        [
            reply(
                [
                    {"id": "given", "function": {"name": "missing", "arguments": {}}},
                    {"function": {"name": "also_missing", "arguments": {}}},
                ]
            ),
            reply(text="RESPUESTA: SIN DATO"),
        ],
    )
    _, metrics = await evaluar.preguntar(client, "Question", herramientas=TOOLS)
    assert metrics["errores_herramienta"] == 2
    assert metrics["llamadas"] == ["missing", "also_missing"]
    history = requests[1]["cuerpo"]["messages"]
    assert [m["tool_name"] for m in history[-2:]] == ["missing", "also_missing"]
    assert all("herramienta no ofrecida" in m["content"] for m in history[-2:])
    assert client.messages is client


async def test_dict_arguments_and_generated_ids_survive_multiple_turns(monkeypatch):
    import motor_ollama

    client, requests = client_with(
        monkeypatch,
        [
            reply(
                [
                    {"id": "call_1", "function": {"name": "ipca", "arguments": {"year": 2023}}},
                    {"function": {"name": "ipca", "arguments": {"year": 2024}}},
                ]
            ),
            reply([{"function": {"name": "ipca", "arguments": {}}}]),
            reply(text="RESPUESTA: 4.83"),
        ],
    )
    seen = []

    class Session:
        async def call_tool(self, name, args):
            seen.append((name, args))
            return NS(structured_content={"valor": 4.83}, is_error=False)

    text, metrics = await evaluar.preguntar(
        client, "Question", sesion=comparar.Registrador(Session()), herramientas=TOOLS
    )
    assert (text, metrics["errores_herramienta"]) == ("RESPUESTA: 4.83", 0)
    assert seen == [("ipca", {"year": 2023}), ("ipca", {"year": 2024}), ("ipca", {})]
    assert client._ids == {"call_1", "call_2", "call_3"}
    assert [m["role"] for m in requests[-1]["cuerpo"]["messages"]] == [
        "system",
        "user",
        "assistant",
        "tool",
        "tool",
        "assistant",
        "tool",
    ]
    monkeypatch.delenv("OLLAMA_HOST")
    assert motor_ollama.ClienteOllama().host == "http://localhost:11434"


async def test_ollama_cost_zero_and_cap_never_cuts(monkeypatch):
    client, _ = client_with(monkeypatch, [reply(text="RESPUESTA: SIN DATO", prompt_eval_count=100)] * 3)
    question = {"id": "example", "conjunto": "desarrollo", "tipo": "texto", "pregunta": "Q", "patron": "yes"}
    rows, _, spending = await comparar.correr(
        client, [{"id": "sin", "tipo": "sin"}], [question], motor="ollama", repeticiones=3, tope=0
    )
    assert len(rows) == 3 and all(r["costo_usd"] == 0 for r in rows)
    assert spending == {"usd": 0.0, "cortado": False}


def test_main_ollama_without_key_or_anthropic_import(monkeypatch, tmp_path, capsys):
    client, _ = client_with(monkeypatch, [reply(text="RESPUESTA: SIN DATO")])
    import motor_ollama

    monkeypatch.setattr(motor_ollama, "ClienteOllama", lambda: client)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    original_import = builtins.__import__

    def guarded_import(name, *args, **kwargs):
        if name == "anthropic":
            raise AssertionError("Ollama must not import anthropic")
        return original_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", guarded_import)
    assert (
        comparar.main(
            [
                "--motor",
                "ollama",
                "--modelo",
                "test:cloud",
                "--brazo",
                "sin",
                "--id",
                "ipca-brasil-2024",
                "--conjunto",
                "todos",
                "--salida",
                str(tmp_path),
            ]
        )
        == 0
    )
    resultado_json = next(p for p in tmp_path.glob("*.json") if not p.name.endswith("-manifiesto.json"))
    result = json.loads(resultado_json.read_text())
    assert (result["motor"], result["modelo"], result["gasto_estimado_usd"]) == ("ollama", "test:cloud", 0)
    assert result["identidad"]["brazos"]["sin"] == {"tipo": "sin", "paquete": None}
    assert result["cortado_por_limite_uso"] is False and result["cola_danada"] is None
    manifiesto = json.loads(next(tmp_path.glob("*-manifiesto.json")).read_text())
    assert manifiesto["experimento"]["motor"] == "ollama"
    assert {"sistema_prompt", "preguntas", "brazos"} <= set(manifiesto["hashes"])
    output = capsys.readouterr()
    assert "motor: ollama | modelo: test:cloud" in output.out
    assert (
        "Resultados con otro modelo: sirven para comparar brazos entre sí, no son comparables con los de Claude."
        in output.err
    )
