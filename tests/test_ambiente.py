"""`avisos_inumet` y `rios_del_pais`, sin red: las respuestas son las que dieron las APIs el 09/12/2026."""

from __future__ import annotations

import shutil
from datetime import date
from pathlib import Path

import pytest
from uydatos import dinagua, inumet_avisos

from mcp_uruguay import herramientas as h

FIXTURES = Path(__file__).parent / "fixtures"
HOY = date(2026, 12, 9)


@pytest.fixture
def apis(monkeypatch):
    """Reemplaza las tres descargas por las copias de la forma real y cuenta cuántas se pidieron."""
    bajadas: list[str] = []

    def falso(nombre: str, fixture: str):
        def bajar(destino: Path) -> Path:
            bajadas.append(nombre)
            shutil.copy(FIXTURES / fixture, destino)
            return destino

        return bajar

    monkeypatch.setattr(dinagua, "descargar_datos", falso("datos", "dinagua_datos.json"))
    monkeypatch.setattr(dinagua, "descargar_reservas", falso("reservas", "dinagua_reservas.json"))
    monkeypatch.setattr(inumet_avisos, "descargar", falso("avisos", "inumet_avisos.json"))
    return bajadas


# --- avisos_inumet -------------------------------------------------------------------------------------


def test_los_avisos_traen_fechas_texto_y_vigencia(apis):
    r = h.avisos_inumet(hoy=HOY)
    assert r["vigentes"] == 1
    (a,) = r["avisos"]
    assert (a["emitido"], a["vence"], a["vigente"]) == ("2026-12-08", "2026-12-10", True)
    assert a["titulo"] == "Precipitaciones puntualmente copiosas y vientos fuertes"
    assert a["parrafos"] and all(isinstance(p, str) and p for p in a["parrafos"])
    assert r["fuente"] == h.FUENTE_AVISOS
    assert "no reemplaza el aviso oficial" in r["nota"]


def test_un_aviso_vencido_se_lista_pero_no_cuenta_como_vigente(apis):
    r = h.avisos_inumet(hoy=date(2026, 12, 11))
    assert r["vigentes"] == 0
    assert [a["vigente"] for a in r["avisos"]] == [False]


def test_los_avisos_se_sirven_de_la_copia_dentro_del_ttl(apis):
    h.avisos_inumet(hoy=HOY)
    h.avisos_inumet(hoy=HOY)
    assert apis == ["avisos"]


# --- rios_del_pais -------------------------------------------------------------------------------------


def test_una_estacion_por_nombre_trae_ultima_lectura_atraso_y_dias(apis):
    r = h.rios_del_pais(buscar="carmelo", hoy=HOY)
    assert r["variable"] == "nivel" and r["encontradas"] == 1
    (e,) = r["estaciones"]
    assert (e["proveedor"], e["nombre"], e["unidad"]) == ("DINAGUA", "CARMELO (ATRACADERO)", "m")
    assert e["ultima"] == {"fecha": "2026-12-09", "hora": "03:00", "valor": 1.36}
    assert e["dias_de_atraso"] == 0
    assert e["con_valor"] <= e["lecturas"] and e["por_dia"]
    assert e["minimo"] <= e["ultima"]["valor"] <= e["maximo"]
    assert r["ventana"]["hasta"] == "2026-12-09"


def test_el_dia_cortado_de_la_ventana_no_se_presenta_como_dia_entero(apis):
    (e,) = h.rios_del_pais(buscar="carmelo", hoy=HOY)["estaciones"]
    assert sum(d["lecturas"] for d in e["por_dia"]) == e["con_valor"]
    assert "cortados" in h.rios_del_pais(buscar="carmelo", hoy=HOY)["nota"]


def test_la_variacion_a_24_horas_es_la_ultima_menos_la_de_hace_un_dia(apis):
    (e,) = h.rios_del_pais(buscar="carmelo", hoy=HOY)["estaciones"]
    lecturas = dinagua.leer_datos(FIXTURES / "dinagua_datos.json")["nivel"]
    lecturas = next(x for x in lecturas if x["nombre"] == "CARMELO (ATRACADERO)")["lecturas"]
    ayer = next(x for x in lecturas if (x["fecha"], x["hora"]) == ("2026-12-08", "03:00"))
    assert e["variacion_24h"] == round(1.36 - ayer["valor"], 3)


def test_el_caudal_sale_en_metros_cubicos_por_segundo(apis):
    r = h.rios_del_pais(variable="caudal", buscar="fray marcos", hoy=HOY)
    assert {e["proveedor"] for e in r["estaciones"]} == {"DINAGUA", "cessQ"}
    assert {e["unidad"] for e in r["estaciones"]} == {"m3/s"}  # tal cual la publica la fuente
    assert r["conflictos"] == 1  # la lectura de cessQ que dos trozos traían con valor distinto


def test_las_mas_cercanas_traen_distancia_y_van_de_cerca_a_lejos(apis):
    r = h.rios_del_pais(lat=-34.0, lon=-58.3, cantidad=3, hoy=HOY)
    km = [e["distancia_km"] for e in r["estaciones"]]
    assert len(km) == 3 and km == sorted(km)


def test_filtrar_por_proveedor_y_por_nombre_se_combinan(apis):
    r = h.rios_del_pais(proveedor="ctm", buscar="arapey", hoy=HOY)
    assert [e["nombre"] for e in r["estaciones"]] == ["ARAPEY CHICO"]


def test_las_reservas_traen_la_ultima_con_valor_y_el_sin_dato_sale_null(apis):
    r = h.rios_del_pais(variable="reservas", hoy=HOY)
    assert r["estaciones"] == [] and [x["nombre"] for x in r["reservas"]] == [
        "Represa Paso Severino",
        "Represa Canelón Grande",
    ]
    assert r["sin_dato"] > 0
    for reserva in r["reservas"]:
        for param, ultima in reserva["ultima"].items():
            assert ultima is None or ultima["valor"] is not None, param
        assert all(p["valor"] != -999.0 for serie in reserva["parametros"].values() for p in serie)


def test_las_reservas_se_filtran_por_nombre(apis):
    r = h.rios_del_pais(variable="reservas", buscar="severino", hoy=HOY)
    assert [x["nombre"] for x in r["reservas"]] == ["Represa Paso Severino"]


def test_sin_filtro_se_rechaza_y_dice_que_pasar(apis):
    with pytest.raises(ValueError, match="buscar.*lat.*lon.*proveedor"):
        h.rios_del_pais(hoy=HOY)
    assert apis == []  # rechaza antes de bajar 4 MB


def test_un_nombre_sin_coincidencia_se_rechaza_con_ejemplos(apis):
    with pytest.raises(ValueError, match="no coincide.*Algunas: "):
        h.rios_del_pais(buscar="rio negro", hoy=HOY)


def test_un_proveedor_desconocido_lista_los_que_hay(apis):
    with pytest.raises(ValueError, match="proveedor 'xyz'.*CTM"):
        h.rios_del_pais(proveedor="xyz", hoy=HOY)


@pytest.mark.parametrize(
    "argumentos, motivo",
    [
        ({"lat": -34.0}, "lat y lon van juntas"),
        ({"variable": "reservas", "proveedor": "CTM"}, "solo se filtra por `buscar`"),
        ({"variable": "reservas", "buscar": "inexistente"}, "no coincide con ninguna reserva"),
    ],
)
def test_los_pedidos_incoherentes_se_rechazan(apis, argumentos, motivo):
    with pytest.raises(ValueError, match=motivo):
        h.rios_del_pais(hoy=HOY, **argumentos)
