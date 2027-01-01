"""`costo_ute`: bandas y costo de energía del CSV del portal de UTE, sin red.

El CSV es el formato que documenta `uydatos.ute` (Curva de Consumo, período de 1 hora). Los
esperados salen del pliego 2026 y de la lista «Feriados 2026» de UTE, medidos el 2026-12-31.
"""

from __future__ import annotations

from datetime import datetime, timedelta

import anyio
import pytest
from mcp import Client

from mcp_uruguay import herramientas as h
from mcp_uruguay.servidor import servidor

CABECERA = "Fecha Hora;Energia Activa Entrante kWh;Tipo de medida;Energia Reactiva - Q1 kVArh;Tipo de medida"


def _csv(valores: list[float], inicio: datetime = datetime(2026, 2, 13)) -> str:
    """Un CSV del portal con 24 horas por valor diario, desde `inicio` (viernes 13/2/2026 por omisión)."""
    filas = [CABECERA]
    for d, kwh in enumerate(valores):
        for hora in range(24):
            momento = inicio + timedelta(days=d, hours=hora)
            numero = f"{kwh:.2f}".replace(".", ",")
            filas.append(f"{momento:%d-%m-%Y %H:%M:%S};{numero};Real;0;Real")
    return "\n".join(filas) + "\n"


class TestCostoUte:
    def test_bandas_y_tres_tarifas(self):
        # Viernes 13 a lunes 16 de febrero (Carnaval): 1, 1, 1 y 2 kWh por hora.
        r = h.costo_ute(_csv([1.0, 1.0, 1.0, 2.0]))
        assert (r["horas"], r["huecos"], r["completo"]) == (96, 0, True)
        assert (r["desde"], r["hasta"]) == ("2026-02-13T00:00:00", "2026-02-16T23:00:00")
        assert r["bandas_kwh"] == {"punta": 4.0, "llano": 81.0, "valle": 35.0}
        assert r["trt"]["nombre"] == "Tarifa Residencial Triple Horario"
        assert r["trt"]["precios_sin_iva"] == {"punta": 12.034, "llano": 5.172, "valle": 2.443}
        # 4*12,034 + 81*5,172 + 35*2,443 = 552,573 sin IVA; con IVA 22 % sobre los 552,57 redondeados.
        assert (r["trt"]["costo_energia_sin_iva"], r["trt"]["iva"], r["trt"]["costo_energia_con_iva"]) == (
            552.57,
            121.57,
            674.14,
        )
        # 4*12,034 + 116*4,771 = 601,572.
        assert r["trd"]["costo_energia_sin_iva"] == 601.57 and r["trd"]["costo_energia_con_iva"] == 733.92
        # Sin febrero completo, la TRS no se calcula: se dice por qué.
        assert r["trs"] is None and "2026-02" in r["trs_motivo"] and "TRS" in r["trs_motivo"]
        assert r["supuestos"] == []
        assert (r["trt"]["cargo_fijo_sin_iva"], r["trt"]["cargo_potencia_sin_iva"]) == (488.0, 83.2)
        assert r["punta_inicio"] == 18
        assert r["fuente"].startswith("UTE")

    def test_feriados_de_ute_no_los_cinco_pagos(self):
        r = h.costo_ute(_csv([1.0]))
        assert len(r["feriados_2026"]) == 15
        assert "2026-04-02" in r["feriados_2026"] and "2026-04-03" in r["feriados_2026"]
        assert "2026-01-06" in r["feriados_2026"] and "2026-11-02" in r["feriados_2026"]
        assert "2026-04-01" not in r["feriados_2026"]

    def test_trs_con_febrero_completo(self):
        r = h.costo_ute(_csv([1.0] * 28, datetime(2026, 2, 1)))
        # 672 kWh: 100*6,744 + 500*8,452 + 72*10,539 = 5.659,208.
        assert r["trs"] is not None and r["trs"]["costo_energia_sin_iva"] == 5659.21
        assert r["trs"]["costo_energia_con_iva"] == 6904.24
        assert r["supuestos"] and "mes calendario" in r["supuestos"][0]
        assert r["trs_motivo"] is None

    def test_punta_inicio_19_cambia_la_punta(self):
        filas = [CABECERA]
        for hora in range(24):
            filas.append(f"13-02-2026 {hora:02d}:00:00;{hora + 1},00;Real;0;Real")
        r = h.costo_ute("\n".join(filas) + "\n", punta_inicio=19)
        assert r["punta_inicio"] == 19 and r["bandas_kwh"]["punta"] == 86.0  # horas 20 a 23

    def test_huecos_se_informan(self):
        lineas = _csv([1.0]).splitlines()
        sin_mediodia = "\n".join(linea for linea in lineas if "13-02-2026 12:00:00" not in linea) + "\n"
        r = h.costo_ute(sin_mediodia)
        assert (r["horas"], r["huecos"], r["completo"]) == (23, 1, False)

    def test_rechaza_csv_vacio(self):
        with pytest.raises(ValueError, match="consumo_csv vacío"):
            h.costo_ute("   ")

    def test_rechaza_encabezado_desconocido(self):
        with pytest.raises(ValueError, match="columnas inesperadas"):
            h.costo_ute("Fecha Hora;Consumo\n13-02-2026 00:00:00;1,00\n")

    def test_rechaza_horas_fuera_de_2026(self):
        with pytest.raises(ValueError, match="2025-12-31"):
            h.costo_ute(_csv([1.0], datetime(2025, 12, 31)))

    def test_rechaza_hora_repetida(self):
        texto = _csv([1.0])
        linea = texto.splitlines()[1]
        with pytest.raises(ValueError, match="ya estaba en la fila"):
            h.costo_ute(texto + linea + "\n")

    def test_rechaza_el_tope_de_tamano(self):
        with pytest.raises(ValueError, match="tope"):
            h.costo_ute("x" * 2_000_001)


class TestHerramientaMCP:
    def test_por_mcp_trae_bandas_y_procedencia(self):
        async def llamar():
            async with Client(servidor) as c:
                return await c.call_tool("costo_ute", {"consumo_csv": _csv([1.0])})

        r = anyio.run(llamar)
        assert not r.is_error
        d = r.structured_content
        assert d["bandas_kwh"] == {"punta": 4.0, "llano": 13.0, "valle": 7.0}
        assert d["trt"]["costo_energia_sin_iva"] == 132.47  # 4*12,034 + 13*5,172 + 7*2,443
        (bloque,) = d["procedencia"]
        assert bloque["fuente"].startswith("UTE")
        assert bloque["url"] == "https://www.ute.com.uy/sites/default/files/docs/Pliego%20Tarifario%20Enero%202026.pdf"
        assert bloque["periodo"] == "2026-02-13"
        assert bloque["descargado"] is None and "descargado" in bloque["faltantes"]

    def test_por_mcp_un_csv_malo_da_error_con_motivo(self):
        async def llamar():
            async with Client(servidor) as c:
                return await c.call_tool("costo_ute", {"consumo_csv": "no es el csv"})

        r = anyio.run(llamar)
        assert r.is_error and "columnas inesperadas" in r.content[0].text
