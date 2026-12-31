"""Contrato de privacidad publicado y alcance del registro HTTP propio, sin proxy."""

import logging
from pathlib import Path

import pytest


def test_la_politica_distingue_los_canales_y_no_promete_borrado_del_proxy():
    docs = Path(__file__).resolve().parents[1] / "docs"
    texto = (docs / "privacidad-servidor-remoto.md").read_text(encoding="utf-8")
    for canal in ("POST /mcp", "GET /v1/", "URL", "nginx", "catalogodatos.gub.uy"):
        assert canal in texto
    assert "se borra a los 14 días" not in texto
    assert "seguridad-remota.md" in texto
    assert (docs / "seguridad-remota.md").is_file()


def test_ninguna_herramienta_que_lee_datos_del_bcu_queda_en_el_perfil_remoto():
    """Hasta que el BCU autorice el uso en una versión alojada (#134), sus datos son solo de la
    instalación local. Si se suma una herramienta que lee BCU, va en `LEEN_BCU` y este test exige
    que no esté en `_HERRAMIENTAS_PILOTO`."""
    from mcp_uruguay.servidor import _HERRAMIENTAS_PILOTO
    from mcp_uruguay.superficie import LEEN_BCU

    assert {"cotizacion", "cotizacion_mensual", "pesos_constantes", "variacion_real"} <= LEEN_BCU
    assert not (_HERRAMIENTAS_PILOTO & LEEN_BCU)


def test_registro_de_duracion_no_copia_la_consulta_get(caplog, monkeypatch, tmp_path):
    pytest.importorskip("starlette")
    from starlette.testclient import TestClient

    from mcp_uruguay.remoto import construir_app
    from mcp_uruguay.servidor import servidor_piloto

    monkeypatch.setenv("MCP_URUGUAY_TELEMETRIA_DIR", str(tmp_path))
    marca = "MARCA_SINTETICA"
    with caplog.at_level(logging.INFO, logger="uvicorn.error"):
        with TestClient(construir_app(servidor_piloto), base_url="http://127.0.0.1:8420") as cliente:
            respuesta = cliente.get("/v1/clima", params={"campo_desconocido": marca})
    assert respuesta.status_code == 400
    assert marca not in respuesta.text
    # El cliente HTTP puede registrar la URL completa; no confundirlo con el servidor.
    mensajes = [r.getMessage() for r in caplog.records if r.name == "uvicorn.error"]
    assert any("MCP HTTP estado=400" in m for m in mensajes)
    assert all(marca not in m and "campo_desconocido" not in m for m in mensajes)
