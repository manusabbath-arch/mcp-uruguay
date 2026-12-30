"""`remision_leche`, offline: el .xls de INALE del 2026-12-13."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest
from uydatos import inale_leche

from mcp_uruguay import cache
from mcp_uruguay import herramientas as h

FIXTURE = Path(__file__).parent / "fixtures" / "inale_leche.xls"


@pytest.fixture
def inale(monkeypatch):
    bajadas: list[Path] = []

    def falso(destino: Path, url=None) -> Path:
        bajadas.append(destino)
        shutil.copy(FIXTURE, destino)
        return destino

    monkeypatch.setattr(inale_leche, "descargar", falso)
    return bajadas


def test_sin_fechas_devuelve_los_ultimos_trece_meses(inale):
    r = h.remision_leche()
    assert [r["meses"][0]["mes"], r["meses"][-1]["mes"], len(r["meses"])] == ["2025-10", "2026-10", 13]
    ultimo = r["meses"][-1]
    assert ultimo["litros"] == pytest.approx(238285731.39914596)
    assert ultimo["solidos_kg"] == pytest.approx(18573797.214333314)
    assert r["fuente"] and r["bajado"] and r["nota"]


def test_grasa_y_proteina_son_fracciones_y_no_porcentajes(inale):
    ultimo = h.remision_leche()["meses"][-1]
    assert 0 < ultimo["grasa"] < 1 and 0 < ultimo["proteina"] < 1


def test_la_serie_llega_a_2002(inale):
    r = h.remision_leche("2002-01", "2002-03")
    assert [p["mes"] for p in r["meses"]] == ["2002-01", "2002-02", "2002-03"]
    assert r["meses"][0]["litros"] == pytest.approx(105355000.0)


@pytest.mark.parametrize(
    ("argumentos", "motivo"),
    [
        ({"desde": "1990-01", "hasta": "1990-12"}, "va de 2002-01"),
        ({"desde": "2026-05", "hasta": "2026-01"}, "posterior"),
        ({"desde": "2015-01", "hasta": "2026-12"}, "va de 2002-01"),
        ({"desde": "2002-01", "hasta": "2027-12"}, "hasta 240"),
        ({"desde": "2002-01"}, "hasta 240"),
    ],
)
def test_lo_que_no_se_puede_responder_se_rechaza_con_motivo(inale, argumentos, motivo):
    with pytest.raises(ValueError, match=motivo):
        h.remision_leche(**argumentos)


def test_un_solo_extremo_se_completa_con_la_serie(inale):
    con_desde = h.remision_leche("2026-08")
    assert [p["mes"] for p in con_desde["meses"]] == ["2026-08", "2026-09", "2026-10"]
    con_hasta = h.remision_leche(hasta="2002-02")
    assert [p["mes"] for p in con_hasta["meses"]] == ["2002-01", "2002-02"]


def test_la_copia_se_reusa_y_se_anota_en_la_procedencia(inale, cache_temporal):
    h.remision_leche()
    with cache.vigilar_procedencia() as copias:
        h.remision_leche("2020-01", "2020-12")
    assert len(inale) == 1
    (copia,) = copias
    assert copia["archivo"] == "inale/remision.xls"
    assert copia["bytes"] == (cache_temporal / "inale" / "remision.xls").stat().st_size
