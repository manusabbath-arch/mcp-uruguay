"""Offline subprocess tests for the subscription Codex engine."""

import asyncio
import builtins
import json
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "evals"))
import comparar  # noqa: E402


@pytest.fixture
def fake_codex(tmp_path, monkeypatch):
    executable = tmp_path / "codex"
    executable.write_text(
        f"#!{sys.executable}\n"
        "import json, os, sys, time\n"
        "from pathlib import Path\n"
        "prompt = sys.stdin.read()\n"
        "with open(os.environ['CAPTURE'], 'a') as f:\n"
        " f.write(json.dumps({'args':sys.argv[1:], 'prompt':prompt, 'cwd':os.getcwd(),"
        "'system':Path('system.txt').read_text()})+'\\n')\n"
        "def emit(e): print(json.dumps(e), flush=True)\n"
        "emit({'type':'turn.started'})\n"
        "if os.environ.get('MODE') == 'login':\n"
        " emit({'type':'turn.failed','error':{'message':'Please login interactively'}}); sys.exit(1)\n"
        "if os.environ.get('MODE') == 'quota':\n"
        " emit({'type':'turn.failed','error':{'message':"
        '"You\'ve hit your usage limit. Try again later."}}); sys.exit(1)\n'
        "if os.environ.get('MODE') == 'builtin':\n"
        " emit({'type':'item.completed','item':{'id':'builtin','type':'mcp_tool_call',"
        "'server':'codex','tool':'list_mcp_resources','arguments':{},'result':{'resources':[]}}})\n"
        "if os.environ.get('MODE') == 'approval':\n"
        " emit({'type':'item.completed','item':{'id':'approval','type':'mcp_tool_call',"
        "'server':'brazo','tool':'call_tool','arguments':{},'status':'failed',"
        "'error':{'message':'MCP tool call requires approval, but approval policy is never'}}})\n"
        "emit({'type':'item.started','item':{'id':'tool1','type':'mcp_tool_call',"
        "'server':'brazo','tool':'dato','arguments':{'year':2024},'status':'in_progress'}})\n"
        "emit({'type':'item.completed','item':{'id':'tool1','type':'mcp_tool_call',"
        "'server':'brazo','tool':'dato','arguments':{'year':2024},'status':'completed',"
        "'result':{'content':[{'text':'{\"fuente\":\"official\",\"value\":4.83}'}], 'isError':True}}})\n"
        "if os.environ.get('MODE') == 'timeout': time.sleep(10)\n"
        "if os.environ.get('MODE') == 'leak':\n"
        " emit({'type':'item.completed','item':{'id':'cmd','type':'command_execution',"
        "'command':'cat answer','exit_code':0,'status':'completed'}})\n"
        "emit({'type':'item.completed','item':{'id':'msg','type':'agent_message',"
        "'text':'Explanation\\nRESPUESTA: 4.83'}})\n"
        "emit({'type':'turn.completed','usage':{'input_tokens':100,'cached_input_tokens':30,'output_tokens':7}})\n"
    )
    executable.chmod(0o755)
    monkeypatch.setenv("PATH", str(tmp_path) + os.pathsep + os.environ["PATH"])
    monkeypatch.setenv("CAPTURE", str(tmp_path / "capture.jsonl"))
    return tmp_path


def test_cli_codex_incremental_and_resume(fake_codex, monkeypatch, capsys):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    original = builtins.__import__

    def guarded(name, *args, **kwargs):
        if name == "anthropic":
            raise AssertionError("Codex must not import anthropic")
        return original(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", guarded)
    args = [
        "--motor",
        "codex",
        "--modelo",
        "test",
        "--brazo",
        "sin",
        "--brazo",
        "mcp-uruguay",
        "--id",
        "ipca-brasil-2024",
        "--conjunto",
        "todos",
        "--tope-usd",
        "0",
        "--salida",
        str(fake_codex / "results"),
    ]
    assert comparar.main(args) == 0
    path = next((fake_codex / "results").glob("*.json"))
    result = json.loads(path.read_text())
    rows = result["filas"]
    assert len(rows) == 2
    assert all(r["clase"] == "correcta" and r["costo_usd"] == 0 for r in rows)
    assert all(r["motor"] == "codex" and r["modelo"] == "test" for r in rows)
    assert all(r["tokens_entrada"] == 70 and r["tokens_cache_leidos"] == 30 and r["tokens_salida"] == 7 for r in rows)
    assert all(len(r["llamadas"]) == 1 and r["errores_herramienta"] == 1 for r in rows)
    assert all(r["textos_herramientas"] and Path(r["eventos_archivo"]).is_file() for r in rows)
    assert [json.loads(s) for s in path.with_suffix(".jsonl").read_text().splitlines()] == rows
    invocations = [json.loads(s) for s in (fake_codex / "capture.jsonl").read_text().splitlines()]
    for invocation in invocations:
        argv = invocation["args"]
        assert "--ephemeral" in argv and "--ignore-user-config" in argv and "--json" in argv
        assert "read-only" in argv and 'approval_policy="never"' in argv
        assert 'web_search="disabled"' in argv and "features.shell_tool=false" in argv
        assert "features.unified_exec=false" in argv
        assert comparar.evaluar.cargar("todos", ["ipca-brasil-2024"])[0]["pregunta"] == invocation["prompt"]
        assert invocation["system"] == comparar.evaluar.SISTEMA
        assert 'instructions=""' in argv and "--strict-config" in argv
        assert invocation["cwd"] != str(Path.cwd())
    assert not any("mcp_servers.brazo.command" in a for a in invocations[0]["args"])
    assert 'mcp_servers.brazo.command="uvx"' in invocations[1]["args"]
    assert 'mcp_servers.brazo.args=["mcp-uruguay"]' in invocations[1]["args"]
    assert 'mcp_servers.brazo.default_tools_approval_mode="approve"' in invocations[1]["args"]
    assert not any("default_tools_approval_mode" in a for a in invocations[0]["args"])
    assert comparar.main(args + ["--reanudar", str(path.with_suffix(".jsonl"))]) == 0
    assert len((fake_codex / "capture.jsonl").read_text().splitlines()) == 2
    assert "otro modelo y otro harness" in capsys.readouterr().err


@pytest.mark.parametrize("mode,reason", [("timeout", "timeout"), ("login", "error_motor"), ("leak", "end_turn")])
def test_failure_timeout_and_leakage(fake_codex, monkeypatch, mode, reason):
    import motor_codex

    monkeypatch.setenv("MODE", mode)
    text, metrics = asyncio.run(
        motor_codex.ClienteCodex(fake_codex / "events").preguntar(
            "Q", sistema="S", brazo={"id": "sin", "tipo": "sin"}, modelo="test", esfuerzo="low", timeout=0.3
        )
    )
    assert metrics["motivo_fin"] == reason
    assert Path(metrics["eventos_archivo"]).is_file()
    if mode == "timeout":
        assert metrics["segundos"] < 3 and len(metrics["llamadas"]) == 1
    if mode == "login":
        assert "login" in metrics["error_motor"]
    if mode == "leak":
        assert metrics["herramientas_nativas"] == ["command_execution"] and "4.83" in text


def test_http_rejected_before_spawn(fake_codex):
    import motor_codex

    with pytest.raises(ValueError, match="stdio"):
        asyncio.run(
            motor_codex.ClienteCodex().preguntar(
                "Q", sistema="S", brazo={"id": "remote", "tipo": "http"}, modelo="test", esfuerzo="low", timeout=1
            )
        )
    assert not (fake_codex / "capture.jsonl").exists()


@pytest.mark.parametrize("mode", ["builtin", "approval", "quota"])
def test_validity_diagnostics(fake_codex, monkeypatch, mode):
    import motor_codex

    monkeypatch.setenv("MODE", mode)
    _, metrics = asyncio.run(
        motor_codex.ClienteCodex(fake_codex / "events").preguntar(
            "Q",
            sistema="S",
            brazo={"id": "sin", "tipo": "sin"},
            modelo="test",
            esfuerzo="low",
            timeout=2,
        )
    )
    if mode == "builtin":
        assert metrics["herramientas_builtin_usadas"] == ["codex.list_mcp_resources"]
    elif mode == "approval":
        assert metrics["errores_herramienta"] == 2
        assert metrics["errores_herramienta_detalle"][0]["texto"] == (
            "MCP tool call requires approval, but approval policy is never"
        )
    else:
        assert metrics["limite_uso"] is True and metrics["motivo_fin"] == "error_motor"
