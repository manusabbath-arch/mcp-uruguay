"""Las herramientas, sin red: el BCU se reemplaza por uno falso y ANCAP lee un CSV en la caché."""

from __future__ import annotations

import os
from datetime import date

import pytest
from conftest import BcuFalso
from uydatos import bcu

from mcp_uruguay import cache, criterios
from mcp_uruguay import herramientas as h

HOY = date(2026, 10, 9)  # viernes


@pytest.fixture
def bcu_falso(monkeypatch):
    falso = BcuFalso(valor=lambda d: 40.0 + d.day / 100, hasta=HOY)
    monkeypatch.setattr(bcu, "descargar", falso)
    return falso


class TestCotizacion:
    def test_dia_publicado(self, bcu_falso):
        r = h.cotizacion("USD", "2026-10-08", hoy=HOY)
        assert r["valor_en_pesos"] == pytest.approx(40.08)
        assert r["fecha_cotizacion"] == "2026-10-08"
        assert r["fuente"].startswith("Banco Central del Uruguay")
        assert r["bajado"]

    def test_sabado_sin_hacia_atras_es_null_y_lo_explica(self, bcu_falso):
        r = h.cotizacion("USD", "2026-10-03", hoy=HOY)
        assert r["valor_en_pesos"] is None
        assert "hacia_atras" in r["nota"]

    def test_sabado_hacia_atras_dice_que_dia_uso(self, bcu_falso):
        r = h.cotizacion("USD", "2026-10-03", hacia_atras=True, hoy=HOY)
        assert r["valor_en_pesos"] == pytest.approx(40.02)
        assert r["fecha_cotizacion"] == "2026-10-02"
        assert "2026-10-02" in r["nota"]

    def test_lunes_hacia_atras_cruza_el_mes(self, bcu_falso):
        """El 1.º de junio de 2026 es lunes: hacia atrás pide también mayo."""
        r = h.cotizacion("UI", "2026-06-01", hacia_atras=True, hoy=HOY)
        assert r["fecha_cotizacion"] == "2026-06-01"
        r = h.cotizacion("UI", "2026-08-01", hacia_atras=True, hoy=HOY)  # sábado
        assert r["fecha_cotizacion"] == "2026-07-31"

    def test_moneda_desconocida(self):
        with pytest.raises(ValueError, match="USD"):
            h.cotizacion("EUR", "2026-10-08")

    def test_fecha_mal_escrita(self):
        with pytest.raises(ValueError, match="DD/MM/AAAA"):
            h.cotizacion("USD", "14/13/2026")

    def test_acepta_la_fecha_como_se_escribe_aca(self, bcu_falso):
        """Informe v0.19: `14/12/2026` se rechazaba aunque es la forma local."""
        r = h.cotizacion("USD", "08/10/2026", hoy=HOY)
        assert r["fecha_pedida"] == "2026-10-08"
        assert r["valor_en_pesos"] == pytest.approx(40.08)

    def test_acepta_hoy_ayer_y_ultimo_habil(self, bcu_falso):
        assert h.cotizacion("USD", "hoy", hoy=HOY)["fecha_pedida"] == "2026-10-09"
        assert h.cotizacion("USD", "ayer", hoy=HOY)["fecha_pedida"] == "2026-10-08"
        sabado = date(2026, 10, 10)
        assert h.cotizacion("USD", "ultimo_habil", hoy=sabado)["fecha_pedida"] == "2026-10-09"
        assert h.cotizacion("USD", "último hábil", hoy=sabado)["fecha_pedida"] == "2026-10-09"

    def test_ultimo_se_rechaza_sin_consultar_la_serie(self, monkeypatch):
        """`ultimo` exigiría bajar la serie para saber la última fecha: se rechaza con motivo."""
        from uydatos import bcu

        monkeypatch.setattr(bcu, "descargar", lambda *a, **k: pytest.fail("no debe salir a la red"))
        with pytest.raises(ValueError, match="ultimo"):
            h.cotizacion("USD", "ultimo", hoy=HOY)


class TestCotizacionYUsoFiscal:
    """Circulan tres versiones de la regla fiscal (DGI: interbancario del día anterior; guías privadas:
    compra del BROU; e-Factura: el campo no está especificado). Desde el 2026-12-18 la regla viaja como el
    criterio `crit-cotizacion-fiscal-dgi` (ver `tests/test_criterios.py`): cita la guía de la DGI, dice cómo
    pedirla y que hay otras versiones, sin decidir por el contador. La nota queda para lo de ese día."""

    def test_en_moneda_extranjera_el_criterio_cita_la_guia_de_la_dgi_y_como_pedirla(self, bcu_falso):
        respuesta = h.cotizacion("USD", "2026-10-08", hoy=HOY)
        assert respuesta["nombre_bcu"] == "DLS. USA BILLETE"  # qué serie es
        assert "DGI" not in respuesta["nota"]
        [fiscal] = [c for c in criterios.aplicables("cotizacion", {"moneda": "USD"}, respuesta) if "DGI" in c["texto"]]
        assert "día anterior" in fiscal["texto"] and "hacia_atras" in fiscal["texto"]
        assert "BROU" in fiscal["texto"]  # que existen otras versiones, para que el contador confirme

    def test_la_ui_no_es_moneda_extranjera_y_no_lleva_la_regla(self, bcu_falso):
        respuesta = h.cotizacion("UI", "2026-10-08", hoy=HOY)
        assert "DGI" not in respuesta["nota"]
        assert not any("DGI" in c["texto"] for c in criterios.aplicables("cotizacion", {"moneda": "UI"}, respuesta))


class TestMensual:
    def test_el_mes_en_curso_va_marcado_incompleto(self, bcu_falso):
        r = h.cotizacion_mensual("USD", "2026-09", "2026-10", hoy=HOY)
        assert [(m["mes"], m["completo"]) for m in r["meses"]] == [("2026-09", True), ("2026-10", False)]
        assert r["meses"][1]["dias"] == 7

    def test_sin_fechas_devuelve_los_ultimos_trece_meses(self, bcu_falso):
        r = h.cotizacion_mensual("USD", hoy=HOY)
        assert [r["meses"][0]["mes"], r["meses"][-1]["mes"], len(r["meses"])] == ["2025-10", "2026-10", 13]

    def test_con_desde_solo_completa_hasta_el_mes_en_curso(self, bcu_falso):
        r = h.cotizacion_mensual("USD", "2026-08", hoy=HOY)
        assert [m["mes"] for m in r["meses"]] == ["2026-08", "2026-09", "2026-10"]

    def test_con_hasta_solo_completa_desde_el_inicio_consultable(self, monkeypatch):
        from mcp_uruguay.herramientas import monedas

        llamadas = []

        def falso(codigo, desde, hasta, hoy=None, forzar=False):
            llamadas.append((desde, hasta))
            return {date(2026, 9, 1): 40.0, date(2026, 9, 2): 40.0}, "sello"

        monkeypatch.setattr(monedas, "_bcu_serie", falso)
        r = h.cotizacion_mensual("USD", hasta="2026-09", hoy=HOY)
        assert llamadas == [(date(2006, 10, 1), date(2026, 9, 30))]
        assert [m["mes"] for m in r["meses"]] == ["2026-09"]

    def test_el_tope_se_calcula_despues_de_completar(self, monkeypatch):
        from uydatos import bcu

        monkeypatch.setattr(bcu, "descargar", lambda *a, **k: pytest.fail("no debe salir a la red"))
        with pytest.raises(ValueError, match="240"):
            h.cotizacion_mensual("USD", desde="2006-09", hoy=HOY)

    def test_rango_demasiado_largo(self):
        with pytest.raises(ValueError, match="240"):
            h.cotizacion_mensual("USD", "1990-01", "2026-01")


class TestPesosConstantes:
    def test_lleva_a_pesos_del_mes_base(self, monkeypatch):
        ui = {8: 6.0, 9: 6.3}
        monkeypatch.setattr(bcu, "descargar", BcuFalso(valor=lambda d: ui[d.month], hasta=HOY))
        r = h.pesos_constantes({"2026-08": 100.0}, "2026-09", hoy=HOY)
        assert r["montos_en_pesos_de_la_base"] == {"2026-08": 105.0}
        assert r["indice_usado"] == {"2026-08": 6.0, "2026-09": 6.3}

    def test_vacio(self):
        with pytest.raises(ValueError, match="vacío"):
            h.pesos_constantes({}, "2026-09")


class TestAncap:
    @pytest.fixture(autouse=True)
    def csv_en_cache(self, cache_temporal):
        cache_temporal.mkdir(parents=True, exist_ok=True)
        (cache_temporal / "ancap.csv").write_text(
            "\ufeff\ufeffAño;Mes;Producto;Unidad;Valor\n"
            "2026;7;GASOIL 50-S *;58,68;$/lt\n"
            "2026;7;GASOIL 50-S *;58,68;$/lt\n"
            "2026;8;GASOIL 50-S *;S/C;S/C\n"
            "2026;7;SUPER 95 *;75,10;$/lt\n",
            encoding="utf-8-sig",
        )

    def test_sin_producto_lista_los_productos(self):
        assert h.combustible_ancap()["productos"] == ["GASOIL 50-S *", "SUPER 95 *"]

    def test_la_serie_viene_deduplicada(self):
        r = h.combustible_ancap("GASOIL 50-S *")
        assert r["precios"] == [
            {"mes": "2026-07", "precio": 58.68, "unidad": "$/lt"},
            {"mes": "2026-08", "precio": None, "unidad": ""},
        ]

    def test_un_mes(self):
        assert h.combustible_ancap("SUPER 95 *", 2026, 7)["precios"][0]["precio"] == 75.10

    def test_el_nombre_comun_resuelve_y_el_desconocido_sugiere(self):
        assert h.combustible_ancap("gasoil")["producto"] == "GASOIL 50-S *"
        assert h.combustible_ancap("nafta")["producto"] == "SUPER 95 *"
        with pytest.raises(ValueError, match="Parecidos: .*GASOIL 50-S"):
            h.combustible_ancap("gasoil 90")


class TestSinRed:
    def test_rut_y_cedula(self):
        assert h.validar_documento("1.234.567-2", "ci")["valido"] is True
        r = h.validar_documento("1.234.567-3", "ci")
        assert (r["valido"], r["estado"]) == (False, "dv_no_valida")
        assert "DGI" in r["nota"]

    def test_una_cedula_de_puros_ceros_no_es_valida(self):
        """Los ceros cierran el verificador y no son la cédula de nadie (informe de fallas, 08/12/2026)."""
        r = h.validar_documento("0" * 8, "ci")  # armado: el literal lo caza la guarda de privacidad
        assert (r["valido"], r["estado"], r["normalizado"]) == (False, "vacio_o_cero", None)
        assert h.validar_documento("000000000000", "rut")["valido"] is False

    def test_los_digitos_de_ancho_completo_se_normalizan_a_ascii(self):
        """Antes, ocho ceros de ancho completo salían válidos y `normalizado` traía esos caracteres."""
        r = h.validar_documento("\uff11.234.567-2", "ci")
        assert (r["normalizado"], r["valido"]) == ("12345672", True)
        ancho = h.validar_documento("\uff10" * 8, "ci")
        assert (ancho["valido"], ancho["estado"]) == (False, "vacio_o_cero")

    def test_una_lista_en_una_llamada(self):
        """Validar 397 RUT costaba 397 llamadas (auditoría, 14/12/2026). Es cálculo local, sin datos de nadie."""
        r = h.validar_documento(numeros=["1.234.567-2", "1.234.567-3", "abc"], tipo="ci")
        assert [x["valido"] for x in r["lista"]] == [True, False, False]
        assert [x["numero"] for x in r["lista"]] == ["1.234.567-2", "1.234.567-3", "abc"]
        assert (r["validos"], r["invalidos"], r["valido"]) == (1, 2, False)

    def test_numero_y_lista_a_la_vez_o_una_lista_vacia_se_rechaza(self):
        with pytest.raises(ValueError):
            h.validar_documento("1.234.567-2", "ci", numeros=["1.234.567-2"])
        with pytest.raises(ValueError):
            h.validar_documento(numeros=[], tipo="ci")
        # Sin lista, un número vacío sigue siendo un resultado de dominio y no un error.
        assert h.validar_documento("", "ci")["valido"] is False
        with pytest.raises(ValueError, match="1000"):
            h.validar_documento(numeros=["1"] * 1001, tipo="ci")

    def test_semana(self):
        r = h.semana("2027-01-01")
        assert (r["etiqueta_con_anio"], r["desde"], r["hasta"]) == ("2026-W53", "2026-12-28", "2027-01-03")

    def test_semana_que_cruza_el_primer_anio_calculable_trae_sus_feriados_y_avisa(self):
        r = h.semana("2001-12-31")
        assert [f["fecha"] for f in r["feriados"]] == ["2002-01-01", "2002-01-06"]
        assert "2002" in r["nota"]

    def test_semana_entera_anterior_a_2002_no_trae_feriados_y_avisa(self):
        r = h.semana("2001-05-18")
        assert r["feriados"] == []
        assert "se calculan desde 2002" in r["nota"]

    @pytest.mark.parametrize(
        "pedido",
        [
            lambda: h.semana("9999-12-31"),
            lambda: h.feriados(desde="9999-12-01", hasta="9999-12-31"),
        ],
    )
    def test_el_fin_del_calendario_se_rechaza_con_motivo(self, pedido):
        with pytest.raises(ValueError, match="fin del calendario"):
            pedido()


class TestGeocodificar:
    def test_devuelve_calidad_coordenada_y_fuente(self, monkeypatch):
        from uydatos import ideuy

        respuesta = {
            "idTipoClasificacion": 1,
            "error": "",
            "puntoX": -56.18,
            "puntoY": -34.90,
            "direccion": {
                "calle": {"nombre_normalizado": "AVENIDA 18 DE JULIO"},
                "numero": {"nro_puerta": 1360},
                "localidad": {"nombre_normalizado": "MONTEVIDEO"},
            },
        }
        monkeypatch.setattr(ideuy, "_consultar", lambda url: [respuesta])
        r = h.geocodificar_direccion("Av. 18 de Julio 1360", "Montevideo", "Montevideo")
        assert (r["calidad"], r["lat"], r["lon"]) == ("puerta_exacta", -34.90, -56.18)
        assert r["fuente"].startswith("IDE.uy")

    def test_direccion_vacia(self):
        with pytest.raises(ValueError, match="vacía"):
            h.geocodificar_direccion("  ")


class TestVentasCombustible:
    @pytest.fixture(autouse=True)
    def ventas(self, cache_temporal):
        cache_temporal.mkdir(parents=True, exist_ok=True)
        (cache_temporal / "ancap_ventas.csv").write_text(
            "Mercado;Mes;Anio;FamiliaDeProducto;LineaDeProducto;Bandera;CantidadCorregida;Unidad\n"
            "INTERNO;01;2024;BLANCOS;GAS OIL;B/N;100,5;Miles de m3\n"
            "INTERNO;02;2024;BLANCOS;GAS OIL;B/N;90;Miles de m3\n"
            "Bunker;01;2024;BLANCOS;GAS OIL;B/E;10;Miles de m3\n"
            "Bunker;01;2024;BLANCOS;GAS OIL;B/N;5;Miles de m3\n"
            "INTERNO;01;2025;BLANCOS;GAS OIL;B/N;-0,5;Miles de m3\n"
            "INTERNO;01;2024;SOLVENTES;QUEROSENOS;B/N;1;Miles de m3\n"
            "INTERNO;01;2024;BLANCOS;QUEROSENO;B/N;2;Miles de m3\n"
            "INTERNO;02;2024;COMBUSTIBLES SÓLIDOS;PETCOKE;B/N;3000;Toneladas\n",
            encoding="utf-8",
        )

    def test_sin_linea_lista_productos_y_meses_que_faltan(self):
        r = h.ventas_combustible()
        assert {x["linea"] for x in r["lineas"]} == {"GAS OIL", "QUEROSENOS", "QUEROSENO", "PETCOKE"}
        assert next(x for x in r["lineas"] if x["linea"] == "PETCOKE")["unidad"] == "Toneladas"
        assert r["cobertura"]["2025"] == list(range(2, 13))

    def test_suma_banderas_y_mercados_y_dice_cuantos_meses_tiene_cada_anio(self):
        r = h.ventas_combustible("gas oil")
        assert r["ventas"][0] == {"mes": "2024-01", "cantidad": 115.5}
        assert r["por_anio"][0]["meses"] == 2 and r["por_anio"][1]["cantidad"] == -0.5

    def test_un_mercado_y_un_periodo(self):
        r = h.ventas_combustible("GAS OIL", "bunker", "2024-01", "2024-12")
        assert r["mercado"] == "Bunker" and r["ventas"] == [{"mes": "2024-01", "cantidad": 15.0}]

    def test_queroseno_y_querosenos_no_se_mezclan(self):
        assert h.ventas_combustible("QUEROSENO")["ventas"][0]["cantidad"] == 2.0

    def test_linea_o_mercado_inexistente_dicen_que_hay(self):
        with pytest.raises(ValueError, match="GAS OIL"):
            h.ventas_combustible("gasoil")
        with pytest.raises(ValueError, match="INTERNO"):
            h.ventas_combustible("GAS OIL", "Montevideo")


class TestIndicadorSocial:
    PAGINA = (
        "<html><head><title>Tasa de empleo según departamento. Total país | MIDES</title>"
        '<meta name="description" content="Ocupados sobre población en edad de trabajar." /></head><body>'
        '<input name="current_filters" value="{&quot;Departamento&quot;:{&quot;Salto&quot;:&quot;Salto&quot;},'
        '&quot;A\\u00f1o&quot;:{&quot;2023&quot;:&quot;2023&quot;,&quot;2024&quot;:&quot;2024&quot;}}" />'
        "<table><tr><th>Departamento</th><th>2023</th><th>2024</th></tr>"
        "<tr><td>Salto</td><td>50,1</td><td>-</td></tr><tr><td>Paysandú</td><td>52</td><td>53,5</td></tr>"
        "<tr><td>Total</td><td>57</td><td>57,9</td></tr></table>"
        "<h3>Fuente</h3><p>INE Encuesta Continua de Hogares</p><h3>Unidad de observación</h3><p>Por cien</p>"
        "<h3>Período</h3><ul><li>Año de inicio:\n2006</li><li>Año de fin:\n2024</li></ul>"
        "<footer></footer></body></html>"
    )

    @pytest.fixture(autouse=True)
    def sin_red(self, monkeypatch):
        import json

        from uydatos import observatorio

        monkeypatch.setattr(
            observatorio, "indice", lambda: ["tasa-empleo-segun-departamento-total-pais", "tasa-empleo-total-pais"]
        )
        monkeypatch.setattr(
            observatorio.red, "bajar", lambda url, ruta: ruta.write_text(self.PAGINA, encoding="utf-8") or ruta
        )
        self.json = json

    def test_buscar_devuelve_nombres_y_el_total(self):
        r = h.buscar_indicador_social("empleo departamento")
        assert r["indicadores"] == ["tasa-empleo-segun-departamento-total-pais"] and r["total"] == 2

    def test_una_frase_entera_ignora_las_palabras_que_no_discriminan(self, monkeypatch):
        """Informe de uso 0.24: «ingresos de los hogares» daba cero porque el «de los» tenía que estar
        en el nombre del indicador, y no está."""
        from uydatos import observatorio

        monkeypatch.setattr(
            observatorio,
            "indice",
            lambda: ["promedio-ingresos-del-hogar-total-pais", "tasa-empleo-total-pais"],
        )
        r = h.buscar_indicador_social("ingresos de los hogares")
        assert r["indicadores"] == ["promedio-ingresos-del-hogar-total-pais"]
        assert "por separado" not in r["nota"]

    def test_la_palabra_de_la_calle_encuentra_el_indicador(self, monkeypatch):
        from uydatos import observatorio

        monkeypatch.setattr(
            observatorio,
            "indice",
            lambda: ["tasa-neta-asistencia-segun-subsistema-educativo-total-pais", "tasa-empleo-total-pais"],
        )
        r = h.buscar_indicador_social("asistencia escolar")
        assert r["indicadores"] == ["tasa-neta-asistencia-segun-subsistema-educativo-total-pais"]

    def test_si_ninguno_tiene_todas_las_palabras_busca_por_separado(self, monkeypatch):
        from uydatos import observatorio

        monkeypatch.setattr(
            observatorio,
            "indice",
            lambda: ["poblacion-trabajadora-total-pais", "cantidad-personas-total-pais"],
        )
        r = h.buscar_indicador_social("gente trabajando")
        assert set(r["indicadores"]) == {"poblacion-trabajadora-total-pais", "cantidad-personas-total-pais"}
        assert "se buscó por separado" in r["nota"]

    def test_lee_la_ficha_la_tabla_y_los_avisos(self):
        r = h.indicador_social("tasa-empleo-segun-departamento-total-pais")
        assert r["unidad"] == "Por cien" and r["fuente_del_dato"] == "INE Encuesta Continua de Hogares"
        assert r["filas"][0] == {"dimensiones": {"Departamento": "Salto"}, "valores": {"2023": 50.1, "2024": None}}
        assert any("filas de total" in a for a in r["avisos"])

    PAGINA_TRAMOS = (
        "<html><head><title>Pobreza según tramo de edad. Total país | MIDES</title>"
        '<meta name="description" content="Personas bajo la línea de pobreza." /></head><body>'
        '<input name="current_filters" value="{&quot;Edad&quot;:{&quot;0 a 14&quot;:&quot;0 a 14&quot;},'
        '&quot;A\\u00f1o&quot;:{&quot;2023&quot;:&quot;2023&quot;}}" />'
        "<table><tr><th>Edad</th><th>2023</th></tr>"
        "<tr><td>0 a 14</td><td>18,8</td></tr><tr><td>14 a 24</td><td>20,9</td></tr>"
        "<tr><td>65 y más años</td><td>2,2</td></tr><tr><td>Total</td><td>10,1</td></tr></table>"
        "<h3>Fuente</h3><p>INE Encuesta Continua de Hogares</p><h3>Unidad de observación</h3><p>Por cien</p>"
        "<h3>Período</h3><ul><li>Año de inicio:\n2006</li><li>Año de fin:\n2023</li></ul></body></html>"
    )

    def test_avisa_si_los_tramos_de_edad_se_superponen(self, monkeypatch):
        """Informe v0.19: la fuente publica «0 a 14» y «14 a 24» y el 14 entra en los dos."""
        from uydatos import observatorio

        monkeypatch.setattr(
            observatorio.red, "bajar", lambda url, ruta: ruta.write_text(self.PAGINA_TRAMOS, encoding="utf-8") or ruta
        )
        r = h.indicador_social("tasa-empleo-segun-departamento-total-pais")
        aviso = next(a for a in r["avisos"] if "superponen" in a)
        assert "0 a 14" in aviso and "14 a 24" in aviso

    def test_sin_solape_no_avisa_de_tramos(self, monkeypatch):
        from uydatos import observatorio

        sin_solape = self.PAGINA_TRAMOS.replace("0 a 14", "0 a 13")
        monkeypatch.setattr(
            observatorio.red, "bajar", lambda url, ruta: ruta.write_text(sin_solape, encoding="utf-8") or ruta
        )
        r = h.indicador_social("tasa-empleo-segun-departamento-total-pais")
        assert not any("superponen" in a for a in r["avisos"])

    PAGINA_UN_CORTE = (
        "<html><head><title>Pobreza según departamento. Total país | MIDES</title>"
        '<meta name="description" content="Personas bajo la línea de pobreza." /></head><body>'
        '<input name="current_filters" value="{&quot;Departamento&quot;:{&quot;Montevideo&quot;:'
        "&quot;Montevideo&quot;},&quot;A\\u00f1o&quot;:{&quot;2006&quot;:&quot;2006&quot;,"
        '&quot;2022&quot;:&quot;2022&quot;,&quot;2023&quot;:&quot;2023&quot;}}" />'
        '<a href="/ministerio-desarrollo-social/export-table/8083/csv">Exportar</a>'
        '<input type="radio" name="filter_options" value="2006" />'
        '<input type="radio" name="filter_options" value="2022" />'
        '<input type="radio" name="filter_options" value="2023" />'
        "<table><tr><th>Departamento</th><th>2023</th></tr>"
        "<tr><td>Montevideo</td><td>12,8</td></tr><tr><td>Salto</td><td>14,3</td></tr>"
        "<tr><td>Total</td><td>10,1</td></tr></table>"
        "<h3>Fuente</h3><p>INE Encuesta Continua de Hogares</p><h3>Unidad de observación</h3><p>Por cien</p>"
        "<h3>Período</h3><ul><li>Año de inicio:\n2006</li><li>Año de fin:\n2023</li></ul></body></html>"
    )
    CSV_UN_CORTE = (
        '"Departamento";"2006";"2022";"2023"\n'
        '"Montevideo";"32,9";"12,8";"12,8"\n'
        '"Salto";"39,4";"10,2";"14,3"\n'
        '"Total";"32,5";"9,9";"10,1"\n'
    )

    def test_completa_la_serie_desde_la_exportacion(self, monkeypatch):
        """Informe v0.19: la página por departamento trae un solo corte; el servicio exporta los 18 años."""
        from uydatos import observatorio

        def bajar(url, ruta):
            texto = self.CSV_UN_CORTE if "export-table" in url else self.PAGINA_UN_CORTE
            ruta.write_text(texto, encoding="utf-8")
            return ruta

        monkeypatch.setattr(observatorio.red, "bajar", bajar)
        r = h.indicador_social("tasa-empleo-segun-departamento-total-pais")
        assert r["periodos"] == ["2006", "2022", "2023"]
        assert r["parcial"] is False and r["periodos_disponibles"] == []
        salto = next(f for f in r["filas"] if f["dimensiones"]["Departamento"] == "Salto")
        assert salto["valores"] == {"2006": 39.4, "2022": 10.2, "2023": 14.3}
        assert any("serie completa" in a for a in r["avisos"])
        assert not any("esta lectura no trae" in a for a in r["avisos"])

    def test_si_la_exportacion_no_responde_queda_parcial_y_lo_dice(self, monkeypatch):
        from uydatos import observatorio

        def bajar(url, ruta):
            if "export-table" in url:
                raise OSError("sin red")
            ruta.write_text(self.PAGINA_UN_CORTE, encoding="utf-8")
            return ruta

        monkeypatch.setattr(observatorio.red, "bajar", bajar)
        r = h.indicador_social("tasa-empleo-segun-departamento-total-pais")
        assert r["parcial"] is True
        assert any("no se pudo bajar" in a for a in r["avisos"])

    def test_el_bajado_es_el_de_la_tabla_que_sustento_los_datos(self, monkeypatch):
        """Si la serie viene de la exportación, `bajado` es la copia del CSV, no la de la página."""
        from uydatos import observatorio

        def bajar(url, ruta):
            if "export-table" in url:
                ruta.write_text(self.CSV_UN_CORTE, encoding="utf-8")
                os.utime(ruta, (1_800_000_000, 1_800_000_000))  # una fecha que la página no tiene
            else:
                ruta.write_text(self.PAGINA_UN_CORTE, encoding="utf-8")
            return ruta

        monkeypatch.setattr(observatorio.red, "bajar", bajar)
        r = h.indicador_social("tasa-empleo-segun-departamento-total-pais")
        carpeta = cache.directorio() / "observatorio"
        csv = carpeta / "tasa-empleo-segun-departamento-total-pais.csv"
        pagina = carpeta / "tasa-empleo-segun-departamento-total-pais.html"
        assert r["bajado"] == cache.sello(csv)
        assert r["bajado"] != cache.sello(pagina)

    def test_el_filtro_compara_sin_tildes(self):
        r = h.indicador_social("tasa-empleo-segun-departamento-total-pais", "paysandu")
        assert [f["dimensiones"]["Departamento"] for f in r["filas"]] == ["Paysandú"] and r["filas_totales"] == 1

    def test_un_indicador_que_no_esta_en_el_indice_sugiere(self):
        with pytest.raises(ValueError, match="tasa-empleo-segun-departamento-total-pais"):
            h.indicador_social("tasa-empleo-segun-departamentos")

    def test_un_filtro_sin_filas_dice_que_valores_hay(self):
        with pytest.raises(ValueError, match="Salto"):
            h.indicador_social("tasa-empleo-segun-departamento-total-pais", "Rivera")

    PAGINA_VIEJA = "<html><head><title>X</title></head><body><table></table></body></html>"

    def test_un_indicador_ilegible_sale_de_la_busqueda(self, monkeypatch):
        from uydatos import observatorio

        monkeypatch.setattr(
            observatorio.red, "bajar", lambda url, ruta: ruta.write_text(self.PAGINA_VIEJA, encoding="utf-8") or ruta
        )
        with pytest.raises(observatorio.ObservatorioInvalido):
            h.indicador_social("tasa-empleo-total-pais")
        r = h.buscar_indicador_social("empleo")
        assert "tasa-empleo-total-pais" not in r["indicadores"]
        assert r["descartados_ilegibles"] == 1 and r["encontrados"] == 1
        assert "última lectura fue rechazada" in r["nota"]
        assert "30 días" in r["nota"]

    def test_un_indicador_recuperado_vuelve_a_la_busqueda(self, monkeypatch):
        from uydatos import observatorio

        slug = "tasa-empleo-total-pais"
        monkeypatch.setattr(
            observatorio.red, "bajar", lambda url, ruta: ruta.write_text(self.PAGINA_VIEJA, encoding="utf-8")
        )
        with pytest.raises(observatorio.ObservatorioInvalido):
            h.indicador_social(slug)
        assert slug not in h.buscar_indicador_social("empleo")["indicadores"]
        monkeypatch.setattr(observatorio.red, "bajar", lambda url, ruta: ruta.write_text(self.PAGINA, encoding="utf-8"))
        assert h.indicador_social(slug)["filas"]
        r = h.buscar_indicador_social("empleo")
        assert slug in r["indicadores"]
        assert r["descartados_ilegibles"] == 0

    def test_sin_ilegibles_no_descarta_nada(self):
        r = h.buscar_indicador_social("empleo")
        assert r["descartados_ilegibles"] == 0 and len(r["indicadores"]) == 2

    def test_dos_lecturas_concurrentes_no_pierden_marcas(self, monkeypatch):
        from concurrent.futures import ThreadPoolExecutor
        from pathlib import Path
        from threading import Barrier

        from mcp_uruguay.herramientas import sinred

        barrera = Barrier(2)
        escribir = Path.write_text

        def simultanea(ruta, *args, **kwargs):
            resultado = escribir(ruta, *args, **kwargs)
            if ruta.name.endswith(".nuevo"):
                barrera.wait(timeout=5)
            return resultado

        monkeypatch.setattr(Path, "write_text", simultanea)
        slugs = ["tasa-empleo-total-pais", "tasa-empleo-segun-departamento-total-pais"]
        with ThreadPoolExecutor(max_workers=2) as grupo:
            list(grupo.map(sinred._marcar_ilegible, slugs))
        assert sinred._ilegibles() == set(slugs)

    def test_la_marca_usa_el_reloj_de_uruguay(self, monkeypatch):
        from datetime import date

        from mcp_uruguay import cache
        from mcp_uruguay.herramientas import sinred

        monkeypatch.setattr(cache, "hoy", lambda: date(2026, 10, 31))
        sinred._marcar_ilegible("tasa-empleo-total-pais")
        assert sinred._leer_marcas()["tasa-empleo-total-pais"] == "2026-10-31"
        assert "tasa-empleo-total-pais" in sinred._ilegibles()

    def test_una_lectura_valida_retira_tambien_una_marca_del_registro_anterior(self, cache_temporal):
        from mcp_uruguay import cache

        slug = "tasa-empleo-total-pais"
        ruta = cache_temporal / "observatorio" / "ilegibles.json"
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_text(self.json.dumps({slug: cache.hoy().isoformat()}), encoding="utf-8")
        assert h.buscar_indicador_social("empleo")["descartados_ilegibles"] == 1
        assert h.indicador_social(slug)["filas"]
        assert h.buscar_indicador_social("empleo")["descartados_ilegibles"] == 0

    def test_la_marca_de_ilegible_vence(self):
        from datetime import timedelta

        from mcp_uruguay import cache

        ruta = cache.directorio() / "observatorio" / "ilegibles.json"
        ruta.parent.mkdir(parents=True, exist_ok=True)
        vieja = (cache.hoy() - timedelta(days=31)).isoformat()
        ruta.write_text(self.json.dumps({"tasa-empleo-total-pais": vieja}), encoding="utf-8")
        assert h.buscar_indicador_social("empleo")["descartados_ilegibles"] == 0


class TestParidadCombustibles:
    @pytest.fixture(autouse=True)
    def archivos(self, cache_temporal, monkeypatch):
        from uydatos import ursea

        d = cache_temporal / "ursea"
        d.mkdir(parents=True, exist_ok=True)
        cols = ursea.COLUMNAS_PPI

        def fila(inicio, fin, super_ag, gasoil_ag):
            v = {c: "1" for c in cols[2:]}
            v.update({"Super_ExP_AC": str(super_ag), "Gasoil50S_ExP_AC": str(gasoil_ag)})
            for c in ("Premium_ExP_AC", "Gasoil10S_ExP_AC"):
                v[c] = "30"
            return ",".join([inicio, fin] + [v[c] for c in cols[2:]])

        (d / ursea.ARCHIVOS["ppi"][1]).write_text(
            ",".join(cols)
            + "\n"
            + fila("2026-06-26", "2026-07-25", 35.7, 37.05)
            + "\n"
            + fila("2026-07-26", "2026-08-25", 37.04, 39.85)
            + "\n",
            encoding="utf-8",
        )
        ex = "Año-Mes;Producto;Unidad;PrecioExPlantaUYU\n"
        for p_ in ("Gasolina Super 95", "Gasolina Premium 97", "Gasoil 50-S", "Gasoil 10-S"):
            ex += f"2026-08;{p_};$/lt;34,92\n2026-09;{p_};$/lt;38\n"
        (d / ursea.ARCHIVOS["ex_planta"][1]).write_text(ex, encoding="utf-8")
        (d / ursea.ARCHIVOS["componentes"][1]).write_text(
            "producto,fecha_cierre,fecha_vigencia,precio_fob_ajustado,subtotal_3_precio_ex_planta_con_biocombustible,"
            "total_precio_ex_planta_1,tipo_cambio_promedio,total_precio_ex_planta_2\n"
            "Gas Oil 50S,2026-08-25,2026-08-01,1010.24,1131.35,1475.74,40.25,59.39\n",
            encoding="utf-8",
        )

    def test_sin_producto_resume_los_cuatro(self):
        r = h.paridad_combustibles()
        assert [x["producto"] for x in r["resumen"]] == [
            "Gasolina Super 95",
            "Gasolina Premium 97",
            "Gasoil 50-S",
            "Gasoil 10-S",
        ]
        gasoil = r["resumen"][2]
        assert gasoil["ultimo"] == {
            "mes": "2026-09",
            "ancap_ex_planta": 38.0,
            "ppi": 39.85,
            "diferencia": -1.85,
            "diferencia_pct": -4.6,
        }
        assert gasoil["meses"] == 2 and "sin impuestos" in r["metodo"]

    def test_con_producto_la_serie_y_el_desglose(self):
        r = h.paridad_combustibles("gasoil 50-s", desde="2026-08", hasta="2026-08")
        assert r["producto"] == "Gasoil 50-S" and [s["mes"] for s in r["serie"]] == ["2026-08"]
        assert r["desglose_ultimo"]["precio_fob_ajustado"] == 1010.24
        assert any("publica la vigencia" in a for a in r["avisos"])

    def test_el_glp_no_se_compara(self):
        with pytest.raises(ValueError, match="GLP no"):
            h.paridad_combustibles("GLP")


class TestPedidosDeInformes:
    @pytest.fixture(autouse=True)
    def archivos(self, cache_temporal):
        d = cache_temporal / "parlamento"
        d.mkdir(parents=True, exist_ok=True)
        (d / "pedidos-informes.csv").write_text(
            "Organismo,Fecha,Autores,Tema,Estado,URLoficio,URLcontestacion\n"
            "MINISTERIO DE SALUD PÚBLICA,2025/03/01,Ana Pérez,VACUNAS,CONTESTADO,https://x/o1.pdf,https://x/c1.pdf\n"
            "MINISTERIO DE TRANSPORTE Y OBRAS PÚBLICAS,2025/04/10,Ana Pérez +  Juan Gómez,RUTA 3,VENCIDO,https://x/o2.pdf,\n",
            encoding="utf-8",
        )
        (d / "nomina.csv").write_text(
            "Nombre,Genero,Edad,PartidoPolitico,Departamento,HojaVotacion\n"
            '"PÉREZ LÓPEZ, ANA",Mujer,40,Partido A,Salto,1.0\n'
            '"GÓMEZ RUIZ, JUAN",Varón,50,Partido B,Rivera,2.0\n',
            encoding="utf-8",
        )

    def test_resumen_general_sin_lista_de_pedidos(self):
        r = h.pedidos_de_informes()
        assert r["total"]["pedidos"] == 2 and r["total"]["pct_contestado_con_plazo_cumplido"] == 50.0
        assert r["pedidos_por_partido"] == {"Partido A": 2, "Partido B": 1} and r["pedidos"] == []

    def test_por_organismo_trae_los_pedidos_con_enlaces(self):
        r = h.pedidos_de_informes(organismo="transporte")
        assert r["total"]["pedidos"] == 1 and r["pedidos"][0]["url_oficio"] == "https://x/o2.pdf"
        assert r["pedidos"][0]["autores"] == ["Ana Pérez", "Juan Gómez"]

    def test_por_tema_sin_tildes(self):
        assert h.pedidos_de_informes(tema="vacunas")["pedidos"][0]["tema"] == "VACUNAS"

    def test_un_organismo_sin_pedidos_lo_dice(self):
        with pytest.raises(ValueError, match="ningún pedido"):
            h.pedidos_de_informes(organismo="turismo")


def test_busqueda_catalogo_con_licencia_y_paginacion(monkeypatch):
    from mcp_uruguay.herramientas import sinred

    pedidos = []

    def accion(nombre, **args):
        pedidos.append((nombre, args))
        return {"count": 8, "results": [{"name": "ejemplo", "title": "Ejemplo", "license_id": "odc-uy"}]}

    monkeypatch.setattr(sinred.catalogo, "accion", accion)
    resultado = sinred.buscar_datasets_catalogo(" Salto ", 3, 2)
    assert pedidos == [("package_search", {"q": "Salto", "rows": 3, "start": 3})]
    assert resultado["total"] == 8
    assert resultado["datasets"][0]["licencia"] == "odc-uy"
    assert resultado["datasets"][0]["url"] == "https://catalogodatos.gub.uy/dataset/ejemplo"
