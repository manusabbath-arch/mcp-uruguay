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
    "precio_tierra",
    "remision_leche",
    "stock_ganadero",
    "poder_compra_leche",
    "precio_industria_lactea",
    "buscar_datasets_catalogo",
    "recursos_catalogo",
    "validar_documento",
    "feriados",
    "semana",
    "cotizacion",
    "cotizacion_mensual",
    "pesos_constantes",
    "ajuste_alquiler",
    "que_puedo_consultar",
    "vencimientos_dgi",
    "tasas_dgi",
    "variacion_real",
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
    assert anyio.run(probe.medir, False)["herramientas"] == 28
    assert calls == []
    probe, _ = _probe(monkeypatch, GENERAL - {"semana"})
    with pytest.raises(RuntimeError, match="catálogo general"):
        anyio.run(probe.medir, False)


def test_catalogo_sonda_coincide_con_servidor_general(monkeypatch):
    from mcp_uruguay.servidor import servidor_piloto

    nombres = [t.name for t in anyio.run(servidor_piloto.list_tools)]
    assert len(nombres) == 28 and set(nombres) == GENERAL
    probe, _ = _probe(monkeypatch, nombres)
    assert anyio.run(probe.medir, False)["herramientas"] == 28


def test_fixture_historico_y_cobertura(monkeypatch):
    probe, calls = _probe(monkeypatch, GENERAL)
    assert anyio.run(probe.medir, True)["con_H"] == 288
    assert calls == [("nivel_rio", {"estacion": "Salto", "desde": "2026-09-01", "hasta": "2026-09-03"})]
    probe, _ = _probe(monkeypatch, GENERAL, coverage=287)
    with pytest.raises(RuntimeError, match="cobertura"):
        anyio.run(probe.medir, True)


def test_catalogo_rechaza_herramienta_duplicada(monkeypatch):
    probe, _ = _probe(monkeypatch, sorted(GENERAL) + ["semana"])
    with pytest.raises(RuntimeError, match="catálogo general"):
        anyio.run(probe.medir, False)


@pytest.mark.parametrize(
    ("names", "coverage", "argv", "code"),
    [
        (GENERAL - {"semana"}, 288, [], "catalog_mismatch"),
        (GENERAL, 287, ["--fixture"], "fixture_coverage_mismatch"),
    ],
)
def test_cli_distingue_fallos_con_codigo_estable(monkeypatch, capsys, names, coverage, argv, code):
    import json
    import sys

    probe, _ = _probe(monkeypatch, names, coverage=coverage)
    monkeypatch.setattr(sys, "argv", ["sonda.py", *argv])
    assert probe.main() == 1
    assert json.loads(capsys.readouterr().out) == {"estado": "error", "tipo": "RuntimeError", "codigo": code}


def test_cli_no_publica_detalles_de_fallo_inesperado(monkeypatch, capsys):
    import json
    import sys

    probe, _ = _probe(monkeypatch, GENERAL)

    async def falla(_):
        raise OSError("ruta privada que no debe aparecer")

    monkeypatch.setattr(probe, "medir", falla)
    monkeypatch.setattr(sys, "argv", ["sonda.py"])
    assert probe.main() == 1
    assert json.loads(capsys.readouterr().out) == {"estado": "error", "tipo": "OSError"}
