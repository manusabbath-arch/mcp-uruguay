"""The dollar series `cotizacion` and `cotizacion_mensual` can read, without network."""

from __future__ import annotations

from datetime import date

import pytest
from conftest import BcuFalso
from mcp import Client
from uydatos import bcu

from mcp_uruguay import herramientas as h
from mcp_uruguay.servidor import servidor

HOY = date(2026, 10, 9)
SERIES = [
    ("billete", 2225, "DLS. USA BILLETE"),
    ("cable", 2224, "DLS. USA CABLE"),
    ("promedio_fondo", 2230, "DLS.PROMED.FONDO"),
]
VALORES = {2225: 40.0, 2224: 41.0, 2230: 42.0}


class PorMoneda(BcuFalso):
    """Each BCU code publishes its own value, so a crossed series is visible."""

    def __call__(self, moneda, desde, hasta, destino):
        self.valor = lambda d: VALORES.get(moneda, 10.0)
        return super().__call__(moneda, desde, hasta, destino)


@pytest.fixture(autouse=True)
def bcu_falso(monkeypatch):
    monkeypatch.setattr(bcu, "descargar", PorMoneda())


@pytest.mark.parametrize("serie,codigo,nombre", SERIES)
def test_cada_serie_lee_su_codigo_y_se_nombra(serie, codigo, nombre, cache_temporal):
    r = h.cotizacion("USD", "2026-09-04", serie_dolar=serie, hoy=HOY)
    assert (r["valor_en_pesos"], r["nombre_bcu"]) == (VALORES[codigo], nombre)
    assert f"«{nombre}»" in r["nota"]
    assert (cache_temporal / "bcu" / f"{codigo}_2026-09.xml").exists()


@pytest.mark.parametrize("serie,codigo,nombre", SERIES)
def test_el_promedio_mensual_usa_la_serie_pedida(serie, codigo, nombre):
    r = h.cotizacion_mensual("USD", "2026-09", "2026-09", serie_dolar=serie, hoy=HOY)
    assert (r["meses"][0]["promedio"], r["nombre_bcu"]) == (VALORES[codigo], nombre)


def test_sin_serie_la_respuesta_es_la_de_billete():
    assert h.cotizacion("USD", "2026-09-04", hoy=HOY) == h.cotizacion(
        "USD", "2026-09-04", serie_dolar="billete", hoy=HOY
    )
    assert h.cotizacion("USD", "2026-09-04", hoy=HOY)["nombre_bcu"] == "DLS. USA BILLETE"
    assert h.cotizacion_mensual("USD", "2026-09", "2026-09", hoy=HOY)["nombre_bcu"] == "DLS. USA BILLETE"


@pytest.mark.parametrize(
    "llamada",
    [
        lambda **k: h.cotizacion("USD", "2026-09-04", hoy=HOY, **k),
        lambda **k: h.cotizacion_mensual("USD", "2026-09", "2026-09", hoy=HOY, **k),
    ],
)
def test_una_serie_desconocida_dice_cuales_hay(llamada):
    with pytest.raises(ValueError, match="billete, cable, promedio_fondo"):
        llamada(serie_dolar="interbancario")


def test_una_serie_de_dolar_no_se_acepta_para_otra_moneda():
    with pytest.raises(ValueError, match="solo.*USD"):
        h.cotizacion("UI", "2026-09-04", serie_dolar="cable", hoy=HOY)
    assert h.cotizacion("BRL", "2026-09-04", serie_dolar="billete", hoy=HOY)["nombre_bcu"] == "REAL BILLETE"


@pytest.mark.anyio
async def test_por_mcp_la_serie_viaja_y_la_desconocida_lista_las_validas():
    async with Client(servidor) as cliente:
        bien = await cliente.call_tool("cotizacion", {"moneda": "USD", "fecha": "2026-09-04", "serie_dolar": "cable"})
        mal = await cliente.call_tool(
            "cotizacion", {"moneda": "USD", "fecha": "2026-09-04", "serie_dolar": "interbancario"}
        )
    assert not bien.is_error and bien.structured_content["nombre_bcu"] == "DLS. USA CABLE"
    assert bien.structured_content["procedencia"][0]["archivo"] == "bcu/2224_2026-09.xml"
    texto = mal.content[0].text
    assert mal.is_error and all(s in texto for s, _, _ in SERIES)
    # The reason is the server's own, in Spanish, not the validator's.
    assert "las válidas son" in texto and "validation error" not in texto
