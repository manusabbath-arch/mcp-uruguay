"""`desempleo_ine`: la tasa de desempleo de ECH0013, sin red, con la planilla real del INE."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest
from uydatos import ine_ech

from mcp_uruguay import herramientas as h

FIXTURES = Path(__file__).parent / "fixtures"
ZONAS = {
    "total_pais": 6.51339584005762,
    "montevideo": 6.32288088877581,
    "interior": 6.63901103749674,
    "localidades_5000_o_mas": 7.29744211102509,
    "localidades_pequenas_rurales": 4.6102224345854,
}


def _sin_red(*args, **kwargs):
    raise AssertionError("este test no puede salir a la red")


@pytest.fixture(autouse=True)
def sin_descargas(monkeypatch):
    """La planilla sale de la caché sembrada: si algo intentara bajar, el test falla."""
    monkeypatch.setattr(ine_ech, "descargar", _sin_red)


@pytest.fixture
def ech_en_cache(cache_temporal):
    carpeta = cache_temporal / "ine"
    carpeta.mkdir(parents=True, exist_ok=True)
    shutil.copy(FIXTURES / "ine_ech0013.xlsx", carpeta / "ech.xlsx")
    return carpeta / "ech.xlsx"


class TestDesempleoIne:
    def test_sin_fechas_devuelve_el_ultimo_mes_del_total_pais(self, ech_en_cache):
        r = h.desempleo_ine()
        assert r["puntos"] == [{"periodo": "2026-10", "valor": 6.51339584005762}]
        assert r["zona"] == "total_pais" and r["zona_etiqueta"] == "Total Pais"
        assert r["periodicidad"] == "mensual"
        assert "tasa de desempleo" in r["serie"].lower() and "mensual" in r["serie"]
        assert r["fuente"] == h.FUENTE_DESEMPLEO_INE and r["bajado"]
        assert "tasa" in r["nota"] and "trimestral" in r["nota"] and "no se interpolan" in r["nota"]
        assert any("(22)" in n for n in r["notas"])

    def test_el_ultimo_trimestre_conserva_su_etiqueta(self, ech_en_cache):
        r = h.desempleo_ine(periodicidad="trimestral")
        assert r["puntos"] == [{"periodo": "2026-T3", "valor": 7.08945844942788, "etiqueta": "Julio - Setiembre/26"}]

    def test_el_ultimo_anio_es_2025(self, ech_en_cache):
        r = h.desempleo_ine(periodicidad="anual")
        assert r["puntos"] == [{"periodo": "2025", "valor": 7.45107444830836}]

    def test_cada_zona_y_frecuencia_tiene_su_ultimo_punto(self, ech_en_cache):
        for zona, valor in ZONAS.items():
            r = h.desempleo_ine(zona=zona)
            assert r["puntos"] == [{"periodo": "2026-10", "valor": valor}], zona
        for periodicidad in ("mensual", "trimestral", "anual"):
            r = h.desempleo_ine(periodicidad=periodicidad)
            assert r["periodicidad"] == periodicidad and r["puntos"]

    def test_un_rango_mensual_es_inclusivo(self, ech_en_cache):
        r = h.desempleo_ine(desde="2026-01", hasta="2026-03")
        assert [(p["periodo"], p["valor"]) for p in r["puntos"]] == [
            ("2026-01", 7.44763090312829),
            ("2026-02", 7.40910985138013),
            ("2026-03", 7.76733182191915),
        ]

    def test_un_rango_trimestral_es_inclusivo(self, ech_en_cache):
        r = h.desempleo_ine(periodicidad="trimestral", desde="2024-T4", hasta="2025-T1")
        assert [p["periodo"] for p in r["puntos"]] == ["2024-T4", "2025-T1"]
        assert all("etiqueta" in p for p in r["puntos"])

    def test_un_rango_anual_es_inclusivo(self, ech_en_cache):
        r = h.desempleo_ine(periodicidad="anual", desde="2024", hasta="2025")
        assert [(p["periodo"], p["valor"]) for p in r["puntos"]] == [
            ("2024", 8.18267357742713),
            ("2025", 7.45107444830836),
        ]

    def test_un_solo_extremo_se_completa_con_la_serie(self, ech_en_cache):
        con_desde = h.desempleo_ine(desde="2026-08")
        assert [p["periodo"] for p in con_desde["puntos"]] == ["2026-08", "2026-09", "2026-10"]
        con_hasta = h.desempleo_ine(hasta="2007-01")
        assert [con_hasta["puntos"][0]["periodo"], con_hasta["puntos"][-1]["periodo"]] == ["2006-01", "2007-01"]
        trimestral = h.desempleo_ine(periodicidad="trimestral", hasta="2007-T1")
        assert [trimestral["puntos"][0]["periodo"], trimestral["puntos"][-1]["periodo"]] == ["2006-T1", "2007-T1"]
        anual = h.desempleo_ine(periodicidad="anual", hasta="2007")
        assert [anual["puntos"][0]["periodo"], anual["puntos"][-1]["periodo"]] == ["2006", "2007"]

    def test_un_argumento_invalido_se_rechaza_antes_de_bajar(self, monkeypatch):
        monkeypatch.setattr(ine_ech, "descargar", _sin_red)
        with pytest.raises(ValueError, match="desde: '2026-T1' no es un mes AAAA-MM"):
            h.desempleo_ine(desde="2026-T1")
        with pytest.raises(ValueError, match="invertido"):
            h.desempleo_ine(desde="2026-03", hasta="2026-01")

    def test_una_zona_o_una_frecuencia_inexistente_se_rechaza(self, ech_en_cache):
        with pytest.raises(ValueError, match="zona"):
            h.desempleo_ine(zona="salto")
        with pytest.raises(ValueError, match="periodicidad"):
            h.desempleo_ine(periodicidad="semanal")

    def test_el_periodo_tiene_la_forma_de_la_frecuencia(self, ech_en_cache):
        with pytest.raises(ValueError, match="desde: '2026-T1' no es un mes AAAA-MM"):
            h.desempleo_ine(desde="2026-T1", hasta="2026-03")
        with pytest.raises(ValueError, match="desde: '2026-01' no es un trimestre AAAA-T1"):
            h.desempleo_ine(periodicidad="trimestral", desde="2026-01", hasta="2026-T3")
        with pytest.raises(ValueError, match="desde: '2026-01' no es un año AAAA"):
            h.desempleo_ine(periodicidad="anual", desde="2026-01", hasta="2026")

    def test_un_rango_invertido_se_rechaza(self, ech_en_cache):
        with pytest.raises(ValueError, match="invertido"):
            h.desempleo_ine(desde="2026-03", hasta="2026-01")

    def test_un_rango_sin_datos_rechaza_con_la_cobertura_real(self, ech_en_cache):
        with pytest.raises(ValueError, match=r"1990-01.*2006-01.*2026-10"):
            h.desempleo_ine(desde="1990-01", hasta="1990-12")

    def test_un_rango_que_empieza_antes_no_inventa_meses(self, ech_en_cache):
        r = h.desempleo_ine(desde="2005-01", hasta="2006-02")
        assert [p["periodo"] for p in r["puntos"]] == ["2006-01", "2006-02"]

    def test_la_frecuencia_pedida_es_la_unica_que_vuelve(self, ech_en_cache):
        assert all("-T" not in p["periodo"] for p in h.desempleo_ine(desde="2026-01", hasta="2026-03")["puntos"])
        trimestral = h.desempleo_ine(periodicidad="trimestral")
        assert all("-T" in p["periodo"] for p in trimestral["puntos"])
        anual = h.desempleo_ine(periodicidad="anual")
        assert all(p["periodo"].isdigit() for p in anual["puntos"])

    def test_dos_llamadas_dentro_del_ttl_comparten_una_descarga(self, monkeypatch):
        bajadas = []

        def descargar(destino):
            bajadas.append(destino)
            return shutil.copy(FIXTURES / "ine_ech0013.xlsx", destino)

        monkeypatch.setattr(ine_ech, "descargar", descargar)
        h.desempleo_ine(desde="2026-01", hasta="2026-03")
        h.desempleo_ine()
        assert len(bajadas) == 1

    def test_el_cliente_ve_los_puntos_y_el_esquema(self, ech_en_cache):
        import anyio
        from mcp import Client

        from mcp_uruguay.servidor import servidor

        async def llamar():
            async with Client(servidor) as c:
                r = await c.call_tool("desempleo_ine", {"zona": "montevideo"})
                esquemas = {t.name: t.output_schema or {} for t in (await c.list_tools()).tools}
            return r, esquemas

        r, esquemas = anyio.run(llamar)
        assert not r.is_error
        assert r.structured_content["puntos"] == [{"periodo": "2026-10", "valor": 6.32288088877581}]
        assert "puntos" in esquemas["desempleo_ine"]["properties"]
