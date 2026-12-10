"""El plugin de Claude Code: lo que declara `.claude-plugin/` coincide con el paquete y con el README.

`claude plugin validate` revisa la forma del manifiesto. Esto revisa lo que no puede ver: que la versión sea la
del paquete y que los módulos y las preguntas que ofrece existan.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from mcp_uruguay import superficie as sup

RAIZ = Path(__file__).resolve().parents[1]
#: Una pregunta numerada, «así», seguida de la llamada que la responde.
_PREGUNTA = re.compile(r"^\d\. \*\*(«[^»]+»)\*\*[^`]*`([^`]+)`", re.MULTILINE)


def _leer(relativa: str) -> str:
    return (RAIZ / relativa).read_text(encoding="utf-8")


def _plugin() -> dict:
    return json.loads(_leer(".claude-plugin/plugin.json"))


def test_la_version_del_plugin_es_la_del_paquete():
    """Con `version` fija, Claude Code no actualiza el plugin hasta que cambia: si queda vieja, nadie lo recibe."""
    version = re.search(r'^version = "([^"]+)"', _leer("pyproject.toml"), re.MULTILINE).group(1)
    assert _plugin()["version"] == version


def test_el_plugin_levanta_el_paquete_publicado_y_le_pasa_los_modulos():
    servidor = _plugin()["mcpServers"]["uruguay"]
    assert [servidor["command"], *servidor["args"]] == ["uvx", "mcp-uruguay"]
    assert servidor["env"] == {"MCP_URUGUAY_MODULOS": "${user_config.modulos}"}


def test_la_opcion_de_modulos_es_opcional_y_vacia_carga_todos():
    opcion = _plugin()["userConfig"]["modulos"]
    assert opcion["required"] is False
    assert sup.superficie_del_entorno({"MCP_URUGUAY_MODULOS": opcion["default"]}) == ("completa", None)


def test_la_opcion_de_modulos_nombra_los_que_existen():
    descripcion = _plugin()["userConfig"]["modulos"]["description"]
    listados = re.search(r"Módulos: ([^.]+)\.", descripcion).group(1)
    assert tuple(listados.split(", ")) == sup.MODULOS

    ejemplo = re.search(r"por ejemplo: ([a-z,]+)\.", descripcion).group(1)
    assert sup.superficie_del_entorno({"MCP_URUGUAY_MODULOS": ejemplo})[1] == set(ejemplo.split(","))


def test_el_plugin_no_viaja_en_el_paquete_mcpb():
    """Claude Desktop no lo lee: dentro del paquete sería peso sin consumidor."""
    ignorados = _leer(".mcpbignore").splitlines()
    assert {".claude-plugin/", "commands/"} <= set(ignorados)


def test_empezar_ofrece_las_tres_preguntas_del_readme():
    """El README es la fuente: si una pregunta o su llamada cambia ahí, el comando no puede quedar con la vieja."""
    seccion = _leer("README.md").split("## Tres preguntas para empezar\n", 1)[1].split("\n## ", 1)[0]
    preguntas = _PREGUNTA.findall(seccion)
    assert len(preguntas) == 3
    assert _PREGUNTA.findall(_leer("commands/empezar.md")) == preguntas


def test_el_marketplace_ofrece_este_plugin_sin_repetir_la_version():
    """La versión de `plugin.json` manda sobre la de la entrada: repetirla solo agrega un lugar donde queda vieja."""
    marketplace = json.loads(_leer(".claude-plugin/marketplace.json"))
    (entrada,) = marketplace["plugins"]
    assert entrada["name"] == _plugin()["name"]
    assert entrada["source"] == "./"
    assert "version" not in entrada
