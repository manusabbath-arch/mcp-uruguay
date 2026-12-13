"""`capa_geografica` y la cuenca de `ubicar_punto`, sin red: capas sintéticas en la caché.

Ningún nombre de las fixtures sale de la fuente.
"""

from __future__ import annotations

import json

import pytest
from mcp import Client
from uydatos import capas, ideuy

from mcp_uruguay import cache, contrato, precalentar
from mcp_uruguay import herramientas as h
from mcp_uruguay.herramientas import geografia, territorio
from mcp_uruguay.servidor import servidor


def _cuadrado(lon0: float, lat0: float, lado: float = 0.1) -> list:
    return [[[[lon0, lat0], [lon0 + lado, lat0], [lon0 + lado, lat0 + lado], [lon0, lat0 + lado], [lon0, lat0]]]]


def _escribir(cache, capa: str, *elementos: tuple[dict, str, object]) -> None:
    ruta = cache / "capas" / f"{capa}.geojson"
    ruta.parent.mkdir(parents=True, exist_ok=True)
    features = [
        {"type": "Feature", "properties": p, "geometry": {"type": t, "coordinates": c}} for p, t, c in elementos
    ]
    ruta.write_text(
        json.dumps({"type": "FeatureCollection", "totalFeatures": len(features), "features": features}),
        encoding="utf-8",
    )


def _playa(gid: int, nombre: str, depto: str, lon: float, lat: float) -> tuple[dict, str, object]:
    return {"gid": gid, "nombre": nombre, "depto": depto}, "Point", [lon, lat]


def _plano(gid: int, balneario: str, fecha: str | None, lon: float) -> tuple[dict, str, object]:
    props = {
        "gid": gid,
        "balneario": balneario,
        "departamento": "ROCHA          ",
        "fecha_reg": fecha,
        "area_has": 1.0,
    }
    return props, "MultiPolygon", _cuadrado(lon, -34.5)


def _cuenca(codigo: int, campo: str, nombre: str) -> tuple[dict, str, object]:
    props = {"codcuenca": codigo, "area": 100, "cabecera": codigo, campo: nombre}
    return props, "MultiPolygon", _cuadrado(-58.0, -31.5, 0.5)


@pytest.fixture(autouse=True)
def sin_red(monkeypatch):
    def no(capa, destino):
        raise OSError("/ruta/privada: sin red en los tests de unidad")

    monkeypatch.setattr(capas, "descargar", no)
    geografia._leidas.clear()


@pytest.fixture
def playas(cache_temporal):
    _escribir(
        cache_temporal,
        "playas",
        _playa(1, "Playa del Este", "ROCHA", -54.0, -34.5),
        _playa(2, "Playa del Río", "RÍO NEGRO", -58.3, -33.1),
        _playa(3, "Otra", "ROCHA", -53.6, -34.1),
    )


class TestFiltros:
    def test_por_departamento_sin_tildes_ni_mayusculas(self, playas):
        r = h.capa_geografica("playas", departamento="rio negro")
        assert [e["nombre"] for e in r["resultados"]] == ["Playa del Río"]
        assert r["total"] == 1 and r["resultados"][0]["distancia_km"] is None

    def test_por_parte_del_nombre(self, playas):
        assert h.capa_geografica("playas", nombre="del")["total"] == 2

    def test_cantidad_recorta_pero_total_dice_cuantos_hay(self, playas):
        r = h.capa_geografica("playas", cantidad=1)
        assert r["total"] == 3 and len(r["resultados"]) == 1

    def test_con_un_punto_ordena_por_cercania(self, playas):
        r = h.capa_geografica("playas", lat=-34.1, lon=-53.6)
        assert [e["nombre"] for e in r["resultados"]][:2] == ["Otra", "Playa del Este"]
        assert r["resultados"][0]["distancia_km"] == 0.0 and r["resultados"][0]["adentro"] is None

    def test_un_nombre_que_no_esta_da_cero_y_dice_que_no_prueba_que_no_exista(self, playas):
        r = h.capa_geografica("playas", nombre="inexistente")
        assert r["total"] == 0 and "no dice que no exista" in r["nota"]

    @pytest.mark.parametrize(
        "argumentos, motivo",
        [
            ({"departamento": "Narnia"}, "los que hay son"),
            ({"lat": -34.0}, "van juntas"),
            ({"lat": -54.0, "lon": -34.0}, "fuera de Uruguay"),
            ({"cantidad": 101}, "cantidad"),
        ],
    )
    def test_un_pedido_invalido_se_rechaza_antes_de_la_red(self, cache_temporal, argumentos, motivo):
        with pytest.raises(ValueError, match=motivo):
            h.capa_geografica("playas", **argumentos)

    def test_una_capa_sin_departamento_rechaza_el_filtro(self, cache_temporal):
        with pytest.raises(ValueError, match="no trae departamento"):
            h.capa_geografica("lagunas", departamento="Rocha")


def test_los_planos_se_agrupan_por_balneario(cache_temporal):
    _escribir(
        cache_temporal,
        "planos_balnearios",
        _plano(1, "BALNEARIO UNO", "1950-01-01Z", -54.0),
        _plano(2, "BALNEARIO UNO", "1940-01-01Z", -54.2),
        _plano(3, "BALNEARIO DOS", None, -53.6),
    )
    r = h.capa_geografica("planos_balnearios", departamento="Rocha")
    assert r["total"] == 2
    uno = next(e for e in r["resultados"] if e["nombre"] == "BALNEARIO UNO")
    assert uno["datos"] == {"planos": 2, "primer_registro": "1940-01-01", "ultimo_registro": "1950-01-01"}
    assert next(e for e in r["resultados"] if e["nombre"] == "BALNEARIO DOS")["datos"]["primer_registro"] is None


def test_un_punto_adentro_de_un_poligono(cache_temporal):
    props = {
        "cod_ast": 1,
        "nom_ast": "BARRIO DE PRUEBA",
        "tipo": "AI",
        "coddepto": 15,
        "nombloc": "SALTO",
        "obs": None,
    }
    _escribir(cache_temporal, "asentamientos", (props, "MultiPolygon", _cuadrado(-58.0, -31.4)))
    r = h.capa_geografica("asentamientos", lat=-31.35, lon=-57.95)
    assert r["resultados"][0]["adentro"] is True and r["resultados"][0]["distancia_km"] == 0.0
    assert "2014" in r["nota"] and "2014" in r["fuente"]


def test_sin_red_ni_copia_el_error_sube(cache_temporal):
    with pytest.raises(OSError):
        h.capa_geografica("playas")


class TestCuenca:
    @pytest.fixture
    def cuencas(self, cache_temporal):
        _escribir(cache_temporal, "cuencas_1", _cuenca(1, "nombrec1", "Gran cuenca de prueba"))
        _escribir(cache_temporal, "cuencas_3", _cuenca(101, "nombrec3", "Tramo de prueba"))

    def test_adentro(self, cuencas):
        c = geografia.cuenca_del_punto(-31.3, -57.8)
        assert (c["gran_cuenca"], c["tramo"], c["codigo"], c["area_km2"]) == (
            "Gran cuenca de prueba",
            "Tramo de prueba",
            101,
            100,
        )

    def test_fuera_de_toda_cuenca_es_nulo_y_se_dice(self, cuencas):
        c = geografia.cuenca_del_punto(-36.0, -54.0)
        assert c["gran_cuenca"] is None and c["codigo"] is None and "ninguna cuenca" in c["nota"]


@pytest.mark.anyio
async def test_por_el_cliente_la_respuesta_cita_la_capa_que_leyo(playas):
    async with Client(servidor) as c:
        r = await c.call_tool("capa_geografica", {"capa": "playas", "departamento": "Rocha"})
    assert not r.is_error, r.content
    bloques = r.structured_content["procedencia"]
    assert [b["url"] for b in bloques] == [capas.CAPAS["playas"]["url"]]
    assert bloques[0]["archivo"] == "capas/playas.geojson" and len(bloques[0]["sha256"]) == 64


@pytest.mark.red
def test_las_capas_reales_responden(cache_temporal, monkeypatch):
    """Medido el 2026-12-13. `sin_red` se deshace: este sí sale a la red."""
    monkeypatch.undo()
    monkeypatch.setenv("MCP_URUGUAY_CACHE", str(cache_temporal))
    assert h.capa_geografica("playas", departamento="Rocha")["total"] == 68
    assert h.capa_geografica("planos_balnearios", departamento="Rocha")["total"] > 20
    cuenca = geografia.cuenca_del_punto(-31.3833, -57.9667)
    assert cuenca["gran_cuenca"] == "Río Uruguay" and cuenca["codigo"] // 100 == 1


class TestRevision:
    """Los casos que señaló la revisión del PR 52."""

    @pytest.mark.parametrize("geometria", [{"type": "MultiPolygon", "coordinates": []}, {"type": "MultiPolygon"}])
    def test_una_geometria_rota_en_las_cuencas_no_tira_ubicar_punto(self, cache_temporal, monkeypatch, geometria):
        props = {"codcuenca": 1, "area": 1, "cabecera": 1, "nombrec1": "x"}
        ruta = cache_temporal / "capas" / "cuencas_1.geojson"
        ruta.parent.mkdir(parents=True)
        feature = {"type": "Feature", "properties": props, "geometry": geometria}
        ruta.write_text(json.dumps({"type": "FeatureCollection", "features": [feature]}), encoding="utf-8")
        departamento = {"nombre": "Salto", "tipo": "departamento", "codigo": 15, "departamento": "SALTO", "datos": {}}
        area = {**departamento, "bbox": (-59.0, -32.0, -57.0, -31.0), "poligonos": [_cuadrado(-59.0, -32.0, 2.0)[0]]}
        monkeypatch.setattr(territorio, "_capa", lambda capa: ([area], "2026-01-01T00:00-03:00"))
        monkeypatch.setattr(territorio, "_poblacion_oficial", lambda loc: (None, ""))
        monkeypatch.setattr(ideuy, "inversa", lambda *a: [])
        r = h.ubicar_punto(-31.4, -57.9)
        assert r["cuenca"] is None and r["departamento"]["nombre"] == "Salto"
        assert "no cumple el formato" in r["nota"]

    def test_vaciar_la_memoria_durante_la_lectura_no_rompe_la_consulta(self, playas, monkeypatch):
        monkeypatch.setattr(cache, "anotar_lectura", lambda *a, **k: geografia._leidas.clear())
        assert h.capa_geografica("playas")["total"] == 3

    def test_la_distancia_tambien_mide_al_borde_de_un_hueco(self):
        exterior = [(-58.0, -32.0), (-56.0, -32.0), (-56.0, -30.0), (-58.0, -30.0), (-58.0, -32.0)]
        hueco = [(-57.5, -31.5), (-56.5, -31.5), (-56.5, -30.5), (-57.5, -30.5), (-57.5, -31.5)]
        e = {"bbox": (-58.0, -32.0, -56.0, -30.0), "poligonos": [[exterior, hueco]]}
        adentro, km = geografia._distancia(e, -31.49, -57.49)
        assert adentro is False and km < 2

    @pytest.mark.parametrize("campo", ["nombre", "departamento"])
    def test_un_filtro_que_queda_vacio_al_normalizar_se_rechaza(self, playas, campo):
        with pytest.raises(ValueError, match=campo):
            h.capa_geografica("playas", **{campo: "東京"})

    def test_los_asentamientos_declaran_su_periodo(self):
        (cita,) = contrato.ESPECIFICACIONES["capa_geografica"]({}, {"capa": "asentamientos"})
        assert cita.periodo == "2014"
        (cita,) = contrato.ESPECIFICACIONES["capa_geografica"]({}, {"capa": "playas"})
        assert cita.periodo is None

    def test_precalentar_informa_por_separado_las_capas_de_cuencas(self, monkeypatch):
        pedidas = []
        monkeypatch.setattr(h, "capa_geografica", lambda capa, **k: pedidas.append(capa))
        for nombre, tarea in precalentar._tareas():
            if nombre == "capa_geografica":
                tarea()
        assert pedidas == ["cuencas_1", "cuencas_3"]
