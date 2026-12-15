"""`proyectos_fdi` sin red: el tablero de la OPP se reemplaza por una cartera armada."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest
from uydatos import opp_fdi

from mcp_uruguay import cache
from mcp_uruguay import herramientas as h

DEPARTAMENTOS = {21: "Artigas", 29: "Maldonado", 30: "Montevideo", 33: "Rivera"}


def _proyecto(codigo: str, nombre: str, estado: str = "EJECUCIÓN") -> dict:
    return {
        "codigo": codigo,
        "nombre": nombre,
        "categoria": "Infraestructura integral",
        "estado": estado,
        "financiamiento_opp": 92456175,
        "certificado": 11538849,
        "saldo": 80917321,
    }


@pytest.fixture
def opp(monkeypatch):
    pedidos: list = []
    cartera = {
        "departamento": "Rivera",
        "anio": 2026,
        "alicuota_pct": 5.1,
        "presupuesto": 100,
        "comprometido": 90,
        "sin_ejecucion": 10,
        "certificado_precios_basicos": 80,
        "certificado_con_ajustes": 81,
        "hasta_mes": 12,
        "proyectos": [
            _proyecto("FDI2026/1015", "Pluviales Cuenca Ventura Píriz"),
            _proyecto("FDI2022/1001", "Calles de Tranqueras", "SUSPENDIDO"),
        ],
        "certificaciones_por_mes": {
            "FDI2026/1015": {**{m: 0 for m in range(1, 12)}, 8: 9188435, 9: 3494701, 12: None},
            "FDI2022/1001": {**{m: 0 for m in range(1, 12)}, 12: None},
        },
    }

    def descargar(destino: Path, departamento: int, anio: int, mes: int = 12) -> Path:
        pedidos.append((departamento, anio))
        destino.write_text("html", encoding="utf-8")
        return destino

    def leer(ruta: Path) -> dict:
        if pedidos and pedidos[-1][0] == 30:
            raise opp_fdi.FdiInvalido(f"{ruta.name}: el tablero devolvió la página vacía (sin departamento, todo en 0)")
        return cartera

    def tablero(destino: Path) -> Path:
        destino.write_text("t", encoding="utf-8")
        return destino

    monkeypatch.setattr(opp_fdi, "descargar", descargar)
    monkeypatch.setattr(opp_fdi, "leer", leer)
    monkeypatch.setattr(opp_fdi, "descargar_departamentos", tablero)
    monkeypatch.setattr(opp_fdi, "leer_departamentos", lambda ruta: DEPARTAMENTOS)
    monkeypatch.setattr(cache, "hoy", lambda: date(2026, 12, 14))
    return pedidos


def test_el_departamento_va_por_nombre_y_el_anio_por_defecto_es_el_actual(opp):
    r = h.proyectos_fdi("rivera")
    assert opp == [(33, 2026)]
    assert r["departamento"] == "Rivera" and r["anio"] == 2026 and r["total"] == 2
    p = r["proyectos"][0]
    assert p["codigo"] == "FDI2026/1015" and p["estado"] == "EJECUCIÓN"
    assert p["ultima_certificacion"] == "2026-09"


def test_sin_certificaciones_la_ultima_es_null(opp):
    p = next(x for x in h.proyectos_fdi("Rivera")["proyectos"] if x["codigo"] == "FDI2022/1001")
    assert p["ultima_certificacion"] is None


def test_filtra_por_estado_y_por_texto_sin_tildes(opp):
    assert [p["codigo"] for p in h.proyectos_fdi("Rivera", estado="suspendido")["proyectos"]] == ["FDI2022/1001"]
    assert [p["codigo"] for p in h.proyectos_fdi("Rivera", buscar="piriz")["proyectos"]] == ["FDI2026/1015"]


def test_montevideo_no_recibe_fdi_y_se_dice_sin_el_archivo_temporal(opp):
    with pytest.raises(ValueError, match="vacía") as e:
        h.proyectos_fdi("Montevideo")
    assert str(e.value).startswith("Montevideo 2026: ") and ".html" not in str(e.value)


def test_un_departamento_desconocido_sugiere(opp):
    with pytest.raises(ValueError, match="Rivera"):
        h.proyectos_fdi("Riviera")


@pytest.mark.parametrize("argumentos", [{"anio": 2014}, {"anio": 2027}, {"estado": "INVENTADO"}])
def test_argumentos_fuera_de_contrato(opp, argumentos):
    with pytest.raises(ValueError):
        h.proyectos_fdi("Rivera", **argumentos)


@pytest.mark.parametrize("alicuota", [float("nan"), float("inf")])
def test_una_alicuota_no_finita_se_rechaza(opp, monkeypatch, alicuota):
    """Revisión del PR #70: `float()` acepta «NaN» e «Infinity» y el lector de uydatos 0.22.14 los dejaba pasar."""
    leer = opp_fdi.leer
    monkeypatch.setattr(opp_fdi, "leer", lambda ruta: {**leer(ruta), "alicuota_pct": alicuota})
    with pytest.raises(ValueError, match="alícuota"):
        h.proyectos_fdi("Rivera")


def test_una_alicuota_finita_pasa_sin_cambios(opp):
    assert h.proyectos_fdi("Rivera")["alicuota_pct"] == 5.1
