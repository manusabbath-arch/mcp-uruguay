"""`comun`: los ayudantes de fechas y el comparador sin tildes que comparten las herramientas.

El módulo no registra ninguna herramienta propia: su cara visible son `_fecha`, `_mes` y
`_sin_tildes`, y los mensajes de error con que rechazan llegan tal cual al cliente MCP a
través de las herramientas que los usan.
"""

from __future__ import annotations

from datetime import date

import pytest

from mcp_uruguay import herramientas as h
from mcp_uruguay.herramientas import comun


class TestFecha:
    def test_acepta_aaaa_mm_dd_y_saca_espacios(self):
        assert comun._fecha(" 2026-10-09 ", "fecha") == date(2026, 10, 9)

    def test_acepta_la_forma_local_dd_mm_aaaa(self):
        assert comun._fecha("09/10/2026", "fecha") == date(2026, 10, 9)

    def test_rechaza_lo_que_no_es_fecha_diciendo_el_campo(self):
        with pytest.raises(ValueError, match="desde: '09/13/2026' no es una fecha AAAA-MM-DD ni DD/MM/AAAA"):
            comun._fecha("09/13/2026", "desde")

    def test_rechaza_un_dia_que_no_existe(self):
        with pytest.raises(ValueError, match="no es una fecha AAAA-MM-DD"):
            comun._fecha("2026-02-30", "fecha")


class TestMes:
    def test_acepta_aaaa_mm_y_saca_espacios(self):
        assert comun._mes(" 2026-10 ", "desde") == date(2026, 10, 1)

    def test_rechaza_una_fecha_completa(self):
        with pytest.raises(ValueError, match="no es un mes AAAA-MM"):
            comun._mes("2026-10-09", "hasta")

    def test_rechaza_un_mes_que_no_existe(self):
        with pytest.raises(ValueError, match="no es un mes AAAA-MM"):
            comun._mes("2026-13", "desde")

    def test_rechaza_otro_separador(self):
        with pytest.raises(ValueError, match="hasta: '2026/10' no es un mes AAAA-MM"):
            comun._mes("2026/10", "hasta")


class TestSinTildes:
    def test_quita_tildes_y_pasa_a_mayusculas(self):
        assert comun._sin_tildes("Tacuarembó") == "TACUAREMBO"
        assert comun._sin_tildes("paysandú") == "PAYSANDU"
        assert comun._sin_tildes("Río Negro") == "RIO NEGRO"

    def test_saca_espacios_de_los_extremos(self):
        assert comun._sin_tildes("  salto  ") == "SALTO"


class TestComoLoVeElCliente:
    def test_el_mensaje_de_comun_llega_como_respuesta_de_la_herramienta(self):
        """La herramienta rechaza con el mensaje de `_mes` antes de tocar la red o la caché."""
        with pytest.raises(ValueError, match="desde: '2026/10' no es un mes AAAA-MM"):
            h.cotizacion_mensual("USD", "2026/10", "2026-12")


class TestNombrePropio:
    def test_un_nombre_de_la_capa_se_lee_como_se_escribe(self):
        """Las capas del INE traen PAYSANDU en mayúsculas; un nombre propio no se lee así."""
        assert comun._nombre_propio("PAYSANDU") == "Paysandu"
        assert comun._nombre_propio("SAN JOSE DE MAYO") == "San Jose de Mayo"
        assert comun._nombre_propio("JOSE BATLLE Y ORDOÑEZ") == "Jose Batlle y Ordoñez"
        assert comun._nombre_propio("MONTEVIDEO") == "Montevideo"

    def test_un_nombre_ya_escrito_no_se_toca(self):
        assert comun._nombre_propio("Salto") == "Salto"
        assert comun._nombre_propio("Flores") == "Flores"
        assert comun._nombre_propio("") == ""
