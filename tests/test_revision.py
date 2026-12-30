"""La revisión que identifica el commit exacto desplegado (string o None).

El hueco que motiva esto: una instancia pública anunciaba 25 tools con una versión que no permite
saber qué artefacto es. `REVISION` lo cierra: el sha horneado en el build, o `None` cuando no se
puede determinar (dev sin hornear ni instalación git/editable).
"""

from __future__ import annotations

import json
import sys
import types

import mcp_uruguay


def test_revision_es_str_o_none():
    assert isinstance(mcp_uruguay.REVISION, (str, type(None)))


def test_el_archivo_horneado_manda_sobre_el_direct_url(monkeypatch):
    """(a) `_revision.py` tiene prioridad sobre `direct_url.json`."""
    horneada = types.ModuleType("mcp_uruguay._revision")
    horneada.REVISION = "a" * 40
    monkeypatch.setitem(sys.modules, "mcp_uruguay._revision", horneada)
    monkeypatch.setattr(mcp_uruguay, "_revision_desde_direct_url", lambda: "otro-sha")
    assert mcp_uruguay._resolver_revision() == "a" * 40


def test_el_direct_url_aporta_el_commit_id_cuando_no_hay_archivo(monkeypatch):
    """(b) sin `_revision.py`, una instalación git/editable aporta `vcs_info.commit_id`."""

    class Dist:
        def read_text(self, nombre):
            assert nombre == "direct_url.json"
            return json.dumps({"url": "file:///ruta", "vcs_info": {"commit_id": "b" * 40}})

    monkeypatch.setitem(sys.modules, "mcp_uruguay._revision", None)
    monkeypatch.setattr(mcp_uruguay, "distribution", lambda nombre: Dist())
    assert mcp_uruguay._resolver_revision() == "b" * 40


def test_sin_archivo_ni_direct_url_la_revision_es_none(monkeypatch):
    """(c) sin `_revision.py` y sin `direct_url.json` (wheel de PyPI sin hornear), es None."""

    def sin_direct_url(nombre):
        raise FileNotFoundError  # instalación desde un wheel común, sin direct_url.json

    monkeypatch.setitem(sys.modules, "mcp_uruguay._revision", None)
    monkeypatch.setattr(mcp_uruguay, "distribution", sin_direct_url)
    assert mcp_uruguay._resolver_revision() is None


def test_no_expone_texto_arbitrario_de_los_metadatos(monkeypatch):
    monkeypatch.setitem(sys.modules, "mcp_uruguay._revision", None)
    dist = types.SimpleNamespace(read_text=lambda _: '{"vcs_info":{"commit_id":"ruta/privada"}}')
    monkeypatch.setattr(mcp_uruguay, "distribution", lambda _: dist)
    assert mcp_uruguay._resolver_revision() is None
