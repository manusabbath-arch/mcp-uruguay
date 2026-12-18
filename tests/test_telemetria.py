"""Telemetría del remoto público: agregados diarios, sin IP, argumentos ni identificador de persona.

Ver `docs/privacidad-servidor-remoto.md`: lo que se cuenta acá es exactamente lo que promete esa página.
"""

from __future__ import annotations

import json
import urllib.error
from datetime import date

import pytest

pytest.importorskip("starlette")

from mcp import Client  # noqa: E402
from starlette.testclient import TestClient  # noqa: E402

from mcp_uruguay import herramientas as h  # noqa: E402
from mcp_uruguay import telemetria as t  # noqa: E402
from mcp_uruguay.remoto import construir_app  # noqa: E402
from mcp_uruguay.servidor import servidor, servidor_piloto  # noqa: E402


def _rpc(cliente, metodo, params=None):
    return cliente.post(
        "/mcp",
        json={"jsonrpc": "2.0", "id": 1, "method": metodo, "params": params or {}},
        headers={"Accept": "application/json, text/event-stream"},
    )


def _caida(codigo: int) -> OSError:
    """Un error de red como los arma `uydatos.red`: un `OSError` con el `HTTPError` de causa."""
    causa = urllib.error.HTTPError("https://fuente.example/x.csv", codigo, "Service Unavailable", None, None)
    error = OSError(f"https://fuente.example/x.csv: el servidor respondió {codigo} Service Unavailable")
    error.__cause__ = causa
    return error


@pytest.mark.parametrize(
    ("agente", "familia"),
    [
        ("Claude-User (claude-code/2.1; +https://support.anthropic.com/)", "claude"),
        ("Anthropic/ClaudeAI", "claude"),
        ("openai-mcp/1.0.0", "chatgpt"),
        ("Mozilla/5.0 ChatGPT-User/1.0", "chatgpt"),
        ("Mistral-LeChat/1.0", "mistral"),
        ("python-httpx/0.28.1", "otro"),
        ("", "sin_dato"),
        (None, "sin_dato"),
    ],
)
def test_el_cliente_se_reduce_a_una_familia(agente, familia):
    assert t.familia_cliente(agente) == familia


def test_registrar_acumula_por_dia_herramienta_y_resultado(tmp_path):
    tel = t.Telemetria(tmp_path)
    dia = date(2026, 12, 18)
    tel.registrar("cotizacion", "ok", "claude", dia=dia)
    tel.registrar("cotizacion", "ok", "claude", dia=dia)
    tel.registrar("cotizacion", "fuente", "chatgpt", dia=dia)
    tel.registrar("feriados", "rechazo", "claude", dia=dia)

    datos = json.loads((tmp_path / "2026-12-18.json").read_text(encoding="utf-8"))
    assert datos == {
        "dia": "2026-12-18",
        "herramientas": {
            "cotizacion": {"ok": 2, "fuente": 1},
            "feriados": {"rechazo": 1},
        },
        "clientes": {"claude": 3, "chatgpt": 1},
    }


def test_un_resultado_desconocido_se_rechaza(tmp_path):
    with pytest.raises(ValueError, match="resultado"):
        t.Telemetria(tmp_path).registrar("cotizacion", "raro", "claude", dia=date(2026, 12, 18))


def test_resumen_suma_los_dias_de_la_semana_iso(tmp_path):
    tel = t.Telemetria(tmp_path)
    tel.registrar("cotizacion", "ok", "claude", dia=date(2026, 12, 14))  # lunes de la W51
    tel.registrar("cotizacion", "interno", "claude", dia=date(2026, 12, 20))  # domingo de la W51
    tel.registrar("cotizacion", "ok", "chatgpt", dia=date(2026, 12, 21))  # lunes de la W52, fuera

    resumen = tel.resumen("2026-W51")
    assert resumen["desde"] == "2026-12-14" and resumen["hasta"] == "2026-12-20"
    assert resumen["dias_con_uso"] == 2
    assert resumen["pedidos"] == 2
    assert resumen["herramientas"] == {"cotizacion": {"ok": 1, "interno": 1}}
    assert resumen["clientes"] == {"claude": 2}


def test_resumen_de_una_semana_mal_escrita_se_rechaza(tmp_path):
    with pytest.raises(ValueError, match="AAAA-Www"):
        t.Telemetria(tmp_path).resumen("51")


def test_sin_la_variable_va_junto_a_la_cache_y_no_adentro(monkeypatch, cache_temporal):
    """`diagnostico` lista en público todo lo que hay en la caché: la telemetría no puede estar ahí."""
    monkeypatch.delenv("MCP_URUGUAY_TELEMETRIA_DIR", raising=False)
    d = t.directorio()
    assert d == cache_temporal.parent / "mcp-uruguay-telemetria"


def test_la_variable_elige_el_directorio(monkeypatch, tmp_path):
    monkeypatch.setenv("MCP_URUGUAY_TELEMETRIA_DIR", str(tmp_path / "tel"))
    assert t.directorio() == tmp_path / "tel"


def _archivos(d) -> list:
    return sorted(d.glob("*.json")) if d.exists() else []


def test_el_piloto_http_cuenta_cada_resultado_sin_guardar_argumentos(monkeypatch, tmp_path):
    destino = tmp_path / "tel"
    monkeypatch.setenv("MCP_URUGUAY_TELEMETRIA_DIR", str(destino))

    with TestClient(construir_app(servidor_piloto), base_url="http://127.0.0.1:8420") as cliente:

        def llamar(nombre: str, argumentos: dict) -> dict:
            r = cliente.post(
                "/mcp",
                json={
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "tools/call",
                    "params": {"name": nombre, "arguments": argumentos},
                },
                headers={"Accept": "application/json, text/event-stream", "User-Agent": "openai-mcp/1.0.0"},
            )
            return r.json()["result"]

        # Un cálculo local que responde bien: no sale a la red.
        assert not llamar("semana", {"fecha": "2001-02-03"})["isError"]

        def romper_con(excepcion: Exception) -> None:
            def rota(*args, **kwargs):
                raise excepcion

            monkeypatch.setattr(h, "buscar_datasets_catalogo", rota)

        romper_con(ValueError("no hay datasets con esa consulta"))
        assert llamar("buscar_datasets_catalogo", {"consulta": "Salto secreto"})["isError"]
        romper_con(_caida(503))
        assert llamar("buscar_datasets_catalogo", {"consulta": "Salto secreto"})["isError"]
        romper_con(RuntimeError("bug del servidor"))
        assert llamar("buscar_datasets_catalogo", {"consulta": "Salto secreto"})["isError"]
        # Un pedido que no es una llamada a una herramienta no cuenta.
        _rpc(cliente, "tools/list")

    [archivo] = _archivos(destino)
    texto = archivo.read_text(encoding="utf-8")
    datos = json.loads(texto)
    assert datos["herramientas"] == {
        "semana": {"ok": 1},
        "buscar_datasets_catalogo": {"rechazo": 1, "fuente": 1, "interno": 1},
    }
    assert datos["clientes"] == {"chatgpt": 4}
    for privado in ("Salto", "secreto", "2001-02-03", "openai-mcp", "127.0.0.1", "testclient"):
        assert privado not in texto


def test_si_no_se_puede_escribir_la_herramienta_responde_igual(monkeypatch, tmp_path):
    bloqueo = tmp_path / "no-es-directorio"
    bloqueo.write_text("x", encoding="utf-8")
    monkeypatch.setenv("MCP_URUGUAY_TELEMETRIA_DIR", str(bloqueo))
    with TestClient(construir_app(servidor_piloto), base_url="http://127.0.0.1:8420") as cliente:
        r = _rpc(cliente, "tools/call", {"name": "semana", "arguments": {"fecha": "2026-12-18"}})
    assert r.status_code == 200
    assert not r.json()["result"]["isError"]


def test_apagada_por_variable_no_escribe(monkeypatch, tmp_path):
    destino = tmp_path / "tel"
    monkeypatch.setenv("MCP_URUGUAY_TELEMETRIA_DIR", str(destino))
    monkeypatch.setenv("MCP_URUGUAY_TELEMETRIA", "0")
    with TestClient(construir_app(servidor_piloto), base_url="http://127.0.0.1:8420") as cliente:
        _rpc(cliente, "tools/call", {"name": "semana", "arguments": {"fecha": "2026-12-18"}})
    assert _archivos(destino) == []


@pytest.mark.anyio
async def test_por_stdio_no_se_cuenta_nada(monkeypatch, tmp_path):
    """La instalación local no es el servidor público: no escribe telemetría."""
    destino = tmp_path / "tel"
    monkeypatch.setenv("MCP_URUGUAY_TELEMETRIA_DIR", str(destino))
    async with Client(servidor) as c:
        await c.call_tool("semana", {"fecha": "2026-12-18"})
    assert _archivos(destino) == []


def test_la_linea_de_comandos_imprime_el_resumen(monkeypatch, tmp_path, capsys):
    monkeypatch.setenv("MCP_URUGUAY_TELEMETRIA_DIR", str(tmp_path))
    t.Telemetria(tmp_path).registrar("cotizacion", "ok", "claude", dia=date(2026, 12, 16))
    assert t.main(["2026-W51"]) == 0
    salida = json.loads(capsys.readouterr().out)
    assert salida["pedidos"] == 1 and salida["semana"] == "2026-W51"


def test_un_cliente_2026_se_identifica_por_client_info_y_no_por_user_agent(monkeypatch, tmp_path):
    """Desde la spec 2026-07-28 cada pedido trae `_meta["io.modelcontextprotocol/clientInfo"]`.

    Es la identidad que declara el cliente MCP; el User-Agent es de la biblioteca HTTP que usa y queda
    como respaldo para los clientes de la era anterior.
    """
    destino = tmp_path / "tel"
    monkeypatch.setenv("MCP_URUGUAY_TELEMETRIA_DIR", str(destino))
    meta = {
        "io.modelcontextprotocol/protocolVersion": "2026-07-28",
        "io.modelcontextprotocol/clientCapabilities": {},
        "io.modelcontextprotocol/clientInfo": {"name": "claude-ai", "version": "1.0"},
    }
    with TestClient(construir_app(servidor_piloto), base_url="http://127.0.0.1:8420") as cliente:
        r = cliente.post(
            "/mcp",
            json={
                "jsonrpc": "2.0",
                "id": 1,
                "method": "tools/call",
                "params": {"name": "semana", "arguments": {"fecha": "2026-12-18"}, "_meta": meta},
            },
            headers={
                "Accept": "application/json, text/event-stream",
                "MCP-Protocol-Version": "2026-07-28",
                "Mcp-Method": "tools/call",
                "Mcp-Name": "semana",
                "User-Agent": "python-httpx/0.28.1",
            },
        )
    assert r.status_code == 200 and not r.json()["result"]["isError"]
    [archivo] = _archivos(destino)
    assert json.loads(archivo.read_text(encoding="utf-8"))["clientes"] == {"claude": 1}
