"""El manifiesto de la extensión de Claude Desktop (MCPB) dice lo mismo que el servidor."""

from __future__ import annotations

import json
import os

from mcp_uruguay import manifiesto


def test_el_manifiesto_esta_al_dia():
    """Si falla, quedó viejo: correr `python -m mcp_uruguay.manifiesto`."""
    assert manifiesto.RUTA.exists(), "falta manifest.json: correr `python -m mcp_uruguay.manifiesto`"
    assert manifiesto.RUTA.read_text(encoding="utf-8") == manifiesto.texto()


def test_regenerar_el_manifiesto_no_toca_el_archivo(tmp_path, monkeypatch):
    """Igual que el documento: dos corridas seguidas dejan el archivo quieto, sin temporales."""
    ruta = tmp_path / "manifest.json"
    monkeypatch.setattr(manifiesto, "RUTA", ruta)
    manifiesto.main()
    viejo = 1_600_000_000_000_000_000
    os.utime(ruta, ns=(viejo, viejo))
    manifiesto.main()
    assert ruta.stat().st_mtime_ns == viejo
    assert ruta.read_text(encoding="utf-8") == manifiesto.texto()
    assert sorted(p.name for p in tmp_path.iterdir()) == ["manifest.json"]


def test_la_version_es_la_de_pyproject_y_server_json():
    m = json.loads(manifiesto.RUTA.read_text(encoding="utf-8"))
    server = json.loads((manifiesto.RAIZ / "server.json").read_text(encoding="utf-8"))
    assert m["version"] == manifiesto._version() == server["version"]


def test_la_descripcion_del_registro_cabe_en_cien_caracteres():
    """El registro MCP rechaza con HTTP 422 una descripción de más de 100: la 0.23.0 no publicó por eso."""
    server = json.loads((manifiesto.RAIZ / "server.json").read_text(encoding="utf-8"))
    descripcion = server["description"]
    assert len(descripcion) <= 100, f"{len(descripcion)} caracteres: {descripcion!r}"
    assert descripcion.strip() == descripcion, "sin espacios en los bordes"


def test_corre_con_uv_y_el_punto_de_entrada_existe():
    """El tipo `uv` es el que no le pide Python instalado a quien usa Claude Desktop."""
    m = manifiesto.manifiesto()
    assert m["server"]["type"] == "uv"
    assert (manifiesto.RAIZ / m["server"]["entry_point"]).is_file()


def test_el_servidor_remoto_del_registro_es_streamable_http_por_https():
    """`remotes` es lo que el registro anuncia como URL para usar sin instalar: tiene que ser el `/mcp` del modo
    `--remoto` detrás de TLS. La URL `.invalid` es el marcador hasta tener dominio; publicar.yml la rechaza."""
    from urllib.parse import urlsplit

    server = json.loads((manifiesto.RAIZ / "server.json").read_text(encoding="utf-8"))
    for remoto in server.get("remotes", []):
        assert remoto["type"] == "streamable-http", remoto
        url = urlsplit(remoto["url"])
        assert url.scheme == "https", remoto["url"]
        assert url.path == "/mcp", remoto["url"]
        assert not url.query and not url.fragment, remoto["url"]
