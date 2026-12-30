"""Los índices de precios y la variación real con el IPCA, sin red.

`ipc_argentina`, `ipca_brasil` y `variacion_real(indice="IPCA_BR")` hoy solo los cubre
`test_red.py -m red` (online): acá las series se siembran en la caché y se prueban contra los
datos de la semilla. La cotización y el promedio mensual del BCU ya tienen cobertura offline en
`test_herramientas.py` (y la variación real con UI e IPC_AR, en `test_rio_y_variacion.py`); este
archivo agrega además dos límites que el propio `monedas.py` nombra: el hueco más largo que lo
que `hacia_atras` puede saltar y el mes sin UI publicada.
"""

from __future__ import annotations

import shutil
from datetime import date
from pathlib import Path

import pytest
from conftest import BcuFalso, xml_bcu
from uydatos import bcu, ibge, indec, ine_ipc

from mcp_uruguay import herramientas as h

FIXTURES = Path(__file__).parent / "fixtures"
HOY = date(2026, 10, 9)  # viernes


def _sin_red(*args, **kwargs):
    raise AssertionError("este test no puede salir a la red")


@pytest.fixture(autouse=True)
def sin_descargas(monkeypatch):
    """Las series de INDEC e IBGE salen de la caché sembrada: si algo intentara bajar, el test falla."""
    monkeypatch.setattr(indec, "descargar", _sin_red)
    monkeypatch.setattr(ibge, "descargar", _sin_red)


@pytest.fixture
def ipc_argentina_en_cache(cache_temporal):
    """La serie real del IPC nacional, base diciembre 2016 = 100, de 2016-12 a 2017-12."""
    cache_temporal.mkdir(parents=True, exist_ok=True)
    shutil.copy(FIXTURES / "indec_ipc_nacional_2016-12_a_2017-12.json", cache_temporal / "indec_ipc.json")


@pytest.fixture
def ipca_brasil_en_cache(cache_temporal):
    """El número-índice del IPCA con la forma de la API SIDRA: valores sembrados (la base
    1993-12 = 100 es la real), y junio de 1994 todavía sin publicar, marcado con `...`."""
    cache_temporal.mkdir(parents=True, exist_ok=True)
    shutil.copy(FIXTURES / "monedas_ipca_brasil_1993-12_a_1994-06.json", cache_temporal / "ibge_ipca.json")


class TestIpcArgentina:
    def test_la_base_diciembre_2016_es_100(self, ipc_argentina_en_cache):
        r = h.ipc_argentina("2016-12", "2016-12")
        assert r["puntos"] == [{"periodo": "2016-12", "valor": 100.0}]
        assert r["serie"] == "IPC nacional de Argentina, base diciembre 2016 = 100"
        assert r["fuente"] == h.FUENTE_INDEC and r["bajado"]
        assert "índice, no una inflación" in r["nota"]

    def test_recorta_ambos_extremos_inclusive(self, ipc_argentina_en_cache):
        r = h.ipc_argentina("2017-03", "2017-05")
        assert r["puntos"] == [
            {"periodo": "2017-03", "valor": 106.1476},
            {"periodo": "2017-04", "valor": 108.9667},
            {"periodo": "2017-05", "valor": 110.5301},
        ]

    def test_un_rango_fuera_de_la_serie_no_es_error(self, ipc_argentina_en_cache):
        """Sin puntos en la ventana pedida, la lista viene vacía; el resto de la respuesta sigue."""
        r = h.ipc_argentina("2018-01", "2018-12")
        assert r["puntos"] == [] and r["fuente"] == h.FUENTE_INDEC

    def test_un_mes_mal_escrito(self, ipc_argentina_en_cache):
        with pytest.raises(ValueError, match="hasta: '201704' no es un mes AAAA-MM"):
            h.ipc_argentina("2017-03", "201704")


class TestIpcaBrasil:
    def test_la_base_diciembre_1993_es_100(self, ipca_brasil_en_cache):
        r = h.ipca_brasil("1993-12", "1993-12")
        assert r["puntos"] == [{"periodo": "1993-12", "valor": 100.0}]
        assert r["serie"] == "IPCA de Brasil, número-índice, base diciembre 1993 = 100"
        assert r["fuente"] == h.FUENTE_IBGE and r["bajado"]

    def test_recorta_ambos_extremos_inclusive(self, ipca_brasil_en_cache):
        r = h.ipca_brasil("1994-01", "1994-04")
        assert [(p["periodo"], p["valor"]) for p in r["puntos"]] == [
            ("1994-01", 108.6),
            ("1994-02", 120.1),
            ("1994-03", 140.2),
            ("1994-04", 163.9),
        ]

    def test_un_dato_faltante_no_es_un_cero(self, ipca_brasil_en_cache):
        """SIDRA marca el mes sin publicar con `...`: ese mes no entra a la lista."""
        r = h.ipca_brasil("1994-05", "1994-06")
        assert r["puntos"] == [{"periodo": "1994-05", "valor": 177.8}]

    def test_un_mes_mal_escrito(self, ipca_brasil_en_cache):
        with pytest.raises(ValueError, match="desde: '1993/12' no es un mes AAAA-MM"):
            h.ipca_brasil("1993/12", "1994-03")


@pytest.fixture
def ipc_uruguay_en_cache(cache_temporal):
    """La planilla real del INE del 09/12/2026, la misma que lee `ajuste_alquiler`."""
    carpeta = cache_temporal / "ine"
    carpeta.mkdir(parents=True, exist_ok=True)
    shutil.copy(FIXTURES / "ine_ipc_2022-2026.xlsx", carpeta / "ipc.xlsx")
    return carpeta / "ipc.xlsx"


class TestIpcUruguay:
    def test_sin_fechas_devuelve_el_ultimo_mes(self, ipc_uruguay_en_cache):
        r = h.ipc_uruguay()
        assert r["puntos"] == [{"periodo": "2026-11", "valor": 120.18978447}]
        assert "total del país" in r["serie"] and "octubre 2022 = 100" in r["serie"]
        assert r["fuente"] == h.FUENTE_IPC and r["bajado"]
        assert "índice, no una inflación" in r["nota"]
        assert "índice(b)/índice(a) - 1" in r["nota"]
        assert "2022-01" in r["nota"] and "2026-11" in r["nota"]

    def test_recorta_ambos_extremos_inclusive(self, ipc_uruguay_en_cache):
        r = h.ipc_uruguay("2022-10", "2022-12")
        assert [(p["periodo"], p["valor"]) for p in r["puntos"]] == [
            ("2022-10", 100.0),
            ("2022-11", 99.719979),
            ("2022-12", 99.4653644),
        ]

    def test_un_extremo_se_completa_con_la_serie(self, ipc_uruguay_en_cache):
        """Un solo extremo se completa con el inicio o el fin publicado de la planilla."""
        con_hasta = h.ipc_uruguay(hasta="2022-12")
        assert [p["periodo"] for p in con_hasta["puntos"]][:2] == ["2022-01", "2022-02"]
        assert con_hasta["puntos"][-1]["periodo"] == "2022-12"
        con_desde = h.ipc_uruguay(desde="2026-10")
        assert [p["periodo"] for p in con_desde["puntos"]] == ["2026-10", "2026-11"]

    def test_un_argumento_invalido_se_rechaza_antes_de_bajar(self, monkeypatch):
        """La validación que no depende de la serie sigue rechazando sin tocar la red."""
        monkeypatch.setattr(ine_ipc, "descargar", _sin_red)
        with pytest.raises(ValueError, match="invertido"):
            h.ipc_uruguay("2026-03", "2025-12")
        with pytest.raises(ValueError, match="no es un mes AAAA-MM"):
            h.ipc_uruguay("2022/10", "")

    def test_un_rango_invertido_se_rechaza(self, ipc_uruguay_en_cache):
        with pytest.raises(ValueError, match="invertido"):
            h.ipc_uruguay("2026-03", "2025-12")

    def test_un_mes_mal_escrito(self, ipc_uruguay_en_cache):
        with pytest.raises(ValueError, match="desde: '2022/10' no es un mes AAAA-MM"):
            h.ipc_uruguay("2022/10", "2022-12")

    def test_un_rango_sin_datos_rechaza_con_la_cobertura_real(self, ipc_uruguay_en_cache):
        with pytest.raises(ValueError, match=r"2019-01.*2022-01.*2026-11"):
            h.ipc_uruguay("2019-01", "2019-12")

    def test_un_rango_que_empieza_antes_no_inventa_meses(self, ipc_uruguay_en_cache):
        r = h.ipc_uruguay("2021-12", "2022-02")
        assert [p["periodo"] for p in r["puntos"]] == ["2022-01", "2022-02"]

    def test_dos_llamadas_dentro_del_ttl_comparten_una_descarga(self, monkeypatch):
        bajadas = []

        def descargar(destino):
            bajadas.append(destino)
            return shutil.copy(FIXTURES / "ine_ipc_2022-2026.xlsx", destino)

        monkeypatch.setattr(ine_ipc, "descargar", descargar)
        h.ipc_uruguay("2026-01", "2026-03")
        h.ipc_uruguay()
        assert len(bajadas) == 1

    def test_el_cliente_ve_los_puntos_y_el_esquema(self, ipc_uruguay_en_cache):
        import anyio
        from mcp import Client

        from mcp_uruguay.servidor import servidor

        async def llamar():
            async with Client(servidor) as c:
                r = await c.call_tool("ipc_uruguay", {})
                esquemas = {t.name: t.output_schema or {} for t in (await c.list_tools()).tools}
            return r, esquemas

        r, esquemas = anyio.run(llamar)
        assert not r.is_error
        assert r.structured_content["puntos"] == [{"periodo": "2026-11", "valor": 120.18978447}]
        assert "puntos" in esquemas["ipc_uruguay"]["properties"]


class TestVariacionReal:
    def test_con_el_ipca_de_brasil(self, ipca_brasil_en_cache):
        r = h.variacion_real(100.0, "1993-12", 120.0, "1994-03", indice="IPCA_BR")
        assert (r["variacion_nominal_pct"], r["inflacion_del_periodo_pct"]) == (20.0, 40.2)
        assert r["variacion_real_pct"] == -14.408
        assert r["monto_inicial_en_moneda_final"] == 140.2
        assert r["moneda"] == "reales"
        assert r["indice"] == {"1993-12": 100.0, "1994-03": 140.2, "descripcion": "IPCA de Brasil, IBGE"}
        assert r["fuente"] == h.FUENTE_IBGE

    def test_un_indice_desconocido_dice_los_que_hay(self):
        with pytest.raises(ValueError, match="UI, IPC, IPC_AR, IPCA_BR"):
            h.variacion_real(100.0, "1993-12", 120.0, "1994-03", indice="IPC_BR")


class TestElIpcDelIne:
    """Informe de uso 0.24: el salario mínimo real salió con la Unidad Indexada porque `variacion_real`
    no ofrecía el IPC, que el servidor ya lee para los alquileres."""

    def test_la_variacion_real_con_ipc(self, ipc_uruguay_en_cache):
        r = h.variacion_real(100.0, "2025-10", 110.0, "2026-10", indice="IPC")
        assert r["inflacion_del_periodo_pct"] == pytest.approx(4.8735, abs=1e-4)
        assert r["indice"]["descripcion"] == "IPC del total del país (INE), base octubre 2022 = 100"
        assert r["moneda"] == "pesos uruguayos" and r["fuente"] == h.FUENTE_IPC

    def test_los_pesos_constantes_con_ipc(self, ipc_uruguay_en_cache):
        r = h.pesos_constantes({"2025-10": 1000.0}, "2026-10", indice="IPC")
        assert r["indice"] == "IPC"
        assert r["montos_en_pesos_de_la_base"]["2025-10"] == pytest.approx(1048.74, abs=0.02)
        assert set(r["indice_usado"]) == {"2025-10", "2026-10"}
        assert r["fuente"] == h.FUENTE_IPC and "IPC(base)" in r["metodo"]

    def test_el_ipc_no_estima_un_mes_que_no_publico(self, ipc_uruguay_en_cache):
        with pytest.raises(ValueError, match="sin IPC para \\['2030-01'\\]"):
            h.pesos_constantes({"2030-01": 1000.0}, "2026-10", indice="IPC")

    def test_un_indice_de_flactar_desconocido(self, ipc_uruguay_en_cache):
        with pytest.raises(ValueError, match="UI .*o IPC"):
            h.pesos_constantes({"2025-10": 1.0}, "2026-10", indice="IPC_AR")


class TestCotizacion:
    def test_un_hueco_mas_largo_que_la_semana_no_es_fin_de_semana(self, monkeypatch, cache_temporal):
        """`hacia_atras` no salta más de `bcu.MAX_DIAS_ATRAS`: un hueco largo es un dato que falta."""
        (cache_temporal / "bcu").mkdir(parents=True, exist_ok=True)
        (cache_temporal / "bcu" / "9800_2026-08.xml").write_text(
            xml_bcu([("2026-08-03", 9800, 6.0), ("2026-08-04", 9800, 6.1)]), encoding="utf-8"
        )
        monkeypatch.setattr(bcu, "descargar", _sin_red)
        r = h.cotizacion("UI", "2026-08-20", hacia_atras=True, hoy=HOY)
        assert r["valor_en_pesos"] is None and r["fecha_cotizacion"] is None
        assert "7 días previos" in r["nota"] and "no es un fin de semana" in r["nota"]

    def test_la_cotizacion_de_hoy_no_es_un_dato_que_falta(self, monkeypatch):
        """Informe v0.19: a las 10:10 del día la respuesta decía que no era fin de semana, sin decir que
        el BCU publica más tarde. Se vuelve a bajar una vez antes de responder."""
        falso = BcuFalso(hasta=date(2026, 10, 8))
        monkeypatch.setattr(bcu, "descargar", falso)
        r = h.cotizacion("USD", "2026-10-09", hoy=HOY)
        assert r["valor_en_pesos"] is None
        assert "publica la cotización del día durante la mañana" in r["nota"]
        assert "no es un fin de semana" not in r["nota"]
        assert falso.bajadas.count("2026-10") == 2  # la copia y el reintento del día

    def test_si_el_bcu_publica_en_el_reintento_la_trae(self, monkeypatch):
        class PublicaTarde(BcuFalso):
            def __init__(self):
                super().__init__(hasta=date(2026, 10, 8))
                self.veces = 0

            def __call__(self, *args, **kwargs):
                self.veces += 1
                self.hasta = date(2026, 10, 9) if self.veces > 1 else date(2026, 10, 8)
                return super().__call__(*args, **kwargs)

        monkeypatch.setattr(bcu, "descargar", PublicaTarde())
        r = h.cotizacion("USD", "2026-10-09", hoy=HOY)
        assert r["valor_en_pesos"] == 40.0 and r["fecha_cotizacion"] == "2026-10-09"

    def test_el_peso_argentino_avisa_la_precision(self, monkeypatch):
        """Informe v0.19: el BCU publica 3 decimales (0,027) y el redondeo mueve el valor cerca de 2 %."""
        monkeypatch.setattr(bcu, "descargar", BcuFalso(valor=lambda d: 0.027))
        r = h.cotizacion_mensual("ARS", "2026-09", "2026-09", hoy=HOY)
        assert "tres decimales" in r["nota"]


class TestPesosConstantes:
    def test_un_mes_sin_ui_se_rechaza(self, monkeypatch):
        """Sin UI publicada del mes no se deja el monto nominal en silencio."""
        monkeypatch.setattr(bcu, "descargar", BcuFalso(hasta=date(2026, 9, 30)))
        with pytest.raises(ValueError, match="sin UI"):
            h.pesos_constantes({"2026-10": 100.0}, "2026-10", hoy=HOY)


class TestUltimoEnLasOtrasDos:
    """El centinela de `ajuste_alquiler` faltaba en las otras dos herramientas que llevan un mes a precios
    de otro: el caso es el mismo, un sueldo o un precio «hasta hoy»."""

    def test_la_variacion_real_resuelve_el_ultimo_ipc(self, ipc_uruguay_en_cache):
        r = h.variacion_real(100.0, "2025-10", 110.0, "ultimo", indice="IPC")
        assert "2026-11" in r["indice"]
        assert "se usó 2026-11" in r["nota"]

    def test_los_pesos_constantes_resuelven_la_base(self, ipc_uruguay_en_cache):
        r = h.pesos_constantes({"2025-10": 1000.0}, "ultimo", indice="IPC")
        assert r["base"] == "2026-11" and "se usó 2026-11" in r["metodo"]

    def test_con_la_ui_el_ultimo_es_el_mes_publicado(self, monkeypatch):
        """La UI se publica día a día: el último es el mes de hoy si ya tiene días, y si no, el anterior."""
        monkeypatch.setattr(bcu, "descargar", BcuFalso(valor=lambda d: 6.0, hasta=HOY))
        r = h.pesos_constantes({"2026-09": 100.0}, "ultimo", hoy=HOY)
        assert r["base"] == f"{HOY:%Y-%m}"
