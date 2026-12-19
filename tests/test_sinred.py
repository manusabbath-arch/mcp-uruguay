"""Las herramientas de `sinred.py`, sin red: documentos, semanas, catálogos, indicadores, paridad y diagnóstico.

Las fuentes que salen a internet (el índice y las páginas del Observatorio, los CSV de URSEA y
ANCAP ex planta) van sembradas en la caché desde `tests/fixtures/`; las que no salen (RUT, cédula,
semanas ISO) se prueban directo. `diagnostico()` se prueba contra un directorio de caché armado a mano.
"""

from __future__ import annotations

import re
import shutil
from pathlib import Path

import pytest
from uydatos import catalogo, ideuy, red

from mcp_uruguay import herramientas as h

FIXTURES = Path(__file__).parent / "fixtures"
SEXO = "porcentaje-personas-situacion-pobreza-segun-sexo"
DEPTOS = "porcentaje-personas-situacion-pobreza-segun-departamento-y-tramo-de-edad"
URL_SEXO = f"https://www.gub.uy/ministerio-desarrollo-social/indicador/{SEXO}"
SELLO = r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}-03:00"


def _fuera_de_linea(*args, **kwargs):
    raise AssertionError("un test offline no debería salir a la red")


@pytest.fixture(autouse=True)
def sin_red(monkeypatch):
    """Todo lo que se lee viene de la caché sembrada: una bajada es un error del test."""
    monkeypatch.setattr(red, "bajar", _fuera_de_linea)
    monkeypatch.setattr(red, "pedir", _fuera_de_linea)


def _sembrar(cache: Path, origen: Path, destino: Path) -> None:
    destino.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(origen, destino)


@pytest.fixture
def indicadores(cache_temporal):
    """El índice del sitemap del MIDES y dos páginas de indicador, sembrados en la caché."""
    indice = cache_temporal / "observatorio" / "indice.json"
    _sembrar(cache_temporal, FIXTURES / "sinred_observatorio_indice.json", indice)
    for slug in (SEXO, DEPTOS):
        _sembrar(
            cache_temporal,
            FIXTURES / f"sinred_observatorio_{slug}.html",
            cache_temporal / "observatorio" / f"{slug}.html",
        )


@pytest.fixture
def ursea(cache_temporal):
    """El PPI y los componentes de URSEA, y el ex planta de ANCAP, sembrados en la caché."""
    _sembrar(cache_temporal, FIXTURES / "sinred_ursea_ppi.csv", cache_temporal / "ursea" / "ppi_da_nuevo.csv")
    _sembrar(
        cache_temporal,
        FIXTURES / "sinred_ursea_ex_planta.csv",
        cache_temporal / "ursea" / "datos-de-precios-de-combustibles-ex-planta.csv",
    )
    _sembrar(
        cache_temporal,
        FIXTURES / "sinred_ursea_componentes.csv",
        cache_temporal / "ursea" / "componentes-del-ppi-de-gasolinas-gasoils-y-glp.csv",
    )


class TestValidarDocumento:
    def test_un_rut_valido(self):
        # El número de este test no se pudo confirmar como sintético: no está en el `uydatos` de
        # arriba (que arma los RUT desde una base fija), ni en el padrón público de sanciones de la
        # DSS, ni en el historial del repo hermano de datos abiertos. Por eso la guarda de
        # privacidad lo cuenta como pendiente en vez de darlo por bueno, y hay que revisarlo a mano.
        r = h.validar_documento("211003600015", "rut")
        assert (r["tipo"], r["normalizado"], r["estado"], r["valido"]) == ("rut", "211003600015", "valido", True)
        assert "DGI" in r["nota"]

    def test_un_rut_con_digito_verificador_mal(self):
        r = h.validar_documento("211003600016", "rut")
        assert (r["estado"], r["valido"]) == ("dv_no_valida", False)

    def test_el_cero_inicial_que_excel_se_come(self):
        """`12345678919` llegó sin el cero adelante (un float de Excel): vuelve a las doce cifras."""
        r = h.validar_documento("12345678919", "rut")
        assert (r["estado"], r["valido"], r["normalizado"]) == ("dv_ok_estructura_rara", True, "012345678919")

    def test_una_ci_con_separadores(self):
        r = h.validar_documento("1.234.567-2", "ci")
        assert (r["tipo"], r["estado"], r["normalizado"], r["valido"]) == ("ci", "valido", "12345672", True)

    def test_una_ci_con_digito_verificador_mal(self):
        r = h.validar_documento("1.234.567-3", "ci")
        assert (r["estado"], r["valido"]) == ("dv_no_valida", False)

    def test_un_tipo_que_no_es(self):
        with pytest.raises(ValueError, match="tipo: 'rut' o 'ci'"):
            h.validar_documento("1.234.567-2", "pasaporte")


class TestSemana:
    def test_un_jueves_de_octubre(self):
        r = h.semana("2026-10-08")
        assert r == {
            "etiqueta": "W41",
            "etiqueta_con_anio": "2026-W41",
            "desde": "2026-10-05",
            "hasta": "2026-10-11",
            "de_total": "W41/53",
            "feriados": [],
            "nota": (
                "Semana ISO 8601, de lunes a domingo. El año de la semana puede no ser el del día. "
                "`feriados`: los nacionales que se observan esa semana (los trasladados, en su lunes)."
            ),
        }

    def test_el_anio_de_la_semana_no_es_el_del_dia(self):
        """El 01/01/2027 es la W53 de 2026 y el 29/12/2025 es la W1 de 2026."""
        r = h.semana("2027-01-01")
        assert (r["etiqueta_con_anio"], r["desde"], r["hasta"], r["de_total"]) == (
            "2026-W53",
            "2026-12-28",
            "2027-01-03",
            "W53/53",
        )
        r = h.semana("2025-12-29")
        assert (r["etiqueta_con_anio"], r["desde"], r["hasta"], r["de_total"]) == (
            "2026-W01",
            "2025-12-29",
            "2026-01-04",
            "W1/53",
        )

    def test_una_fecha_mal_escrita(self):
        with pytest.raises(ValueError, match=r"fecha: '2026-13-01' no es una fecha AAAA-MM-DD"):
            h.semana("2026-13-01")


class TestGeocodificarDireccion:
    @staticmethod
    def _geocodificar_falso(direccion, localidad="", departamento=""):
        """Lo que devuelve `ideuy.geocodificar` cuando la API encuentra la puerta pedida."""
        return {
            "direccion": direccion,
            "localidad": localidad,
            "departamento": departamento,
            "calidad": "puerta_exacta",
            "lat": -34.9056,
            "lon": -56.1964,
            "dentro_de_uruguay": True,
            "puerta_pedida": 1360,
            "puerta_devuelta": 1360,
            "direccion_devuelta": "AVENIDA 18 DE JULIO 1360",
            "metodo": "v0",
            "aviso_de_la_api": "",
        }

    def test_pasa_la_respuesta_y_agrega_la_nota_y_la_fuente(self, monkeypatch):
        monkeypatch.setattr(ideuy, "geocodificar", self._geocodificar_falso)
        r = h.geocodificar_direccion("Avenida 18 de Julio 1360", "Montevideo", "Montevideo")
        assert (r["calidad"], r["lat"], r["lon"], r["puerta_devuelta"]) == ("puerta_exacta", -34.9056, -56.1964, 1360)
        assert r["fuente"] == h.FUENTE_IDE
        assert "puerta_exacta" in r["nota"]

    def test_una_direccion_vacia(self):
        with pytest.raises(ValueError, match="direccion vacía"):
            h.geocodificar_direccion("   ")

    def test_una_esquina_que_aparece_en_varias_localidades_no_da_coordenada(self, monkeypatch):
        """Informe v0.19: «18 de Julio y Ejido» sin localidad devolvía una coordenada en Pando."""

        def ambiguo(direccion, localidad="", departamento=""):
            return {
                **self._geocodificar_falso(direccion, localidad, departamento),
                "calidad": "calle_sin_numero",
                "lat": -34.7215,
                "lon": -55.9610,
                "direccion_devuelta": "18 DE JULIO PANDO",
                "aviso_de_la_api": "la dirección aparece en 32 localidades y se eligió una: pasar `localidad`",
            }

        monkeypatch.setattr(ideuy, "geocodificar", ambiguo)
        r = h.geocodificar_direccion("18 de Julio y Ejido")
        assert r["calidad"] == "esquina_ambigua"
        assert (r["lat"], r["lon"], r["dentro_de_uruguay"]) == (None, None, None)
        assert "no se devuelve coordenada" in r["aviso_de_la_api"]
        assert "esquina_ambigua" in r["nota"]

    def test_una_esquina_resuelta_conserva_la_coordenada(self, monkeypatch):
        def esquina(direccion, localidad="", departamento=""):
            return {**self._geocodificar_falso(direccion, localidad, departamento), "calidad": "esquina"}

        monkeypatch.setattr(ideuy, "geocodificar", esquina)
        r = h.geocodificar_direccion("18 de Julio y Ejido")
        assert r["calidad"] == "esquina" and r["lat"] == -34.9056


class TestRecursosCatalogo:
    def test_lista_los_recursos_del_dataset(self, monkeypatch):
        def recursos_falsos(dataset):
            return [
                {
                    "nombre": "Datos de precios de combustibles",
                    "url": "https://catalogodatos.gub.uy/dataset/x/resource/y/download/datos.csv",
                    "formato": "CSV",
                    "modificado": "2026-10-12",
                }
            ]

        monkeypatch.setattr(catalogo, "recursos", recursos_falsos)
        r = h.recursos_catalogo("ancap-precio-combustible-pe")
        assert r == {
            "dataset": "ancap-precio-combustible-pe",
            "recursos": [
                {
                    "nombre": "Datos de precios de combustibles",
                    "url": "https://catalogodatos.gub.uy/dataset/x/resource/y/download/datos.csv",
                    "formato": "CSV",
                    "modificado": "2026-10-12",
                }
            ],
            "fuente": "catalogodatos.gub.uy, package_show?id=ancap-precio-combustible-pe",
        }

    def test_filtra_por_formato(self, monkeypatch):
        """Informe v0.19: cada serie se repite en CSV, XLSX y XML y no había filtro."""

        def recursos_falsos(dataset):
            return [
                {"nombre": "Plan", "url": "u1", "formato": "CSV", "modificado": "2026-10-12"},
                {"nombre": "Plan", "url": "u2", "formato": "XLSX", "modificado": "2026-10-13"},
            ]

        monkeypatch.setattr(catalogo, "recursos", recursos_falsos)
        r = h.recursos_catalogo("x", formato="csv")
        assert [x["formato"] for x in r["recursos"]] == ["CSV"]


class TestFilasCatalogo:
    def test_consulta_el_datastore_y_declara_la_nota(self, monkeypatch):
        visto = {}

        def falso(recurso, *, limite, desde, filtros):
            visto.update(recurso=recurso, limite=limite, desde=desde, filtros=filtros)
            return {"total": 3, "campos": ["_id", "fecha"], "filas": [{"_id": "1", "fecha": "2020-01-01"}]}

        monkeypatch.setattr(catalogo, "datastore_search", falso)
        r = h.filas_catalogo("f800fc53", limite=50, desde=10, filtros={"estacion_id": "Rocha G3"})
        assert visto == {"recurso": "f800fc53", "limite": 50, "desde": 10, "filtros": {"estacion_id": "Rocha G3"}}
        assert r["total"] == 3 and r["campos"] == ["_id", "fecha"] and r["filas"][0]["_id"] == "1"
        assert "no del archivo original" in r["nota"] and "encabezado" in r["nota"]
        assert r["fuente"] == "catalogodatos.gub.uy, datastore_search?resource_id=f800fc53"

    def test_rechaza_un_recurso_vacio_y_un_limite_fuera_de_rango(self):
        with pytest.raises(ValueError, match="id del recurso"):
            h.filas_catalogo(" ")
        with pytest.raises(ValueError, match="limite"):
            h.filas_catalogo("x", limite=0)
        with pytest.raises(ValueError, match="desde"):
            h.filas_catalogo("x", desde=-1)


class TestBuscarIndicadorSocial:
    def test_todas_las_palabras_y_los_cortos_primero(self, indicadores):
        r = h.buscar_indicador_social("pobreza departamento")
        assert r["indicadores"] == [
            "porcentaje-personas-situacion-pobreza-segun-departamento",
            "porcentaje-personas-situacion-pobreza-segun-departamento-y-tramo-de-edad",
        ]
        assert (r["encontrados"], r["total"]) == (2, 7)
        assert r["fuente"] == h.FUENTE_OBSERVATORIO + " (sitemap)" and r["bajado"]

    def test_la_cantidad_recorta_la_lista(self, indicadores):
        assert h.buscar_indicador_social("tasa", cantidad=1)["indicadores"] == ["tasa-empleo-total-pais"]

    def test_sin_resultados_lo_dice_en_la_nota(self, indicadores):
        r = h.buscar_indicador_social("xyz")
        assert r["indicadores"] == []
        assert "Sin resultados" in r["nota"]

    def test_una_busqueda_sin_palabras_largas(self, indicadores):
        with pytest.raises(ValueError, match="hace falta al menos una palabra"):
            h.buscar_indicador_social("de")


class TestIndicadorSocial:
    def test_la_ficha_y_la_tabla_de_la_pagina(self, indicadores):
        r = h.indicador_social(SEXO)
        assert r["titulo"] == "Porcentaje de personas en situación de pobreza según sexo"
        assert (r["unidad"], r["frecuencia"]) == ("Porcentaje", "Anual")
        assert r["fuente_del_dato"] == "Encuesta Continua de Hogares, INE."
        assert r["periodo_ficha"] == {"inicio": 2006, "fin": 2024}
        assert r["periodos"] == ["2023", "2024"]
        assert r["dimensiones"] == ["Sexo"]
        assert r["filas"] == [
            {"dimensiones": {"Sexo": "Total"}, "valores": {"2023": 8.6, "2024": None}},
            {"dimensiones": {"Sexo": "Mujeres"}, "valores": {"2023": 9.1, "2024": 9.4}},
            {"dimensiones": {"Sexo": "Varones"}, "valores": {"2023": 8.0, "2024": None}},
        ]
        assert (r["filas_totales"], r["parcial"], r["periodos_disponibles"]) == (3, False, [])
        assert r["avisos"][0] == "hay filas de total (Total) mezcladas con las demás: no sumar la columna entera"
        assert r["url"] == URL_SEXO
        assert r["fuente"] == h.FUENTE_OBSERVATORIO and r["bajado"]

    def test_el_filtro_deja_solo_las_filas_que_dicen_esa_dimension(self, indicadores):
        r = h.indicador_social(SEXO, "mujeres")
        assert r["filas_totales"] == 1
        assert r["filas"][0]["dimensiones"] == {"Sexo": "Mujeres"}

    def test_un_filtro_sin_filas_dice_los_valores_posibles(self, indicadores):
        with pytest.raises(
            ValueError,
            match=r"ninguna fila tiene 'Argentina'\. Valores posibles: \['Mujeres', 'Total', 'Varones'\]",
        ):
            h.indicador_social(SEXO, "Argentina")

    def test_mas_de_80_filas_se_recortan_y_se_avisa(self, indicadores):
        r = h.indicador_social(DEPTOS)
        assert (r["filas_totales"], len(r["filas"])) == (95, 80)
        assert "se muestran 80 de 95 filas: usar `filtro` para acotar" in r["avisos"]
        assert r["filas"][0] == {
            "dimensiones": {"Departamento": "Artigas", "Tramo de edad": "Menos de 14"},
            "valores": {"2023": 0.3, "2024": 1.0},
        }

    def test_el_filtro_evita_el_recorte(self, indicadores):
        r = h.indicador_social(DEPTOS, "Montevideo")
        assert r["filas_totales"] == 5 and len(r["filas"]) == 5
        assert {f["dimensiones"]["Departamento"] for f in r["filas"]} == {"Montevideo"}
        assert not any("se muestran" in a for a in r["avisos"])

    def test_un_indicador_que_no_es(self, indicadores):
        with pytest.raises(
            ValueError, match="no es un indicador del MIDES. Parecidos: buscarlo con buscar_indicador_social"
        ):
            h.indicador_social("tasa-desempleo-total-pais")
        with pytest.raises(ValueError, match=r"Parecidos: \['tasa-empleo-total-pais'\]"):
            h.indicador_social("tasa-empleo-total-pai")


class TestParidadCombustibles:
    def test_el_resumen_de_los_cuatro_comparables(self, ursea):
        r = h.paridad_combustibles()
        assert [x["producto"] for x in r["resumen"]] == [
            "Gasolina Super 95",
            "Gasolina Premium 97",
            "Gasoil 50-S",
            "Gasoil 10-S",
        ]
        assert r["resumen"][2] == {
            "producto": "Gasoil 50-S",
            "ultimo": {
                "mes": "2026-10",
                "ancap_ex_planta": 26.2,
                "ppi": 25.45,
                "diferencia": 0.75,
                "diferencia_pct": 2.9,
            },
            "promedio_pct_12_meses": 3.0,
            "meses": 3,
        }
        assert r["avisos"] == ["ventana del PPI descartada por imposible: 2026-12-26 a 2026-12-25"]
        assert r["fuente"] == h.FUENTE_URSEA and r["metodo"] and r["bajado"]

    def test_la_serie_de_un_producto_con_el_desglose_del_ultimo_cierre(self, ursea):
        r = h.paridad_combustibles("gasoil 50-s", desde="2026-09")
        assert r["producto"] == "Gasoil 50-S"
        assert [s["mes"] for s in r["serie"]] == ["2026-09", "2026-10"]
        assert r["serie"][0] == {
            "mes": "2026-09",
            "ancap_ex_planta": 26.1,
            "ppi": 25.35,
            "diferencia": 0.75,
            "diferencia_pct": 3.0,
        }
        assert r["promedio_pct"] == 3.0
        assert r["desglose_ultimo"] == {
            "fecha_cierre": "2026-09-25",
            "vigencia": "2026-10",
            "precio_fob_ajustado": 520.0,
            "fletes_internacionales": 45.0,
            "subtotal_1_precio_cif": 565.0,
            "subtotal_2_precio_ex_planta_distribucion": 580.0,
            "subtotal_3_precio_ex_planta_con_biocombustible": 585.0,
            "imesi": 16.8,
            "impuesto_co2": 4.2,
            "iva": 11.5,
            "total_precio_ex_planta_1": 617.5,
            "tipo_cambio_promedio": 43.5,
            "total_precio_ex_planta_2": 26.86,
            "unidad": "USD/m3, salvo tipo_cambio_promedio ($/USD) y total_precio_ex_planta_2 ($/litro)",
        }
        r = h.paridad_combustibles("Gasoil 50-S", hasta="2026-09")
        assert [s["mes"] for s in r["serie"]] == ["2026-08", "2026-09"] and r["promedio_pct"] == 3.1

    def test_la_vigencia_publicada_distinta_se_avisa(self, ursea):
        r = h.paridad_combustibles("Gasoil 10-S")
        assert (
            "URSEA publica la vigencia de este cierre como 2026-09; por la regla del resto de las filas rige en 2026-10"
        ) in r["avisos"]

    def test_el_desglose_de_los_cuatro_comparables(self, ursea, cache_temporal):
        ruta = cache_temporal / "ursea" / "componentes-del-ppi-de-gasolinas-gasoils-y-glp.csv"
        filas = (
            "Gasolina Super 95,2026-09-25,2026-10-01,520.00,45.00,565.00,580.00,585.00,"
            "16.80,4.20,11.50,617.50,43.50,26.86\n"
            "Gasolina Premium 97,2026-09-25,2026-10-01,530.00,45.00,575.00,590.00,595.00,"
            "16.80,4.20,11.50,627.50,43.50,27.30\n"
        )
        ruta.write_text(ruta.read_text(encoding="utf-8") + filas, encoding="utf-8")
        esperados = {
            "Gasolina Super 95": 520.0,
            "Gasolina Premium 97": 530.0,
            "Gasoil 50-S": 520.0,
            "Gasoil 10-S": 530.0,
        }
        for producto, fob in esperados.items():
            r = h.paridad_combustibles(producto)
            desglose = r["desglose_ultimo"]
            assert desglose["fecha_cierre"] == "2026-09-25"
            assert desglose["vigencia"] == "2026-10"
            assert desglose["precio_fob_ajustado"] == fob
            assert {
                "fecha_cierre",
                "vigencia",
                "precio_fob_ajustado",
                "fletes_internacionales",
                "subtotal_1_precio_cif",
                "subtotal_2_precio_ex_planta_distribucion",
                "subtotal_3_precio_ex_planta_con_biocombustible",
                "imesi",
                "impuesto_co2",
                "iva",
                "total_precio_ex_planta_1",
                "tipo_cambio_promedio",
                "total_precio_ex_planta_2",
                "unidad",
            } <= desglose.keys()
        assert (
            h.paridad_combustibles("Gasolina Súper 95")["desglose_ultimo"]
            == h.paridad_combustibles("Gasolina Super 95")["desglose_ultimo"]
        )

    def test_un_producto_sin_componentes_avisa(self, ursea):
        r = h.paridad_combustibles("Gasolina Super 95")
        assert r["desglose_ultimo"] == {}
        assert len(r["serie"]) == 3
        assert any("Gasolina Super 95" in a and "desglose_ultimo" in a for a in r["avisos"])

    def test_el_glp_no_se_compara(self, ursea):
        with pytest.raises(
            ValueError,
            match=r"producto 'GLP': se comparan \['Gasolina Super 95', 'Gasolina Premium 97', 'Gasoil 50-S', "
            r"'Gasoil 10-S'\] \(el GLP no: \$/l contra \$/kg\)",
        ):
            h.paridad_combustibles("GLP")

    def test_un_periodo_sin_meses_comparables(self, ursea):
        with pytest.raises(
            ValueError,
            match=r"no hay meses comparables de Gasoil 50-S en ese período\. El último mes comparable es 2026-10",
        ):
            h.paridad_combustibles("Gasoil 50-S", desde="2027-01")

    def test_un_desde_mal_escrito(self, ursea):
        with pytest.raises(ValueError, match=r"desde: '2026-13' no es un mes AAAA-MM"):
            h.paridad_combustibles("Gasoil 50-S", desde="2026-13")


class TestDiagnostico:
    def test_la_cache_vacia_no_es_error(self):
        r = h.diagnostico()
        assert r["copias"] == 0 and "archivos" not in r
        assert "todavia no se pidio" in r["nota"]

    def test_los_archivos_van_solo_si_se_piden(self, cache_temporal):
        """Informe de uso 0.24: la respuesta ocupaba 32.600 caracteres para decir qué fuente está al día.
        Sin la lista, cada fuente ya trae cuántos archivos tiene; la lista completa se pide."""
        bcu = cache_temporal / "bcu"
        bcu.mkdir(parents=True)
        (bcu / "2222_2026-10.xml").write_bytes(b"<xml/>")
        corto = h.diagnostico()
        assert "archivos" not in corto and corto["copias"] == 1
        assert corto["fuentes"][0]["archivos"] == 1
        assert "archivos=true" in corto["nota"]
        largo = h.diagnostico(archivos=True)
        (a,) = largo["archivos"]
        assert (a["archivo"], a["bytes"]) == ("bcu/2222_2026-10.xml", 6)

    def test_inventaria_cada_archivo_con_su_sello_y_su_tamano(self, cache_temporal):
        bcu = cache_temporal / "bcu"
        bcu.mkdir(parents=True)
        (bcu / "2222_2026-10.xml").write_bytes(b"<xml/>")
        r = h.diagnostico(archivos=True)
        assert r["directorio"] == str(cache_temporal)
        (a,) = r["archivos"]
        assert (a["archivo"], a["bytes"]) == ("bcu/2222_2026-10.xml", 6)
        assert re.fullmatch(SELLO, a["bajado"])

    def test_las_descargas_en_curso_se_omiten(self, cache_temporal):
        """Ni el `<archivo>.nuevo` ni la carpeta temporal `.nuevo-` (con su parcial adentro) son copias vigentes."""
        cache_temporal.mkdir(parents=True, exist_ok=True)
        (cache_temporal / "ancap.csv").write_bytes(b"A;B\n1;2\n")
        (cache_temporal / "ancap.csv.nuevo").write_bytes(b"parcial")
        en_curso = cache_temporal / ".nuevo-8k3j2h"
        en_curso.mkdir()
        (en_curso / "2222_2026-11.xml").write_bytes(b"<xml parcial")
        r = h.diagnostico(archivos=True)
        assert [a["archivo"] for a in r["archivos"]] == ["ancap.csv"]
        assert ".nuevo" in r["nota"]


class TestLaVersionPublicada:
    """El diagnóstico dice qué versión responde; para saber si quedó vieja hay que preguntar a PyPI, y eso
    solo se hace si se pide: por defecto la herramienta no sale a la red."""

    def test_sin_pedirlo_no_sale_a_la_red(self, monkeypatch):
        from uydatos import red

        monkeypatch.setattr(red, "pedir", lambda *a, **k: pytest.fail("no debe salir a la red"))
        assert "version_publicada" not in h.diagnostico()

    def test_pedido_compara_contra_pypi(self, monkeypatch):
        from uydatos import red

        monkeypatch.setattr(red, "pedir", lambda *a, **k: b'{"info": {"version": "9.9.9"}}')
        r = h.diagnostico(consultar_version=True)
        assert (r["version_publicada"], r["actualizada"]) == ("9.9.9", False)
        assert "9.9.9" in r["nota"] and "version nueva" in r["nota"]

    def test_si_pypi_no_responde_el_diagnostico_sigue(self, monkeypatch):
        from uydatos import red

        def caido(*a, **k):
            raise OSError("sin red")

        monkeypatch.setattr(red, "pedir", caido)
        r = h.diagnostico(consultar_version=True)
        assert r["version_publicada"] is None and "No se pudo consultar PyPI" in r["nota"]
