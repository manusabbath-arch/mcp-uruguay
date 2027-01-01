"""El contrato de procedencia: todas las herramientas registradas citan de dónde sale su dato.

Sin red y sin tocar la caché real (la fixture `cache_temporal` de `conftest.py` la aísla). Cada
herramienta tiene una muestra de respuesta con la forma de las reales: el contrato se verifica sobre
esa muestra y, para las herramientas que corren sin red, sobre la respuesta verdadera de un cliente MCP.

La regla: un campo que no se conoce es `None` y su motivo está en `faltantes`. Nunca una cadena vacía,
nunca una URL o una licencia inventada.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

import pytest
from mcp import Client
from pydantic import TypeAdapter

from mcp_uruguay import cache, contrato
from mcp_uruguay.servidor import servidor

pytestmark = pytest.mark.anyio

CAMPOS = ("url", "periodo", "publicado", "descargado", "bajado", "licencia")
BAJADO = "2026-12-01T10:00-03:00"


def _copia(archivo: str) -> dict:
    return {"archivo": archivo, "url": None, "sha256": "a" * 64, "bajado": BAJADO, "bytes": 10}


# nombre de la herramienta -> (argumentos, respuesta de muestra, copias del disco que se leyeron)
MUESTRAS: dict[str, tuple[dict, dict, list[str]]] = {
    "cotizacion": (
        {"moneda": "USD", "fecha": "2026-03-10"},
        {"fecha_cotizacion": "2026-03-10", "fecha_pedida": "2026-03-10", "bajado": BAJADO},
        ["bcu/2225_2026-03.xml"],
    ),
    "cotizacion_mensual": (
        {"moneda": "USD", "desde": "2026-01", "hasta": "2026-03"},
        {"meses": [{"mes": "2026-01"}, {"mes": "2026-02"}, {"mes": "2026-03"}], "bajado": BAJADO},
        ["bcu/2225_2026-01.xml", "bcu/2225_2026-02.xml"],
    ),
    "pesos_constantes": (
        {"montos": {"2025-01": 100.0}, "base": "2026-03"},
        {"base": "2026-03", "montos_en_pesos_de_la_base": {"2025-01": 110.0}, "bajado": BAJADO},
        ["bcu/2225_2025-01.xml"],
    ),
    "ipc_argentina": (
        {"desde": "2024-01", "hasta": "2024-03"},
        {"puntos": [{"periodo": "2024-01", "valor": 1.0}, {"periodo": "2024-03", "valor": 2.0}], "bajado": BAJADO},
        ["indec_ipc.json"],
    ),
    "ipca_brasil": (
        {"desde": "2024-01", "hasta": "2024-03"},
        {"puntos": [{"periodo": "2024-01", "valor": 1.0}, {"periodo": "2024-03", "valor": 2.0}], "bajado": BAJADO},
        ["ibge_ipca.json"],
    ),
    "balance_hidrico": (
        {"lat": -31.39, "lon": -57.96, "variable": "ibh", "anio": 2025},
        {
            "variable": "ibh",
            "anio": 2025,
            "unidad": "% (ETR/ETP x 100)",
            "celda": {"lat": -31.3335, "lon": -58.0, "id": 54, "distancia_km": 7.34},
            "meses": [
                {
                    "mes": "2025-01",
                    "promedio": 31.77,
                    "decadas": [
                        {"decada": 1, "valor": 30.4},
                        {"decada": 2, "valor": 30.1},
                        {"decada": 3, "valor": 34.5},
                    ],
                },
                {
                    "mes": "2025-02",
                    "promedio": 40.1,
                    "decadas": [
                        {"decada": 1, "valor": 41.0},
                        {"decada": 2, "valor": 39.2},
                        {"decada": 3, "valor": 40.3},
                    ],
                },
            ],
            "nota": "…",
            "fuente": "INIA-GRAS",
            "bajado": BAJADO,
        },
        ["inia_grilla/ibh_2025.csv"],
    ),
    "remision_leche": (
        {"desde": "2025-10", "hasta": "2026-10"},
        {
            "meses": [
                {"mes": "2025-10", "litros": 2.1e8, "solidos_kg": 1.6e7, "grasa": 0.039, "proteina": 0.036},
                {"mes": "2026-10", "litros": 2.38e8, "solidos_kg": 1.86e7, "grasa": 0.0395, "proteina": 0.0362},
            ],
            "nota": "…",
            "fuente": "INALE",
            "bajado": BAJADO,
        },
        ["inale/remision.xls"],
    ),
    "costo_construccion": (
        {"serie": "general", "desde": "2025-10", "hasta": "2026-10"},
        {
            "serie": "general",
            "base": "Junio 2023 = 100",
            "meses": [
                {"mes": "2025-10", "indice": 113.5, "variacion_mensual": 0.4},
                {"mes": "2026-10", "indice": 119.3, "variacion_mensual": 0.15},
            ],
            "factor": 1.05088,
            "variacion_pct": 5.088,
            "corregidos": {},
            "nota": "…",
            "fuente": "INE, ICCV",
            "bajado": BAJADO,
        },
        ["ine/icc.xlsx"],
    ),
    "indice_salarios": (
        {"desde": "2019-10", "hasta": "2026-10"},
        {
            "base": "Julio 2008 = 100",
            "meses": [
                {"mes": "2019-10", "indice": 327.9, "variacion_mensual": 0.6},
                {"mes": "2026-10", "indice": 533.71, "variacion_mensual": 0.1},
            ],
            "factor": 1.62776,
            "variacion_pct": 62.776,
            "nota": "…",
            "fuente": "INE, IMS",
            "bajado": BAJADO,
        },
        ["ine/ims.xls"],
    ),
    "ipc_uruguay": (
        {"desde": "2024-01", "hasta": "2024-03"},
        {"puntos": [{"periodo": "2024-01", "valor": 1.0}, {"periodo": "2024-03", "valor": 2.0}], "bajado": BAJADO},
        ["ine/ipc.xlsx"],
    ),
    "desempleo_ine": (
        {"zona": "total_pais", "periodicidad": "mensual", "desde": "2024-01", "hasta": "2024-03"},
        {"puntos": [{"periodo": "2024-01", "valor": 1.0}, {"periodo": "2024-03", "valor": 2.0}], "bajado": BAJADO},
        ["ine/ech.xlsx"],
    ),
    "precio_hacienda": (
        {"categoria": "novillo"},
        {"meses": [{"mes": "2026-10"}, {"mes": "2026-11"}], "bajado": BAJADO},
        ["inac/hacienda.xlsx"],
    ),
    "precio_racion": (
        {"producto": "TERNEROS RECRIA"},
        {"fecha": "2026-12-18", "bajado": BAJADO},
        ["camara/raciones.xlsx"],
    ),
    "llamados_abiertos": (
        {"inciso": 3},
        {"llamados": [{"cierra": "2026-12-15T10:00"}, {"cierra": "2027-01-20T10:00"}], "bajado": BAJADO},
        ["llamados/3.xml"],
    ),
    "adjudicaciones_recientes": (
        {"organismo": "Intendencia de Maldonado"},
        {"inciso": 88, "publicado_desde": "2026-11-14", "publicado_hasta": "2026-12-14", "bajado": BAJADO},
        ["adjudicaciones/88_2026-11-14_2026-12-14.xml"],
    ),
    "adjudicacion": (
        {"id": "1375153"},
        {
            "fecha": "2026-11-06",
            "url": "https://www.comprasestatales.gub.uy/consultas/detalle/id/1375153",
            "bajado": BAJADO,
        },
        ["adjudicaciones/detalle/1375153.html"],
    ),
    "proyectos_fdi": (
        {"departamento": "Rivera"},
        {"anio": 2026, "bajado": BAJADO},
        ["fdi/33_2026.html"],
    ),
    "debida_diligencia": (
        {"documento": "x"},
        {"sanciones_consumidor": {"consultado": True, "copia_del": "resoluciones hasta 2025-12-01"}, "bajado": BAJADO},
        ["sanciones/sanciones.csv"],
    ),
    "agenda_comisiones": (
        {},
        {"desde": "2026-12-13", "hasta": "2026-12-27", "citaciones": [], "bajado": BAJADO},
        ["comisiones/citaciones.json"],
    ),
    "comision_parlamentaria": (
        {"comision": "1", "camara": "senado"},
        {"url": "https://parlamento.gub.uy/x", "actas": [{"fecha": "2026-12-08"}], "bajado": BAJADO},
        ["comisiones/asuntos.json"],
    ),
    "combustible_ancap": (
        {"producto": "SUPER 95 *"},
        {"producto": "SUPER 95 *", "precios": [{"mes": "2026-06"}, {"mes": "2026-07"}], "bajado": BAJADO},
        ["ancap.csv"],
    ),
    "ventas_combustible": (
        {"linea": "GAS OIL"},
        {"linea": "GAS OIL", "ventas": [{"mes": "2025-01"}, {"mes": "2025-06"}], "bajado": BAJADO},
        ["ancap_ventas.csv"],
    ),
    "paridad_combustibles": (
        {"producto": "Gasoil 50-S"},
        {"producto": "Gasoil 50-S", "serie": [{"mes": "2022-01"}, {"mes": "2026-06"}], "bajado": BAJADO},
        ["ursea/ppi_da_nuevo.csv", "ursea/datos-de-precios-de-combustibles-ex-planta.csv"],
    ),
    "clima": (
        {"desde": "2026-01-01", "hasta": "2026-01-31"},
        {"dias": [{"fecha": "2026-01-01"}, {"fecha": "2026-01-31"}], "bajado": BAJADO},
        ["inia/2026.csv"],
    ),
    "observaciones_inumet": (
        {"variable": "temperatura", "estacion": "Salto", "desde": "2026-01-01", "hasta": "2026-01-03"},
        {"variable": "temperatura", "series": [{"dias": [{"fecha": "2026-01-01"}, {"fecha": "2026-01-03"}]}]},
        ["inumet/inumet_temperatura.csv"],
    ),
    "estaciones_cercanas": (
        {"lat": -31.4, "lon": -57.9},
        {"estaciones": [], "bajado": BAJADO},
        ["salto_grande.xml"],
    ),
    "nivel_rio": (
        {"estacion": "Salto", "desde": "2026-01-01", "hasta": "2026-01-10"},
        {"dias": [{"dia": "2026-01-01"}, {"dia": "2026-01-10"}], "bajado": BAJADO},
        ["salto_grande/Salto_2026-01.xml"],
    ),
    "nivel_rio_comparado": (
        {"estacion": "Salto", "dias": 7},
        {"actual": {"desde": "2026-12-01", "hasta": "2026-12-07"}, "bajado": BAJADO},
        ["salto_grande/Salto_2026-12.xml"],
    ),
    "nivel_rio_ina": (
        {"escala": "Concordia"},
        {"puntos": [{"periodo": "2026-11-01"}, {"periodo": "2026-11-30"}], "serie_id": 29, "bajado": BAJADO},
        ["ina/serie_29_2026-11-01_2026-11-30.csv"],
    ),
    "precio_tierra": (
        {"tipo": "arrendamientos", "departamento": "Soriano"},
        {"tipo": "arrendamientos", "anios": [{"anio": 2024}, {"anio": 2025}], "bajado": BAJADO},
        ["diea/arrendamientos.xlsx"],
    ),
    "poder_compra_leche": (
        {},
        {"meses": [{"mes": "2025-11"}, {"mes": "2026-11"}], "nota": "…", "fuente": "INALE", "bajado": BAJADO},
        ["inale_poder_compra/poder_compra.xlsx"],
    ),
    "precio_industria_lactea": (
        {},
        {"meses": [{"mes": "2025-10"}, {"mes": "2026-10"}], "nota": "…", "fuente": "INALE", "bajado": BAJADO},
        ["inale_industria/precio_industria.xlsx"],
    ),
    "stock_ganadero": (
        {},
        {"anios": [{"anio": 2018}, {"anio": 2025}], "bajado": BAJADO},
        ["diea_anuario/existencias.xlsx"],
    ),
    "valor_bps": (
        {"indicador": "salario_minimo", "mes": "2026-11"},
        {"mes": "2026-11", "vigente": {"vigencia": "2026-07"}, "bajado": BAJADO},
        ["bps/valores_21.html"],
    ),
    "vencimientos_dgi": (
        {"mes": "2026-12", "grupo": "cede"},
        {"anio": 2026, "vencimiento": {"mes": "2026-12"}, "bajado": BAJADO},
        ["dgi/vencimientos.html"],
    ),
    "bps_menu": (
        {},
        {"nodos": [{"id": 3}], "bajado": BAJADO},
        ["bps_observatorio/menu.json"],
    ),
    "bps_paneles": (
        {},
        {"paneles": [{"id": 2}], "bajado": BAJADO},
        ["bps_observatorio/paneles.json"],
    ),
    "bps_indicador": (
        {"bloque": 2},
        {"bloque": 2, "encontrado": True, "filas": [], "bajado": BAJADO},
        ["bps_observatorio/bloque_2_1.json"],
    ),
    "tasas_dgi": (
        {"serie": "mora"},
        {"serie": "mora", "desde": "2026-01", "hasta": "2026-12", "puntos": [{"periodo": "2026-01", "tasa": 1.0}]},
        ["dgi_tasas/mora.html"],
    ),
    "ajuste_alquiler": (
        {"monto": 30000, "desde": "2025-11", "hasta": "2026-11"},
        {"indice": "cra", "desde": "2025-11", "hasta": "2026-11", "bajado": BAJADO},
        ["impo/valores.html"],
    ),
    "avisos_inumet": (
        {},
        {"avisos": [{"emitido": "2026-12-09"}], "bajado": BAJADO},
        ["inumet_avisos/avisos.json"],
    ),
    "rios_del_pais": (
        {"buscar": "paso de los toros"},
        {"variable": "nivel", "ventana": {"desde": "2026-12-04", "hasta": "2026-12-09"}, "bajado": BAJADO},
        ["dinagua/datos.json"],
    ),
    "calidad_agua": (
        {"localidad": "Salto"},
        {"trimestres": [{"trimestre": "2023-T1"}, {"trimestre": "2023-T4"}], "bajado": BAJADO},
        ["ose/bacteriologico.csv"],
    ),
    "variacion_real": (
        {"monto_inicial": 100.0, "mes_inicial": "2025-01", "monto_final": 120.0, "mes_final": "2026-01"},
        {"variacion_real_pct": 1.0, "bajado": BAJADO},
        ["bcu/2225_2025-01.xml"],
    ),
    "ubicar_punto": (
        {"lat": -31.4, "lon": -57.9},
        {"departamento": "Salto", "bajado": BAJADO},
        ["limites/departamentos.geojson"],
    ),
    "cercania": (
        {"lat": -34.9058, "lon": -56.1913, "capa": "cultura"},
        {"capa": "cultura", "resultados": [], "bajado": BAJADO},
        ["montevideo/espacios_culturales.csv"],
    ),
    "capa_geografica": (
        {"capa": "playas"},
        {"capa": "playas", "resultados": [], "bajado": BAJADO},
        ["capas/playas.geojson"],
    ),
    "localidad": (
        {"nombre": "Salto"},
        {"localidades": [], "bajado": BAJADO},
        ["censo/localidades.xlsx"],
    ),
    "resultados_electorales": (
        {"eleccion": "nacionales-2024"},
        {"eleccion": "nacionales-2024", "bajado": BAJADO},
        ["elecciones/nacionales-2024_x.csv"],
    ),
    "compras_estado": (
        {"anio": 2025},
        {"anio": 2025, "bajado": BAJADO},
        ["compras/2025.zip", "bcu/2225_2025-01.xml"],
    ),
    "compras_proveedor": (
        {"anio": 2025, "documento": "R/210000000019"},
        {"anio": 2025, "bajado": BAJADO},
        ["compras/2025.zip", "bcu/2225_2025-01.xml"],
    ),
    "asistencia_parlamentaria": (
        {"camara": "diputados"},
        {"camara": "diputados", "legislatura": 50, "bajado": BAJADO},
        ["parlamento/asistencias-diputados.csv"],
    ),
    "leyes": (
        {"desde": "2025-01-01"},
        {"leyes": [{"fecha": "2025-02-01"}, {"fecha": "2025-09-30"}], "bajado": BAJADO},
        ["parlamento/leyes.csv"],
    ),
    "norma_impo": (
        {"anio": 2019, "numero": "19850"},
        {"tipo": "Ley", "numero": "19850", "anio": 2019, "articulos": []},
        ["impo_normas/leyes-19850-2019.json"],
    ),
    "pedidos_de_informes": (
        {"desde": "2025-01-01"},
        {"desde": "2025-01-01", "hasta": "2025-12-31", "bajado": BAJADO},
        ["parlamento/pedidos-informes.csv"],
    ),
    "proyectos_parlamento": (
        {"desde": "2025-01-01"},
        {"proyectos": [{"fecha": "2025-03-01"}, {"fecha": "2025-08-01"}], "bajado": BAJADO},
        ["parlamento/proyectos.csv"],
    ),
    "validar_documento": ({"numero": "1.234.567-2", "tipo": "ci"}, {"valido": True}, []),
    "semana": ({"fecha": "2026-12-09"}, {"desde": "2026-12-07", "hasta": "2026-12-13"}, []),
    "que_puedo_consultar": ({"perfil": "contador"}, {"perfil": "contador"}, []),
    "feriados": (
        {"anio": 2026},
        {"anio": 2026, "desde": "2026-01-01", "hasta": "2026-12-31"},
        [],
    ),
    "costo_ute": (
        {
            "consumo_csv": (
                "Fecha Hora;Energia Activa Entrante kWh;Tipo de medida;Energia Reactiva - Q1 kVArh;Tipo de medida\n"
                "13-02-2026 00:00:00;0,50;Real;0;Real\n"
            )
        },
        {"desde": "2026-02-13T00:00:00", "hasta": "2026-02-13T23:00:00"},
        [],
    ),
    "geocodificar_direccion": ({"direccion": "18 de Julio 1000"}, {"direccion": "18 de Julio 1000"}, []),
    "buscar_indicador_social": (
        {"texto": "pobreza"},
        {"indicadores": [], "bajado": BAJADO},
        ["observatorio/indice.json"],
    ),
    "indicador_social": (
        {"indicador": "tasa-de-empleo"},
        {
            "periodos": ["2022", "2023"],
            "url": "https://www.gub.uy/ministerio-desarrollo-social/datos-y-estadisticas/tasa-de-empleo",
            "bajado": BAJADO,
        },
        ["observatorio/tasa-de-empleo.html"],
    ),
    "buscar_datasets_catalogo": ({"consulta": "agua"}, {"datasets": [], "total": 0, "pagina": 1}, []),
    "recursos_catalogo": ({"dataset": "ancap-precio-combustible-pe"}, {"dataset": "x", "recursos": []}, []),
    "filas_catalogo": (
        {"recurso": "f800fc53-556b-4d1c-8bd6-28b41f9cf146"},
        {"recurso": "f800fc53-556b-4d1c-8bd6-28b41f9cf146", "total": 0, "campos": [], "filas": []},
        [],
    ),
    "diagnostico": ({}, {"archivos": []}, []),
    "estado_fuentes": ({}, {"fuentes": []}, []),
    "catalogo": ({"tipo": "escalas_ina"}, {"tipo": "escalas_ina", "valores": [], "total": 0}, []),
    "serie": (
        {"indicador": "UI", "desde": "2026-01", "hasta": "2026-02"},
        {"puntos": [{"periodo": "2026-01", "valor": 1.0}, {"periodo": "2026-02", "valor": 2.0}], "bajado": BAJADO},
        ["bcu/9800_2026-01.xml"],
    ),
    "buscar_recursos": (
        {"consulta": "turbidez", "formato": "csv"},
        {"recursos": [], "total": 0, "pagina": 1, "fuente": "catalogodatos.gub.uy"},
        [],
    ),
    "vista_previa": (
        {"dataset": "calidad-de-agua"},
        {"dataset": "calidad-de-agua", "campos": ["a"], "filas": [], "total": 1, "fuente": "catalogo"},
        [],
    ),
}


def _archivos_de(entrada: dict) -> list[dict]:
    """Las copias de un bloque: el manifiesto agrupado (`archivos`) o el bloque suelto de siempre."""
    if "archivos" in entrada:
        return [a if isinstance(a, dict) else {"archivo": a} for a in entrada["archivos"]]
    return [entrada] if "archivo" in entrada else []


def _verificar(entrada: dict) -> None:
    """Un bloque de procedencia cumple el contrato: nada vacío, todo hueco declarado."""
    assert isinstance(entrada["fuente"], str) and entrada["fuente"].strip(), entrada
    faltantes = entrada["faltantes"]
    assert isinstance(faltantes, dict), entrada
    for campo in CAMPOS:
        assert campo in entrada, f"falta la clave {campo}: {entrada}"
        valor = entrada[campo]
        if valor is None:
            motivo = faltantes.get(campo)
            assert isinstance(motivo, str) and motivo.strip(), f"{campo} es null sin motivo en faltantes: {entrada}"
        else:
            assert isinstance(valor, str) and valor.strip() == valor and valor, (
                f"{campo} vacío o con espacios: {entrada}"
            )
            assert campo not in faltantes, f"{campo} tiene valor y figura como faltante: {entrada}"
    assert set(faltantes) <= set(CAMPOS), faltantes
    if entrada["url"] is not None:
        assert entrada["url"].startswith(("http://", "https://")), entrada["url"]
    if entrada["descargado"] is not None:
        datetime.fromisoformat(entrada["descargado"])
    if entrada["publicado"] is not None:
        datetime.fromisoformat(entrada["publicado"])
    if "archivos" in entrada and entrada["archivos"] and isinstance(entrada["archivos"][0], dict):
        for archivo in _archivos_de(entrada):
            assert archivo["sha256"] and archivo["bajado"] and isinstance(archivo["bytes"], int), archivo


async def test_las_muestras_cubren_las_herramientas_registradas():
    """Una herramienta nueva sin muestra ni especificación no pasa: el contrato no tiene excepciones tácitas."""
    async with Client(servidor) as c:
        registradas = {t.name for t in (await c.list_tools()).tools}
    assert registradas == set(MUESTRAS) == set(contrato.ESPECIFICACIONES)
    assert len(registradas) == 73


# Medido el 2026-12-10: la carpeta de cache de estas seis herramientas no esta en `contrato._clasificar`, asi que
# su respuesta trae un bloque «fuente no reconocida» con la copia real. Ya estaban asi en main cuando se
# sumo `cercania`. `xfail(strict)`: al arreglar una, el test avisa y hay que sacarla de aca.
SIN_RECONOCER_PENDIENTES: set[str] = set()
# Vacío desde el 2026-12-13: se clasificaron `impo/`, `inumet_avisos/`, `diea/`, `dinagua/`, `bps/` y
# `dgi/`. No agregar entradas para tapar un caso nuevo: la respuesta publicaría «fuente no reconocida»
# en lugar de la fuente, que es justo lo que este servidor promete no hacer.


@pytest.mark.parametrize(
    "nombre",
    [
        pytest.param(n, marks=pytest.mark.xfail(strict=True, reason="carpeta de cache sin clasificar"))
        if n in SIN_RECONOCER_PENDIENTES
        else n
        for n in sorted(MUESTRAS)
    ],
)
def test_ninguna_copia_de_una_muestra_queda_sin_reconocer(nombre):
    """Una carpeta de la cache que `_clasificar` no conoce sale en la respuesta como «fuente no reconocida».
    Medido el 2026-12-10 por stdio con `cercania`: el bloque de su copia salia asi y ningun test lo vio."""
    argumentos, resultado, archivos = MUESTRAS[nombre]
    entradas = contrato.completar(nombre, resultado, argumentos, [_copia(a) for a in archivos])
    assert [e["archivo"] for e in entradas if e["fuente"] == contrato.FUENTE_NO_RECONOCIDA] == []


@pytest.mark.parametrize("nombre", sorted(MUESTRAS))
def test_cada_herramienta_cumple_el_contrato(nombre):
    argumentos, resultado, archivos = MUESTRAS[nombre]
    copias = [_copia(a) for a in archivos]
    entradas = contrato.completar(nombre, resultado, argumentos, copias)
    assert entradas, f"{nombre}: una respuesta exitosa sin ninguna fuente citada"
    for entrada in entradas:
        _verificar(entrada)
    # cada copia del disco que respaldó la respuesta sigue en la lista, con sus campos de siempre
    vistas = [a for e in entradas for a in _archivos_de(e)]
    for copia in copias:
        assert any(a.get("archivo") == copia["archivo"] and a.get("sha256") == copia["sha256"] for a in vistas)


@pytest.mark.parametrize("nombre", sorted(MUESTRAS))
def test_ninguna_cita_inventa_licencia_ni_url(nombre):
    """Una licencia solo viene de las que se verificaron contra la fuente; una URL, de un constructor."""
    argumentos, resultado, archivos = MUESTRAS[nombre]
    for entrada in contrato.completar(nombre, resultado, argumentos, [_copia(a) for a in archivos]):
        if entrada["licencia"] is not None:
            assert entrada["licencia"] in contrato.LICENCIAS_VERIFICADAS.values()


def test_un_dato_que_la_herramienta_no_trae_se_declara_y_no_se_arregla():
    """Sin lista de meses no hay período que inventar: `periodo` es null y el motivo lo dice."""
    (e,) = contrato.completar("cotizacion_mensual", {"meses": [], "bajado": BAJADO}, {"moneda": "USD"}, [])
    assert e["periodo"] is None and "periodo" in e["faltantes"]
    _verificar(e)


def test_el_periodo_sale_de_los_datos_devueltos():
    argumentos, resultado, archivos = MUESTRAS["cotizacion_mensual"]
    entradas = contrato.completar("cotizacion_mensual", resultado, argumentos, [_copia(a) for a in archivos])
    assert {e["periodo"] for e in entradas} == {"2026-01/2026-03"}


def test_una_fuente_con_licencia_verificada_la_declara_y_con_url_que_repite_la_consulta():
    argumentos, resultado, archivos = MUESTRAS["combustible_ancap"]
    (e,) = contrato.completar("combustible_ancap", resultado, argumentos, [_copia(a) for a in archivos])
    assert e["fuente"].startswith("ANCAP")
    assert e["url"] == "https://catalogodatos.gub.uy/api/3/action/package_show?id=ancap-precio-combustible-pe"
    assert e["licencia"] == "Licencia de DAG de Uruguay (odc-uy)"
    assert e["descargado"] == BAJADO and e["publicado"] is None and "publicado" in e["faltantes"]


def test_el_bcu_no_tiene_url_get_y_lo_dice():
    argumentos, resultado, archivos = MUESTRAS["cotizacion"]
    (e,) = contrato.completar("cotizacion", resultado, argumentos, [_copia(a) for a in archivos])
    assert e["url"] is None and "SOAP" in e["faltantes"]["url"]
    assert e["licencia"] is None and "licencia" in e["faltantes"]


def test_varias_fuentes_son_varias_entradas():
    argumentos, resultado, archivos = MUESTRAS["paridad_combustibles"]
    entradas = contrato.completar("paridad_combustibles", resultado, argumentos, [_copia(a) for a in archivos])
    assert {e["fuente"].split(",")[0] for e in entradas} == {"URSEA", "ANCAP"}


def test_una_copia_que_no_se_reconoce_se_conserva_y_se_declara():
    """Un archivo de caché nuevo que el contrato no conoce no se descarta ni se atribuye a una fuente al azar."""
    (e, extra) = contrato.completar(
        "ipc_argentina", MUESTRAS["ipc_argentina"][1], {}, [_copia("indec_ipc.json"), _copia("raro.bin")]
    )
    assert extra["archivo"] == "raro.bin"
    _verificar(extra)
    assert extra["fuente"] == contrato.FUENTE_NO_RECONOCIDA


def test_una_herramienta_desconocida_se_rechaza():
    with pytest.raises(KeyError):
        contrato.completar("inventada", {}, {}, [])


def test_el_bloque_de_procedencia_es_el_mismo_que_arma_el_servidor():
    from mcp_uruguay.servidor import _con_procedencia

    argumentos, resultado, archivos = MUESTRAS["ipc_argentina"]
    r = _con_procedencia("ipc_argentina", argumentos, resultado, [_copia(a) for a in archivos])
    assert r["procedencia"] == contrato.completar("ipc_argentina", resultado, argumentos, [_copia(a) for a in archivos])
    assert "puntos" in r  # el resto de la respuesta queda como estaba


def test_una_respuesta_que_no_es_un_diccionario_no_se_toca():
    from mcp_uruguay.servidor import _con_procedencia

    assert _con_procedencia("semana", {}, "texto", []) == "texto"


# --- punta a punta: un cliente MCP real, sin red -----------------------------------------------------


@pytest.mark.parametrize(
    ("nombre", "argumentos"),
    [
        ("validar_documento", {"numero": "1.234.567-2", "tipo": "ci"}),
        ("semana", {"fecha": "2026-12-09"}),
        ("feriados", {"anio": 2026}),
        (
            "costo_ute",
            {
                "consumo_csv": (
                    "Fecha Hora;Energia Activa Entrante kWh;Tipo de medida;Energia Reactiva - Q1 kVArh;Tipo de medida\n"
                    "13-02-2026 00:00:00;0,50;Real;0;Real\n"
                )
            },
        ),
        ("diagnostico", {}),
    ],
)
async def test_las_herramientas_sin_red_traen_procedencia_en_la_respuesta_real(nombre, argumentos):
    async with Client(servidor) as c:
        r = await c.call_tool(nombre, argumentos)
    assert not r.is_error
    bloque = r.structured_content["procedencia"]
    assert bloque
    for entrada in bloque:
        _verificar(entrada)


async def test_el_cliente_ve_los_campos_nuevos_de_una_herramienta_con_copia(monkeypatch, tmp_path):
    monkeypatch.setenv("MCP_URUGUAY_CACHE", str(tmp_path))
    csv = "﻿Año;Mes;Producto;Unidad;Valor\n2026;7;SUPER 95 *;75,10;$/lt\n"
    (tmp_path / "ancap.csv").write_text(csv, encoding="utf-8-sig")
    async with Client(servidor) as c:
        r = await c.call_tool("combustible_ancap", {"producto": "SUPER 95 *"})
    assert not r.is_error
    (e,) = r.structured_content["procedencia"]
    _verificar(e)
    assert e["archivo"] == "ancap.csv" and e["periodo"] == "2026-07"
    assert e["descargado"] == e["bajado"] == cache.sello(tmp_path / "ancap.csv")


@pytest.mark.parametrize("variable", ["ibh", "anr", "pad"])
async def test_la_licencia_de_las_tres_grillas_llega_al_cliente(variable, monkeypatch):
    from mcp_uruguay import herramientas as h

    argumentos, muestra, _ = MUESTRAS["balance_hidrico"]
    resultado = {**muestra, "variable": variable}
    monkeypatch.setattr(h, "balance_hidrico", lambda *args: resultado)
    async with Client(servidor) as cliente:
        respuesta = await cliente.call_tool("balance_hidrico", {**argumentos, "variable": variable})
    assert not respuesta.is_error
    datos = respuesta.structured_content
    assert {k: v for k, v in datos.items() if k not in {"procedencia", "cita", "contrato_datos"}} == resultado
    assert datos["cita"]
    assert datos["contrato_datos"]["series"][0]["valores_en"] == "meses[].promedio"
    assert datos["procedencia"]
    for entrada in datos["procedencia"]:
        assert entrada["licencia"] == "Licencia de DAG de Uruguay (odc-uy)"
        assert "licencia" not in entrada["faltantes"]


async def test_todos_los_esquemas_declaran_la_procedencia():
    """El SDK descarta las claves de primer nivel que el esquema de salida no declara: `procedencia` tiene que
    estar en los 33. Sus campos no se declaran uno por uno —el esquema la publica como lista de objetos para
    que `tools/list` no repita la definición en cada herramienta (`servidor._resumir_procedencia`)— y llegan
    igual: lo prueban `test_el_cliente_ve_los_campos_nuevos_de_una_herramienta_con_copia` y
    `test_las_herramientas_sin_red_traen_procedencia_en_la_respuesta_real`."""
    async with Client(servidor) as c:
        esquemas = {t.name: t.output_schema or {} for t in (await c.list_tools()).tools}
    assert set(esquemas) == set(MUESTRAS)
    for nombre, esquema in esquemas.items():
        propiedades = esquema.get("properties", {})
        assert "procedencia" in propiedades, f"{nombre}: el esquema no declara procedencia"
        assert propiedades["procedencia"].get("type") == "array", f"{nombre}: procedencia no es una lista"


@pytest.mark.parametrize(
    ("clave", "frase"),
    [
        ("impo_normas", "prohíben copiarla, reproducirla, cederla a terceros y comercializarla"),
        ("inac_hacienda", "prohíben distribuir, publicar o explotar comercialmente"),
        ("bcu", "prohíben redistribuirlo o comercializarlo sin autorización expresa"),
    ],
)
@pytest.mark.parametrize("copias", [1, 2, 12])
def test_una_fuente_con_terminos_restrictivos_lo_dice_en_los_dos_detalles(clave, frase, copias):
    info = contrato.FUENTES[clave]
    for detalle in ("completo", "minimo"):
        bloques = [contrato._bloque(contrato.Cita(clave), None, {}, unica=True, detalle=detalle) for _ in range(copias)]
        bloque = bloques[0] if copias == 1 else contrato._manifiesto(bloques, detalle)
        TypeAdapter(list[cache.BloqueProcedencia]).validate_python([bloque])
        assert bloque.get("licencia") is None
        motivo = bloque["faltantes"]["licencia"]
        if detalle == "completo":
            assert frase in motivo and "https://" in motivo
        else:
            assert motivo == "licencia_restringida"
    assert info.restringida


def test_la_duda_sobre_los_valores_de_impo_se_declara_sin_darla_por_resuelta():
    motivo = contrato.FUENTES["impo_valores"].motivo_licencia
    assert "no está claro" in motivo and not contrato.FUENTES["impo_valores"].restringida


@pytest.mark.parametrize("meses", [2, 12])
@pytest.mark.parametrize("detalle", ["completo", "minimo"])
def test_el_manifiesto_cumple_el_tipo_de_salida_en_los_dos_detalles(meses, detalle):
    """#97: con `detalle="minimo"` el manifiesto de varias copias no cumplía `BloqueProcedencia` y el SDK,
    que valida la salida contra el tipo declarado, devolvía un error genérico. 12 meses: más de 10 archivos."""
    from mcp_uruguay.servidor import _con_procedencia

    archivos = [f"bcu/2225_2025-{m:02d}.xml" for m in range(1, meses + 1)]
    resultado = {"meses": [{"mes": f"2025-{m:02d}"} for m in range(1, meses + 1)], "bajado": BAJADO}
    argumentos = {"moneda": "USD", "desde": "2025-01", "hasta": f"2025-{meses:02d}", "detalle": detalle}
    r = _con_procedencia("cotizacion_mensual", argumentos, resultado, [_copia(a) for a in archivos], detalle=detalle)
    assert any("archivos" in b for b in r["procedencia"])
    tipo = TypeAdapter(list[cache.BloqueProcedencia])
    assert tipo.validate_python(r["procedencia"]) == r["procedencia"]


@pytest.mark.parametrize("detalle", ["completo", "minimo"])
@pytest.mark.parametrize("nombre", sorted(MUESTRAS))
def test_la_procedencia_de_cada_herramienta_cumple_el_tipo_de_salida(nombre, detalle):
    """El servidor valida cada respuesta contra `BloqueProcedencia`: se prueba con las muestras de todas las
    herramientas, como bloque suelto (1 copia), manifiesto de nombres (2) y rango resumido (12)."""
    argumentos, resultado, archivos = MUESTRAS[nombre]
    tipo = TypeAdapter(list[cache.BloqueProcedencia])
    for veces in (1, 2, 12):
        rutas = [Path(a) for a in archivos]
        copias = [_copia(str(r.with_name(f"{r.stem}_{i}{r.suffix}"))) for r in rutas for i in range(veces)]
        bloques = contrato.completar(nombre, resultado, argumentos, copias, detalle=detalle)
        tipo.validate_python(bloques)
        if detalle == "completo":  # el tipo las admite ausentes por el manifiesto compacto; acá no pueden faltar
            for bloque in bloques:
                assert {*CAMPOS, "fuente", "faltantes"} <= bloque.keys(), bloque
