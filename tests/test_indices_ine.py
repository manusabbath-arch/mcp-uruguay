"""`costo_construccion` e `indice_salarios`, offline: las planillas del INE del 2026-12-13."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest
from uydatos import ine_icc, ine_ims

from mcp_uruguay import cache
from mcp_uruguay import herramientas as h

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def ine(monkeypatch):
    """Las dos planillas: el mismo fixture para el ICCV y el IMS, cada uno con su lector."""
    bajadas: list[Path] = []

    def bajar_icc(destino: Path) -> Path:
        bajadas.append(destino)
        shutil.copy(FIXTURES / "ine_icc.xlsx", destino)
        return destino

    def bajar_ims(destino: Path) -> Path:
        bajadas.append(destino)
        shutil.copy(FIXTURES / "ine_ims.xls", destino)
        return destino

    monkeypatch.setattr(ine_icc, "descargar", bajar_icc)
    monkeypatch.setattr(ine_ims, "descargar", bajar_ims)
    return bajadas


class TestCostoConstruccion:
    def test_sin_fechas_devuelve_trece_meses_del_general(self, ine):
        r = h.costo_construccion()
        assert r["serie"] == "general"
        assert r["base"] == "Junio 2023 = 100"
        assert [r["meses"][0]["mes"], r["meses"][-1]["mes"], len(r["meses"])] == ["2025-10", "2026-10", 13]
        ultimo = r["meses"][-1]
        assert ultimo["indice"] == pytest.approx(119.31287233)
        assert ultimo["variacion_mensual"] == pytest.approx(0.15524252)
        assert r["fuente"] and r["bajado"] and r["nota"]

    def test_la_serie_publica_es_la_unica_que_llega_a_1976(self, ine):
        publica = h.costo_construccion("publica", "1976-01", "1976-03")
        assert [p["mes"] for p in publica["meses"]] == ["1976-01", "1976-02", "1976-03"]
        general = h.costo_construccion()
        assert general["meses"][0]["mes"] > "2023-01"

    def test_con_los_dos_extremos_trae_factor_y_variacion(self, ine):
        r = h.costo_construccion("general", "2025-10", "2026-10")
        assert r["factor"] == pytest.approx(1.0508802262317902)
        assert r["variacion_pct"] == pytest.approx(5.088)

    def test_los_meses_corregidos_traen_la_nota_de_la_fuente(self, ine):
        r = h.costo_construccion("publica", "2017-06", "2017-10")
        assert r["corregidos"] == {
            "2017-06": "Datos corregidos a Octubre 2017.",
            "2017-07": "Datos corregidos a Octubre 2017.",
            "2017-08": "Datos corregidos a Octubre 2017.",
            "2017-10": "Datos corregidos a Diciembre 2017.",
        }

    @pytest.mark.parametrize(
        ("argumentos", "motivo"),
        [
            ({"serie": "publico"}, "serie"),
            ({"serie": "general", "desde": "1976-01", "hasta": "1976-12"}, "va de 2023-06"),
            ({"desde": "2026-05", "hasta": "2026-01"}, "posterior"),
            ({"desde": "2020-01", "hasta": "2026-12"}, "va de 2023-06"),
            ({"desde": "2007-01", "hasta": "2027-12"}, "hasta 240"),
            ({"desde": "2027-01"}, "va de 2023-06"),
        ],
    )
    def test_lo_que_no_se_puede_responder_se_rechaza_con_motivo(self, ine, argumentos, motivo):
        with pytest.raises(ValueError, match=motivo):
            h.costo_construccion(**argumentos)

    def test_un_solo_extremo_se_completa_con_la_serie(self, ine):
        con_desde = h.costo_construccion("general", "2026-08")
        assert [p["mes"] for p in con_desde["meses"]] == ["2026-08", "2026-09", "2026-10"]
        assert "factor" in con_desde and "variacion_pct" in con_desde
        con_hasta = h.costo_construccion("general", "", "2023-07")
        assert [p["mes"] for p in con_hasta["meses"]] == ["2023-06", "2023-07"]

    def test_el_tope_se_calcula_despues_de_completar(self, ine):
        with pytest.raises(ValueError, match="hasta 240"):
            h.costo_construccion("publica", hasta="2023-01")  # 1976-01..2023-01 supera el tope

    def test_la_copia_se_reusa_y_se_anota_en_la_procedencia(self, ine, cache_temporal):
        h.costo_construccion()
        with cache.vigilar_procedencia() as copias:
            h.costo_construccion("privada")
        assert len(ine) == 1  # dos series de la misma planilla: una sola bajada
        (copia,) = copias
        assert copia["archivo"] == "ine/icc.xlsx"
        assert copia["bytes"] == (cache_temporal / "ine" / "icc.xlsx").stat().st_size


class TestIndiceSalarios:
    def test_sin_fechas_devuelve_trece_meses(self, ine):
        r = h.indice_salarios()
        assert r["base"] == "Julio 2008 = 100"
        assert [r["meses"][0]["mes"], r["meses"][-1]["mes"], len(r["meses"])] == ["2025-10", "2026-10", 13]
        ultimo = r["meses"][-1]
        assert ultimo["indice"] == pytest.approx(533.71)
        assert ultimo["variacion_mensual"] == pytest.approx(0.105036106161505)

    def test_el_cociente_entre_dos_meses_es_el_ajuste_nominal(self, ine):
        r = h.indice_salarios("2019-10", "2026-10")
        assert r["factor"] == pytest.approx(1.6277601561546908)
        assert r["variacion_pct"] == pytest.approx(62.776)

    @pytest.mark.parametrize(
        ("argumentos", "motivo"),
        [
            ({"desde": "1960-01", "hasta": "1970-12"}, "va de 1968-01"),
            ({"desde": "2026-10", "hasta": "2026-01"}, "posterior"),
        ],
    )
    def test_lo_que_no_se_puede_responder_se_rechaza_con_motivo(self, ine, argumentos, motivo):
        with pytest.raises(ValueError, match=motivo):
            h.indice_salarios(**argumentos)

    def test_un_solo_extremo_se_completa_con_la_serie(self, ine):
        con_desde = h.indice_salarios("2026-08")
        assert [p["mes"] for p in con_desde["meses"]] == ["2026-08", "2026-09", "2026-10"]
        assert "factor" in con_desde and "variacion_pct" in con_desde
        con_hasta = h.indice_salarios("", "1968-03")
        assert [p["mes"] for p in con_hasta["meses"]] == ["1968-01", "1968-02", "1968-03"]

    def test_la_copia_se_reusa(self, ine):
        h.indice_salarios()
        h.indice_salarios("2020-01", "2026-10")
        assert len(ine) == 1
