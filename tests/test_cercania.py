"""Tests de `cercania`: lo mas cercano a un punto de Montevideo, sin red, con un CSV sintetico."""

from __future__ import annotations

import pytest
from uydatos import espacios_culturales as ec

from mcp_uruguay import herramientas as h

CABECERA = ",".join(ec.COLUMNAS)
VIANA = "Biblioteca,IM,Biblioteca Javier de Viana,Grecia 3190,,,,,A,-34.8941009,-56.24716034"
CERRO = "Museo,IM,Museo del Cerro,Cerro 1,,,,,A,-34.8800000,-56.2600000"
DESCENTRALIZADO = "Espacio descentralizado,IM,Espacio Casavalle,X 1,,,,,D,-34.8700000,-56.1500000"


@pytest.fixture
def capa_cultura(monkeypatch):
    csv = "\r\n".join([CABECERA, VIANA, CERRO, DESCENTRALIZADO]) + "\r\n"

    def bajar(destino):
        destino.write_bytes(csv.encode("utf-8"))
        return destino

    monkeypatch.setattr(ec, "descargar", bajar)


def test_devuelve_lo_mas_cercano_con_distancia_y_fuente(capa_cultura):
    r = h.cercania(-34.8941, -56.2471, "cultura", cantidad=2)
    assert [x["nombre"] for x in r["resultados"]] == ["Biblioteca Javier de Viana", "Museo del Cerro"]
    assert r["resultados"][0]["distancia_km"] < 0.1
    assert r["resultados"][0]["lat"] == pytest.approx(-34.8941009)
    assert "Intendencia de Montevideo" in r["fuente"]
    assert r["bajado"]


def test_filtra_por_tipo_y_lo_dice(capa_cultura):
    r = h.cercania(-34.8941, -56.2471, "cultura", tipo="museo")
    assert [x["nombre"] for x in r["resultados"]] == ["Museo del Cerro"]
    assert r["tipo"] == "Museo"


def test_sin_tipo_avisa_que_los_descentralizados_dominan_y_lista_los_tipos(capa_cultura):
    r = h.cercania(-34.8941, -56.2471, "cultura")
    assert r["tipos_disponibles"] == ["Biblioteca", "Espacio descentralizado", "Museo"]
    assert "descentralizados" in r["nota"]
    assert "agenda" in r["nota"]


def test_un_tipo_que_no_existe_se_rechaza_diciendo_cuales_hay(capa_cultura):
    with pytest.raises(ValueError, match="Biblioteca, Espacio descentralizado, Museo"):
        h.cercania(-34.8941, -56.2471, "cultura", tipo="Cine")


def test_un_punto_fuera_de_montevideo_se_rechaza(capa_cultura):
    with pytest.raises(ValueError, match="Montevideo"):
        h.cercania(-31.39, -57.96, "cultura")


def test_una_capa_que_no_existe_se_rechaza_diciendo_cuales_hay(capa_cultura):
    with pytest.raises(ValueError, match="cultura"):
        h.cercania(-34.9, -56.2, "recarga_stm")


def test_la_cantidad_fuera_de_rango_se_rechaza(capa_cultura):
    with pytest.raises(ValueError, match="cantidad"):
        h.cercania(-34.9, -56.2, "cultura", cantidad=0)


def test_un_punto_fuera_de_montevideo_se_rechaza_sin_salir_a_la_red(monkeypatch):
    """Revision del 2026-12-10: validaba despues de bajar, y con el catalogo caido un pedido invalido
    contestaba un error de red en vez del motivo."""

    def caido(destino):
        raise OSError("catalogo caido")

    monkeypatch.setattr(ec, "descargar", caido)
    with pytest.raises(ValueError, match="Montevideo"):
        h.cercania(-31.39, -57.96, "cultura")


def test_no_recorta_por_radio_en_silencio(monkeypatch):
    """Revision del 2026-12-10: un resultado a mas de 30 km se descartaba sin aviso y la lista parecia completa.
    Dentro de la caja de Montevideo se devuelven los `cantidad` pedidos, cada uno con su distancia."""
    lejos = "Museo,IM,Museo del Oeste,X 1,,,,,A,-34.72,-56.45"
    cerca = "Museo,IM,Museo del Centro,X 2,,,,,A,-34.9,-56.2"
    csv = "\r\n".join([CABECERA, cerca, lejos]) + "\r\n"
    monkeypatch.setattr(ec, "descargar", lambda d: d.write_bytes(csv.encode("utf-8")) or d)
    r = h.cercania(-35.05, -55.95, "cultura", tipo="Museo", cantidad=2)
    assert len(r["resultados"]) == 2
    assert r["resultados"][1]["distancia_km"] > 30
