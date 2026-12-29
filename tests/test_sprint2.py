"""Sprint 2: vocabulario de fechas, catálogos, serie genérica, lista de montos y candidatos."""

from __future__ import annotations

import json
import shutil
from datetime import date
from pathlib import Path

import pytest

from mcp_uruguay import cache
from mcp_uruguay import herramientas as h
from mcp_uruguay.herramientas import monedas, rio_y_clima

FIXTURES = Path(__file__).parent / "fixtures"


def _geojson_localidades(ruta: Path, localidades: list[tuple[str, str, float, float]]) -> None:
    features = []
    for nombre, depto, lat, lon in localidades:
        lon0, lat0 = lon - 0.05, lat - 0.05
        anillo = [
            [lon0, lat0],
            [lon0 + 0.1, lat0],
            [lon0 + 0.1, lat0 + 0.1],
            [lon0, lat0 + 0.1],
            [lon0, lat0],
        ]
        features.append(
            {
                "type": "Feature",
                "properties": {
                    "CODLOC": 1,
                    "NOMBLOC": nombre,
                    "NOMBDEPTO": depto,
                    "pob_tot_23": 1000,
                    "viv_tot_23": 300,
                    "capital": True,
                },
                "geometry": {"type": "MultiPolygon", "coordinates": [[anillo]]},
            }
        )
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(json.dumps({"type": "FeatureCollection", "features": features}), encoding="utf-8")


# --- 3.1/3.2 fechas relativas y rangos de un lado ----------------------------------------------------


def test_feriados_acepta_fecha_y_ayer(monkeypatch):
    monkeypatch.setattr(cache, "hoy", lambda: date(2026, 1, 2))
    r = h.feriados(fecha="ayer")
    assert (r["desde"], r["hasta"]) == ("2026-01-01", "2026-01-01")
    assert [f["fecha"] for f in r["feriados"]] == ["2026-01-01"]


def test_feriados_ultimo_habil_salta_feriado_y_fin_de_semana(monkeypatch):
    monkeypatch.setattr(cache, "hoy", lambda: date(2026, 12, 25))  # viernes feriado
    r = h.feriados(desde="ultimo_habil", hasta="hoy")
    ini = date.fromisoformat(r["desde"])
    assert r["desde"] == "2026-12-24" and ini.weekday() < 5
    assert r["desde"] != "2026-12-25"  # el feriado no cuenta como día hábil


def test_clima_con_desde_solo_llega_al_ultimo_dato(monkeypatch):
    serie = [{"fecha": date(2026, 1, 1)}, {"fecha": date(2026, 1, 31)}]
    monkeypatch.setattr(rio_y_clima, "_clima", lambda: (serie, "2026-01-31T10:00-03:00"))
    capturado = {}
    monkeypatch.setattr(
        rio_y_clima,
        "clima_salto",
        lambda d, h_: capturado.setdefault("rango", (d, h_)) or {"dias": [], "bajado": "x"},
    )
    rio_y_clima.clima(desde="2026-01-10")
    assert capturado["rango"] == ("2026-01-10", "2026-01-31")


def test_clima_con_hasta_solo_empieza_en_el_primer_dato(monkeypatch):
    serie = [{"fecha": date(2026, 1, 1)}, {"fecha": date(2026, 1, 31)}]
    monkeypatch.setattr(rio_y_clima, "_clima", lambda: (serie, "2026-01-31T10:00-03:00"))
    capturado = {}
    monkeypatch.setattr(
        rio_y_clima,
        "clima_salto",
        lambda d, h_: capturado.setdefault("rango", (d, h_)) or {"dias": [], "bajado": "x"},
    )
    rio_y_clima.clima(hasta="2026-01-20")
    assert capturado["rango"] == ("2026-01-01", "2026-01-20")


# --- 3.3 candidatos -----------------------------------------------------------------------------------


def test_estacion_desconocida_da_tres_candidatos_y_no_manda_a_otra_cosa(cache_temporal):
    cache_temporal.mkdir(parents=True, exist_ok=True)
    shutil.copy(FIXTURES / "salto_grande_estaciones_recorte.xml", cache_temporal / "salto_grande.xml")
    with pytest.raises(ValueError) as exc:
        rio_y_clima._estacion("Saltoo")
    texto = str(exc.value)
    assert "Parecidas:" in texto and "Salto" in texto
    assert "catalogo(tipo='estaciones_ctm')" in texto
    assert "estaciones_cercanas" not in texto


# --- 3.4 catálogo y estaciones por lugar --------------------------------------------------------------


def test_catalogo_de_categorias_y_escalas_no_sale_a_la_red():
    escalas = h.catalogo_uy("escalas_ina")
    assert escalas["total"] == 6
    assert {"id": "79", "nombre": "Concordia", "datos": {"variable": "H", "estacion": 79}} in escalas["valores"]
    categorias = h.catalogo_uy("categorias_hacienda")
    assert {v["id"] for v in categorias["valores"]} == {"novillo", "vaca", "vaquillona", "ovinos"}


def test_catalogo_de_estaciones_usa_la_copia(cache_temporal):
    cache_temporal.mkdir(parents=True, exist_ok=True)
    shutil.copy(FIXTURES / "salto_grande_estaciones_recorte.xml", cache_temporal / "salto_grande.xml")
    r = h.catalogo_uy("estaciones_ctm")
    assert r["total"] >= 3 and any(v["nombre"] == "Salto" for v in r["valores"])


def test_estaciones_cercanas_acepta_localidad(cache_temporal):
    cache_temporal.mkdir(parents=True, exist_ok=True)
    shutil.copy(FIXTURES / "salto_grande_estaciones_recorte.xml", cache_temporal / "salto_grande.xml")
    _geojson_localidades(cache_temporal / "limites" / "localidades.geojson", [("SALTO", "SALTO", -31.39, -57.96)])
    r = h.estaciones_cercanas(localidad="Salto", cantidad=2)
    assert r["lugar"]["localidad"] == "Salto" and r["lugar"]["departamento"] == "Salto"
    assert len(r["estaciones"]) == 2
    assert r["estaciones"][0]["distancia_km"] >= 0


# --- 3.5 pesos_constantes con lista y serie genérica --------------------------------------------------


def test_pesos_constantes_acepta_lista_de_mes_y_monto(monkeypatch):
    def falsa(moneda, desde, hasta, hoy=None):
        return {desde.replace(day=15): float(desde.month)}, "2026-01-01T10:00-03:00"

    monkeypatch.setattr(monedas, "_bcu_serie", falsa)
    r = h.pesos_constantes(
        [{"mes": "2025-01", "monto": 1000}, {"mes": "2025-02", "monto": 2000}], "2026-03", hoy=date(2026, 3, 15)
    )
    assert r["montos_en_pesos_de_la_base"]["2025-01"] == pytest.approx(3000.0)
    assert r["montos_en_pesos_de_la_base"]["2025-02"] == pytest.approx(3000.0)


def test_serie_generica_mensual(monkeypatch):
    dias = {date(2026, 1, 2): 1.0, date(2026, 1, 3): 1.2, date(2026, 2, 2): 2.0}
    monkeypatch.setattr(monedas, "_bcu_serie", lambda *a, **k: (dias, "2026-02-10T10:00-03:00"))
    r = h.serie("USD", desde="2026-01", hasta="2026-02", agregacion="mensual", hoy=date(2026, 2, 10))
    assert r["agregacion"] == "mensual" and r["indicador"] == "USD"
    assert r["puntos"][0]["periodo"] == "2026-01" and r["puntos"][0]["valor"] == pytest.approx(1.1)
    assert r["puntos"][1] == {"periodo": "2026-02", "valor": 2.0}


def test_serie_generica_diaria(monkeypatch):
    dias = {date(2026, 1, 2): 1.0, date(2026, 1, 3): 1.2}
    monkeypatch.setattr(monedas, "_bcu_serie", lambda *a, **k: (dias, "2026-01-03T10:00-03:00"))
    r = h.serie("USD", desde="2026-01-02", hasta="2026-01-03", agregacion="diaria", hoy=date(2026, 1, 3))
    assert r["agregacion"] == "diaria" and [p["periodo"] for p in r["puntos"]] == ["2026-01-02", "2026-01-03"]


def test_serie_rechaza_agregacion_desconocida():
    with pytest.raises(ValueError, match="mensual o diaria"):
        h.serie("USD", agregacion="semanal")


def test_todas_las_herramientas_publican_un_ejemplo_de_llamada():
    import anyio
    from mcp import Client

    from mcp_uruguay.servidor import servidor

    async def fichas():
        async with Client(servidor) as c:
            return (await c.list_tools()).tools

    tools = anyio.run(fichas)
    sin_ejemplo = [t.name for t in tools if not (t.input_schema or {}).get("examples")]
    assert not sin_ejemplo, sin_ejemplo
    clima = next(t for t in tools if t.name == "clima")
    assert set(clima.input_schema["examples"][0]) >= {"desde", "hasta", "agregacion"}


def test_clima_con_desde_solo_y_rango_largo_dice_hasta_donde_se_completo(monkeypatch):
    serie = [{"fecha": date(2024, 1, 1)}, {"fecha": date(2026, 1, 31)}]
    monkeypatch.setattr(rio_y_clima, "_clima", lambda: (serie, "2026-01-31T10:00-03:00"))
    with pytest.raises(ValueError, match=r"solo `desde`.*último dato \(2026-01-31\).*762 días.*`hasta`"):
        rio_y_clima.clima(desde="2024-01-01")


def test_clima_con_hasta_solo_y_rango_largo_dice_desde_donde_se_completo(monkeypatch):
    serie = [{"fecha": date(2024, 1, 1)}, {"fecha": date(2026, 1, 31)}]
    monkeypatch.setattr(rio_y_clima, "_clima", lambda: (serie, "2026-01-31T10:00-03:00"))
    with pytest.raises(ValueError, match=r"solo `hasta`.*primer dato \(2024-01-01\).*762 días.*`desde`"):
        rio_y_clima.clima(hasta="2026-01-31")
