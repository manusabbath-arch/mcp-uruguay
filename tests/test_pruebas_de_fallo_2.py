"""Segunda ronda del informe «Pruebas de fallo del MCP» (08/12/2026): invariantes y casos límite, sin red."""

from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path

import pytest
from conftest import BcuFalso
from mcp import Client
from test_limites import _cuadrado, _escribir, sin_descargas_censo  # noqa: F401  (fixture autouse)
from test_ose_ina import InaFalso
from uydatos import bcu, red

from mcp_uruguay import herramientas as h
from mcp_uruguay.servidor import servidor

HOY = date(2026, 12, 8)


# --- localidad: las 19 capitales -------------------------------------------------------------------


def test_las_capitales_que_la_capa_no_marca_salen_como_capital(cache_temporal):
    """La capa del INE marca `capital` en 13 de las 19 (medido el 08/12/2026): Maldonado, Rivera, Tacuarembó,
    Melo, Artigas y Durazno vienen en false. Una capital departamental no es un dato que se mida."""

    def loc(cod, nombre, depto, capital):
        props = {"DEPTO": cod // 1000, "CODLOC": cod, "NOMBDEPTO": depto, "NOMBLOC": nombre, "capital": capital}
        props |= {"pob_tot_23": 1000, "viv_tot_23": 300}
        return {
            "type": "Feature",
            "properties": props,
            "geometry": {"type": "MultiPolygon", "coordinates": _cuadrado(-55, -34, 0.05)},
        }

    _escribir(
        cache_temporal / "limites" / "localidades.geojson",
        [
            loc(10020, "MALDONADO", "MALDONADO", False),
            loc(4020, "MELO", "CERRO LARGO", False),
            loc(15120, "SALTO", "SALTO", True),
            loc(10120, "SAN CARLOS", "MALDONADO", False),
        ],
    )
    capital = {x["nombre"]: x["capital"] for x in h.localidad(cantidad=10)["localidades"]}
    assert capital == {"Maldonado": True, "Melo": True, "Salto": True, "San Carlos": False}


def test_la_tabla_de_capitales_tiene_las_19():
    from mcp_uruguay.herramientas import territorio

    assert len(territorio.CAPITALES) == 19
    assert len({dep for dep, _ in territorio.CAPITALES}) == 19


# --- nivel_rio_ina: meses cortados y huecos ---------------------------------------------------------


class TestMesesYHuecosIna:
    def test_un_mes_cortado_por_el_rango_no_sale_como_completo(self, monkeypatch):
        """Junio de 1992 pedido hasta el 15 daba 23.829 m³/s y el mes entero 17.646: sin marca, se lee como el mes."""
        InaFalso(monkeypatch)
        r = h.nivel_rio_ina("Concordia", "Q", "1991-03-10", "1992-06-15", hoy=HOY)
        puntos = {p["periodo"]: p for p in r["puntos"]}
        assert puntos["1991-03"]["completo"] is False and puntos["1992-06"]["completo"] is False
        assert puntos["1991-04"]["completo"] is True
        # `pocos_dias` no lo ve: dentro del rango, junio de 1992 tiene dato en 15 de 15 días pedidos.
        assert "pocos_dias" not in puntos["1992-06"]
        assert "1991-03" in r["nota"] and "completo" in r["nota"]

    def test_un_anio_cortado_tampoco(self, monkeypatch):
        InaFalso(monkeypatch)
        r = h.nivel_rio_ina("Concordia", "Q", "1991-03-10", "1992-06-15", hoy=HOY, agregacion="anual")
        assert [(p["periodo"], p["completo"]) for p in r["puntos"]] == [("1991", False), ("1992", False)]

    def test_el_mes_en_curso_no_esta_completo(self, monkeypatch):
        InaFalso(monkeypatch, ultimo=HOY)
        r = h.nivel_rio_ina("Concordia", "H", "2025-01-01", hoy=HOY)
        assert r["puntos"][-1]["periodo"] == "2026-12" and r["puntos"][-1]["completo"] is False

    def test_los_huecos_se_resumen(self, monkeypatch):
        """Antes había que detectarlos por las fechas que faltaban."""
        InaFalso(monkeypatch)
        original = red.bajar

        def con_hueco(url, destino):
            original(url, destino)
            lineas = Path(destino).read_text(encoding="utf-8").splitlines()
            # Fuera del 10 al 24 de octubre: 15 días sin fila.
            fuera = {(date(2026, 10, 10) + timedelta(days=i)).isoformat() for i in range(15)}
            Path(destino).write_text(
                "\n".join(x for x in lineas if x.split(",")[3][:10] not in fuera) + "\n", encoding="utf-8"
            )
            return Path(destino)

        monkeypatch.setattr(red, "bajar", con_hueco)
        r = h.nivel_rio_ina("Concordia", "H", "2026-10-01", "2026-10-27", hoy=date(2026, 10, 27))
        c = r["cobertura"]
        assert (c["dias_pedidos"], c["dias_con_dato"]) == (27, 12)
        assert c["huecos"] == [{"desde": "2026-10-10", "hasta": "2026-10-24", "dias": 15}]

    def test_sin_huecos_la_lista_va_vacia(self, monkeypatch):
        InaFalso(monkeypatch)
        r = h.nivel_rio_ina(hoy=date(2026, 10, 27))
        assert r["cobertura"]["huecos"] == [] and r["cobertura"]["dias_pedidos"] == 31


# --- pesos_constantes y variacion_real: solo los meses usados ---------------------------------------


class TestSoloLosMesesUsados:
    """Comparar enero de 2020 con octubre de 2026 bajaba y citaba los 82 archivos mensuales intermedios."""

    @pytest.fixture
    def falso(self, monkeypatch):
        f = BcuFalso(valor=lambda d: 4.0 + (d.year - 2020) + d.month / 100, hasta=HOY)
        monkeypatch.setattr(bcu, "descargar", f)
        return f

    def test_pesos_constantes(self, falso):
        h.pesos_constantes({"2020-01": 1000.0}, "2026-10", hoy=HOY)
        assert sorted(falso.bajadas) == ["2020-01", "2026-10"]

    def test_variacion_real(self, falso):
        r = h.variacion_real(1000, "2020-01", 1500, "2026-10", hoy=HOY)
        assert sorted(falso.bajadas) == ["2020-01", "2026-10"]
        assert r["indice"]["2020-01"] == pytest.approx(4.01)

    @pytest.mark.anyio
    async def test_la_procedencia_cita_solo_esos_meses(self, falso):
        async with Client(servidor) as c:
            r = await c.call_tool("pesos_constantes", {"montos": {"2020-01": 1000}, "base": "2026-10"})
        assert not r.is_error
        archivos = sorted(
            a["archivo"]
            for p in r.structured_content["procedencia"]
            for a in p.get("archivos") or ([p] if p.get("archivo") else [])
        )
        assert archivos == ["bcu/9800_2020-01.xml", "bcu/9800_2026-10.xml"]


# --- tamaño de la respuesta -------------------------------------------------------------------------


@pytest.mark.anyio
async def test_el_texto_de_la_respuesta_va_sin_sangria():
    """La sangría era el 38 % de una respuesta larga (medido en caudal mensual: 104 KB contra 65 KB)."""
    async with Client(servidor) as c:
        r = await c.call_tool("semana", {"fecha": "2026-10-09"})
    texto = r.content[0].text
    assert "\n" not in texto
    assert json.loads(texto) == r.structured_content
