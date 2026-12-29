"""`precio_racion`, offline: fixture reconstruida de la hoja ESPAÑOL del 18/12/2026."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest
from uydatos import camara_raciones

from mcp_uruguay import cache
from mcp_uruguay import herramientas as h

FIXTURE = Path(__file__).parent / "fixtures" / "camara_raciones.xlsx"


@pytest.fixture
def raciones(monkeypatch):
    bajadas: list[Path] = []

    def falso(destino: Path, url=None) -> Path:
        bajadas.append(destino)
        shutil.copy(FIXTURE, destino)
        return destino

    monkeypatch.setattr(camara_raciones, "descargar", falso)
    return bajadas


def test_sin_fecha_devuelve_la_ultima(raciones):
    r = h.precio_racion()
    assert r["fecha"] == "2026-12-18"
    assert len(r["raciones"]) == 20
    ternero = next(x for x in r["raciones"] if x["producto"] == "TERNEROS RECRIA")
    assert ternero["precio_usd_kg"] == pytest.approx(0.337)
    assert r["fuente"] and r["bajado"] and r["nota"]


def test_filtra_por_producto(raciones):
    r = h.precio_racion(producto="lecheras")
    nombres = {x["producto"] for x in r["raciones"]}
    assert nombres == {"LECHERAS", "LECHERAS DE ALTO RENDIMIENTO"}


def test_cero_publicado_no_es_precio(raciones):
    r = h.precio_racion("2026-11-27", "CARNEROS")
    (fila,) = r["raciones"]
    assert fila["estado"] == "cero" and fila["precio_usd_kg"] is None


@pytest.mark.parametrize(
    ("argumentos", "motivo"),
    [
        ({"fecha": "2020-01-01"}, "va de 2024-12-27"),
        ({"fecha": "18/12/2026"}, "AAAA-MM-DD"),
        ({"producto": "no existe"}, "ningún producto"),
    ],
)
def test_lo_que_no_se_puede_responder_se_rechaza_con_motivo(raciones, argumentos, motivo):
    with pytest.raises(ValueError, match=motivo):
        h.precio_racion(**argumentos)


def test_la_copia_se_reusa_y_se_anota_en_la_procedencia(raciones, cache_temporal):
    h.precio_racion()
    with cache.vigilar_procedencia() as copias:
        h.precio_racion("2026-12-18")
    assert len(raciones) == 1
    (copia,) = copias
    assert copia["archivo"] == "camara/raciones.xlsx"
    assert copia["bytes"] == (cache_temporal / "camara" / "raciones.xlsx").stat().st_size
