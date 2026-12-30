"""`poder_compra_leche` and `precio_industria_lactea`, offline: INALE's two workbooks."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest
from uydatos import inale_poder_compra, inale_precio_industria

from mcp_uruguay import cache
from mcp_uruguay import herramientas as h

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def inale(monkeypatch):
    for lector, archivo in (
        (inale_poder_compra, "inale_poder_compra.xlsx"),
        (inale_precio_industria, "inale_precio_industria.xlsx"),
    ):

        def falso(destino: Path, url=None, origen=FIXTURES / archivo) -> Path:
            shutil.copy(origen, destino)
            return destino

        monkeypatch.setattr(lector, "descargar", falso)


def test_poder_de_compra_sin_fechas_devuelve_los_ultimos_trece_meses(inale):
    r = h.poder_compra_leche()
    assert [r["meses"][0]["mes"], r["meses"][-1]["mes"], len(r["meses"])] == ["2025-11", "2026-11", 13]
    ultimo = r["meses"][-1]
    assert ultimo["poder_compra_pesos_2024"] == pytest.approx(88.38978859628602)
    assert ultimo["poder_compra_usd_2014"] == pytest.approx(73.31583839759301)
    assert r["fuente"] and r["bajado"] and "índice" in r["nota"]


def test_precio_industria_sin_fechas_devuelve_los_ultimos_trece_meses(inale):
    r = h.precio_industria_lactea()
    assert [r["meses"][0]["mes"], r["meses"][-1]["mes"], len(r["meses"])] == ["2025-10", "2026-10", 13]
    ultimo = r["meses"][-1]
    assert ultimo["promedio_pesos"] == pytest.approx(24.60865145619194)
    assert ultimo["exportacion_usd"] == pytest.approx(0.5229505238977199)
    assert r["fuente"] and r["bajado"] and "no es el precio pagado al productor" in r["nota"]


def test_un_rango_devuelve_solo_esos_meses(inale):
    r = h.precio_industria_lactea("2016-01", "2016-02")
    assert [p["mes"] for p in r["meses"]] == ["2016-01", "2016-02"]
    assert r["meses"][0]["tipo_cambio"] == pytest.approx(30.818)


@pytest.mark.parametrize(
    ("herramienta", "argumentos", "motivo"),
    [
        ("poder_compra_leche", {"desde": "2014-01", "hasta": "2014-12"}, "va de 2014-03"),
        ("precio_industria_lactea", {"desde": "2015-12", "hasta": "2016-02"}, "va de 2016-01"),
    ],
)
def test_lo_que_no_se_puede_responder_se_rechaza_con_motivo(inale, herramienta, argumentos, motivo):
    with pytest.raises(ValueError, match=motivo):
        getattr(h, herramienta)(**argumentos)


def test_un_solo_extremo_se_completa_con_la_serie(inale):
    precio = h.precio_industria_lactea(desde="2026-08")
    assert [p["mes"] for p in precio["meses"]] == ["2026-08", "2026-09", "2026-10"]
    poder = h.poder_compra_leche(hasta="2014-05")
    assert [p["mes"] for p in poder["meses"]] == ["2014-03", "2014-04", "2014-05"]


def test_cada_fuente_guarda_su_copia_en_su_carpeta(inale):
    with cache.vigilar_procedencia() as copias:
        h.poder_compra_leche()
        h.precio_industria_lactea()
    assert [c["archivo"] for c in copias] == [
        "inale_poder_compra/poder_compra.xlsx",
        "inale_industria/precio_industria.xlsx",
    ]
