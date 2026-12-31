"""Contrato de datos v1.0 (`CONTRATO.md`): cada valor del remoto tiene su serie descrita, con la misma forma.

La forma es por serie, no valor por valor: una serie dice dónde están sus valores y sus períodos dentro de la
respuesta (`valores_en`, `periodos_en`) y lo que comparten (unidad, estado, publicación, URL, cálculo). Lo
que no se sabe va a `faltantes` con su motivo, como en `procedencia`.
"""

from __future__ import annotations

import anyio
import pytest
from conftest import BcuFalso
from mcp import Client
from uydatos import bcu

from mcp_uruguay import contrato
from mcp_uruguay import contrato_datos as cd
from mcp_uruguay.servidor import _HERRAMIENTAS_PILOTO, servidor, servidor_piloto

CAMPOS = {
    "serie",
    "valores_en",
    "periodos_en",
    "periodo",
    "unidad",
    "unidad_en",
    "estado",
    "fecha_publicacion",
    "url_fuente",
    "calculo",
    "faltantes",
}

# herramienta -> (argumentos, una respuesta mínima con la forma real). Las que no devuelven valores, vacías.
MUESTRAS: dict[str, tuple[dict, dict]] = {
    "cotizacion": (
        {"moneda": "USD", "fecha": "2026-12-01"},
        {"moneda": "USD", "nombre_bcu": "DLS. USA BILLETE", "fecha_cotizacion": "2026-12-01", "valor_en_pesos": 40.1},
    ),
    "cotizacion_mensual": (
        {"moneda": "USD"},
        {"moneda": "USD", "nombre_bcu": "DLS. USA BILLETE", "meses": [{"mes": "2026-11", "promedio": 40.0}]},
    ),
    "pesos_constantes": (
        {"montos": {"2026-01": 100}, "base": "2026-11"},
        {
            "base": "2026-11",
            "indice": "UI",
            "montos_en_pesos_de_la_base": {"2026-01": 104.2},
            "indice_usado": {"2026-01": 6.3, "2026-11": 6.5},
            "metodo": "monto × UI(base) / UI(mes)",
        },
    ),
    "ajuste_alquiler": (
        {"monto": 1000, "desde": "2025-11", "hasta": "2026-11", "indice": "ipc"},
        {
            "indice": "ipc",
            "desde": "2025-11",
            "hasta": "2026-11",
            "factor": 1.05,
            "variacion_pct": 5.0,
            "monto_ajustado": 1050.0,
            "valor_inicial": {"mes": "2025-11", "valor": 110.0},
            "valor_final": {"mes": "2026-11", "valor": 115.5},
            "formula": "IPC(2026-11) / IPC(2025-11)",
        },
    ),
    "feriados": (
        {"desde": "2026-01-01", "hasta": "2026-01-31"},
        {
            "desde": "2026-01-01",
            "hasta": "2026-01-31",
            "dias_habiles": {"dias": 31, "lunes_a_viernes": 22, "sin_ningun_feriado": 21, "sin_feriados_pagos": 21},
        },
    ),
    "calidad_agua": (
        {"localidad": "Salto"},
        {
            "trimestres": [
                {"trimestre": "2026-T1", "numericos": [{"unidad": "NTU", "min_exacto": 0.1, "max_exacto": 0.9}]}
            ]
        },
    ),
    "clima": (
        {"desde": "2026-01-01", "hasta": "2026-01-02"},
        {
            "dias": [
                {
                    "fecha": "2026-01-01",
                    "tmax": 30.0,
                    "tmin": 20.0,
                    "lluvia_mm": 0.0,
                    "anomalia_tmax": 1.0,
                    "anomalia_tmin": 0.5,
                }
            ]
        },
    ),
    "nivel_rio": (
        {},
        {
            "dias": [{"dia": "2026-12-01", "min": 4.0, "media": 4.5, "max": 5.0}],
            "ultima_lectura": {"fecha": "2026-12-01T10:00", "H": 4.6},
        },
    ),
    "nivel_rio_comparado": (
        {},
        {
            "actual": {"desde": "2026-11-25", "hasta": "2026-12-01", "media": 4.5},
            "anios_anteriores": [{"anio": 2025, "desde": "2025-11-25", "hasta": "2025-12-01", "media": 5.1}],
        },
    ),
    "nivel_rio_ina": (
        {},
        {"variable": "H", "unidad": "m", "puntos": [{"periodo": "2026-12-01", "min": 4.0, "media": 4.4, "max": 4.9}]},
    ),
    "rios_del_pais": (
        {"buscar": "paso de los toros"},
        {
            "estaciones": [
                {
                    "unidad": "m",
                    "ultima": {"fecha": "2026-12-01", "hora": "10:00", "valor": 2.0},
                    "por_dia": [{"fecha": "2026-12-01", "media": 2.0, "minimo": 1.9, "maximo": 2.1}],
                }
            ]
        },
    ),
    "observaciones_inumet": (
        {"variable": "temperatura", "estacion": "Salto", "desde": "2026-12-01", "hasta": "2026-12-01"},
        {"series": [{"columna": "t", "agregacion": "max", "dias": [{"fecha": "2026-12-01", "valor": 31.0}]}]},
    ),
    "balance_hidrico": (
        {"lat": -31.7, "lon": -55.9},
        {"unidad": "mm", "meses": [{"mes": "2025-01", "promedio": 10.0, "decadas": [9.0, 10.0, 11.0]}]},
    ),
    "precio_tierra": (
        {},
        {
            "unidad_del_precio": "USD por hectárea",
            "anios": [{"anio": 2025, "contratos": 3, "hectareas": 100.0, "monto_usd": 5000.0, "precio_usd_ha": 50.0}],
        },
    ),
    "remision_leche": (
        {},
        {"meses": [{"mes": "2026-10", "litros": 1.0, "solidos_kg": 2.0, "grasa": 0.03, "proteina": 0.03}]},
    ),
    "poder_compra_leche": (
        {},
        {
            "meses": [
                {
                    "mes": "2026-11",
                    "poder_compra_pesos_2014": 73.0,
                    "poder_compra_pesos_2024": 88.0,
                    "poder_compra_usd_2014": 73.0,
                    "poder_compra_usd_2024": 88.0,
                }
            ]
        },
    ),
    "precio_industria_lactea": (
        {},
        {
            "meses": [
                {
                    "mes": "2026-10",
                    "tipo_cambio": 40.0,
                    "promedio_usd": 0.6,
                    "promedio_pesos": 24.0,
                    "interno_usd": 1.0,
                    "interno_pesos": 43.0,
                    "exportacion_usd": 0.5,
                    "exportacion_pesos": 21.0,
                }
            ]
        },
    ),
    "stock_ganadero": ({}, {"anios": [{"anio": 2025, "vacunos_miles": 11582.2, "ovinos_miles": 4800.0}]}),
    "tasas_dgi": (
        {"serie": "mora"},
        {
            "serie": "mora",
            "unidad": "% mensual",
            "desde": "2026-01",
            "hasta": "2026-02",
            "puntos": [{"periodo": "2026-01", "tasa": 1.0}, {"periodo": "2026-02", "tasa": 1.0}],
        },
    ),
    "variacion_real": (
        {"monto_inicial": 100, "mes_inicial": "2025-01", "monto_final": 110, "mes_final": "2025-10", "indice": "UI"},
        {
            "variacion_nominal_pct": 10.0,
            "inflacion_del_periodo_pct": 4.0,
            "variacion_real_pct": 5.77,
            "monto_inicial_en_moneda_final": 104.0,
            "moneda": "UYU",
            "indice": {"2025-01": 6.2, "2025-10": 6.45, "descripcion": "UI promedio del mes"},
        },
    ),
    # Sin valores numéricos que describir: el contrato lo dice en `sin_valores`.
    "vencimientos_dgi": (
        {"mes": "2026-12", "grupo": "no_cede"},
        {"anio": 2026, "vencimiento": {"grupo": "no_cede", "mes": "2026-12", "fecha": "2026-12-21"}},
    ),
    "validar_documento": ({"tipo": "ci", "numero": "1"}, {"valido": False}),
    "semana": ({"fecha": "2026-12-18"}, {"desde": "2026-12-14", "hasta": "2026-12-20"}),
    "que_puedo_consultar": ({"perfil": "contador"}, {"perfil": "contador"}),
    "buscar_datasets_catalogo": ({"consulta": "agua"}, {"datasets": []}),
    "recursos_catalogo": ({"dataset": "x"}, {"recursos": []}),
    "avisos_inumet": ({}, {"avisos": []}),
    "estaciones_cercanas": ({"lat": -31.4, "lon": -57.9}, {"estaciones": []}),
}

SIN_VALORES = {
    "vencimientos_dgi",
    "validar_documento",
    "semana",
    "que_puedo_consultar",
    "buscar_datasets_catalogo",
    "recursos_catalogo",
    "avisos_inumet",
    "estaciones_cercanas",
}


def test_cubre_el_remoto_y_conserva_los_contratos_locales():
    # `serie` también lee BCU (LEEN_BCU) pero todavía no devuelve contrato_datos.
    locales = {"validar_documento", "cotizacion", "cotizacion_mensual", "pesos_constantes", "variacion_real"}
    assert set(cd.ESPECIFICACIONES) == _HERRAMIENTAS_PILOTO | locales == set(MUESTRAS)


@pytest.mark.parametrize("nombre", sorted(MUESTRAS))
def test_cada_serie_tiene_la_forma_y_sus_rutas_llevan_a_valores(nombre):
    argumentos, resultado = MUESTRAS[nombre]
    bloque = cd.describir(nombre, resultado, argumentos, [])
    assert bloque["version"] == cd.VERSION == "1.0"
    if nombre in SIN_VALORES:
        assert bloque["series"] == [] and bloque["sin_valores"].strip()
        return
    assert bloque["series"] and "sin_valores" not in bloque
    for serie in bloque["series"]:
        assert set(serie) == CAMPOS, serie
        valores = cd.leer(resultado, serie["valores_en"])
        assert any(v is not None for v in valores), serie["valores_en"]
        assert all(v is None or isinstance(v, (int, float)) for v in valores), serie["valores_en"]
        if serie["periodos_en"] is not None:
            assert len(cd.leer(resultado, serie["periodos_en"])) == len(valores), serie["periodos_en"]
        elif serie["periodo"] is None:
            assert "periodo" in serie["faltantes"]
        if serie["unidad"] is None and serie["unidad_en"] is None:
            assert "unidad" in serie["faltantes"]
        if serie["unidad_en"] is not None:
            assert cd.leer(resultado, serie["unidad_en"])
        assert serie["estado"] in cd.ESTADOS or (serie["estado"] is None and "estado" in serie["faltantes"])
        for campo in ("fecha_publicacion", "url_fuente"):
            assert serie[campo] is not None or campo in serie["faltantes"]
        assert all(isinstance(m, str) and m.strip() for m in serie["faltantes"].values())


def test_una_serie_sin_datos_en_la_respuesta_no_se_describe():
    """Sin `localidad`, `calidad_agua` lista localidades: no hay trimestres que describir."""
    bloque = cd.describir("calidad_agua", {"localidades": []}, {}, [])
    assert bloque["series"] == [] and bloque["sin_valores"].strip()


def test_la_publicacion_y_la_url_salen_de_la_procedencia():
    procedencia = [{"fuente": contrato.FUENTES["inia_grilla"].fuente, "url": "https://x", "publicado": "2026-12-01"}]
    argumentos, resultado = MUESTRAS["balance_hidrico"]
    (serie,) = cd.describir("balance_hidrico", resultado, argumentos, procedencia)["series"]
    assert serie["url_fuente"] == "https://x" and serie["fecha_publicacion"] == "2026-12-01"
    assert "url_fuente" not in serie["faltantes"] and "fecha_publicacion" not in serie["faltantes"]


def test_un_valor_que_calcula_el_servidor_lo_dice():
    argumentos, resultado = MUESTRAS["cotizacion_mensual"]
    (serie,) = cd.describir("cotizacion_mensual", resultado, argumentos, [])["series"]
    assert serie["calculo"] and "promedio" in serie["calculo"]
    argumentos, resultado = MUESTRAS["cotizacion"]
    (serie,) = cd.describir("cotizacion", resultado, argumentos, [])["series"]
    assert serie["calculo"] is None  # el BCU lo publica así
    assert serie["unidad"] == "UYU por USD" and serie["periodos_en"] == "fecha_cotizacion"


def test_la_ruta_lee_listas_y_diccionarios():
    r = {"a": [{"b": 1}, {"b": 2}], "d": {"2026-01": 3.0, "2026-02": 4.0}}
    assert cd.leer(r, "a[].b") == [1, 2]
    assert cd.leer(r, "d{}") == [3.0, 4.0]
    assert cd.leer(r, "d{clave}") == ["2026-01", "2026-02"]
    assert cd.leer(r, "falta[].x") == []
    assert cd.leer(r, "a[1].b") == [2] and cd.leer(r, "a[5].b") == []
    assert cd.leer(r, "d{1}") == [4.0] and cd.leer(r, "d{9}") == []
    assert cd.leer({"p": {"x.y": [{"v": 1}, {"v": None}]}}, "p{0}[].v") == [1, None]
    with pytest.raises(ValueError, match="tramo"):
        cd.leer(r, "a[x]")


def test_el_servidor_lo_devuelve_y_el_esquema_lo_declara(monkeypatch):
    monkeypatch.setattr(bcu, "descargar", BcuFalso())

    async def llamar():
        async with Client(servidor) as c:
            herramientas = {t.name: t for t in (await c.list_tools()).tools}
            r = await c.call_tool("cotizacion", {"moneda": "USD", "fecha": "2026-08-10"})
            s = await c.call_tool("semana", {"fecha": "2026-12-18"})
            return herramientas, r, s

    herramientas, r, s = anyio.run(llamar)
    assert not r.is_error
    bloque = r.structured_content["contrato_datos"]
    (serie,) = bloque["series"]
    assert serie["unidad"] == "UYU por USD"
    assert serie["periodos_en"] == "fecha_cotizacion"
    # El BCU se consulta por SOAP: no hay URL que repetir, y el motivo viene de la procedencia.
    assert serie["url_fuente"] is None and "SOAP" in serie["faltantes"]["url_fuente"]
    assert s.structured_content["contrato_datos"]["series"] == []
    for nombre, herramienta in herramientas.items():
        destino = nombre in cd.ESPECIFICACIONES
        assert ("contrato_datos" in (herramienta.output_schema or {}).get("properties", {})) == destino, nombre


def test_el_remoto_declara_contrato_datos_en_todas_sus_herramientas():
    async def listar():
        async with Client(servidor_piloto) as c:
            return {t.name: t for t in (await c.list_tools()).tools}

    for nombre, herramienta in anyio.run(listar).items():
        assert "contrato_datos" in (herramienta.output_schema or {}).get("properties", {}), nombre


def test_el_esquema_local_declara_solo_los_contratos_disponibles():

    async def listar():
        async with Client(servidor) as c:
            return {t.name: t for t in (await c.list_tools()).tools}

    for nombre, herramienta in anyio.run(listar).items():
        propiedades = (herramienta.output_schema or {}).get("properties", {})
        assert ("contrato_datos" in propiedades) == (nombre in cd.ESPECIFICACIONES), nombre


def test_un_null_conserva_su_lugar_y_no_desfasa_los_periodos():
    """Un día sin dato no corre los valores siguientes al período anterior."""
    r = {"dias": [{"fecha": "2026-01-01", "tmax": None}, {"fecha": "2026-01-02", "tmax": 31.0}]}
    assert cd.leer(r, "dias[].tmax") == [None, 31.0]
    assert cd.leer(r, "dias[].fecha") == ["2026-01-01", "2026-01-02"]
    series = cd.describir("clima", r, {}, [])["series"]
    assert [s["valores_en"] for s in series] == ["dias[].tmax"]


def test_una_serie_toda_null_no_se_describe():
    r = {"dias": [{"fecha": "2026-01-01", "tmax": None}]}
    bloque = cd.describir("clima", r, {}, [])
    assert bloque["series"] == [] and bloque["sin_valores"].strip()


def test_cada_parametro_de_cada_reserva_es_su_serie():
    """Los parámetros de DINAGUA llevan punto (`H.obs`): la ruta los toma por posición."""
    r = {
        "variable": "reservas",
        "estaciones": [],
        "reservas": [
            {
                "nombre": "Rincón del Bonete",
                "ultima": {"H.obs": {"fecha": "2026-12-01", "valor": 70.1}},
                "parametros": {
                    "H.obs": [{"fecha": "2026-11-30", "valor": None}, {"fecha": "2026-12-01", "valor": 70.1}],
                    "V.val": [{"fecha": "2026-12-01", "valor": 5000.0}],
                },
            }
        ],
    }
    cota, volumen = cd.describir("rios_del_pais", r, {"variable": "reservas"}, [])["series"]
    assert cd.leer(r, cota["valores_en"]) == [None, 70.1] and len(cd.leer(r, cota["periodos_en"])) == 2
    assert cd.leer(r, volumen["valores_en"]) == [5000.0]
    assert "H.obs" in cota["serie"] and "V.val" in volumen["serie"]


def test_inumet_dice_que_hay_una_serie_por_columna_y_usa_la_estacion_resuelta():
    r = {
        "variable": "viento",
        "estacion": "Salto G3",
        "series": [
            {"columna": "dir_viento", "agregacion": "media", "dias": [{"fecha": "2026-12-01", "valor": 180.0}]},
            {"columna": "int_viento", "agregacion": "media", "dias": [{"fecha": "2026-12-01", "valor": 5.2}]},
        ],
    }
    direccion, intensidad = cd.describir("observaciones_inumet", r, {"variable": "viento", "estacion": "salto"}, [])[
        "series"
    ]
    assert cd.leer(r, direccion["valores_en"]) == [180.0] and cd.leer(r, intensidad["valores_en"]) == [5.2]
    assert "dir_viento" in direccion["serie"] and "int_viento" in intensidad["serie"]
    assert all("Salto G3" in s["serie"] for s in (direccion, intensidad))


def test_precio_tierra_marca_sus_sumas_como_calculo():
    argumentos, resultado = MUESTRAS["precio_tierra"]
    series = cd.describir("precio_tierra", resultado, argumentos, [])["series"]
    assert len(series) == 4
    for serie in series:
        assert serie["calculo"] and "servidor" in serie["calculo"], serie["valores_en"]
        assert "como lo publica" not in serie["calculo"]


def test_balance_hidrico_lo_publica_inia_gras():
    argumentos, resultado = MUESTRAS["balance_hidrico"]
    (serie,) = cd.describir("balance_hidrico", resultado, argumentos, [])["series"]
    assert serie["calculo"] is None and "modelo" in serie["serie"]


def test_variacion_real_usa_los_meses_de_la_respuesta_y_la_fuente_del_indice():
    argumentos, resultado = MUESTRAS["variacion_real"]
    series = {s["serie"]: s for s in cd.describir("variacion_real", resultado, argumentos, [])["series"]}
    assert series["índice del mes inicial"]["periodo"] == "2025-01"
    assert series["índice del mes final"]["periodo"] == "2025-10"
    assert series["variación real"]["periodo"] == "2025-01/2025-10"
    assert series["monto inicial en moneda del mes final"]["unidad_en"] == "moneda"
    ipc = cd.describir("variacion_real", resultado, {**argumentos, "indice": "IPC_AR"}, [])["series"][0]
    assert ipc["unidad"] is None and "unidad" in ipc["faltantes"]


def test_ajuste_alquiler_describe_el_factor_y_la_moneda_de_ur():
    argumentos, resultado = MUESTRAS["ajuste_alquiler"]
    rutas = {s["valores_en"] for s in cd.describir("ajuste_alquiler", resultado, argumentos, [])["series"]}
    assert {"factor", "variacion_pct"} <= rutas
    ur = {
        **resultado,
        "indice": "ur",
        "valor_inicial": {"mes": "2025-11", "valor": 1800.0, "moneda": "$"},
        "valor_final": {"mes": "2026-11", "valor": 1890.0, "moneda": "$"},
    }
    series = cd.describir("ajuste_alquiler", ur, {**argumentos, "indice": "ur"}, [])["series"]
    inicial = next(s for s in series if s["valores_en"] == "valor_inicial.valor")
    assert inicial["unidad_en"] == "valor_inicial.moneda" and "unidad" not in inicial["faltantes"]
