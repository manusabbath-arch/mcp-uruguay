"""Guardas de finitud en la aritmética monetaria, sin red.

Dos fallas medidas por la auditoría de 2026: con entradas **finitas** los intermedios se desbordan.

- ``pesos_constantes(montos={'2026-01': 1e308}, base='2026-03')``: ``monto * UI(base)`` supera el
  máximo float y el producto queda en ``inf``; la respuesta sale con ``null`` donde el esquema
  declara ``number`` y el SDK aborta con ``RuntimeError``, no con un error de herramienta.
- ``variacion_real(monto_inicial=1e-308, ..., monto_final=1e308, ...)``: ``monto_final /
  monto_inicial`` desborda a ``inf`` y ``(inf - 1) * 100`` deja ``null`` en la respuesta.

La entrada finita más grande o más chica que Python puede representar tiene que rechazarse con un
error de herramienta con motivo (``is_error=True``), no con una respuesta de éxito llena de ``null``
ni con una excepción del SDK. Las operaciones ordinarias quedan igual: se prueban aquí mismo el
mismo mes, un período histórico y la herramienta hermana, con sus valores y metadatos intactos.

NaN e ``inf`` como entrada no llegan por JSON (el transporte los convierte en ``null`` y el esquema
los rechaza antes de la herramienta), así que la guarda directa de no finitos se prueba llamando a
la función, agrupada en ``TestEntradaNoFinitaDirecta``: es una defensa del cuerpo, no un camino
público.
"""

from __future__ import annotations

from datetime import date

import pytest
from conftest import BcuFalso
from mcp import Client
from uydatos import bcu

from mcp_uruguay import herramientas as h
from mcp_uruguay.servidor import servidor

pytestmark = pytest.mark.anyio

HOY = date(2026, 10, 9)  # viernes

#: La UI promedio de cada mes en el BCU falso. Un valor > 1 hace que ``monto * UI(base) / UI(mes)``
#: desborde con un monto del orden de ``1e308``; el cociente ``UI(final) / UI(inicial)`` es modesto.
_UI = {1: 6.0, 2: 6.1, 3: 6.3, 4: 6.4}


@pytest.fixture
def bcu_falso(monkeypatch):
    """El BCU publica un promedio de UI por mes; se reemplaza la descarga, no el cálculo."""
    falso = BcuFalso(valor=lambda d: _UI[d.month], hasta=HOY)
    monkeypatch.setattr(bcu, "descargar", falso)
    return falso


def _texto(respuesta) -> str:
    return respuesta.content[0].text if respuesta.content else ""


class TestPesosConstantesFinita:
    async def test_desborde_de_intermedio_es_error_de_herramienta_no_null(self, bcu_falso):
        """El monto es finito y el esquema lo acepta; el intermedio ``1e308 * 6.3`` no cabe en float.

        Antes de la guarda: respuesta de éxito con ``montos_en_pesos_de_la_base`` en ``null`` y
        ``RuntimeError`` del SDK por el ``structuredContent`` inválido.
        """
        async with Client(servidor) as c:
            r = await c.call_tool("pesos_constantes", {"montos": {"2026-01": 1e308}, "base": "2026-03"})
        assert r.is_error, "un resultado monetario no representable es un rechazo, no un éxito con null"
        assert "1e+308" in _texto(r) or "represent" in _texto(r).lower()

    async def test_el_mismo_mes_no_cambia_y_conserva_metadatos(self, bcu_falso):
        async with Client(servidor) as c:
            r = await c.call_tool("pesos_constantes", {"montos": {"2026-03": 1000.0}, "base": "2026-03"})
        assert not r.is_error
        datos = r.structured_content
        assert datos["montos_en_pesos_de_la_base"] == {"2026-03": 1000.0}
        assert datos["ui_promedio_usada"] == {"2026-03": 6.3}
        assert datos["base"] == "2026-03"
        assert datos["bajado"] and datos["fuente"].startswith("Banco Central del Uruguay")
        assert datos["metodo"].startswith("monto x UI(base) / UI(mes)")

    async def test_un_mes_historico_mantiene_el_valor_redondeado(self, bcu_falso):
        async with Client(servidor) as c:
            r = await c.call_tool("pesos_constantes", {"montos": {"2026-01": 100.0}, "base": "2026-04"})
        assert not r.is_error
        # 100 * 6.4 / 6.0 = 106,666... -> 106.67 al redondear a dos decimales (sin cambios).
        assert r.structured_content["montos_en_pesos_de_la_base"] == {"2026-01": 106.67}

    async def test_un_monto_finito_grande_pero_representable_pasa(self, bcu_falso):
        """No se pone un tope arbitrario: si el resultado cabe en float, la operación es válida."""
        async with Client(servidor) as c:
            r = await c.call_tool("pesos_constantes", {"montos": {"2026-01": 1e300}, "base": "2026-01"})
        assert not r.is_error
        assert r.structured_content["montos_en_pesos_de_la_base"] == {"2026-01": 1e300}


class TestVariacionRealFinita:
    async def test_desborde_del_cociente_es_error_de_herramienta_no_null(self, bcu_falso):
        """``1e308 / 1e-308`` desborda a ``inf``: antes salía éxito con ``variacion_real_pct = null``."""
        async with Client(servidor) as c:
            r = await c.call_tool(
                "variacion_real",
                {
                    "monto_inicial": 1e-308,
                    "mes_inicial": "2026-03",
                    "monto_final": 1e308,
                    "mes_final": "2026-03",
                },
            )
        assert r.is_error, "un cociente no representable es un rechazo, no un éxito con null"
        assert "represent" in _texto(r).lower() or "1e+308" in _texto(r)

    async def test_desborde_al_calcular_el_porcentaje_es_error_no_null(self, bcu_falso):
        """El cociente ``1e307 / 1.0`` es finito, pero ``(1e307 - 1) * 100`` desborda a ``inf``.

        El desborde ocurre al multiplicar por 100 para el porcentaje, no en el cociente: antes la
        respuesta salía con éxito y ``variacion_real_pct = null``, y el SDK abortaba con
        ``RuntimeError`` de ``structuredContent`` inválido.
        """
        async with Client(servidor) as c:
            r = await c.call_tool(
                "variacion_real",
                {
                    "monto_inicial": 1.0,
                    "mes_inicial": "2025-03",
                    "monto_final": 1e307,
                    "mes_final": "2025-03",
                },
            )
        assert r.is_error, "un porcentaje no representable es un rechazo, no un éxito con null"
        assert "represent" in _texto(r).lower() or "1e+307" in _texto(r) or "inf" in _texto(r)

    async def test_el_mismo_mes_no_cambia_y_conserva_metadatos(self, bcu_falso):
        async with Client(servidor) as c:
            r = await c.call_tool(
                "variacion_real",
                {
                    "monto_inicial": 100.0,
                    "mes_inicial": "2026-03",
                    "monto_final": 100.0,
                    "mes_final": "2026-03",
                },
            )
        assert not r.is_error
        datos = r.structured_content
        assert datos["variacion_nominal_pct"] == 0.0
        assert datos["inflacion_del_periodo_pct"] == 0.0
        assert datos["variacion_real_pct"] == 0.0
        assert datos["monto_inicial_en_moneda_final"] == 100.0
        assert datos["moneda"] == "pesos uruguayos"
        assert datos["indice"]["2026-03"] == 6.3

    async def test_un_periodo_historico_mantiene_la_variacion_real(self, bcu_falso):
        async with Client(servidor) as c:
            r = await c.call_tool(
                "variacion_real",
                {
                    "monto_inicial": 100.0,
                    "mes_inicial": "2026-01",
                    "monto_final": 110.0,
                    "mes_final": "2026-03",
                    "indice": "UI",
                },
            )
        assert not r.is_error
        datos = r.structured_content
        # inflación de período = 6.3 / 6.0 - 1 = 5 %; nominal = 10 %; real = 1.10 / 1.05 - 1.
        assert datos["inflacion_del_periodo_pct"] == pytest.approx(5.0)
        assert datos["variacion_nominal_pct"] == pytest.approx(10.0)
        assert datos["variacion_real_pct"] == pytest.approx(4.7619, abs=1e-3)


class TestSiblingsSinCambios:
    """Las herramientas hermanas del mismo módulo no cambian de contrato."""

    async def test_cotizacion_mensual_sigue_promediando(self, bcu_falso):
        async with Client(servidor) as c:
            r = await c.call_tool("cotizacion_mensual", {"moneda": "UI", "desde": "2026-02", "hasta": "2026-03"})
        assert not r.is_error
        meses = r.structured_content["meses"]
        assert [m["promedio"] for m in meses] == pytest.approx([_UI[2], _UI[3]])
        assert all(m["completo"] for m in meses)

    async def test_cotizacion_de_un_dia_sigue_en_pesos(self, bcu_falso):
        async with Client(servidor) as c:
            r = await c.call_tool("cotizacion", {"moneda": "UI", "fecha": "2026-03-02"})
        assert not r.is_error
        assert r.structured_content["valor_en_pesos"] == pytest.approx(_UI[3])


class TestRechazosQueYaExistian:
    """Los errores previos por argumento siguen saliendo como error con motivo."""

    async def test_montos_vacio(self, bcu_falso):
        async with Client(servidor) as c:
            r = await c.call_tool("pesos_constantes", {"montos": {}, "base": "2026-03"})
        assert r.is_error
        assert "vacío" in _texto(r)

    async def test_mes_invalido(self, bcu_falso):
        async with Client(servidor) as c:
            r = await c.call_tool("pesos_constantes", {"montos": {"2026-13": 1.0}, "base": "2026-03"})
        assert r.is_error
        assert "AAAA-MM" in _texto(r)

    async def test_monto_inicial_cero(self, bcu_falso):
        async with Client(servidor) as c:
            r = await c.call_tool(
                "variacion_real",
                {
                    "monto_inicial": 0.0,
                    "mes_inicial": "2026-03",
                    "monto_final": 10.0,
                    "mes_final": "2026-03",
                },
            )
        assert r.is_error
        assert "cero" in _texto(r)


class TestEntradaNoFinitaDirecta:
    """NaN e ``inf`` no cruzan el transporte JSON; la guarda del cuerpo se prueba llamando directo.

    Distinción: los casos de arriba son públicos (``Client`` y esquema de entrada); estos invocan la
    función porque el JSON no puede cargar un no finito. La guarda directa no usa un marcador nuevo
    (no hay ``markers`` propios autorizados); el nombre de la clase es la distinción. Ambos deben
    rechazar con ``ValueError`` (el decorador lo convierte en ``ToolError`` con el motivo).
    """

    def test_pesos_constantes_rechaza_monto_no_finito(self, bcu_falso):
        with pytest.raises(ValueError, match="finit"):
            h.pesos_constantes({"2026-01": float("inf")}, "2026-03", hoy=HOY)

    def test_pesos_constantes_rechaza_nan(self, bcu_falso):
        with pytest.raises(ValueError, match="finit"):
            h.pesos_constantes({"2026-01": float("nan")}, "2026-03", hoy=HOY)

    def test_variacion_real_rechaza_monto_inicial_no_finito(self, bcu_falso):
        with pytest.raises(ValueError, match="finit"):
            h.variacion_real(float("inf"), "2026-03", 10.0, "2026-03", hoy=HOY)

    def test_variacion_real_rechaza_monto_final_nan(self, bcu_falso):
        with pytest.raises(ValueError, match="finit"):
            h.variacion_real(10.0, "2026-03", float("nan"), "2026-03", hoy=HOY)
