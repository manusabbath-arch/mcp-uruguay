"""`adjudicaciones_recientes` y `adjudicacion`, sin red. Las fuentes se reemplazan por respuestas armadas."""

from __future__ import annotations

from datetime import date, datetime
from pathlib import Path

import pytest
from uydatos import arce_adjudicaciones

from mcp_uruguay import cache
from mcp_uruguay import herramientas as h

INCISOS = {3: "Ministerio de Defensa Nacional", 80: "Intendencia de Artigas", 88: "Intendencia de Maldonado"}


def _pub(n: int, dia: int) -> dict:
    return {
        "id": str(n),
        "procedimiento": f"Compra Directa {n}/2026",
        "organismo": "Intendencia de Maldonado",
        "unidad": "Intendencia de Maldonado",
        "objeto": f"Objeto {n}",
        "publicado": f"2026-12-{dia:02d}T10:00",
        "url": f"https://www.comprasestatales.gub.uy/consultas/detalle/id/{n}",
    }


@pytest.fixture
def arce(monkeypatch):
    pedidos: list = []
    estado = {"publicaciones": [_pub(1, 11), _pub(2, 10), _pub(3, 9)]}

    def descargar(destino: Path, inciso=None, desde=None, hasta=None) -> Path:
        pedidos.append((inciso, desde, hasta))
        destino.write_text("rss", encoding="utf-8")
        return destino

    def incisos(destino: Path) -> Path:
        destino.write_text("form", encoding="utf-8")
        return destino

    detalle = {
        "id": "1375153",
        "procedimiento": "Licitación Abreviada 52/2026",
        "organismo": "Intendencia de Maldonado",
        "unidad": "Intendencia de Maldonado",
        "publicado": "2026-12-09",
        "resolucion": "Adjudicada totalmente",
        "resolucion_numero": "10950/2026",
        "fecha": "2026-11-06",
        "fecha_tipo": "resolucion",
        "monto_total": {"moneda": "UYU", "importe": 361.45},
        "participantes": [{"tipo": "RUT", "documento": "210000000010", "nombre": "VIGILA SA"}],
        "items": [
            {
                "numero": 1,
                "descripcion": "SERVICIO DE VIGILANCIA",
                "articulo": "3960",
                "proveedor": {"nombre": "VIGILA SA", "tipo": "RUT", "documento": "210000000010"},
                "variacion": None,
                "cantidad": 1.0,
                "unidad": "HORA",
                "moneda": "UYU",
                "precio_unitario_sin_impuestos": 296.2704,
                "total_con_impuestos": 361.45,
            }
        ],
    }

    def bajar_detalle(id_compra: str, destino: Path) -> Path:
        pedidos.append(("detalle", id_compra))
        destino.write_text("html", encoding="utf-8")
        return destino

    monkeypatch.setattr(arce_adjudicaciones, "descargar", descargar)
    monkeypatch.setattr(arce_adjudicaciones, "leer", lambda ruta: estado["publicaciones"])
    monkeypatch.setattr(arce_adjudicaciones, "descargar_incisos", incisos)
    monkeypatch.setattr(arce_adjudicaciones, "leer_incisos", lambda ruta: INCISOS)
    monkeypatch.setattr(arce_adjudicaciones, "descargar_detalle", bajar_detalle)
    monkeypatch.setattr(arce_adjudicaciones, "leer_detalle", lambda ruta: detalle)
    monkeypatch.setattr(cache, "hoy", lambda: date(2026, 12, 14))
    monkeypatch.setattr(cache, "ahora", lambda: datetime(2026, 12, 14, 12, 0, tzinfo=cache._zona()))
    return {"pedidos": pedidos, "estado": estado, "detalle": detalle}


def test_el_organismo_se_traduce_al_inciso_y_el_rango_por_defecto_es_30_dias(arce):
    r = h.adjudicaciones_recientes(organismo="intendencia de maldonado")
    assert arce["pedidos"] == [(88, date(2026, 11, 14), date(2026, 12, 14))]
    assert r["inciso"] == 88 and r["total"] == 3
    assert (r["publicado_desde"], r["publicado_hasta"]) == ("2026-11-14", "2026-12-14")
    assert [x["id"] for x in r["adjudicaciones"]] == ["1", "2", "3"]
    assert r["truncada"] is False and "aviso" not in r


def test_un_organismo_desconocido_se_rechaza_con_parecidos(arce):
    with pytest.raises(ValueError, match="Intendencia de Artigas"):
        h.adjudicaciones_recientes(organismo="Intendencia de Artigaz")


def test_mil_es_el_tope_de_arce_y_se_avisa(arce):
    arce["estado"]["publicaciones"] = [_pub(n, 10) for n in range(arce_adjudicaciones.TOPE_RSS)]
    r = h.adjudicaciones_recientes(inciso=3, publicado_desde="2026-01-01")
    assert r["truncada"] is True and "1000" in r["aviso"].replace(".", "")


def test_pagina_con_desde_y_siguiente(arce):
    primera = h.adjudicaciones_recientes(inciso=88, cantidad=2)
    assert primera["siguiente"] == 2
    assert [x["id"] for x in h.adjudicaciones_recientes(inciso=88, cantidad=2, desde=2)["adjudicaciones"]] == ["3"]


@pytest.mark.parametrize(
    "argumentos",
    [
        {},
        {"organismo": "Intendencia de Maldonado", "inciso": 88},
        {"inciso": 88, "publicado_desde": "2026-12-10", "publicado_hasta": "2026-12-01"},
        {"inciso": 88, "publicado_hasta": "2026-12-20"},
        {"inciso": 88, "publicado_desde": "2025-01-01"},
        {"inciso": 88, "cantidad": 51},
        {"inciso": 88, "desde": -1},
    ],
)
def test_argumentos_fuera_de_contrato_se_rechazan(arce, argumentos):
    with pytest.raises(ValueError):
        h.adjudicaciones_recientes(**argumentos)


def test_el_detalle_avisa_cuando_el_monto_es_una_tarifa(arce):
    r = h.adjudicacion("1375153")
    assert arce["pedidos"] == [("detalle", "1375153")]
    assert r["monto_total"] == {"moneda": "UYU", "importe": 361.45}
    assert r["items"][0]["unidad"] == "HORA"
    assert "HORA" in r["aviso"] and "tarifa" in r["aviso"]


def test_con_una_sola_unidad_de_tiempo_el_aviso_no_asegura_que_sea_una_tarifa(arce):
    """La compra 1396874 es 1 HORA a $ 30.866: puede ser el total cargado como una hora."""
    aviso = h.adjudicacion("1375153")["aviso"]
    assert "puede ser" in aviso
    assert "no el total del contrato" not in aviso


def test_con_la_cantidad_publicada_el_monto_es_el_total_y_no_avisa(arce):
    """La compra 1352439: 24 MENSUAL y 60 HORA suman, con IVA, el monto que publica ARCE."""
    base = arce["detalle"]["items"][0]
    arce["detalle"]["monto_total"]["importe"] = 1380727.68
    arce["detalle"]["items"] = [
        {**base, "cantidad": 24.0, "unidad": "MENSUAL", "total_con_impuestos": 1229057.28},
        {
            **base,
            "numero": 2,
            "cantidad": 60.0,
            "precio_unitario_sin_impuestos": 2072.0,
            "total_con_impuestos": 151670.4,
        },
    ]
    assert "aviso" not in h.adjudicacion("1352439")


def test_el_aviso_cuenta_solo_los_items_de_una_unidad_de_tiempo(arce):
    base = arce["detalle"]["items"][0]
    arce["detalle"]["items"] = [base, {**base, "numero": 2, "cantidad": 60.0, "unidad": "DIA"}]
    aviso = h.adjudicacion("1375153")["aviso"]
    assert aviso.startswith("1 de 2 ") and "HORA" in aviso and "DIA" not in aviso


@pytest.mark.parametrize("unidad", ["MENSUAL", "ANUAL"])
def test_un_item_por_un_mes_o_un_anio_tambien_avisa(arce, unidad):
    """ARCE escribe el abono como MENSUAL o ANUAL: con cantidad 1 tiene la misma duda que 1 HORA."""
    item = arce["detalle"]["items"][0]
    item["unidad"] = unidad
    assert f"1 {unidad}" in h.adjudicacion("1375153")["aviso"]
    item["cantidad"] = 12.0
    assert "aviso" not in h.adjudicacion("1375153")


def test_un_detalle_por_unidades_no_avisa(arce):
    arce["detalle"]["items"][0]["unidad"] = "UNIDAD"
    assert "aviso" not in h.adjudicacion("1375153")


@pytest.mark.parametrize("malo", ["", "../x", "abc", "1371708/../../"])
def test_un_id_que_no_es_de_arce_no_sale_a_la_red(arce, malo):
    with pytest.raises(ValueError):
        h.adjudicacion(malo)
    assert arce["pedidos"] == []


def test_el_rechazo_de_la_fuente_no_expone_el_archivo_temporal(arce, monkeypatch):
    """Medido por stdio el 14/12/2026: el error traía «.999999999.html.aed45719.nuevo», el nombre del
    temporal de la caché."""

    def rechaza(ruta):
        raise arce_adjudicaciones.AdjudicacionInvalida(f"{ruta.name}: no es una página de detalle de ARCE")

    monkeypatch.setattr(arce_adjudicaciones, "leer_detalle", rechaza)
    with pytest.raises(ValueError) as e:
        h.adjudicacion("999999999")
    assert ".nuevo" not in str(e.value) and ".html" not in str(e.value)
    assert "999999999" in str(e.value) and "no es una página de detalle" in str(e.value)
