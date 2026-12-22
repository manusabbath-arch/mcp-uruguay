"""The static staging checker must remain fail-closed under Python optimization."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

CHECKER = Path(__file__).parents[1] / "deploy/staging/check_config.py"


def _model():
    common = {
        "pull_policy": "never",
        "user": "10001:10001",
        "read_only": True,
        "cap_drop": ["ALL"],
        "security_opt": ["no-new-privileges:true"],
        "mem_limit": 128 * 1024**2,
        "cpus": 0.5,
        "pids_limit": 64,
        "logging": {"options": {"max-size": "5m"}},
    }
    app = {
        **common,
        "network_mode": "service:proxy",
        "environment": {
            "MCP_URUGUAY_HTTP_HOST": "127.0.0.1",
            "MCP_URUGUAY_HTTP_PAQUETE": "general",
            "MCP_URUGUAY_CACHE": "/var/cache/mcp-uruguay",
        },
        "volumes": [{"target": "/var/cache/mcp-uruguay", "type": "volume"}],
    }
    return {"services": {"app": app, "proxy": common}, "networks": {"offline": {"internal": True}}}


def _check(model, optimized):
    # Exercise the script as a process, without needing a Docker daemon or installed Compose.
    stub = (
        "import runpy, subprocess, sys; "
        "model=sys.argv[2]; subprocess.check_output=lambda *a, **kw: model; "
        "runpy.run_path(sys.argv[1], run_name='__main__')"
    )
    options = ["-O"] if optimized else []
    return subprocess.run(
        [sys.executable, *options, "-c", stub, str(CHECKER), json.dumps(model)],
        capture_output=True,
        text=True,
        check=False,
        timeout=10,
    )


@pytest.mark.parametrize("optimized", [False, True])
def test_accepts_valid_model(optimized):
    result = _check(_model(), optimized)
    assert result.returncode == 0
    assert "Staging static checks passed" in result.stdout


@pytest.mark.parametrize("optimized", [False, True])
def test_rejects_published_port(optimized):
    model = _model()
    model["services"]["app"]["ports"] = [{"target": 8420}]
    result = _check(model, optimized)
    assert result.returncode != 0
    assert "Staging static checks passed" not in result.stdout
