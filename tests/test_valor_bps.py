"""`valor_bps`, sin red: los fragmentos son las respuestas reales del BPS del 09/12/2026 (ver `tests/fixtures`)."""

from __future__ import annotations

import shutil
from datetime import date
from pathlib import Path

import pytest
from uydatos import bps_valores

from mcp_uruguay import herramientas as h

FIXTURES = Path(__file__).parent / "fixtures"
HOY = date(2026, 12, 9)
ARCHIVO = {21: "bps_21_todos.html", 20: "bps_20_todos.html", 9: "bps_9_todos.html"}


@pytest.fixture
def bps(monkeypatch):
    bajadas: list[int] = []

    def falso(indicador: int, destino: Path, anio: int = 0) -> Path:
        bajadas.append(indicador)
        shutil.copy(FIXTURES / ARCHIVO[indicador], destino)
        return destino

    monkeypatch.setattr(bps_valores, "descargar", falso)
    return bajadas


def test_el_salario_minimo_de_noviembre_es_el_de_julio_de_2026(bps):
    r = h.valor_bps("salario_minimo", "2026-11", hoy=HOY)
    assert r["vigente"] == {"vigencia": "2026-07", "valor": 25383.0, "moneda": "$"}
    assert r["serie"] == [r["vigente"]] and r["nombre"] == "Salario mínimo nacional"
    assert r["fuente"] == h.FUENTE_BPS and "lo decide quien consulta" in r["nota"]


def test_el_mes_por_defecto_es_el_actual(bps):
    assert h.valor_bps("bpc", hoy=HOY)["mes"] == "2026-12"
    assert h.valor_bps("bpc", hoy=HOY)["vigente"]["valor"] == 6864.0


def test_el_salario_minimo_de_junio_de_2026_es_el_de_enero(bps):
    assert h.valor_bps("salario_minimo", "2026-06", hoy=HOY)["vigente"] == {
        "vigencia": "2026-01",
        "valor": 24572.0,
        "moneda": "$",
    }


def test_con_desde_trae_cada_cambio_desde_el_valor_que_regia_al_inicio(bps):
    r = h.valor_bps("salario_minimo", "2026-11", "2025-06", hoy=HOY)
    assert [(f["vigencia"], f["valor"]) for f in r["serie"]] == [
        ("2025-01", 23604.0),  # el que regia en junio de 2025: empieza antes de `desde`
        ("2026-01", 24572.0),
        ("2026-07", 25383.0),
    ]


def test_la_ur_de_diciembre_de_2026_ya_esta_en_el_bps(bps):
    assert h.valor_bps("ur", "2026-12", hoy=HOY)["vigente"] == {"vigencia": "2026-12", "valor": 1951.01, "moneda": "$"}


def test_una_serie_que_cruza_1993_declara_la_mezcla_de_monedas_y_no_convierte(bps):
    r = h.valor_bps("salario_minimo", "1993-09", "1992-01", hoy=HOY)
    assert {f["moneda"] for f in r["serie"]} == {"N$", "$"}
    assert r["serie"][0]["valor"] == 230000.0 and "mezcla `N$`" in r["nota"]


def test_antes_de_la_primera_vigencia_se_rechaza_diciendo_desde_cuando_hay(bps):
    with pytest.raises(ValueError, match="el BPS publica salario_minimo desde 1992-01"):
        h.valor_bps("salario_minimo", "1991-06", hoy=HOY)
    with pytest.raises(ValueError, match="desde 2005-01"):
        h.valor_bps("bpc", "2026-06", "2001-01", hoy=HOY)


def test_un_mes_futuro_se_rechaza(bps):
    with pytest.raises(ValueError, match="posterior al mes actual"):
        h.valor_bps("ur", "2027-01", hoy=HOY)
    assert bps == []  # rechaza antes de bajar nada


@pytest.mark.parametrize(
    "argumentos, motivo",
    [
        ({"indicador": "dolar"}, "salario_minimo, bpc, bfc o ur"),
        ({"mes": "2026-05", "desde": "2026-08"}, "posterior a mes"),
        ({"mes": "mayo"}, "mes"),
    ],
)
def test_los_pedidos_incoherentes_se_rechazan(bps, argumentos, motivo):
    with pytest.raises(ValueError, match=motivo):
        h.valor_bps(hoy=HOY, **argumentos)


def test_cada_indicador_se_sirve_de_su_copia_dentro_del_ttl(bps):
    h.valor_bps("bpc", "2026-06", hoy=HOY)
    h.valor_bps("bpc", "2026-07", hoy=HOY)
    h.valor_bps("salario_minimo", "2026-07", hoy=HOY)
    assert bps == [20, 21]
