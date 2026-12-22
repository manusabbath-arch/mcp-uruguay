"""Marcas de calidad en `clima_salto` (INIA): rango y sin dato en todo; plano solo en temperaturas."""

from __future__ import annotations

from datetime import date, timedelta

import pytest

from mcp_uruguay import herramientas as h
from mcp_uruguay.herramientas import rio_y_clima as rio

INICIO = date(2026, 3, 1)


def _dia(i: int, tmax=None, tmin=None, lluvia=None) -> dict:
    return {
        "fecha": INICIO + timedelta(days=i),
        "temperaturaMaxima": 25.0 + (i % 7) * 0.5 if tmax is None else tmax,
        "temperaturaMinima": 14.0 + (i % 5) * 0.4 if tmin is None else tmin,
        "pluviometro": 0.0 if lluvia is None else lluvia,
        "anom_tmax": 0.5,
        "anom_tmin": -0.2,
    }


@pytest.fixture
def clima_falso(monkeypatch):
    """Sirve `dias` en lugar del CSV de INIA: lo que se prueba es qué marca la herramienta."""

    def servir(dias: list[dict]):
        monkeypatch.setattr(rio, "_clima", lambda: ([{"fecha": dias[-1]["fecha"]}], "sello"))
        monkeypatch.setattr(rio.inia, "clima_diario", lambda serie: dias)
        return h.clima_salto(dias[0]["fecha"].isoformat(), dias[-1]["fecha"].isoformat())

    return servir


class TestCalidadClima:
    def test_una_serie_normal_sale_limpia_y_declara_que_probo(self, clima_falso):
        c = clima_falso([_dia(i) for i in range(30)])["calidad"]
        assert c["tmax"]["pruebas"] == ["rango", "plano", "sin_dato"]
        assert c["lluvia_mm"]["pruebas"] == ["rango", "sin_dato"]
        assert c["tmax"]["marcas"] == {"ok": 30, "rango": 0, "plano": 0, "sin_dato": 0}
        assert c["tmax"]["marcadas"] == [] and c["tmax"]["lecturas"] == 30

    def test_diez_dias_secos_no_son_un_sensor_trabado(self, clima_falso):
        """Medido: 1.028 rachas de 6 o más días en 0 mm en 56 años (53% de los días): es el clima."""
        c = clima_falso([_dia(i) for i in range(10)])["calidad"]
        assert c["lluvia_mm"]["marcas"] == {"ok": 10, "rango": 0, "sin_dato": 0}

    def test_una_temperatura_trabada_se_marca_desde_el_sexto_dia(self, clima_falso):
        """Medido: en 56 años la temperatura máxima nunca repitió el mismo valor más de 3 días seguidos."""
        c = clima_falso([_dia(i, tmax=30.0) for i in range(8)])["calidad"]
        assert c["tmax"]["marcas"]["plano"] == 3
        assert c["tmax"]["marcadas"][0] == {"fecha": "2026-03-06", "valor": 30.0, "marca": "plano"}
        assert c["tmin"]["marcas"]["plano"] == 0

    def test_un_dia_sin_dato_se_cuenta_y_se_lista(self, clima_falso):
        dias = [_dia(i) for i in range(10)]
        dias[4]["temperaturaMinima"] = None
        c = clima_falso(dias)["calidad"]
        assert c["tmin"]["marcas"]["sin_dato"] == 1
        assert c["tmin"]["marcadas"] == [{"fecha": "2026-03-05", "valor": None, "marca": "sin_dato"}]

    def test_una_temperatura_o_una_lluvia_imposibles_son_rango_y_siguen_en_los_dias(self, clima_falso):
        dias = [_dia(i) for i in range(10)]
        dias[2]["temperaturaMaxima"] = 60.0
        dias[6]["pluviometro"] = 450.0
        r = clima_falso(dias)
        assert r["calidad"]["tmax"]["marcas"]["rango"] == 1
        assert r["calidad"]["lluvia_mm"]["marcas"]["rango"] == 1
        assert r["dias"][2]["tmax"] == 60.0 and r["dias"][6]["lluvia_mm"] == 450.0  # marca, no descarta

    def test_las_marcadas_tienen_tope_y_el_conteo_es_completo(self, clima_falso):
        c = clima_falso([_dia(i, tmax=30.0) for i in range(40)])["calidad"]["tmax"]
        assert c["marcas"]["plano"] == 35 and len(c["marcadas"]) == rio.MAX_MARCADAS
        assert c["marcadas_omitidas"] == 35 - rio.MAX_MARCADAS

    def test_un_solo_dia_no_rompe(self, clima_falso):
        c = clima_falso([_dia(0)])["calidad"]
        assert c["tmax"]["lecturas"] == 1


def test_clima_registra_todos_los_csv_incluso_con_la_serie_en_memoria(tmp_path, monkeypatch):
    from mcp_uruguay import cache

    monkeypatch.setenv("MCP_URUGUAY_CACHE", str(tmp_path))
    monkeypatch.setattr(rio, "_serie_inia", {})
    monkeypatch.setattr(cache, "vencido", lambda *args: False)
    carpeta = tmp_path / "inia"
    carpeta.mkdir()
    for anio in (2024, 2025):
        (carpeta / f"ppt_tmax_tmin_sg_{anio}.csv").write_text(str(anio), encoding="utf-8")
    serie = [_dia(0)]
    lecturas = []

    def leer(carpeta):
        lecturas.append(carpeta)
        return serie

    monkeypatch.setattr(rio.inia, "leer_serie", leer)
    for _ in range(2):
        with cache.vigilar_procedencia() as copias:
            assert rio._clima()[0] is serie
        assert [copia["archivo"] for copia in copias] == [
            "inia/ppt_tmax_tmin_sg_2024.csv",
            "inia/ppt_tmax_tmin_sg_2025.csv",
        ]
        assert all(len(copia["sha256"]) == 64 for copia in copias)
    assert lecturas == [carpeta]


class TestClimaAgregado:
    """Informe de uso 0.24: la lluvia por mes y por año no se podía pedir, y cruzar el río con la lluvia
    exigía bajar la serie entera y sumarla afuera."""

    @pytest.fixture
    def serie(self, monkeypatch):
        def servir(dias):
            monkeypatch.setattr(rio, "_clima", lambda: (dias, "2026-12-10T10:00:00-03:00"))
            return dias

        return servir

    def _dias(self, anio: int, mes: int, dias: int, lluvia: float, tmax: float = 20.0) -> list[dict]:
        return [
            {
                "fecha": date(anio, mes, d),
                "temperaturaMaxima": tmax,
                "temperaturaMinima": 10.0,
                "pluviometro": lluvia,
                "anom_tmax": 0.0,
                "anom_tmin": 0.0,
            }
            for d in range(1, dias + 1)
        ]

    def test_la_lluvia_de_un_mes_suma_los_dias(self, serie):
        serie(self._dias(2026, 3, 31, lluvia=2.0))
        r = h.clima("2026-03", "2026-03", agregacion="mes")
        (marzo,) = r["periodos"]
        assert marzo == {
            "periodo": "2026-03",
            "lluvia_mm": 62.0,
            "tmax_media": 20.0,
            "tmin_media": 10.0,
            "dias_con_dato": 31,
            "dias_del_periodo": 31,
        }

    def test_un_mes_al_que_le_falta_un_dia_no_es_un_total(self, serie):
        """Un día sin dato hace un piso, no un total: null y los conteos, como el día de INUMET."""
        serie(self._dias(2026, 3, 30, lluvia=2.0))
        (marzo,) = h.clima("2026-03", "2026-03", agregacion="mes")["periodos"]
        assert marzo["lluvia_mm"] is None and marzo["dias_con_dato"] == 30
        assert marzo["dias_del_periodo"] == 31

    def test_el_anio_suma_los_doce_meses(self, serie):
        serie(
            [
                {
                    "fecha": date(2025, 1, 1) + timedelta(days=i),
                    "temperaturaMaxima": 20.0,
                    "temperaturaMinima": 10.0,
                    "pluviometro": 1.0,
                    "anom_tmax": 0.0,
                    "anom_tmin": 0.0,
                }
                for i in range(365)
            ]
        )
        (anio,) = h.clima("2025", "2025", agregacion="anio")["periodos"]
        assert anio["periodo"] == "2025" and anio["lluvia_mm"] == 365.0
        assert anio["dias_con_dato"] == anio["dias_del_periodo"] == 365

    def test_la_temperatura_promedia_y_no_suma(self, serie):
        serie(self._dias(2026, 3, 31, lluvia=0.0, tmax=30.0))
        (marzo,) = h.clima("2026-03", "2026-03", agregacion="mes")["periodos"]
        assert marzo["tmax_media"] == 30.0

    def test_un_periodo_sin_dias_no_inventa_numero(self, serie):
        serie(self._dias(2026, 3, 31, lluvia=1.0))
        (abril,) = h.clima("2026-04", "2026-04", agregacion="mes")["periodos"]
        assert (abril["lluvia_mm"], abril["tmax_media"], abril["dias_con_dato"]) == (None, None, 0)
        assert abril["dias_del_periodo"] == 30

    def test_el_formato_del_periodo_es_el_de_la_agregacion(self, serie):
        serie(self._dias(2026, 3, 31, lluvia=1.0))
        with pytest.raises(ValueError, match="AAAA-MM"):
            h.clima("2026-03-01", "2026-03-31", agregacion="mes")
        with pytest.raises(ValueError, match="AAAA"):
            h.clima("2026-03", "2026-04", agregacion="anio")

    def test_la_agregacion_pide_un_rango(self, serie):
        with pytest.raises(ValueError, match="agregacion"):
            h.clima(agregacion="mes")
