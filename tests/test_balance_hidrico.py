"""`balance_hidrico`, offline: los CSV de la grilla de INIA-GRAS del 2026-12-13."""

from __future__ import annotations

import shutil
from datetime import date
from pathlib import Path

import pytest
from uydatos import inia_grilla

from mcp_uruguay import cache
from mcp_uruguay import herramientas as h

FIXTURES = Path(__file__).parent / "fixtures"

SALTO = (-31.39, -57.96)


@pytest.fixture
def grilla(monkeypatch):
    bajadas: list[tuple[str, int]] = []

    def falso(variable: str, anio: int, destino: Path, url=None) -> Path:
        bajadas.append((variable, anio))
        shutil.copy(FIXTURES / f"inia_grilla_{variable}_{anio}.csv", destino)
        return destino

    monkeypatch.setattr(inia_grilla, "descargar", falso)
    return bajadas


@pytest.fixture
def hoy_2026(monkeypatch):
    monkeypatch.setattr(cache, "hoy", lambda: date(2026, 12, 13))


def test_sin_anio_usa_el_ultimo_cerrado(grilla, hoy_2026):
    r = h.balance_hidrico(*SALTO)
    assert (r["variable"], r["anio"], r["unidad"]) == ("ibh", 2025, "% (ETR/ETP x 100)")
    assert len(r["meses"]) == 12 and r["meses"][0]["mes"] == "2025-01"
    assert r["celda"] == {"lat": -31.33349999785424, "lon": -58.0, "id": 54, "distancia_km": 7.34}
    assert r["meses"][0]["promedio"] == 31.8
    assert [d["decada"] for d in r["meses"][0]["decadas"]] == [1, 2, 3]
    assert all(isinstance(d["valor"], float) and round(d["valor"], 1) == d["valor"] for d in r["meses"][0]["decadas"])
    assert r["fuente"] and r["bajado"] and r["nota"]


def test_un_punto_devuelve_su_celda_mas_cercana(grilla):
    r = h.balance_hidrico(-34.9, -56.2, "ibh", 2025)
    assert r["celda"]["distancia_km"] < inia_grilla.DISTANCIA_MAXIMA_KM
    assert r["celda"]["id"] != 54


def test_el_anio_en_curso_trae_los_meses_cerrados_y_avisa_del_que_falta(grilla, hoy_2026):
    r = h.balance_hidrico(*SALTO, anio=2026)
    assert [m["mes"] for m in r["meses"]] == [f"2026-{m:02d}" for m in range(1, 12)]
    assert "2026-12" in r["nota"] and "a medio publicar" in r["nota"]


def test_un_anio_cerrado_no_avisa_de_meses_parciales(grilla, hoy_2026):
    assert "a medio publicar" not in h.balance_hidrico(*SALTO, anio=2025)["nota"]


def test_sin_ningun_mes_cerrado_se_rechaza(grilla, hoy_2026, monkeypatch):
    """En enero el archivo puede traer solo el mes a medias: una lista vacía parecería «sin datos»."""
    leer = inia_grilla.leer

    def solo_parcial(ruta, variable, anio):
        return {**leer(ruta, variable, anio), "meses": [], "meses_parciales": {"2026-01": ["d1"]}}

    monkeypatch.setattr(inia_grilla, "leer", solo_parcial)
    with pytest.raises(ValueError, match="2026-01"):
        h.balance_hidrico(*SALTO, anio=2026)


@pytest.mark.parametrize(
    ("argumentos", "motivo"),
    [
        ({"variable": "etp", "anio": 2025}, "variable"),
        ({"anio": 2027}, "todavía no se publicó"),
        ({"anio": 1999}, "empieza en 2000"),
        ({"lat": 0.0, "lon": 0.0, "anio": 2025}, "fuera de la grilla"),
        ({"lat": -91.0, "lon": 0.0, "anio": 2025}, "coordenadas imposibles"),
    ],
)
def test_lo_que_no_se_puede_responder_se_rechaza_con_motivo(grilla, hoy_2026, argumentos, motivo):
    puntos = {"lat": argumentos.pop("lat", SALTO[0]), "lon": argumentos.pop("lon", SALTO[1])}
    with pytest.raises(ValueError, match=motivo):
        h.balance_hidrico(**puntos, **argumentos)


def test_la_copia_se_reusa_y_se_anota_en_la_procedencia(grilla, cache_temporal):
    h.balance_hidrico(*SALTO, "ibh", 2025)
    with cache.vigilar_procedencia() as copias:
        h.balance_hidrico(-34.9, -56.2, "ibh", 2025)
    assert grilla == [("ibh", 2025)]
    (copia,) = copias
    assert copia["archivo"] == "inia_grilla/ibh_2025.csv"
    assert copia["bytes"] == (cache_temporal / "inia_grilla" / "ibh_2025.csv").stat().st_size


def _catalogo_sin_el_archivo(variable: str, anio: int, destino: Path, url=None) -> Path:
    raise inia_grilla.GrillaInvalida(
        f"inia-{variable}-por-grilla: 0 recursos con el archivo inia_gras_{variable}{anio}.csv "
        f"(hay ['inia_gras_pad{anio}.csv']): un recurso del catálogo puede apuntar al archivo de otra variable"
    )


def test_un_archivo_que_el_catalogo_no_publica_es_ausencia_de_la_fuente_y_no_del_pedido(hoy_2026, monkeypatch):
    """ANR 2022, el 2026-12-26: el recurso del catálogo apunta al CSV de PAD. El pedido es válido."""
    monkeypatch.setattr(inia_grilla, "descargar", _catalogo_sin_el_archivo)
    with pytest.raises(cache.SinDatos, match="INIA no publica hoy ANR de 2022"):
        h.balance_hidrico(*SALTO, variable="anr", anio=2022)


def test_con_copia_propia_un_catalogo_roto_sirve_la_copia(grilla, hoy_2026, monkeypatch):
    primera = h.balance_hidrico(*SALTO, anio=2025)
    monkeypatch.setattr(inia_grilla, "descargar", _catalogo_sin_el_archivo)
    monkeypatch.setattr(cache, "vencido", lambda *a, **k: True)
    assert h.balance_hidrico(*SALTO, anio=2025)["meses"] == primera["meses"]
