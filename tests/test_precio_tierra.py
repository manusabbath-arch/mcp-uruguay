"""`precio_tierra`, sin red: los XLSX son los del catálogo de datos abiertos (DIEA-MGAP) del 09/12/2026."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest
from uydatos import diea_tierra

from mcp_uruguay import herramientas as h

FIXTURES = Path(__file__).parent / "fixtures"
ARCHIVO = {
    "arrendamientos": "diea_arrendamientos_por_departamento.xlsx",
    "compraventas": "diea_compraventas_por_semestre_anio_y_departamento.xlsx",
}


@pytest.fixture
def diea(monkeypatch):
    bajadas: list[str] = []

    def falso(tipo: str, destino: Path, url=None) -> Path:
        bajadas.append(tipo)
        shutil.copy(FIXTURES / ARCHIVO[tipo], destino)
        return destino

    monkeypatch.setattr(diea_tierra, "descargar", falso)
    return bajadas


def _anio(r: dict, anio: int) -> dict:
    return next(a for a in r["anios"] if a["anio"] == anio)


def test_los_arrendamientos_de_2025_del_pais_son_los_del_comunicado_del_mgap(diea):
    r = h.precio_tierra("arrendamientos", desde=2025, hasta=2025)
    a = _anio(r, 2025)
    assert (a["contratos"], round(a["hectareas"]), round(a["precio_usd_ha"])) == (2831, 900696, 133)
    assert r["departamento"] is None and r["unidad_del_precio"] == "USD corrientes por hectárea y por año"
    assert r["fuente"] == h.FUENTE_DIEA and "10 o más hectáreas" in r["nota"]


def test_un_departamento_se_busca_sin_tildes_ni_mayusculas(diea):
    r = h.precio_tierra("arrendamientos", "paysandu", 2025, 2025)
    assert r["departamento"] == "Paysandú"
    a = _anio(r, 2025)
    assert (a["contratos"], round(a["hectareas"])) == (172, 105033)  # cuadro 3 del MGAP
    assert round(a["precio_usd_ha"]) == 127


def test_por_defecto_trae_los_ultimos_diez_anios(diea):
    r = h.precio_tierra("arrendamientos")
    assert [a["anio"] for a in r["anios"]] == list(range(2016, 2026))


def test_un_rango_de_anios_se_respeta_y_sale_en_orden(diea):
    r = h.precio_tierra("compraventas", "Soriano", 2020, 2022)
    assert [a["anio"] for a in r["anios"]] == [2020, 2021, 2022]
    assert r["unidad_del_precio"] == "USD corrientes por hectárea"
    assert all(a["precio_usd_ha"] > 1000 for a in r["anios"])


def test_el_anio_con_contratos_sin_semestre_lo_marca(diea):
    r = h.precio_tierra("arrendamientos", desde=2006, hasta=2008)
    por_anio = {a["anio"]: (a["con_semestre"], a["sin_semestre"]) for a in r["anios"]}
    assert por_anio == {2006: (False, True), 2007: (True, True), 2008: (True, False)}


def test_montevideo_no_tiene_arrendamientos_y_la_respuesta_lo_dice(diea):
    with pytest.raises(ValueError, match="Montevideo.*no publica arrendamientos.*no tiene arrendamientos"):
        h.precio_tierra("arrendamientos", "Montevideo")
    # En compraventas sí tiene, pero solo dos semestres en 26 años: la serie de Montevideo va de 2007 a 2008.
    anios = h.precio_tierra("compraventas", "Montevideo")["anios"]
    assert [a["anio"] for a in anios] == [2007, 2008]


def test_un_departamento_que_no_existe_lista_los_de_la_fuente(diea):
    with pytest.raises(ValueError, match="Atlantida.*Artigas.*Treinta y Tres"):
        h.precio_tierra("arrendamientos", "Atlantida")
    assert diea == []  # rechaza antes de bajar nada


def test_un_rango_sin_anios_dice_hasta_cuando_hay(diea):
    with pytest.raises(ValueError, match="entre 2030 y 2031.*va de 2000 a 2025"):
        h.precio_tierra("arrendamientos", desde=2030, hasta=2031)


@pytest.mark.parametrize(
    "argumentos, motivo",
    [
        ({"tipo": "ventas"}, "arrendamientos o compraventas"),
        ({"desde": 2025, "hasta": 2020}, "posterior a hasta"),
    ],
)
def test_los_pedidos_incoherentes_se_rechazan(diea, argumentos, motivo):
    with pytest.raises(ValueError, match=motivo):
        h.precio_tierra(**argumentos)


def test_cada_tipo_se_sirve_de_su_copia_dentro_del_ttl(diea):
    h.precio_tierra("arrendamientos", desde=2025, hasta=2025)
    h.precio_tierra("arrendamientos", "Soriano", 2025, 2025)
    h.precio_tierra("compraventas", desde=2025, hasta=2025)
    assert diea == ["arrendamientos", "compraventas"]


def test_solo_hasta_trae_los_diez_anios_que_terminan_ahi(diea):
    r = h.precio_tierra("arrendamientos", hasta=2010)
    assert [a["anio"] for a in r["anios"]] == list(range(2001, 2011))


def test_solo_hasta_cerca_del_inicio_trae_lo_que_hay(diea):
    r = h.precio_tierra("arrendamientos", hasta=2003)
    assert [a["anio"] for a in r["anios"]] == [2000, 2001, 2002, 2003]
