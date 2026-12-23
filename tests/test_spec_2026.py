"""El remoto contra la spec MCP 2026-07-28: lo que se verificó el 2026-12-18 queda fijado acá.

Ver `docs/2026-12-18-remoto-spec-2026-07-28.md`. Casi todo lo resuelve el SDK; estos tests avisan si una
actualización del SDK o un cambio en `remoto.py` lo rompe.
"""

from __future__ import annotations

import pytest

pytest.importorskip("starlette")

from starlette.testclient import TestClient  # noqa: E402

from mcp_uruguay.remoto import construir_app  # noqa: E402
from mcp_uruguay.servidor import servidor_piloto  # noqa: E402

V = "2026-07-28"
META = {"io.modelcontextprotocol/protocolVersion": V, "io.modelcontextprotocol/clientCapabilities": {}}


@pytest.fixture
def cliente(monkeypatch):
    monkeypatch.setenv("MCP_URUGUAY_RATE_LIMIT_RAFAGA", "100")
    monkeypatch.setenv("MCP_URUGUAY_TELEMETRIA", "0")
    with TestClient(construir_app(servidor_piloto), base_url="http://127.0.0.1:8420") as c:
        yield c


def _pedir(cliente, metodo, params=None, *, version=V, mcp_method=True, nombre=None):
    encabezados = {"Accept": "application/json, text/event-stream"}
    if version:
        encabezados["MCP-Protocol-Version"] = version
    if mcp_method:
        encabezados["Mcp-Method"] = metodo
    if nombre:
        encabezados["Mcp-Name"] = nombre
    cuerpo = {"jsonrpc": "2.0", "id": 1, "method": metodo, "params": {"_meta": META} if params is None else params}
    return cliente.post("/mcp", json=cuerpo, headers=encabezados)


def test_server_discover_trae_los_campos_obligatorios(cliente):
    r = _pedir(cliente, "server/discover")
    assert r.status_code == 200
    resultado = r.json()["result"]
    assert resultado["resultType"] == "complete"
    assert V in resultado["supportedVersions"]
    assert "ttlMs" in resultado and "cacheScope" in resultado
    assert resultado["_meta"]["io.modelcontextprotocol/serverInfo"]["name"] == "mcp-uruguay"
    assert "mcp-session-id" not in r.headers


def test_una_llamada_2026_responde_con_result_type(cliente):
    params = {"name": "semana", "arguments": {"fecha": "2026-12-18"}, "_meta": META}
    r = _pedir(cliente, "tools/call", params, nombre="semana")
    assert r.status_code == 200
    assert r.json()["result"]["resultType"] == "complete"
    assert not r.json()["result"]["isError"]
    assert "mcp-session-id" not in r.headers


@pytest.mark.parametrize(
    ("metodo", "params", "nombre"),
    [
        ("tools/list", None, None),  # sin Mcp-Method
        ("tools/call", {"name": "semana", "arguments": {"fecha": "2026-12-18"}, "_meta": META}, "otra"),
    ],
)
def test_encabezados_que_no_coinciden_dan_400_con_32020(cliente, metodo, params, nombre):
    r = _pedir(cliente, metodo, params, mcp_method=nombre is not None, nombre=nombre)
    assert r.status_code == 400
    assert r.json()["error"]["code"] == -32020


def test_una_version_no_soportada_da_400_con_32022_y_las_soportadas(cliente):
    meta = {**META, "io.modelcontextprotocol/protocolVersion": "2099-01-01"}
    r = _pedir(cliente, "tools/list", {"_meta": meta}, version="2099-01-01")
    assert r.status_code == 400
    error = r.json()["error"]
    assert error["code"] == -32022 and V in error["data"]["supported"]


def test_un_metodo_inexistente_da_404(cliente):
    r = _pedir(cliente, "metodo/inexistente")
    assert r.status_code == 404 and r.json()["error"]["code"] == -32601


def test_los_clientes_de_la_era_anterior_siguen_conectando_sin_sesion(cliente):
    params = {"protocolVersion": "2025-11-25", "capabilities": {}, "clientInfo": {"name": "x", "version": "0"}}
    r = _pedir(cliente, "initialize", params, version=None, mcp_method=False)
    assert r.status_code == 200 and "capabilities" in r.json()["result"]
    assert "mcp-session-id" not in r.headers


def test_get_da_405(cliente):
    assert cliente.get("/mcp").status_code == 405
