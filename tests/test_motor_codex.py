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

pytestmark = pytest.mark.skipif(
    sys.platform == "win32",
    reason=(
        "el motor Codex lanza un ejecutable con shebang y mata el árbol con os.killpg: en Windows no hay "
        "grupos de procesos y el harness de evals corre en Linux"
    ),
)

#: El texto real del incidente de aprobación (L1/L3): fixture por la letra exacta.
TEXTO_APROBACION = "MCP tool call requires approval, but approval policy is never"

FAKE_CODEX_BODY = """
import json, os, sys, time
from pathlib import Path
args = sys.argv[1:]
configured = any('mcp_servers.brazo.command' in a for a in args)
if '--version' in args:
    print('codex-cli 0.173.0')
    sys.exit(0)
prompt = sys.stdin.read()
capturadas = ('HOME', 'TMPDIR', 'CODEX_HOME', 'ANTHROPIC_API_KEY', 'UV_CACHE_DIR', 'XDG_CACHE_HOME', 'TOKENC')
with open(os.environ['CAPTURE'], 'a') as f:
    f.write(json.dumps({'args': args, 'prompt': prompt, 'cwd': os.getcwd(),
        'system': Path('system.txt').read_text(),
        'env': {k: os.environ.get(k) for k in os.environ if k in capturadas}}) + '\\n')
def emit(e): print(json.dumps(e), flush=True)
emit({'type': 'turn.started'})
if os.environ.get('MODE') == 'login':
    emit({'type': 'turn.failed', 'error': {'message': 'Please login interactively'}})
    sys.exit(1)
if os.environ.get('MODE') == 'quota':
    emit({'type': 'turn.failed', 'error': {'message': "You've hit your usage limit. Try again at 22:16."}})
    sys.exit(1)
if os.environ.get('MODE') in ('builtin', 'builtin_contaminado'):
    emit({'type': 'item.completed', 'item': {'id': 'builtin', 'type': 'mcp_tool_call',
        'server': 'codex', 'tool': 'list_mcp_resources', 'arguments': {}, 'result': {'resources': []}}})
if os.environ.get('MODE') == 'approval' and configured:
    emit({'type': 'item.completed', 'item': {'id': 'approval', 'type': 'mcp_tool_call',
        'server': 'brazo', 'tool': 'call_tool', 'arguments': {}, 'status': 'failed',
        'error': {'message': 'MCP tool call requires approval, but approval policy is never'}}})
elif configured:
    # La sonda del preflight siempre ejecuta bien: el error de herramienta es de la pregunta.
    es_error = os.environ.get('MODE') == 'tool_error' and 'Preflight de permisos' not in prompt
    emit({'type': 'item.started', 'item': {'id': 'tool1', 'type': 'mcp_tool_call',
        'server': 'brazo', 'tool': 'dato', 'arguments': {'year': 2024}, 'status': 'in_progress'}})
    emit({'type': 'item.completed', 'item': {'id': 'tool1', 'type': 'mcp_tool_call',
        'server': 'brazo', 'tool': 'dato', 'arguments': {'year': 2024}, 'status': 'completed',
        'result': {'content': [{'text': '{"fuente":"official","value":4.83}'}], 'isError': es_error}}})
if os.environ.get('MODE') == 'timeout':
    time.sleep(10)
if os.environ.get('MODE') == 'leak':
    emit({'type': 'item.completed', 'item': {'id': 'cmd', 'type': 'command_execution',
        'command': 'cat answer', 'exit_code': 0, 'status': 'completed'}})
texto = 'Explanation\\nRESPUESTA: 4.83' if os.environ.get('MODE') != 'abstencion' else 'No lo sé.\\nRESPUESTA: SIN DATO'
emit({'type': 'item.completed', 'item': {'id': 'msg', 'type': 'agent_message', 'text': texto}})
emit({'type': 'turn.completed', 'usage': {'input_tokens': 100, 'cached_input_tokens': 30, 'output_tokens': 7}})
"""


@pytest.fixture
def fake_codex(tmp_path, monkeypatch):
    """El codex falso. Las variables de control (CAPTURE, MODE) llegan por `brazo.env`: en una
    corrida real el hijo recibe el entorno aislado (R1), así que los controles viajan igual
    que cualquier env de brazo y de paso ejercitan la entrega sin argv (R2)."""
    executable = tmp_path / "codex"
    executable.write_text(f"#!{sys.executable}\n{FAKE_CODEX_BODY}")
    executable.chmod(0o755)
    monkeypatch.setenv("PATH", str(tmp_path) + os.pathsep + os.environ["PATH"])
    return tmp_path


def brazos_archivo(tmp_path, mode=None, con_env=None, incluir_sin=True) -> Path:
    """Definición de brazos para el CLI, con las variables de control en el env del brazo."""
    control = {"CAPTURE": str(tmp_path / "capture.jsonl")}
    if mode:
        control["MODE"] = mode
    control.update(con_env or {})
    brazo = {
        "id": "mcp-uruguay",
        "tipo": "stdio",
        "comando": "uvx",
        "args": ["mcp-uruguay==0.18.1"],
        "paneles": ["uruguay"],
        "sonda": {"herramienta": "diagnostico", "argumentos": {}},
        "env": control,
    }
    brazos = [brazo]
    if incluir_sin:
        brazos.insert(0, {"id": "sin", "tipo": "sin", "paneles": ["uruguay"], "env": control})
    archivo = tmp_path / "brazos-falsos.json"
    archivo.write_text(json.dumps({"brazos": brazos}))
    return archivo


def invocaciones(tmp_path) -> list[dict]:
    return [json.loads(s) for s in (tmp_path / "capture.jsonl").read_text().splitlines()]


def brazo_sin(tmp_path, mode=None):
    """Brazo `sin` con las variables de control para tests directos del motor."""
    env = {"CAPTURE": str(tmp_path / "capture.jsonl")}
    if mode:
        env["MODE"] = mode
    return {"id": "sin", "tipo": "sin", "env": env}


def brazo_stdio(tmp_path, mode=None):
    env = {"CAPTURE": str(tmp_path / "capture.jsonl")}
    if mode:
        env["MODE"] = mode
    return {
        "id": "mcp-uruguay",
        "tipo": "stdio",
        "comando": "uvx",
        "args": ["mcp-uruguay==0.18.1"],
        "sonda": {"herramienta": "diagnostico", "argumentos": {}},
        "env": env,
    }


def test_cli_codex_incremental_and_resume(fake_codex, monkeypatch, capsys):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "clave-que-no-debe-filtrarse")
    original = builtins.__import__

    def guarded(name, *args, **kwargs):
        if name == "anthropic":
            raise AssertionError("Codex must not import anthropic")
        return original(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", guarded)
    brazos = brazos_archivo(fake_codex, con_env={"TOKENC": "valor-secreto-del-brazo"})
    args = [
        "--motor",
        "codex",
        "--modelo",
        "test",
        "--brazo",
        "sin",
        "--brazo",
        "mcp-uruguay",
        "--brazos-archivo",
        str(brazos),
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
    path = next(p for p in (fake_codex / "results").glob("*.json") if not p.name.endswith("-manifiesto.json"))
    result = json.loads(path.read_text())
    rows = result["filas"]
    assert len(rows) == 2
    assert all(r["clase"] == "correcta" and r["costo_usd"] == 0 for r in rows)
    assert all(r["motor"] == "codex" and r["modelo"] == "test" for r in rows)
    assert all(r["tokens_entrada"] == 70 and r["tokens_cache_leidos"] == 30 and r["tokens_salida"] == 7 for r in rows)
    # L3: sin servidor configurado, la fila del brazo `sin` NO acepta llamadas de servidor.
    assert rows[0]["brazo"] == "sin" and rows[0]["llamadas"] == [] and rows[0]["errores_herramienta"] == 0
    assert rows[0]["contaminado"] is False and rows[0]["herramientas_builtin_usadas"] == []
    assert rows[1]["brazo"] == "mcp-uruguay" and rows[1]["llamadas"] == ["brazo.dato"]
    assert rows[1]["errores_herramienta"] == 0 and rows[1]["contaminado"] is False
    # R3: identidad efectiva en cada fila, en el resultado y en el manifiesto.
    assert rows[0]["identidad"] == {"tipo": "sin", "paquete": None, "codex_cli": "codex-cli 0.173.0"}
    assert rows[1]["identidad"]["paquete"] == "mcp-uruguay" and rows[1]["identidad"]["version"] == "0.18.1"
    assert result["identidad"]["brazos"]["mcp-uruguay"]["version"] == "0.18.1"
    ruta_mani = Path(result["identidad"]["manifiesto"])
    assert ruta_mani.is_file()
    datos_mani = json.loads(ruta_mani.read_text())
    assert datos_mani["experimento"]["motor"] == "codex" and "sistema_prompt" in datos_mani["hashes"]
    assert datos_mani["versiones"]["mcp-uruguay"]["version"] == "0.18.1"
    assert [json.loads(s) for s in path.with_suffix(".jsonl").read_text().splitlines()] == rows
    # Los preflights son parte de la corrida: sin (trivial, sin codex) y stdio vía codex.
    invocations = invocaciones(fake_codex)
    preflights = [i for i in invocations if i["prompt"].startswith("Preflight de permisos")]
    preguntas = [i for i in invocations if not i["prompt"].startswith("Preflight de permisos")]
    assert len(preflights) == 1 and "brazo.diagnostico" in preflights[0]["prompt"]
    assert len(preguntas) == 2
    for invocation in invocations:
        argv = invocation["args"]
        assert "--ephemeral" in argv and "--ignore-user-config" in argv and "--json" in argv
        assert "read-only" in argv and 'approval_policy="never"' in argv
        assert 'web_search="disabled"' in argv and "features.shell_tool=false" in argv
        assert "features.unified_exec=false" in argv
        if not invocation["prompt"].startswith("Preflight de permisos"):
            assert invocation["prompt"] == comparar.evaluar.cargar("todos", ["ipca-brasil-2024"])[0]["pregunta"]
        assert invocation["system"] == comparar.evaluar.SISTEMA
        assert 'instructions=""' in argv and "--strict-config" in argv
        assert invocation["cwd"] != str(Path.cwd())
        # R1: entorno aislado del proceso de Codex, sin claves del padre ni HOME personal.
        env = invocation["env"]
        assert env["HOME"] != os.environ["HOME"] and env["HOME"].endswith("/home")
        assert env["TMPDIR"].endswith("/tmp") and env["XDG_CACHE_HOME"].endswith("/cache")
        assert "ANTHROPIC_API_KEY" not in env, "la clave del padre no sale del proceso"
        assert "CODEX_HOME" not in env or env["CODEX_HOME"].endswith(".codex")
    mcp_invocations = [i for i in invocations if any("mcp_servers.brazo.command" in a for a in i["args"])]
    assert mcp_invocations
    for invocation in mcp_invocations:
        argv = invocation["args"]
        assert 'mcp_servers.brazo.command="uvx"' in argv
        assert 'mcp_servers.brazo.args=["mcp-uruguay==0.18.1"]' in argv
        assert 'mcp_servers.brazo.default_tools_approval_mode="approve"' in argv
        # R2: el valor del env del brazo está en el environment del proceso y NO en argv.
        assert not any("valor-secreto-del-brazo" in a for a in argv)
        assert any(a.startswith('mcp_servers.brazo.env_vars=["') and "TOKENC" in a for a in argv)
        assert invocation["env"]["TOKENC"] == "valor-secreto-del-brazo"
    sin_invocations = [i for i in invocations if not any("mcp_servers.brazo" in a for a in i["args"])]
    assert sin_invocations and not any("mcp_servers.brazo" in a for i in sin_invocations for a in i["args"])
    assert not any("TOKENC" in a for i in sin_invocations for a in i["args"])
    assert comparar.main(args + ["--reanudar", str(path.with_suffix(".jsonl"))]) == 0
    assert len((fake_codex / "capture.jsonl").read_text().splitlines()) == 4  # reanuda: preflight, 0 preguntas
    assert "otro modelo y otro harness" in capsys.readouterr().err


def test_fake_codex_no_inventa_llamadas_de_servidor_sin_config(fake_codex, tmp_path):
    """Contrato L3 del fixture: sin `mcp_servers.brazo.command`, el codex falso no llama nada."""
    import motor_codex

    text, metrics = asyncio.run(
        motor_codex.ClienteCodex(fake_codex / "events").preguntar(
            "Q", sistema="S", brazo=brazo_sin(fake_codex), modelo="test", esfuerzo="low", timeout=5
        )
    )
    assert metrics["llamadas"] == [] and metrics["errores_herramienta"] == 0
    assert metrics["errores_herramienta_detalle"] == [] and metrics["herramientas_nativas"] == []
    assert "4.83" in text and metrics["motivo_fin"] == "end_turn"


def test_preflight_codex_exige_una_llamada_exitosa_de_verdad(fake_codex):
    """L1 vía codex: solo una llamada exitosa del servidor brazo con la config efectiva acepta el brazo."""
    import motor_codex
    import validez

    pf = asyncio.run(
        validez.preflight_codex(
            motor_codex.ClienteCodex(fake_codex / "events"),
            brazo_stdio(fake_codex),
            sistema="S",
            modelo="test",
            esfuerzo="low",
            timeout=5,
        )
    )
    assert pf["aceptado"] is True and pf["sonda"] == "diagnostico"
    # Con la política de aprobación en never, la sonda choca con el texto real del incidente.
    pf_falla = asyncio.run(
        validez.preflight_codex(
            motor_codex.ClienteCodex(fake_codex / "events2"),
            brazo_stdio(fake_codex, mode="approval"),
            sistema="S",
            modelo="test",
            esfuerzo="low",
            timeout=5,
        )
    )
    assert pf_falla["aceptado"] is False
    assert TEXTO_APROBACION in pf_falla["detalle"]


@pytest.mark.parametrize("mode,reason", [("timeout", "timeout"), ("login", "error_motor"), ("leak", "end_turn")])
def test_failure_timeout_and_leakage(fake_codex, mode, reason):
    import motor_codex

    text, metrics = asyncio.run(
        motor_codex.ClienteCodex(fake_codex / "events").preguntar(
            "Q", sistema="S", brazo=brazo_sin(fake_codex, mode=mode), modelo="test", esfuerzo="low", timeout=0.3
        )
    )
    assert metrics["motivo_fin"] == reason
    assert Path(metrics["eventos_archivo"]).is_file()
    if mode == "timeout":
        assert metrics["segundos"] < 3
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


def test_validity_diagnostics(fake_codex):
    import motor_codex

    _, metrics = asyncio.run(
        motor_codex.ClienteCodex(fake_codex / "events").preguntar(
            "Q", sistema="S", brazo=brazo_sin(fake_codex, mode="builtin"), modelo="test", esfuerzo="low", timeout=2
        )
    )
    assert metrics["herramientas_builtin_usadas"] == ["codex.list_mcp_resources"]

    _, metrics = asyncio.run(
        motor_codex.ClienteCodex(fake_codex / "events2").preguntar(
            "Q",
            sistema="S",
            brazo=brazo_stdio(fake_codex, mode="approval"),
            modelo="test",
            esfuerzo="low",
            timeout=2,
        )
    )
    assert metrics["errores_herramienta"] == 1
    assert metrics["errores_herramienta_detalle"][0]["texto"] == TEXTO_APROBACION
    # El rechazo no frena la respuesta del modelo: la clase de la fila no cambia por el error (L1).
    assert metrics["motivo_fin"] == "end_turn"

    _, metrics = asyncio.run(
        motor_codex.ClienteCodex(fake_codex / "events3").preguntar(
            "Q", sistema="S", brazo=brazo_sin(fake_codex, mode="quota"), modelo="test", esfuerzo="low", timeout=2
        )
    )
    assert metrics["limite_uso"] is True and metrics["motivo_fin"] == "error_motor"
    assert metrics["limite_reinicio"] == "22:16"


def test_cli_baseline_contaminada_no_entra_en_el_denominador(fake_codex, monkeypatch):
    """L2: un intento del brazo `sin` con herramientas nativas se marca y sale de los denominadores."""
    brazos = brazos_archivo(fake_codex, mode="builtin_contaminado", incluir_sin=True)
    args = [
        "--motor",
        "codex",
        "--modelo",
        "test",
        "--brazo",
        "sin",
        "--brazos-archivo",
        str(brazos),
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
    path = next(p for p in (fake_codex / "results").glob("*.json") if not p.name.endswith("-manifiesto.json"))
    corpus = json.loads(path.read_text())
    (fila,) = corpus["filas"]
    assert fila["contaminado"] is True and fila["clase"] == "correcta"
    assert fila["herramientas_builtin_usadas"] == ["codex.list_mcp_resources"]
    salida = comparar.resumen(corpus["filas"], corpus["estados"], motor="codex", modelo="test")
    assert "contaminadas=1" in salida
    # La fila correcta queda fuera del denominador: el acierto del baseline contaminado no se publica.
    assert "| sin | 0 | 0/0 | 0 | **0** |" in salida


def test_cli_rechazo_por_permisos_se_reporta_sin_cambiar_la_clase(fake_codex, monkeypatch):
    """L1/L2: sin sonda ejecutable por permisos, el brazo se rechaza y la corrida sigue."""
    brazos = brazos_archivo(fake_codex, mode="approval", incluir_sin=False)
    args = [
        "--motor",
        "codex",
        "--modelo",
        "test",
        "--brazo",
        "mcp-uruguay",
        "--brazos-archivo",
        str(brazos),
        "--id",
        "ipca-brasil-2024",
        "--conjunto",
        "todos",
        "--tope-usd",
        "0",
        "--salida",
        str(fake_codex / "results"),
    ]
    assert comparar.main(args) == 0  # la comparación sigue: el brazo rechazado es el resultado
    path = next(p for p in (fake_codex / "results").glob("*.json") if not p.name.endswith("-manifiesto.json"))
    corpus = json.loads(path.read_text())
    assert corpus["filas"] == []
    estados = {k: v for k, v in corpus["estados"].items() if v}
    (estado,) = estados.values()
    assert estado["conectado"] is False and "preflight" in estado["motivo"]
    assert TEXTO_APROBACION in estado["motivo"]


def test_cli_tool_error_se_cuenta_sin_perder_la_clase(fake_codex, monkeypatch):
    """Con `isError` en el resultado de una llamada del modelo, la fila clásica sigue midiendo la clase."""
    brazos = brazos_archivo(fake_codex, mode="tool_error", incluir_sin=False)
    args = [
        "--motor",
        "codex",
        "--modelo",
        "test",
        "--brazo",
        "mcp-uruguay",
        "--brazos-archivo",
        str(brazos),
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
    path = next(p for p in (fake_codex / "results").glob("*.json") if not p.name.endswith("-manifiesto.json"))
    (fila,) = json.loads(path.read_text())["filas"]
    assert (fila["clase"], fila["llamadas"], fila["errores_herramienta"]) == ("correcta", ["brazo.dato"], 1)
    assert fila["diagnostico_herramientas"] is None  # un error de datos no es un rechazo de permisos
