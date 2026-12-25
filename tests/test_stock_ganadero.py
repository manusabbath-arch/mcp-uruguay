"""`stock_ganadero`, offline: table 10 of DIEA's 2026 agricultural yearbook."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest
from uydatos import diea_anuario_existencias as lector

from mcp_uruguay import cache
from mcp_uruguay import herramientas as h

FIXTURE = Path(__file__).parent / "fixtures" / "diea_existencias.xlsx"


@pytest.fixture
def anuario(monkeypatch):
    bajadas: list[Path] = []

    def falso(destino: Path, url=None) -> Path:
        bajadas.append(destino)
        shutil.copy(FIXTURE, destino)
        return destino

    monkeypatch.setattr(lector, "descargar", falso)
    return bajadas


def test_sin_argumentos_da_el_pais_por_anio_y_los_19_departamentos_del_ultimo(anuario):
    r = h.stock_ganadero()
    assert [a["anio"] for a in r["anios"]] == list(range(2018, 2026))
    assert r["anios"][-1]["vacunos_miles"] == pytest.approx(11582.196)
    assert r["departamento"] is None and len(r["departamentos"]) == 19
    for especie in ("vacunos_miles", "ovinos_miles"):
        assert sum(d[especie] for d in r["departamentos"]) == pytest.approx(r["anios"][-1][especie])
    assert r["fuente"] == h.FUENTE_DIEA_EXISTENCIAS and r["bajado"] and "miles de cabezas" in r["nota"]


def test_el_desglose_es_del_ultimo_anio_pedido(anuario):
    r = h.stock_ganadero(desde=2019, hasta=2020)
    assert [a["anio"] for a in r["anios"]] == [2019, 2020]
    esperado = {
        (f["departamento"], f["especie"]): round(f["miles_cabezas"], 3)
        for f in lector.leer(FIXTURE)
        if f["anio"] == 2020
    }
    for d in r["departamentos"]:
        assert d["vacunos_miles"] == esperado[d["departamento"], "vacunos"]
        assert d["ovinos_miles"] == esperado[d["departamento"], "ovinos"]


def test_un_departamento_se_busca_sin_tildes_ni_mayusculas(anuario):
    r = h.stock_ganadero("paysandu", 2025, 2025)
    assert r["departamento"] == "Paysandú" and r["departamentos"] == []
    (anio,) = r["anios"]
    esperado = {
        f["especie"]: round(f["miles_cabezas"], 3)
        for f in lector.leer(FIXTURE)
        if f["anio"] == 2025 and f["departamento"] == "Paysandú"
    }
    assert (anio["vacunos_miles"], anio["ovinos_miles"]) == (esperado["vacunos"], esperado["ovinos"])


@pytest.mark.parametrize(
    ("argumentos", "motivo"),
    [
        ({"departamento": "Atlántida"}, "los de la fuente son"),
        ({"desde": 2024, "hasta": 2020}, "posterior"),
        ({"desde": 2030}, "va de 2018 a 2025"),
        ({"desde": -2025}, "negativo"),
    ],
)
def test_lo_que_no_se_puede_responder_se_rechaza_con_motivo(anuario, argumentos, motivo):
    with pytest.raises(ValueError, match=motivo):
        h.stock_ganadero(**argumentos)


def test_la_copia_se_reusa_y_se_anota_en_la_procedencia(anuario, cache_temporal):
    h.stock_ganadero()
    with cache.vigilar_procedencia() as copias:
        h.stock_ganadero("Salto")
    assert len(anuario) == 1
    assert [c["archivo"] for c in copias] == ["diea_anuario/existencias.xlsx"]


def test_las_cifras_salen_con_tres_decimales_sin_ruido_binario(anuario):
    """La fuente cuenta cabezas en miles: más de tres decimales es ruido binario, de la planilla o de la suma."""
    pais = h.stock_ganadero()
    por_anio = {a["anio"]: a for a in pais["anios"]}
    assert por_anio[2019]["ovinos_miles"] == 6561.874
    assert por_anio[2025]["vacunos_miles"] == 11582.196
    filas = pais["anios"] + pais["departamentos"]
    for nombre in lector.DEPARTAMENTOS:
        filas += h.stock_ganadero(nombre)["anios"]
    cifras = [f[especie] for f in filas for especie in ("vacunos_miles", "ovinos_miles")]
    assert [c for c in cifras if c is not None and c != round(c, 3)] == []


def test_un_dato_vacio_sigue_vacio_al_redondear(anuario, monkeypatch):
    leer = lector.leer

    def con_hueco(ruta):
        return [
            {**f, "miles_cabezas": None}
            if (f["anio"], f["departamento"], f["especie"]) == (2025, "Salto", "ovinos")
            else f
            for f in leer(ruta)
        ]

    monkeypatch.setattr(lector, "leer", con_hueco)
    r = h.stock_ganadero(desde=2025)
    assert r["anios"][0]["ovinos_miles"] is None
    assert next(d for d in r["departamentos"] if d["departamento"] == "Salto")["ovinos_miles"] is None
