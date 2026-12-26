"""`scripts/linea_base.py`, sin red: el cálculo y el informe, no la medición."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))
import linea_base as lb  # noqa: E402

from mcp_uruguay.superficie import AGUA_AGRO  # noqa: E402


def _m(herramienta="clima", argumentos=None, fase="caliente", segundos=1.0, resultado="datos", kb=1.0):
    return {
        "herramienta": herramienta,
        "argumentos": argumentos or {},
        "fase": fase,
        "segundos": segundos,
        "resultado": resultado,
        "kb": kb,
    }


def test_los_casos_cubren_las_quince_operaciones_con_dos_cada_una():
    por_herramienta: dict[str, int] = {}
    for herramienta, _ in lb.CASOS:
        por_herramienta[herramienta] = por_herramienta.get(herramienta, 0) + 1
    assert set(por_herramienta) == set(AGUA_AGRO)
    assert set(por_herramienta.values()) == {2}


def test_el_percentil_es_un_valor_medido_y_no_una_interpolacion():
    valores = [0.5, 0.1, 0.4, 0.2, 0.3, 0.6, 0.7, 0.8, 0.9, 1.0]
    assert lb.percentil(valores, 50) == 0.5
    assert lb.percentil(valores, 95) == 1.0
    assert lb.percentil([3.0], 95) == 3.0


def test_el_percentil_de_nada_se_rechaza():
    with pytest.raises(ValueError, match="sin mediciones"):
        lb.percentil([], 95)


@pytest.mark.parametrize(
    ("es_error", "texto", "esperado"),
    [
        (False, json.dumps({"anios": [{"anio": 2025}], "procedencia": []}), "datos"),
        (False, json.dumps({"dias": [], "procedencia": [{"fuente": "x"}]}), "vacio"),
        (False, json.dumps({"series": [{"dias": []}], "procedencia": []}), "vacio"),
        (False, json.dumps({"series": [{"dias": [{"fecha": "2025-01-01"}]}]}), "datos"),
        (False, json.dumps({"tendencia_c_por_decada": {"tmax": 0.2}}), "datos"),
        (True, 'Error executing tool x: {"codigo":"PARAMETRO_INVALIDO","mensaje":"m"}', "rechazo"),
        (True, 'Error executing tool x: {"codigo":"SIN_DATOS","mensaje":"m"}', "rechazo"),
        (True, 'Error executing tool x: {"codigo":"FUENTE_CAIDA","mensaje":"m"}', "fuente"),
        (True, "Error executing tool x: boom", "fuente"),
    ],
)
def test_se_distingue_dato_vacio_rechazo_y_falla_de_la_fuente(es_error, texto, esperado):
    assert lb.clasificar(es_error, texto) == esperado


def test_el_resumen_separa_la_fria_de_las_calientes_y_compara_con_la_meta():
    mediciones = [
        _m(fase="fria", segundos=8.5),
        *[_m(segundos=s) for s in (0.4, 0.5, 0.6, 0.7, 2.5)],
        _m("calidad_agua", {"localidad": "Salto"}, segundos=20.0),
        _m("calidad_agua", {"localidad": "Salto"}, segundos=30.0),
    ]
    clima, agua = lb.resumir(mediciones)
    assert (clima["herramienta"], clima["fria_s"], clima["repeticiones"]) == ("clima", 8.5, 5)
    assert (clima["mediana_s"], clima["p95_s"], clima["cumple_meta"]) == (0.6, 2.5, False)
    assert (agua["fria_s"], agua["p95_s"], agua["cumple_meta"]) == (None, 30.0, False)


def test_un_caso_que_no_dio_datos_no_cuenta_como_cumplido_aunque_sea_rapido():
    (caso,) = lb.resumir([_m(segundos=0.1, resultado="fuente"), _m(segundos=0.1, resultado="fuente")])
    assert caso["resultados"] == {"fuente": 2}
    assert caso["cumple_meta"] is None


def test_el_informe_dice_las_condiciones_y_no_esconde_lo_que_no_cumple():
    resumen = lb.resumir([_m(segundos=0.4), _m(segundos=0.5), _m("calidad_agua", segundos=25.0)])
    texto = lb.redactar(resumen, {"fecha": "2026-12-26", "commit": "abc1234", "repeticiones": 2, "maquina": "x"})
    assert "abc1234" in texto and "2026-12-26" in texto
    assert "| `clima` |" in texto and "| `calidad_agua` |" in texto
    assert "1 de 2 casos" in texto
    assert "25,0" in texto
    assert "sin dato" not in texto  # un caso sin pasada fría no es un dato faltante
