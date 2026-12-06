"""Offline retries, question isolation and durable resume through the public CLI."""

import asyncio
import json
import sys
from datetime import datetime, timezone
from email.utils import format_datetime
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace as NS
from urllib.error import HTTPError, URLError

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "evals"))
import comparar  # noqa: E402
import motor_ollama  # noqa: E402


@pytest.mark.parametrize("failure", [429, 503, "reset", "urlreset"])
def test_retry_backoff_and_exhaustion(monkeypatch, failure):
    sleeps, calls = [], []

    async def sleep(seconds):
        sleeps.append(seconds)

    def post(self, payload):
        calls.append(payload)
        if isinstance(failure, int):
            raise HTTPError("http://local", failure, "busy", {}, BytesIO(b"provider busy"))
        if failure == "urlreset":
            raise URLError(ConnectionResetError("reset"))
        raise ConnectionResetError("reset")

    monkeypatch.setattr(motor_ollama.asyncio, "sleep", sleep)
    monkeypatch.setattr(motor_ollama.ClienteOllama, "_post", post)
    client = motor_ollama.ClienteOllama()
    with pytest.raises(RuntimeError, match="5 attempts"):
        asyncio.run(client.create(model="test", messages=[]))
    assert len(calls) == 5 and sleeps == [5, 15, 45, 90]
    assert client.reintentos_429 == (4 if failure == 429 else 0)


@pytest.mark.parametrize("header,expected", [("22", 22), ("bad", 5), ("-2", 5), ("date", 30)])
def test_retry_after_then_success(monkeypatch, header, expected):
    sleeps, calls = [], []
    now = datetime(2026, 1, 1, tzinfo=timezone.utc).timestamp()
    if header == "date":
        header = format_datetime(datetime.fromtimestamp(now + 30, timezone.utc), usegmt=True)
    monkeypatch.setattr(motor_ollama.time, "time", lambda: now)

    async def sleep(seconds):
        sleeps.append(seconds)

    def post(self, payload):
        calls.append(payload)
        if len(calls) == 1:
            raise HTTPError("http://local", 429, "busy", {"Retry-After": header}, BytesIO(b"rate limited"))
        return {"message": {"content": "done"}, "prompt_eval_count": 3, "eval_count": 2}

    monkeypatch.setattr(motor_ollama.asyncio, "sleep", sleep)
    monkeypatch.setattr(motor_ollama.ClienteOllama, "_post", post)
    client = motor_ollama.ClienteOllama()
    result = asyncio.run(client.create(model="test", messages=[]))
    assert result.content[0].text == "done" and result.usage.input_tokens == 3
    assert sleeps == [expected] and len(calls) == 2 and client.reintentos_429 == 1


def test_nonretryable_http_error(monkeypatch):
    def post(self, payload):
        raise HTTPError("http://local", 400, "bad request", {}, BytesIO(b"invalid model"))

    monkeypatch.setattr(motor_ollama.ClienteOllama, "_post", post)
    with pytest.raises(RuntimeError, match="invalid model"):
        asyncio.run(motor_ollama.ClienteOllama().create(model="test", messages=[]))


def test_cli_failure_incremental_resume(monkeypatch, tmp_path, capsys):
    bank = tmp_path / "bank.json"
    bank.write_text(
        json.dumps(
            {
                "preguntas": [
                    {"id": name, "conjunto": "desarrollo", "tipo": "texto", "pregunta": name, "patron": "yes"}
                    for name in ("one", "two", "three")
                ]
            }
        )
    )
    monkeypatch.setitem(comparar.PANELES, "uruguay", bank)
    seen = []

    class Client:
        messages = None
        reintentos_429 = 0

        def __init__(self):
            self.messages = self

        async def create(self, **kwargs):
            question = kwargs["messages"][0]["content"]
            seen.append(question)
            if question == "one":
                raise RuntimeError("HTTP 429 exhausted")
            if question == "two":
                partial = next(tmp_path.glob("*-comparar-*.jsonl"))
                rows = [json.loads(line) for line in partial.read_text().splitlines()]
                assert len(rows) == 1 and rows[0]["clase"] == "error_motor"
            return NS(
                content=[NS(type="text", text="RESPUESTA: yes")],
                stop_reason="end_turn",
                usage=NS(input_tokens=7, output_tokens=2),
            )

    monkeypatch.setattr(motor_ollama, "ClienteOllama", Client)
    args = ["--motor", "ollama", "--modelo", "test", "--brazo", "sin", "--salida", str(tmp_path)]
    assert comparar.main(args) == 0
    result_path = next(tmp_path.glob("*-comparar-*.json"))
    partial = result_path.with_suffix(".jsonl")
    result = json.loads(result_path.read_text())
    assert [r["clase"] for r in result["filas"]] == ["error_motor", "correcta", "correcta"]
    assert "HTTP 429 exhausted" in result["filas"][0]["motivo"]
    assert "error_motor: 1" in capsys.readouterr().out
    lines = partial.read_text().splitlines()
    assert [json.loads(line) for line in lines] == result["filas"]
    # Simulate an interrupted run after two completed rows, then resume only the third.
    partial.write_text("\n".join(lines[:2]) + "\n")
    seen.clear()
    assert comparar.main(args + ["--reanudar", str(partial)]) == 0
    assert seen == ["three"]
    resumed = json.loads(result_path.read_text())
    assert resumed["filas"] == result["filas"]
    assert len(partial.read_text().splitlines()) == 3


def test_resume_rejects_incompatible_rows(tmp_path):
    partial = tmp_path / "partial.jsonl"
    partial.write_text(
        json.dumps(
            {"brazo": "sin", "id": "one", "intento": 1, "motor": "ollama", "modelo": "other", "conjunto": "desarrollo"}
        )
        + "\n"
    )
    with pytest.raises(SystemExit) as error:
        comparar.main(["--motor", "ollama", "--modelo", "test", "--brazo", "sin", "--reanudar", str(partial)])
    assert error.value.code == 2
