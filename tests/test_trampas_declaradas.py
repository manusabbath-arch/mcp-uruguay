"""Responses must not read as complete or current when they are not (issues #62 to #65)."""

from __future__ import annotations

from datetime import date, datetime
from pathlib import Path

import pytest

from mcp_uruguay import cache
from mcp_uruguay.herramientas import ambiente, bps, combustibles, ine, monedas, rio_y_clima

SERIE = [{"periodo": "2026-09", "indice": 1.0}, {"periodo": "2026-10", "indice": 2.0}]


@pytest.fixture
def copia(monkeypatch):
    """Serves `datos` as the cached copy of whatever the tool asks for."""

    def servir(datos):
        monkeypatch.setattr(cache, "archivo", lambda ruta, *a, **k: (datos, Path(ruta)))
        monkeypatch.setattr(cache, "sello", lambda ruta: "2026-12-14T00:00:00-03:00")

    return servir


@pytest.mark.parametrize("herramienta", [monedas.ipc_argentina, monedas.ipca_brasil])
def test_un_rango_que_pasa_lo_publicado_dice_hasta_donde_llega(copia, herramienta):
    copia(SERIE)
    assert "llega a 2026-10" in herramienta("2026-10", "2026-12")["nota"]
    assert "llega a 2026-10" not in herramienta("2026-09", "2026-10")["nota"]


def test_desempleo_dice_hasta_donde_llega(copia):
    serie = {
        "zona": "total_pais",
        "frecuencia": "mensual",
        "zona_etiqueta": "Total país",
        "puntos": [{"periodo": "2026-10", "tasa": 7.0}],
    }
    copia({"series": [serie], "notas": []})
    assert "llega a 2026-10" in ine.desempleo_ine(desde="2026-10", hasta="2026-12")["nota"]
    assert "llega a 2026-10" not in ine.desempleo_ine(desde="2026-10", hasta="2026-10")["nota"]


def test_cotizacion_mensual_dice_que_un_hasta_futuro_se_recorta(monkeypatch):
    monkeypatch.setattr(cache, "bcu_serie", lambda *a, **k: ({date(2026, 12, 1): 40.0}, "2026-12-14T00:00:00-03:00"))
    r = monedas.cotizacion_mensual("USD", "2026-12", "2027-06", hoy=date(2026, 12, 14))
    assert "posterior a hoy" in r["nota"]
    r = monedas.cotizacion_mensual("USD", "2026-12", "2026-12", hoy=date(2026, 12, 14))
    assert "posterior a hoy" not in r["nota"]


def _ventas(anio, mes):
    return {
        "anio": anio,
        "mes": mes,
        "linea": "GAS OIL",
        "familia": "F",
        "unidad": "m3",
        "mercado": "INTERNO",
        "bandera": "B/E",
        "cantidad": 1.0,
    }


def test_ventas_dice_que_faltan_incluye_lo_que_corto_el_rango(copia):
    copia([_ventas(2025, 11), _ventas(2025, 12), *[_ventas(2026, m) for m in (1, 2, 3, 5, 6)]])
    r = combustibles.ventas_combustible(linea="GAS OIL", desde="2025-11", hasta="2026-05")
    assert "fuera del rango" in r["nota"]
    assert "fuera del rango" not in combustibles.ventas_combustible(linea="GAS OIL")["nota"]


def test_ancap_dice_el_ultimo_mes_con_precio(copia, monkeypatch):
    copia([])
    fila = {"producto": "GASOIL", "unidad": "$/lt"}
    serie = [{**fila, "anio": 2026, "mes": 7, "precio": 58.0}, {**fila, "anio": 2026, "mes": 8, "precio": None}]
    monkeypatch.setattr(combustibles.ancap, "serie_mensual", lambda p: serie)
    assert "último mes con precio: 2026-07" in combustibles.combustible_ancap(producto="GASOIL")["nota"]


def test_bps_dice_que_la_fecha_de_subida_no_es_la_de_la_copia(copia, monkeypatch):
    copia({})
    monkeypatch.setattr(
        bps.bps_observatorio,
        "indicador",
        lambda d: {
            "nombre": "n",
            "descripcion": "d",
            "columnas": [],
            "filas": [],
            "fecha_upload": "06/03/2024",
            "archivos": [],
            "filtro_sexo": False,
            "filtro_departamento": False,
        },
    )
    assert "06/03/2024" in bps.bps_indicador(2)["nota"]


def test_observaciones_dice_hasta_donde_llega_la_copia(monkeypatch):
    monkeypatch.setattr(rio_y_clima, "_inumet", lambda v: ([], Path("x"), 0))
    monkeypatch.setattr(cache, "sello", lambda ruta: "2026-12-14T00:00:00-03:00")
    monkeypatch.setattr(rio_y_clima.inumet, "serie_diaria", lambda *a: [])
    monkeypatch.setattr(
        rio_y_clima.inumet,
        "resumen",
        lambda s: {"estaciones": {rio_y_clima.inumet.ESTACIONES[0]: {"ultima": date(2026, 12, 13)}}},
    )
    r = rio_y_clima.observaciones_inumet(
        variable="temperatura",
        estacion=rio_y_clima.inumet.ESTACIONES[0],
        desde="2027-06-01",
        hasta="2027-06-05",
        agregacion="max",
    )
    assert "datos hasta 2026-12-13" in r["nota"]


def test_nivel_rio_avisa_que_el_ultimo_dia_esta_en_curso(monkeypatch):
    lecturas = [{"fecha": datetime(2026, 12, d, 0, 15), "H": float(d), "Q": None} for d in (13, 14)]
    monkeypatch.setattr(rio_y_clima, "_estacion", lambda e: {"id": 1, "nombre": "Salto"})
    monkeypatch.setattr(
        rio_y_clima,
        "_lecturas",
        lambda e, ini, fin, hoy: ([f for f in lecturas if f["fecha"].date() <= fin], "2026-12-14T00:44:00-03:00"),
    )
    hoy = date(2026, 12, 14)
    assert "día en curso" in rio_y_clima.nivel_rio(hoy=hoy)["nota"]
    assert "día en curso" not in rio_y_clima.nivel_rio(hasta="2026-12-13", hoy=hoy)["nota"]


def test_rios_dice_que_los_contadores_son_de_toda_la_api(copia):
    estacion = {
        "proveedor": "UTE",
        "id": "1",
        "nombre": "Paso",
        "lat": None,
        "lon": None,
        "unidad": "m",
        "lecturas": [],
    }
    copia({"nivel": [estacion], "caudal": [], "conflictos": 11, "sin_dato": 0})
    assert "toda la API" in ambiente.rios_del_pais(variable="nivel", buscar="paso")["nota"]


def test_un_aviso_vencido_se_dice(copia, monkeypatch):
    aviso = {"emitido": date(2026, 12, 8), "vence": date(2026, 12, 10), "titulo": "t", "parrafos": []}
    copia([aviso])
    monkeypatch.setattr(ambiente.inumet_avisos, "vigentes", lambda a, h: [])
    assert "vencidos en la lista: 1" in ambiente.avisos_inumet(hoy=date(2026, 12, 14))["nota"]


@pytest.mark.parametrize("herramienta", [monedas.ipc_argentina, monedas.ipca_brasil])
def test_un_rango_anterior_a_la_serie_dice_desde_donde_va(copia, herramienta):
    copia(SERIE)
    assert "arranca en 2026-09" in herramienta("2026-01", "2026-10")["nota"]
    assert "arranca en" not in herramienta("2026-09", "2026-10")["nota"]


def test_desempleo_dice_desde_donde_va(copia):
    serie = {
        "zona": "total_pais",
        "frecuencia": "mensual",
        "zona_etiqueta": "Total país",
        "puntos": [{"periodo": "2026-10", "tasa": 7.0}],
    }
    copia({"series": [serie], "notas": []})
    assert "arranca en 2026-10" in ine.desempleo_ine(desde="2026-01", hasta="2026-10")["nota"]


def test_cotizacion_mensual_cita_el_ultimo_mes_con_datos(monkeypatch):
    monkeypatch.setattr(cache, "bcu_serie", lambda *a, **k: ({date(2026, 12, 1): 40.0}, "2027-01-01T00:00:00-03:00"))
    r = monedas.cotizacion_mensual("USD", "2026-12", "2027-06", hoy=date(2027, 1, 1))
    assert "llega a 2026-12" in r["nota"]


def test_desempleo_trimestral_desordenado_no_contradice_los_datos(copia):
    serie = {
        "zona": "total_pais",
        "frecuencia": "trimestral",
        "zona_etiqueta": "Total país",
        "puntos": [{"periodo": "2026-T4", "tasa": 7.0}, {"periodo": "2026-T3", "tasa": 7.1}],
    }
    copia({"series": [serie], "notas": []})
    nota = ine.desempleo_ine(periodicidad="trimestral", desde="2026-T3", hasta="2026-T4")["nota"]
    assert "lo posterior no está" not in nota and "lo anterior no está" not in nota


def test_desempleo_sin_fechas_elige_el_ultimo_periodo_y_no_la_ultima_fila(copia):
    """Con la planilla desordenada, «el último publicado» es T4 aunque T3 venga después."""
    serie = {
        "zona": "total_pais",
        "frecuencia": "trimestral",
        "zona_etiqueta": "Total país",
        "puntos": [{"periodo": "2026-T4", "tasa": 7.0}, {"periodo": "2026-T3", "tasa": 7.1}],
    }
    copia({"series": [serie], "notas": []})
    r = ine.desempleo_ine(periodicidad="trimestral")
    assert [p["periodo"] for p in r["puntos"]] == ["2026-T4"]


def test_desempleo_sin_datos_dice_el_rango_real_aunque_la_planilla_este_desordenada(copia):
    serie = {
        "zona": "total_pais",
        "frecuencia": "trimestral",
        "zona_etiqueta": "Total país",
        "puntos": [{"periodo": "2026-T4", "tasa": 7.0}, {"periodo": "2026-T3", "tasa": 7.1}],
    }
    copia({"series": [serie], "notas": []})
    with pytest.raises(ValueError, match="la serie va de 2026-T3 a 2026-T4"):
        ine.desempleo_ine(periodicidad="trimestral", desde="2025-T1", hasta="2025-T4")
