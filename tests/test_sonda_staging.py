"""Contract tests for the local general-profile probe."""

from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from types import SimpleNamespace

import anyio
import pytest

GENERAL = {
    "calidad_agua",
    "rios_del_pais",
    "nivel_rio",
    "nivel_rio_comparado",
    "nivel_rio_ina",
    "estaciones_cercanas",
    "clima",
    "observaciones_inumet",
    "avisos_inumet",
    "balance_hidrico",
    "precio_hacienda",
    "precio_tierra",
    "remision_leche",
    "buscar_datasets_catalogo",
    "recursos_catalogo",
    "validar_documento",
    "feriados",
    "semana",
    "cotizacion",
    "cotizacion_mensual",
    "pesos_constantes",
    "ajuste_alquiler",
}


def _probe(monkeypatch, names, coverage=288):
    spec = spec_from_file_location("staging_probe", Path(__file__).parents[1] / "deploy/staging/sonda.py")
    mod = module_from_spec(spec)
    spec.loader.exec_module(mod)
    calls = []

    class FakeClient:
        def __init__(self, url):
            assert url == "http://127.0.0.1:8080/mcp"

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            pass

        async def list_tools(self):
            return SimpleNamespace(tools=[SimpleNamespace(name=n) for n in names])

        async def call_tool(self, name, args):
            calls.append((name, args))
            return SimpleNamespace(is_error=False, structured_content={"cobertura": {"con_H": coverage}})

    monkeypatch.setattr(mod, "Client", FakeClient)
    return mod, calls


def test_catalogo_general_y_no_consulta_sin_fixture(monkeypatch):
    probe, calls = _probe(monkeypatch, GENERAL)
    assert anyio.run(probe.medir, False)["herramientas"] == 22
    assert calls == []
    probe, _ = _probe(monkeypatch, GENERAL - {"semana"})
    with pytest.raises(RuntimeError, match="catálogo general"):
        anyio.run(probe.medir, False)


def test_fixture_historico_y_cobertura(monkeypatch):
    probe, calls = _probe(monkeypatch, GENERAL)
    assert anyio.run(probe.medir, True)["con_H"] == 288
    assert calls == [("nivel_rio", {"estacion": "Salto", "desde": "2026-09-01", "hasta": "2026-09-03"})]
    probe, _ = _probe(monkeypatch, GENERAL, coverage=287)
    with pytest.raises(RuntimeError, match="cobertura"):
        anyio.run(probe.medir, True)
