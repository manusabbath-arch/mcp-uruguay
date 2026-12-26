"""El caso de Salto: se arma con respuestas guardadas, sin red, y no convierte un hueco en un número."""

from __future__ import annotations

import copy
import importlib.util
import json
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
FIXTURE = RAIZ / "tests" / "fixtures" / "demo_salto_respuestas.json"


def _cargar_script():
    ruta = RAIZ / "scripts" / "demo_salto.py"
    assert ruta.exists(), "falta scripts/demo_salto.py"
    spec = importlib.util.spec_from_file_location("demo_salto", ruta)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


@pytest.fixture(scope="module")
def demo():
    return _cargar_script()


@pytest.fixture
def respuestas() -> dict:
    return copy.deepcopy(json.loads(FIXTURE.read_text(encoding="utf-8")))


def _por_anio(filas: list[dict]) -> dict[int, dict]:
    return {fila["anio"]: fila for fila in filas}


def test_las_llamadas_cubren_las_cuatro_fuentes_y_un_anio_por_consulta(demo):
    llamadas = demo.llamadas()
    assert len(llamadas) == 8
    assert {herramienta for _, herramienta, _ in llamadas} == {
        "precio_tierra",
        "clima",
        "balance_hidrico",
        "observaciones_inumet",
    }
    por_clave = {clave: argumentos for clave, _, argumentos in llamadas}
    for anio in (2023, 2024, 2025):
        assert por_clave[f"inumet_{anio}"]["desde"] == f"{anio}-01-01"
        assert por_clave[f"inumet_{anio}"]["hasta"] == f"{anio}-12-31"
        assert por_clave[f"inumet_{anio}"]["agregacion"] == "suma"
        assert por_clave[f"pad_{anio}"]["anio"] == anio


def test_las_llamadas_piden_lo_que_el_fixture_guarda(demo, respuestas):
    assert {clave for clave, _, _ in demo.llamadas()} == set(respuestas)


def test_la_tierra_sale_por_anio_con_sus_contratos(demo, respuestas):
    tierra = _por_anio(demo.armar(respuestas)["tierra"])
    assert (tierra[2023]["precio_usd_ha"], tierra[2023]["contratos"]) == (91.13, 136)
    assert (tierra[2024]["precio_usd_ha"], tierra[2024]["contratos"]) == (85.1, 180)
    assert (tierra[2025]["precio_usd_ha"], tierra[2025]["contratos"]) == (85.45, 161)


def test_la_lluvia_de_inia_trae_sus_dias(demo, respuestas):
    lluvia = _por_anio(demo.armar(respuestas)["lluvia_inia"])
    assert [lluvia[a]["lluvia_mm"] for a in (2023, 2024, 2025)] == [1430.9, 1355.7, 1444.3]
    assert [lluvia[a]["dias_con_dato"] for a in (2023, 2024, 2025)] == [365, 366, 365]
    assert [lluvia[a]["dias_del_periodo"] for a in (2023, 2024, 2025)] == [365, 366, 365]


def test_inumet_con_dias_sin_dato_no_da_total_pero_si_piso(demo, respuestas):
    lluvia = _por_anio(demo.armar(respuestas)["lluvia_inumet"])
    assert [lluvia[a]["total_mm"] for a in (2023, 2024, 2025)] == [None, None, None]
    assert [lluvia[a]["piso_mm"] for a in (2023, 2024, 2025)] == [1197.0, 1191.6, 1080.2]
    assert [lluvia[a]["dias_con_dato"] for a in (2023, 2024, 2025)] == [348, 358, 343]
    assert [lluvia[a]["dias_del_periodo"] for a in (2023, 2024, 2025)] == [365, 366, 365]


def test_inumet_con_todos_los_dias_da_total(demo, respuestas):
    for dia in respuestas["inumet_2024"]["series"][0]["dias"]:
        dia["valor"] = 1.0
    fila = _por_anio(demo.armar(respuestas)["lluvia_inumet"])[2024]
    assert fila["total_mm"] == 366.0 and fila["piso_mm"] == 366.0 and fila["dias_con_dato"] == 366


def test_inumet_con_menos_dias_que_el_calendario_no_da_total(demo, respuestas):
    dias = respuestas["inumet_2024"]["series"][0]["dias"]
    for dia in dias:
        dia["valor"] = 1.0
    del dias[-10:]
    fila = _por_anio(demo.armar(respuestas)["lluvia_inumet"])[2024]
    assert fila["total_mm"] is None
    assert (fila["dias_con_dato"], fila["dias_del_periodo"]) == (356, 366)


def test_el_pad_trae_doce_meses_y_su_minimo(demo, respuestas):
    pad = _por_anio(demo.armar(respuestas)["pad"])
    assert len(pad[2025]["meses"]) == 12
    assert pad[2025]["meses"][0] == 19.4
    assert pad[2025]["minimo"] == {"mes": "2025-01", "valor": 19.4}


def test_un_mes_de_pad_ausente_queda_vacio_y_no_entra_al_minimo(demo, respuestas):
    respuestas["pad_2025"]["meses"] = [m for m in respuestas["pad_2025"]["meses"] if m["mes"] != "2025-01"]
    fila = _por_anio(demo.armar(respuestas)["pad"])[2025]
    assert fila["meses"][0] is None and len(fila["meses"]) == 12
    assert fila["minimo"]["mes"] != "2025-01"


def test_un_anio_que_la_tierra_no_trae_queda_sin_dato(demo, respuestas):
    respuestas["tierra"]["anios"] = [a for a in respuestas["tierra"]["anios"] if a["anio"] != 2024]
    fila = _por_anio(demo.armar(respuestas)["tierra"])[2024]
    assert fila["precio_usd_ha"] is None and fila["contratos"] is None


def test_un_anio_que_el_clima_no_trae_queda_sin_dato(demo, respuestas):
    respuestas["clima"]["periodos"] = [p for p in respuestas["clima"]["periodos"] if p["periodo"] != "2023"]
    fila = _por_anio(demo.armar(respuestas)["lluvia_inia"])[2023]
    assert fila["lluvia_mm"] is None and fila["dias_con_dato"] is None


@pytest.mark.parametrize(
    ("clave", "herramienta"),
    [
        ("tierra", "precio_tierra"),
        ("clima", "clima"),
        ("pad_2024", "balance_hidrico"),
        ("inumet_2025", "observaciones_inumet"),
    ],
)
def test_una_respuesta_de_error_se_rechaza_nombrando_la_herramienta(demo, respuestas, clave, herramienta):
    respuestas[clave] = {"codigo": "FUENTE_CAIDA", "mensaje": "simulado"}
    with pytest.raises(ValueError, match=herramienta):
        demo.armar(respuestas)


def test_el_caso_guarda_el_alcance_y_la_cita_de_cada_fuente(demo, respuestas):
    caso = demo.armar(respuestas)
    assert caso["estaciones"] == {"inia": "INIA Salto Grande (-31,27 / -57,89)", "inumet": "Salto G3"}
    assert caso["celda"]["id"] == 54 and caso["celda"]["distancia_km"] == 6.42
    assert {f["clave"] for f in caso["fuentes"]} == set(respuestas)
    for fuente in caso["fuentes"]:
        assert fuente["cita"] == respuestas[fuente["clave"]]["cita"]
        assert fuente["bajado"] == respuestas[fuente["clave"]]["bajado"]
