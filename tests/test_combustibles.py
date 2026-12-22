"""`combustible_ancap` (precios ANCAP) y `ventas_combustible` (volúmenes), sin red: CSV sembrados.

Los archivos reales son un log de publicaciones apiladas con coma decimal y `S/C` por «sin
cotización»; las ventas suman banderas, mezclan unidades y tienen huecos que no son cero. Las
semillas de `tests/fixtures/` traen esas formas y los tests afirman valores exactos contra ellas.
"""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest
from uydatos import red

from mcp_uruguay import herramientas as h

FIXTURES = Path(__file__).parent / "fixtures"


def _fuera_de_linea(*args, **kwargs):
    raise AssertionError("un test con la caché sembrada no debería salir a la red")


@pytest.fixture(autouse=True)
def sin_red(monkeypatch):
    """La caché viene sembrada: cualquier intento de bajar es un error del test."""
    monkeypatch.setattr(red, "bajar", _fuera_de_linea)
    monkeypatch.setattr(red, "pedir", _fuera_de_linea)


@pytest.fixture
def ancap(cache_temporal):
    """El log de publicaciones de precios de ANCAP, sembrado fresco en la caché."""
    cache_temporal.mkdir(parents=True, exist_ok=True)
    shutil.copy(FIXTURES / "combustibles_ancap.csv", cache_temporal / "ancap.csv")


@pytest.fixture
def ventas(cache_temporal):
    """Las ventas de ANCAP por mercado y línea, sembradas frescas en la caché."""
    cache_temporal.mkdir(parents=True, exist_ok=True)
    shutil.copy(FIXTURES / "combustibles_ancap_ventas.csv", cache_temporal / "ancap_ventas.csv")


class TestCombustibleAncap:
    def test_sin_producto_lista_los_nombres_tal_cual(self, ancap):
        r = h.combustible_ancap()
        assert r["productos"] == ["GLP", "Gasoil 10-S", "Gasoil 50-S", "Gasolina Premium 97", "Gasolina Super 95"]
        assert r["nota"] == (
            "Un nombre de la lista, o el de la calle (nafta, súper, diesel, supergás) cuando coincide con uno solo."
        )
        assert r["fuente"] == h.FUENTE_ANCAP and r["bajado"]

    def test_el_log_apilado_deja_una_fila_por_mes(self, ancap):
        """El archivo apila republicaciones: entre dos precios distintos gana el más reciente."""
        r = h.combustible_ancap("Gasoil 50-S")
        assert r["producto"] == "Gasoil 50-S"
        assert [p["mes"] for p in r["precios"]] == ["2026-01", "2026-02", "2026-03"]
        assert r["precios"][1]["precio"] == 71.9  # 70,480 publicado antes, 71,900 después

    def test_un_sc_posterior_no_borra_el_precio(self, ancap):
        """El valor manda sobre el `S/C`: una republicación sin cotización no vacía el mes."""
        (p,) = h.combustible_ancap("Gasolina Super 95", 2026, 2)["precios"]
        assert (p["mes"], p["precio"], p["unidad"]) == ("2026-02", 81.22, "$/lt")

    def test_un_mes_que_solo_dijo_sc_va_nulo_y_sin_unidad(self, ancap):
        """`S/C` es «sin cotización»: `precio` null (nunca cero) y la unidad en vacío."""
        r = h.combustible_ancap("GLP")
        assert r["precios"][0] == {"mes": "2026-01", "precio": 28.4, "unidad": "$/kg"}
        assert r["precios"][-1] == {"mes": "2026-03", "precio": None, "unidad": ""}

    def test_el_anio_recorta_y_el_mes_ademas(self, ancap):
        r = h.combustible_ancap("Gasoil 50-S", anio=2026)
        assert len(r["precios"]) == 3
        assert h.combustible_ancap("Gasoil 50-S", 2026, 3)["precios"] == [
            {"mes": "2026-03", "precio": 71.9, "unidad": "$/lt"}
        ]

    def test_producto_desconocido_sugiere_los_parecidos(self, ancap):
        with pytest.raises(
            ValueError, match=r"producto 'gasoil 99' no existe\. Parecidos: \['Gasoil 10-S', 'Gasoil 50-S'\]"
        ):
            h.combustible_ancap("gasoil 99")

    def test_el_nombre_incompleto_resuelve_cuando_coincide_uno_solo(self, ancap):
        """«gasoil 50» es como se escribe el producto, sin el sufijo con guion del archivo."""
        assert h.combustible_ancap("gasoil 50")["producto"] == "Gasoil 50-S"
        assert h.combustible_ancap("gasoil 10")["producto"] == "Gasoil 10-S"

    def test_producto_sin_parecidos_lista_los_que_hay(self, ancap):
        with pytest.raises(
            ValueError,
            match=r"Parecidos: \['GLP', 'Gasoil 10-S', 'Gasoil 50-S', 'Gasolina Premium 97', 'Gasolina Super 95'\]",
        ):
            h.combustible_ancap("Queroseno")

    def test_el_nombre_de_la_calle_resuelve_cuando_coincide_uno_solo(self, ancap):
        """Medido el 2026-12-10: nadie pregunta por «Gasolina Super 95». La nota del archivo no cambia
        el número; solo pide un nombre que el archivo tenga."""
        assert h.combustible_ancap("súper")["producto"] == "Gasolina Super 95"
        assert h.combustible_ancap("nafta super")["producto"] == "Gasolina Super 95"
        assert h.combustible_ancap("glp")["producto"] == "GLP"
        assert h.combustible_ancap("supergás")["producto"] == "GLP"

    def test_el_nombre_de_la_calle_no_elige_entre_dos(self, ancap):
        """«Nafta» son dos productos y «gasoil» también: se rechaza con los dos, no se adivina."""
        with pytest.raises(
            ValueError, match=r"producto 'nafta': 2 coinciden y no se elige uno\. Los nombres son \['Gasolina"
        ):
            h.combustible_ancap("nafta")
        with pytest.raises(
            ValueError, match=r"producto 'gasoil': 2 coinciden y no se elige uno\. Los nombres son \['Gasoil 10-S'"
        ):
            h.combustible_ancap("gasoil")

    def test_el_ultimo_mes_es_el_ultimo_con_precio(self, ancap):
        """Medido el 2026-12-10: GLP tiene marzo en S/C y el error decía que el último mes era marzo.
        Un mes publicado sin precio no es un mes con precio."""
        with pytest.raises(
            ValueError, match=r"sin precio publicado para 2026-04\. El último mes con precio es 2026-02"
        ):
            h.combustible_ancap("GLP", 2026, 4)

    def test_un_producto_sin_precios_lo_dice_sin_inventar_un_mes(self, cache_temporal):
        cache_temporal.mkdir(parents=True, exist_ok=True)
        (cache_temporal / "ancap.csv").write_text(
            "Año;Mes;Producto;Unidad;Valor\n2026;3;GASOIL 50-S *;S/C;S/C\n2026;4;GASOIL 50-S *;S/C;S/C\n",
            encoding="utf-8-sig",
        )
        with pytest.raises(
            ValueError, match=r"sin precio publicado para 2026-05\. Ningún mes de la serie tiene precio"
        ):
            h.combustible_ancap("GASOIL 50-S *", 2026, 5)


class TestVentasCombustible:
    def test_sin_linea_trae_lineas_mercados_y_cobertura(self, ventas):
        r = h.ventas_combustible()
        assert r["mercados"] == ["Exportaciones", "INTERNO"]
        assert r["lineas"][0] == {
            "linea": "COMBUSTIBLES SÓLIDOS",
            "familia": "SOLIDOS",
            "unidad": "Toneladas",
            "mercados": ["INTERNO"],
        }
        gas_oil = next(li for li in r["lineas"] if li["linea"] == "GAS OIL")
        assert gas_oil == {
            "linea": "GAS OIL",
            "familia": "BLANCOS",
            "unidad": "Miles de m3",
            "mercados": ["Exportaciones", "INTERNO"],
        }
        assert r["cobertura"] == {"2025": [4, 5, 6, 7, 8, 9, 10, 11, 12], "2026": [2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12]}
        assert r["fuente"] == h.FUENTE_ANCAP_VENTAS and r["bajado"]

    def test_suma_las_banderas_y_los_negativos(self, ventas):
        """B/E y B/N se suman para el total; los negativos son correcciones y también se suman."""
        r = h.ventas_combustible("gas oil")
        assert (r["linea"], r["mercado"], r["unidad"]) == ("GAS OIL", "todos", "Miles de m3")
        assert [v["mes"] for v in r["ventas"]] == ["2025-01", "2025-02", "2025-03", "2026-01"]
        assert r["ventas"][0]["cantidad"] == pytest.approx(95.22)  # 85,42 de INTERNO + 9,80 de Exportaciones
        assert r["ventas"][2]["cantidad"] == pytest.approx(1.09)  # -0,160 de corrección + 1,250
        por_2025, por_2026 = r["por_anio"]
        assert (por_2025["anio"], por_2025["meses"], por_2025["faltan"]) == (2025, 3, [4, 5, 6, 7, 8, 9, 10, 11, 12])
        assert por_2025["cantidad"] == pytest.approx(176.415)
        assert (por_2026["anio"], por_2026["meses"]) == (2026, 1)

    def test_el_mercado_se_normaliza_y_filtra(self, ventas):
        r = h.ventas_combustible("gas oil", "interno")
        assert r["mercado"] == "INTERNO"
        assert r["ventas"][0]["cantidad"] == pytest.approx(85.42)  # sin las Exportaciones
        r = h.ventas_combustible("gas oil", "Exportaciones")
        assert (r["mercado"], [v["mes"] for v in r["ventas"]]) == ("Exportaciones", ["2025-01"])

    def test_queroseno_y_querosenos_son_lineas_distintas(self, ventas):
        r = h.ventas_combustible("QUEROSENO")
        assert (r["linea"], r["ventas"]) == ("QUEROSENO", [{"mes": "2025-01", "cantidad": 0.24}])

    def test_desde_recorta_la_serie_y_el_mes_que_falta_no_es_cero(self, ventas):
        r = h.ventas_combustible("gasolina super", desde="2025-02")
        assert [v["mes"] for v in r["ventas"]] == ["2025-02"]
        (por_2025,) = r["por_anio"]
        assert por_2025["faltan"][0] == 1  # enero no vino: no está, no es cero

    def test_linea_desconocida_sugiere(self, ventas):
        with pytest.raises(ValueError, match=r"linea 'gas' no existe\. Parecidas: \['GAS OIL', 'GASOLINA SUPER'\]"):
            h.ventas_combustible("gas")

    def test_mercado_desconocido_dice_los_que_hay(self, ventas):
        with pytest.raises(ValueError, match=r"mercado 'frontera' no existe\. Hay: \['Exportaciones', 'INTERNO'\]"):
            h.ventas_combustible("gas oil", "frontera")

    def test_periodo_mal_escrito(self, ventas):
        with pytest.raises(ValueError, match=r"desde: '2025-13' no es un mes AAAA-MM"):
            h.ventas_combustible("gas oil", desde="2025-13")

    def test_un_periodo_sin_ventas_dice_el_ultimo_mes_con_ventas(self, ventas):
        """Informe de uso 0.24: un rechazo por período tiene que decir hasta cuándo hay datos."""
        with pytest.raises(
            ValueError,
            match=r"no hay ventas de 'GASOLINA SUPER' en ese período\. El último mes con ventas es 2025-02",
        ):
            h.ventas_combustible("gasolina super", desde="2026-05")

    def test_una_linea_en_dos_unidades_no_se_suma(self, cache_temporal):
        """`Miles de m3` y `Toneladas` no se suman: la línea mixta se rechaza en vez de mezclarse."""
        cache_temporal.mkdir(parents=True, exist_ok=True)
        shutil.copy(FIXTURES / "combustibles_ancap_ventas_dos_unidades.csv", cache_temporal / "ancap_ventas.csv")
        with pytest.raises(
            ValueError,
            match=r"la línea 'GAS OIL' viene en más de una unidad \['Miles de m3', 'Toneladas'\]: no se suman",
        ):
            h.ventas_combustible("gas oil")
