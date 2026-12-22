"""Exercise the offline staging seed against a temporary, isolated cache."""

from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

import pytest
from uydatos import salto_grande

from mcp_uruguay import herramientas as h

ROOT = Path(__file__).parents[1]


def test_siembra_cobertura_y_no_sobrescribe(cache_temporal, monkeypatch):
    spec = spec_from_file_location("staging_seed", ROOT / "deploy/staging/sembrar_fixture.py")
    mod = module_from_spec(spec)
    spec.loader.exec_module(mod)
    original = salto_grande.descargar_datos
    result = mod.sembrar(ROOT / "tests/fixtures/salto_grande_estaciones_recorte.xml")
    assert result["con_H"] == 288
    assert salto_grande.descargar_datos is original

    def fail(*args, **kwargs):
        raise AssertionError("la consulta sembrada no debe recurrir a una descarga")

    monkeypatch.setattr(salto_grande, "descargar_datos", fail)
    assert h.nivel_rio("Salto", "2026-09-01", "2026-09-03")["cobertura"]["con_H"] == 288
    before = {p: p.read_bytes() for p in cache_temporal.rglob("*.xml")}
    assert len(before) == 2
    with pytest.raises(RuntimeError, match="vacía"):
        mod.sembrar(ROOT / "tests/fixtures/salto_grande_estaciones_recorte.xml")
    assert {p: p.read_bytes() for p in cache_temporal.rglob("*.xml")} == before
