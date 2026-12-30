"""`precio_hacienda`, offline: the XLSX is INAC's monthly series as published on 2026-12-13."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest
from uydatos import inac_hacienda

from mcp_uruguay import herramientas as h

FIXTURE = Path(__file__).parent / "fixtures" / "inac_hacienda.xlsx"


@pytest.fixture
def inac(monkeypatch):
    bajadas: list[Path] = []

    def falso(destino: Path, url=None) -> Path:
        bajadas.append(destino)
        shutil.copy(FIXTURE, destino)
        return destino

    monkeypatch.setattr(inac_hacienda, "descargar", falso)
    return bajadas


def test_sin_fechas_devuelve_los_ultimos_doce_meses_del_novillo(inac):
    r = h.precio_hacienda()
    assert r["categoria"] == "novillo"
    assert [r["meses"][0]["mes"], r["meses"][-1]["mes"], len(r["meses"])] == ["2025-12", "2026-11", 12]
    assert r["meses"][-1]["precios"] == {
        "en_pie": 3.428,
        "4ta_balanza": 6.131,
        "campo_4ta_balanza": 6.075,
        "campo_45_dias_4ta_balanza": 6.076,
    }
    assert r["unidad"] == "USD corrientes por kilo"
    assert r["bajado"]


@pytest.mark.parametrize(
    ("categoria", "claves"),
    [
        ("vaca", ["en_pie", "4ta_balanza", "45_dias_4ta_balanza"]),
        ("vaquillona", ["en_pie", "4ta_balanza", "campo_4ta_balanza", "campo_45_dias_4ta_balanza"]),
        ("ovinos", ["cordero_en_gancho", "oveja_en_gancho"]),
    ],
)
def test_cada_categoria_trae_solo_sus_columnas(inac, categoria, claves):
    r = h.precio_hacienda(categoria, "2026-11", "2026-11")
    assert list(r["meses"][0]["precios"]) == claves


def test_una_serie_que_no_habia_empezado_es_nula_y_no_cero(inac):
    precios = h.precio_hacienda("novillo", "1998-11", "1998-11")["meses"][0]["precios"]
    assert precios["en_pie"] > 0
    assert precios["4ta_balanza"] is None


@pytest.mark.parametrize(
    ("argumentos", "motivo"),
    [
        ({"categoria": "cerdo"}, "categoria"),
        ({"desde": "2026-05", "hasta": "2026-01"}, "posterior"),
        ({"desde": "2030-01", "hasta": "2030-02"}, "1998-11 a 2026-11"),
        ({"desde": "2000-01", "hasta": "2026-11"}, "hasta 120"),
        ({"desde": "2030-01"}, "1998-11 a 2026-11"),
        ({"desde": "2000-01"}, "hasta 120"),
    ],
)
def test_lo_que_no_se_puede_responder_se_rechaza_con_motivo(inac, argumentos, motivo):
    with pytest.raises(ValueError, match=motivo):
        h.precio_hacienda(**argumentos)


def test_un_solo_extremo_se_completa_con_la_serie(inac):
    con_desde = h.precio_hacienda("novillo", "2026-08")
    assert [m["mes"] for m in con_desde["meses"]] == ["2026-08", "2026-09", "2026-10", "2026-11"]
    con_hasta = h.precio_hacienda("novillo", "", "2005-12")
    assert [con_hasta["meses"][0]["mes"], con_hasta["meses"][-1]["mes"], len(con_hasta["meses"])] == [
        "1998-11",
        "2005-12",
        86,
    ]


def test_la_copia_se_reusa(inac):
    h.precio_hacienda()
    h.precio_hacienda("ovinos")
    assert len(inac) == 1
