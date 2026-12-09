"""`vencimientos_dgi`, sin red: la página es el bloque real del calendario 2026 de la DGI (09/12/2026)."""

from __future__ import annotations

import shutil
from datetime import date
from pathlib import Path

import pytest
from uydatos import dgi_vencimientos

from mcp_uruguay import herramientas as h

FIXTURE = Path(__file__).parent / "fixtures" / "dgi_vencimientos.html"
HOY = date(2026, 12, 9)


@pytest.fixture
def dgi(monkeypatch):
    bajadas: list[str] = []

    def bajar(destino: Path) -> Path:
        bajadas.append("dgi")
        shutil.copy(FIXTURE, destino)
        return destino

    monkeypatch.setattr(dgi_vencimientos, "descargar", bajar)
    return bajadas


def test_el_vencimiento_cede_de_diciembre_trae_fecha_y_dias_que_faltan(dgi):
    r = h.vencimientos_dgi("2026-12", "cede", hoy=HOY)
    v = r["vencimiento"]
    assert (v["fecha"], v["dias_para_vencer"], v["vencido"], v["resolucion"]) == ("2026-12-22", 13, False, None)
    assert r["seccion"] is None and r["anio"] == 2026
    assert r["fuente"] == h.FUENTE_DGI and "no reemplaza la consulta a la DGI" in r["nota"]


def test_no_cede_es_el_grupo_por_defecto_y_el_mes_es_el_actual(dgi):
    r = h.vencimientos_dgi(hoy=HOY)
    assert r["vencimiento"]["grupo"] == "no_cede" and r["vencimiento"]["mes"] == "2026-12"
    assert r["vencimiento"]["fecha"] == "2026-12-28"


def test_un_vencimiento_prorrogado_trae_su_resolucion_y_el_texto_publicado(dgi):
    v = h.vencimientos_dgi("2026-04", "cede", hoy=HOY)["vencimiento"]
    assert (v["fecha"], v["texto"], v["resolucion"]) == ("2026-04-23", "23(*)", "956/2026")
    assert h.vencimientos_dgi("2026-07", "no_cede", hoy=HOY)["vencimiento"]["resolucion"] == "1721/2026"


def test_un_vencimiento_pasado_sale_vencido_con_dias_negativos(dgi):
    v = h.vencimientos_dgi("2026-11", "entes", hoy=HOY)["vencimiento"]
    assert (v["fecha"], v["vencido"], v["dias_para_vencer"]) == ("2026-11-23", True, -16)


def test_el_dia_del_vencimiento_no_esta_vencido(dgi):
    v = h.vencimientos_dgi("2026-12", "cede", hoy=date(2026, 12, 22))["vencimiento"]
    assert (v["dias_para_vencer"], v["vencido"]) == (0, False)


def test_un_ordinal_entero_trae_sus_tablas_y_notas(dgi):
    r = h.vencimientos_dgi(ordinal=4, hoy=HOY)
    s = r["seccion"]
    assert r["vencimiento"] is None and s["ordinal"] == 4 and s["titulo"].startswith("IVA M")
    filas = s["tablas"][0]["filas"]
    assert (filas[0]["etiqueta"], filas[0]["celdas"][0]["fecha"]) == ("Diciembre 2025", "2026-01-20")
    assert len(r["ordinales"]) == 28


def test_un_ordinal_con_rangos_los_deja_como_texto(dgi):
    celda = h.vencimientos_dgi(ordinal=16, hoy=HOY)["seccion"]["tablas"][0]["filas"][0]["celdas"][0]
    assert (celda["fecha"], celda["texto"]) == (None, "15 de abril al 31 de agosto")


def test_un_ordinal_que_no_existe_lista_los_que_hay(dgi):
    with pytest.raises(ValueError, match="ordinal 99: el calendario trae estos: 1\\. ENTES"):
        h.vencimientos_dgi(ordinal=99, hoy=HOY)


@pytest.mark.parametrize(
    "argumentos, motivo",
    [
        ({"mes": "2025-12"}, "el calendario publicado es el de 2026"),
        ({"mes": "2027-01"}, "el calendario publicado es el de 2026"),
        ({"grupo": "otro"}, "cede, no_cede o entes"),
        ({"ordinal": -1}, "ordinal -1"),
        ({"ordinal": 4, "mes": "2026-12"}, "no se combina con `mes`"),
        ({"mes": "diciembre"}, "mes"),
    ],
)
def test_los_pedidos_incoherentes_se_rechazan(dgi, argumentos, motivo):
    with pytest.raises(ValueError, match=motivo):
        h.vencimientos_dgi(hoy=HOY, **argumentos)


def test_la_pagina_se_sirve_de_la_copia_dentro_del_ttl(dgi):
    h.vencimientos_dgi("2026-12", "cede", hoy=HOY)
    h.vencimientos_dgi("2026-11", "no_cede", hoy=HOY)
    assert dgi == ["dgi"]
