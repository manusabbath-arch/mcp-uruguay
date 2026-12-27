"""Los prompts y los recursos: nombran herramientas que existen y se pueden leer de punta a punta."""

from __future__ import annotations

import pytest
from mcp import Client

from mcp_uruguay import guias
from mcp_uruguay.servidor import servidor

pytestmark = pytest.mark.anyio


async def _herramientas() -> set[str]:
    async with Client(servidor) as cliente:
        return {t.name for t in (await cliente.list_tools()).tools}


async def test_cada_herramienta_tiene_su_trampa_y_ninguna_sobra():
    reales = await _herramientas()
    assert set(guias.TRAMPAS) == reales


async def test_las_caidas_son_herramientas_reales_y_humo_lleva_la_misma_lista(monkeypatch):
    import importlib.util
    from pathlib import Path

    assert set(guias.CAIDAS) <= await _herramientas()
    ruta = Path(__file__).resolve().parent.parent / "scripts" / "humo.py"
    spec = importlib.util.spec_from_file_location("humo", ruta)
    humo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(humo)
    assert set(humo.CAIDAS_CONOCIDAS) == set(guias.CAIDAS)
    for nombre, issue in humo.CAIDAS_CONOCIDAS.items():
        assert f"/issues/{issue}" in guias.CAIDAS[nombre]
    # El mecanismo se prueba con una caída simulada: la lista real puede estar vacía.
    monkeypatch.setitem(humo.CAIDAS_CONOCIDAS, "leyes", 2)
    assert humo.clasificar("leyes", ok=False) == "CAIDA" and humo.clasificar("leyes", ok=True) == "VOLVIO"
    assert humo.clasificar("semana", ok=True) == "OK" and humo.clasificar("semana", ok=False) == "ERROR"
    # Una respuesta salida de una copia vencida no prueba que la fuente responda: en una máquina con
    # caché, las tres del Parlamento se informaban como `VOLVIO` con la fuente todavía en 403.
    assert humo.clasificar("leyes", ok=True, vencida=True) == "CAIDA"
    assert humo.clasificar("semana", ok=True, vencida=True) == "VENCIDA"
    assert humo.clasificar("semana", ok=False, vencida=True) == "ERROR"


async def test_las_instrucciones_del_servidor_nombran_el_recurso_de_trampas():
    """Un cliente solo descubre solo lo que el servidor le dice al conectarse."""
    async with Client(servidor) as cliente:
        instrucciones = cliente.instructions or ""
    assert "uru://trampas" in instrucciones
    assert "uru://trampas" in guias.RECURSOS
    assert "uru://elegir" in instrucciones
    assert "uru://elegir" in guias.RECURSOS


async def test_las_instrucciones_dicen_la_version_del_servidor():
    """Nadie se entera de que corre una copia vieja si el servidor no lo dice al conectarse."""
    from mcp_uruguay import __version__

    async with Client(servidor) as cliente:
        instrucciones = cliente.instructions or ""
    assert __version__ in instrucciones


async def test_las_guias_de_referencia_nombran_herramientas_reales():
    """`uru://elegir` y `uru://tamano` son una tabla de decisión: una herramienta que ya no existe
    manda a quien la lee a un nombre que el servidor no tiene."""
    reales = await _herramientas()
    nombradas = {herramienta for herramienta, _ in guias.ELEGIR.values()} | set(guias.TAMANO) | set(guias.LENTAS)
    assert nombradas <= reales, nombradas - reales


def test_el_glosario_trae_los_terminos_que_mas_se_confunden():
    texto = guias.RECURSOS["uru://glosario"][0]()
    for termino in ("Unidad Indexada", "IPC", "Ex planta", "Paridad", "caudal", "Votos observados", "Null"):
        assert termino in texto, termino


def test_el_glosario_dice_las_dos_formas_de_fecha_que_el_servidor_acepta():
    """Las descripciones piden AAAA-MM-DD y `_fecha` acepta además DD/MM/AAAA: el contrato va escrito."""
    texto = guias.RECURSOS["uru://glosario"][0]()
    assert "AAAA-MM-DD" in texto and "DD/MM/AAAA" in texto


def test_la_constancia_pide_los_campos_que_la_respuesta_trae():
    """La constancia no agrega datos: los copia. Si el flujo deja de nombrarlos, alguien la arma
    con la mitad y el número queda sin respaldo."""
    texto = guias.PROMPTS["constancia_de_consulta"][0]()
    for campo in ("fuente", "bajado", "procedencia", "sha256", "copia_vencida", "version"):
        assert campo in texto, campo
    assert "no es oficial" in texto


def test_el_recurso_de_citar_manda_a_la_constancia_para_un_expediente():
    texto = guias.RECURSOS["uru://citar"][0]()
    assert "constancia_de_consulta" in texto and "sha256" in texto


async def test_el_recurso_de_trampas_dice_que_fuentes_no_responden(monkeypatch):
    monkeypatch.setitem(guias.CAIDAS, "leyes", "simulada en el test")
    async with Client(servidor) as cliente:
        texto = (await cliente.read_resource("uru://trampas")).contents[0].text
    assert "Fuentes que hoy no responden" in texto
    for nombre in guias.CAIDAS:
        assert texto.count(f"`{nombre}`") == 2  # su trampa y su estado


# Qué herramientas debe nombrar cada flujo (y con qué argumentos se pide).
FLUJOS = {
    "combustible_en_pesos_constantes": (
        {},
        {"combustible_ancap", "pesos_constantes", "variacion_real", "paridad_combustibles", "ventas_combustible"},
    ),
    "clima_de_salto": ({"desde": "2026-01-01", "hasta": "2026-01-31"}, {"clima", "observaciones_inumet"}),
    "el_rio_en_salto": ({}, {"nivel_rio_comparado", "nivel_rio", "nivel_rio_ina"}),
    "campo_en_salto": ({}, {"precio_tierra", "clima", "balance_hidrico", "observaciones_inumet"}),
    "compras_del_estado": ({"anio": 2025, "producto": "yerba"}, {"compras_estado"}),
    "real_o_nominal": (
        {"monto_inicial": 100.0, "mes_inicial": "2025-01", "monto_final": 110.0, "mes_final": "2026-01"},
        {"variacion_real"},
    ),
    "ajuste_de_alquiler": ({"monto": 25000.0, "desde": "2025-12"}, {"ajuste_alquiler"}),
    "ficha_de_un_departamento": (
        {},
        {"localidad", "buscar_indicador_social", "indicador_social", "resultados_electorales", "calidad_agua"},
    ),
    "de_una_direccion_a_sus_datos": (
        {"direccion": "Artigas 1234", "localidad": "Salto"},
        {"geocodificar_direccion", "ubicar_punto", "estaciones_cercanas"},
    ),
    "el_rio_en_perspectiva": ({}, {"nivel_rio_ina", "nivel_rio"}),
    "un_monto_en_la_region": (
        {"monto": 1000.0, "mes_inicial": "2020-01", "mes_final": "2024-01"},
        {"variacion_real", "cotizacion"},
    ),
    "un_tema_en_el_parlamento": (
        {"tema": "riego"},
        {"proyectos_parlamento", "leyes", "pedidos_de_informes"},
    ),
    "participar_sobre_un_tema": (
        {"tema": "riego"},
        {"proyectos_parlamento", "agenda_comisiones", "comision_parlamentaria"},
    ),
    "verificar_una_cifra": (
        {"afirmacion": "la pobreza fue de 10,1% en 2023"},
        {"buscar_datasets_catalogo"},
    ),
    "dias_habiles_de_un_plazo": ({"desde": "2026-01-01", "hasta": "2026-01-31"}, {"feriados", "semana"}),
    "constancia_de_consulta": ({}, {"diagnostico"}),
    "escribania": (
        {"fecha_firma": "2026-09-04", "monto_usd": "120000"},
        {"validar_documento", "cotizacion", "feriados", "geocodificar_direccion", "leyes", "debida_diligencia"},
    ),
    "informe_semanal_rio": (
        {},
        {"nivel_rio_comparado", "nivel_rio_ina", "avisos_inumet", "observaciones_inumet", "nivel_rio"},
    ),
}


def test_campo_en_salto_advierte_los_limites():
    texto = guias.PROMPTS["campo_en_salto"][0]()
    assert "400 días" in texto  # el tope de `observaciones_inumet` por consulta
    assert "modelo" in texto and "no una medición" in texto
    assert "no es la tasación" in texto
    assert "2023" in texto and "2025" in texto
    assert "2019" in guias.PROMPTS["campo_en_salto"][0](desde=2019, hasta=2021)


def test_hay_un_caso_por_cada_flujo():
    assert set(FLUJOS) == set(guias.PROMPTS)


@pytest.mark.parametrize("nombre", sorted(FLUJOS))
async def test_un_flujo_nombra_las_herramientas_esperadas_y_existen(nombre):
    argumentos, esperadas = FLUJOS[nombre]
    texto = guias.PROMPTS[nombre][0](**argumentos)
    reales = await _herramientas()
    assert esperadas <= reales
    for herramienta in esperadas:
        assert f"`{herramienta}`" in texto, f"{nombre} no nombra {herramienta}"


async def test_el_cliente_ve_los_prompts_y_los_recursos():
    async with Client(servidor) as cliente:
        prompts = {p.name for p in (await cliente.list_prompts()).prompts}
        recursos = {str(r.uri) for r in (await cliente.list_resources()).resources}
    assert prompts == set(guias.PROMPTS)
    assert recursos == set(guias.RECURSOS)


async def test_un_prompt_se_puede_pedir_con_sus_argumentos():
    async with Client(servidor) as cliente:
        r = await cliente.get_prompt("compras_del_estado", {"anio": "2025", "producto": "arroz"})
    texto = r.messages[0].content.text
    assert "arroz" in texto and "2025" in texto and "compras_estado" in texto


async def test_el_prompt_de_escribania_pide_serie_precision_cita_y_pendientes():
    async with Client(servidor) as cliente:
        r = await cliente.get_prompt(
            "escribania", {"fecha_firma": "2026-09-04", "monto_usd": "120000", "serie_dolar": "promedio_fondo"}
        )
    texto = r.messages[0].content.text
    for esperado in (
        "2026-09-04",
        "120000",
        "serie_dolar `promedio_fondo`",
        "hacia_atras=true",
        "fecha_cotizacion",
        "4 decimales",
        "fracción exacta",
        "no prueba identidad",
        "IMPO",
        "vigencia",
        "`fuente`",
        "`bajado`",
        "padrón",
        "certificados registrales",
        "DGI",
        "BPS",
        "criterio cambiario",
    ):
        assert esperado in texto, esperado
    # The monthly UI average would give a different figure than the signing-day UI.
    assert "No uses `pesos_constantes`" in texto


def test_el_flujo_del_alquiler_pregunta_el_contrato_y_no_elige_indice():
    """Informe de uso 0.24: tres índices, tres resultados y tres meses distintos; el prompt no elige."""
    texto = guias.PROMPTS["ajuste_de_alquiler"][0](25000.0, "2025-12")
    assert "qué dice el contrato" in texto
    assert "`ultimo`" in texto and "no estima" in texto
    assert "lado a lado" in texto
    assert "promedies" in texto
    assert "una decisión del contrato" in texto
    for indice in ("cra", "ipc", "ur", "ura"):
        assert indice in texto, indice
    assert "25000" in texto and "2025-12" in texto


@pytest.mark.parametrize("uri", sorted(guias.RECURSOS))
async def test_un_recurso_se_puede_leer_y_no_esta_vacio(uri):
    async with Client(servidor) as cliente:
        r = await cliente.read_resource(uri)
    assert r.contents[0].text.strip()


async def test_el_recurso_de_fuentes_trae_todas_las_fuentes_del_servidor():
    async with Client(servidor) as cliente:
        texto = (await cliente.read_resource("uru://fuentes")).contents[0].text
    for linea in (v for k, v in vars(guias.h).items() if k.startswith("FUENTE_") and isinstance(v, str)):
        assert linea in texto


def test_sin_caidas_el_recurso_no_anuncia_fuentes_caidas(monkeypatch):
    monkeypatch.setattr(guias, "CAIDAS", {})
    assert "Fuentes que hoy no responden" not in guias.trampas()


def test_vecinos_dice_lo_que_respondio_y_lo_que_no():
    """`uru://vecinos` enlaza lo que se midió el 09/12/2026 y no promete lo que no contesta."""
    texto = guias.RECURSOS["uru://vecinos"][0]()
    assert "https://mcp.okfn.org/docs/es/catalogs/uruguay/" in texto
    assert "https://github.com/okfn/mcp-datos-uruguay-ben" in texto
    assert "https://api.worldbank.org/v2/country/UY/indicator/NY.GDP.MKTP.CD" in texto
    assert "https://statistics.cepal.org/portal/cepalstat/" in texto
    assert "403" in texto and "dataservices.imf.org" in texto  # el FMI no se enlaza: se dice por qué
    assert "no se enlaza" in texto
    assert "captura diaria propia" in texto  # ADME y UTE
    assert "no hay herramienta de energía" in texto
    assert "procedencia" in texto and "diagnostico" in texto


def test_vecinos_enlaza_el_texto_de_las_leyes_con_sus_limites():
    """El vecino no es oficial y su registro va atrasado: el enlace no puede ir sin eso."""
    texto = guias.RECURSOS["uru://vecinos"][0]()
    assert "https://global-law.lexifina.com/mcp" in texto
    assert "`leyes`" in texto and "confirmar el texto en IMPO" in texto
    assert "No es una fuente oficial" in texto and "caveats" in texto


def test_vecinos_no_promete_una_api_de_cepalstat():
    texto = guias.RECURSOS["uru://vecinos"][0]()
    cepal = next(linea for linea in texto.splitlines() if "CEPALSTAT" in linea)
    assert "portal" in cepal.lower() and "no se verificó una API" in texto


def test_vecinos_enlaza_el_servidor_del_ine_con_su_cobertura_y_su_copia_vieja():
    """El vecino del INE responde hoy, pero su cobertura es una foto y una copia vencida no se marca:
    el enlace no puede ir sin las dos cosas."""
    texto = guias.RECURSOS["uru://vecinos"][0]()
    assert "https://mcp.cambio-uruguay.com/mcp/ine" in texto
    assert "228" in texto and "341" in texto and "29/11/2026" in texto
    assert "cinco pasos" in texto and "varias llamadas" in texto
    assert "No es infraestructura oficial del INE" in texto
    assert "`bajado`" in texto and "`copia_vencida`" in texto
    assert "no lo proxya ni lo ejecuta" in texto
    assert "cuadro oficial" in texto


def test_vecinos_enlaza_cotizaciones_de_calle_con_su_licencia_y_sus_limites():
    """`cotizacion` sirve el BCU; lo que paga una casa de cambio es otra cifra y se dice de quién
    viene, con su licencia y sus límites."""
    texto = guias.RECURSOS["uru://vecinos"][0]()
    assert "https://datosuruguay.com/api/v1/indicators" in texto
    assert "CC BY 4.0" in texto and "atribución" in texto
    assert "20 pedidos cada 10 segundos" in texto
    assert "https://uy.dolarapi.com/v1/cotizaciones" in texto and "scraper de DolarHoy" in texto
    assert "Es una tercera parte" in texto


def test_vecinos_agrega_econuy_a_la_macro():
    """El hueco macro no es solo el Banco Mundial: hay una biblioteca que lee el BCU y el INE."""
    texto = guias.RECURSOS["uru://vecinos"][0]()
    assert "https://pypi.org/project/econuy/" in texto and "Apache-2.0" in texto


def test_vecinos_cierra_la_jurisprudencia_que_lexifina_no_cubre():
    """Lexifina avisa que no cubre jurisprudencia; el vecino que sí, con su licencia y su límite."""
    texto = guias.RECURSOS["uru://vecinos"][0]()
    assert "https://uruleyes.com" in texto and "https://api.uruleyes.com" in texto
    assert "Jurisprudencial Nacional (BJN)" in texto and "AGPL-3.0" in texto
    assert "No es una fuente oficial" in texto


def test_vecinos_enlaza_cambio_uruguay_para_alquileres_y_autos():
    """Vivienda y autos usados no tienen herramienta acá: se enlaza el vecino con su alcance."""
    texto = guias.RECURSOS["uru://vecinos"][0]()
    assert "https://api.cambio-uruguay.com" in texto
    assert "https://mcp.cambio-uruguay.com/mcp" in texto and "39" in texto


def test_vecinos_documenta_el_api_de_impo_como_fuente_pendiente():
    """IMPO publica la normativa en JSON desde 2018: es la fuente oficial del texto y este servidor
    todavía no la lee. Se dice, con el charset que declara."""
    texto = guias.RECURSOS["uru://vecinos"][0]()
    assert "https://www.impo.com.uy/resources/basesIMPO.json" in texto
    assert "?json=true" in texto
    assert "ISO-8859-1" in texto
    assert "todavía no la lee" in texto


def test_vecinos_enlaza_el_catalogo_entre_paises():
    """El catálogo propio busca metadatos; el vecino cruza portales y lee filas de DataStore."""
    texto = guias.RECURSOS["uru://vecinos"][0]()
    assert "https://github.com/alcastaro/opendata-latam-mcp" in texto and "DataStore" in texto


def test_vecinos_avisa_que_el_transporte_en_vivo_no_se_sirve():
    """La API histórica de transporte de la IM ya no responde: se dice con la medición, no se enlaza
    como si funcionara."""
    texto = guias.RECURSOS["uru://vecinos"][0]()
    assert "transporteRest" in texto and "404" in texto


async def test_el_cliente_lee_vecinos():
    async with Client(servidor) as cliente:
        leido = (await cliente.read_resource("uru://vecinos")).contents[0].text
    assert leido.startswith("Otros servidores y APIs")
    # Siete vecinos medidos (09/12/2026 y 13/12/2026): el recurso se lee a demanda, no entra en el turno.
    assert 800 < len(leido) < 8000


def test_las_lentas_nombran_la_consulta_que_el_informe_midio_en_35_segundos():
    """El aviso de «qué tarda la primera vez» tiene que cubrir el caso que lo motivó, no solo las otras."""
    assert "observaciones_inumet" in guias.LENTAS
    assert "`observaciones_inumet`" in guias.RECURSOS["uru://tamano"][0]()


async def test_la_escribania_hace_la_debida_diligencia_de_las_partes_y_no_la_da_por_certificado():
    async with Client(servidor) as cliente:
        r = await cliente.get_prompt("escribania", {"fecha_firma": "2026-09-04", "monto_usd": "120000"})
    texto = r.messages[0].content.text
    for esperado in ("debida_diligencia", "no figura", "copia_del", "a las partes"):
        assert esperado in texto, esperado


def test_elegir_dice_como_saber_si_alguien_es_pep_o_que_se_puede_ofertar():
    texto = guias.elegir()
    assert "PEP" in texto and "debida_diligencia" in texto and "llamados_abiertos" in texto


def test_el_glosario_dice_bien_como_se_llama_el_parametro_de_busqueda():
    """Cada herramienta nombrada tiene ese parámetro, y ninguna otra tiene uno de esos nombres sin figurar."""
    import anyio
    from mcp import Client

    from mcp_uruguay.guias import GLOSARIO, PARAMETRO_DE_TEXTO
    from mcp_uruguay.servidor import servidor

    async def listar():
        async with Client(servidor) as s:
            return (await s.list_tools()).tools

    propiedades = {t.name: set((t.input_schema or {}).get("properties", {})) for t in anyio.run(listar)}
    for parametro, nombres in PARAMETRO_DE_TEXTO.items():
        for n in nombres:
            assert parametro in propiedades[n], (n, parametro)
            assert f"`{n}`" in GLOSARIO
    for n, props in propiedades.items():
        for parametro in props & set(PARAMETRO_DE_TEXTO):
            assert n in PARAMETRO_DE_TEXTO[parametro], f"{n} tiene `{parametro}` y el glosario no lo dice"
