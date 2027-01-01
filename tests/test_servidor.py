"""El servidor de punta a punta, con un cliente MCP real conectado en el mismo proceso."""

from __future__ import annotations

import json
import re

import pytest
from mcp import Client

from mcp_uruguay.servidor import servidor

pytestmark = pytest.mark.anyio

ESPERADAS = {
    "cotizacion",
    "cotizacion_mensual",
    "pesos_constantes",
    "ipc_argentina",
    "ipca_brasil",
    "ipc_uruguay",
    "desempleo_ine",
    "costo_construccion",
    "indice_salarios",
    "remision_leche",
    "balance_hidrico",
    "precio_hacienda",
    "precio_racion",
    "costo_ute",
    "agenda_comisiones",
    "comision_parlamentaria",
    "llamados_abiertos",
    "adjudicaciones_recientes",
    "adjudicacion",
    "proyectos_fdi",
    "debida_diligencia",
    "combustible_ancap",
    "ventas_combustible",
    "paridad_combustibles",
    "clima",
    "observaciones_inumet",
    "estaciones_cercanas",
    "nivel_rio",
    "nivel_rio_comparado",
    "nivel_rio_ina",
    "rios_del_pais",
    "ajuste_alquiler",
    "vencimientos_dgi",
    "tasas_dgi",
    "valor_bps",
    "bps_menu",
    "bps_paneles",
    "bps_indicador",
    "precio_tierra",
    "stock_ganadero",
    "poder_compra_leche",
    "precio_industria_lactea",
    "avisos_inumet",
    "variacion_real",
    "validar_documento",
    "geocodificar_direccion",
    "ubicar_punto",
    "capa_geografica",
    "cercania",
    "localidad",
    "calidad_agua",
    "resultados_electorales",
    "compras_estado",
    "compras_proveedor",
    "asistencia_parlamentaria",
    "leyes",
    "norma_impo",
    "pedidos_de_informes",
    "proyectos_parlamento",
    "semana",
    "que_puedo_consultar",
    "feriados",
    "buscar_datasets_catalogo",
    "recursos_catalogo",
    "filas_catalogo",
    "buscar_indicador_social",
    "indicador_social",
    "diagnostico",
    "estado_fuentes",
    "catalogo",
    "serie",
    "buscar_recursos",
    "vista_previa",
}


async def test_publica_las_herramientas_declaradas():
    async with Client(servidor) as c:
        herramientas = (await c.list_tools()).tools
    assert {t.name for t in herramientas} == ESPERADAS
    assert all(t.description for t in herramientas)


async def test_todas_son_de_solo_lectura():
    async with Client(servidor) as c:
        herramientas = (await c.list_tools()).tools
    assert all(t.annotations and t.annotations.read_only_hint for t in herramientas)
    assert not any(t.annotations.destructive_hint for t in herramientas)


async def test_cumple_lo_que_pide_un_directorio_de_conectores():
    """El directorio de conectores de Claude pide título y un nombre de 64 caracteres como máximo por
    herramienta; la especificación limita el nombre a letras, dígitos, `_`, `-` y `.`."""
    async with Client(servidor) as c:
        herramientas = (await c.list_tools()).tools
    sin_titulo = sorted(t.name for t in herramientas if not (t.title or (t.annotations and t.annotations.title)))
    assert not sin_titulo, f"sin título: {sin_titulo}"
    mal_nombre = sorted(t.name for t in herramientas if not re.fullmatch(r"[A-Za-z0-9_.-]{1,64}", t.name))
    assert not mal_nombre, f"nombre fuera de norma: {mal_nombre}"


async def test_una_llamada_devuelve_datos_estructurados():
    async with Client(servidor) as c:
        r = await c.call_tool("validar_documento", {"numero": "1.234.567-2", "tipo": "ci"})
    assert not r.is_error
    assert r.structured_content["valido"] is True


async def test_un_error_vuelve_como_error_con_el_motivo():
    async with Client(servidor) as c:
        r = await c.call_tool("semana", {"fecha": "2026-13-45"})
    assert r.is_error
    assert "AAAA-MM-DD" in r.content[0].text


async def test_un_argumento_que_la_herramienta_no_declara_es_un_error():
    """El SDK valida con `extra="ignore"`: una consulta escrita para otra versión recibía la
    respuesta por defecto sin avisar (informe de fallas, 08/12/2026)."""
    async with Client(servidor) as c:
        r = await c.call_tool("semana", {"fecha": "2026-10-09", "agregacion": "anual"})
    assert r.is_error
    assert "agregacion" in r.content[0].text


async def test_el_esquema_de_entrada_avisa_que_no_hay_argumentos_extra():
    """El rechazo también se publica: el cliente lo ve antes de llamar."""
    async with Client(servidor) as c:
        herramientas = (await c.list_tools()).tools
    sin_cierre = [t.name for t in herramientas if t.input_schema.get("additionalProperties") is not False]
    assert not sin_cierre, sin_cierre


async def test_los_esquemas_de_salida_no_llevan_titulos_ni_definiciones_sueltas():
    """Los `title` de cada campo y la definición de `procedencia` repetida eran 37.143 caracteres de los
    `tools/list`, medidos el 09/12/2026. Las claves y los tipos siguen declarados."""
    async with Client(servidor) as c:
        herramientas = (await c.list_tools()).tools

    def titulos(nodo) -> int:
        if isinstance(nodo, dict):
            return (1 if "title" in nodo else 0) + sum(titulos(v) for v in nodo.values())
        if isinstance(nodo, list):
            return sum(titulos(v) for v in nodo)
        return 0

    con_titulo = [t.name for t in herramientas if titulos(t.output_schema or {})]
    assert not con_titulo, con_titulo
    for t in herramientas:
        if not t.output_schema:
            continue
        definidos = set((t.output_schema.get("$defs") or {}).keys())
        citados = json.dumps(t.output_schema).count('"$ref": "#/$defs/')
        assert len(definidos) <= citados, f"{t.name}: {sorted(definidos)} sin uso"


async def test_los_esquemas_de_salida_siguen_declarando_las_claves_del_resultado():
    """Achicar no es borrar: el modelo tiene que seguir viendo qué campos devuelve cada herramienta."""
    async with Client(servidor) as c:
        esquemas = {t.name: t.output_schema or {} for t in (await c.list_tools()).tools}
    assert "total_pesos" in esquemas["compras_estado"]["properties"]
    assert "puntos" in esquemas["nivel_rio_ina"]["properties"]
    assert "dias_de_atraso" in esquemas["nivel_rio_ina"]["properties"]
    procedencia = esquemas["nivel_rio"]["properties"]["procedencia"]
    assert procedencia == {"type": "array", "items": {"type": "object"}}


def _rechazo(codigo: int) -> OSError:
    """Un error de red como los arma `uydatos.red`: un `OSError` con el `HTTPError` de causa."""
    import urllib.error

    causa = urllib.error.HTTPError("https://fuente.example/x.csv", codigo, "Forbidden", None, None)
    error = OSError(f"https://fuente.example/x.csv: el servidor respondio {codigo} Forbidden")
    error.__cause__ = causa
    return error


def test_un_4xx_no_manda_a_reintentar_y_un_corte_si():
    from mcp_uruguay.servidor import motivo_de_red

    rechazo = motivo_de_red("clima", _rechazo(403))
    assert "No se arregla reintentando" in rechazo and "más tarde" not in rechazo
    assert "Estado conocido" not in rechazo  # clima no está en la lista de caídas
    corte = motivo_de_red("clima", OSError("timed out"))
    assert "Probar de nuevo más tarde" in corte
    assert "Probar de nuevo más tarde" in motivo_de_red("clima", _rechazo(503))


async def test_una_descarga_cortada_vuelve_con_su_motivo(monkeypatch):
    """`IncompleteRead` no es un `OSError`: salía como «Error executing tool», sin motivo."""
    import http.client

    from mcp_uruguay import herramientas as h

    def cortada(*args, **kwargs):
        raise http.client.IncompleteRead(b"x" * 10, 5)

    monkeypatch.setattr(h, "compras_estado", cortada)
    async with Client(servidor) as c:
        r = await c.call_tool("compras_estado", {"anio": 2025})
    assert r.is_error
    texto = r.content[0].text
    assert "No se pudo consultar la fuente" in texto and "IncompleteRead" in texto
    assert "Probar de nuevo más tarde" in texto


async def test_una_fuente_caida_conocida_lo_dice_en_el_error(monkeypatch):
    from mcp_uruguay import guias
    from mcp_uruguay import herramientas as h

    def bloqueada(*args, **kwargs):
        raise _rechazo(403)

    monkeypatch.setattr(h, "leyes", bloqueada)
    monkeypatch.setitem(guias.CAIDAS, "leyes", "parlamento.gub.uy responde 403 (simulado en el test).")
    async with Client(servidor) as c:
        r = await c.call_tool("leyes", {"buscar": "riego"})
    assert r.is_error
    texto = r.content[0].text
    assert "403" in texto and "No se arregla reintentando" in texto
    assert guias.CAIDAS["leyes"] in texto


async def test_el_esquema_de_salida_declara_los_campos():
    async with Client(servidor) as c:
        herramientas = {t.name: t for t in (await c.list_tools()).tools}
    campos = set(herramientas["semana"].output_schema["properties"])
    assert {"etiqueta", "desde", "hasta"} <= campos
    assert set(herramientas["validar_documento"].output_schema["properties"]) >= {"tipo", "valido"}


async def test_ninguna_herramienta_publica_un_esquema_vacio():
    """Si el modelo no sabe que campos devuelve una herramienta, los inventa.

    Con la anotacion de retorno en `dict[str, Any]` el SDK publica un esquema vacio y quien llama
    queda adivinando los nombres. Todas declaran su forma (un objeto con `properties`, o un array
    con `items`): ninguna puede volver a quedar muda.
    """
    async with Client(servidor) as c:
        herramientas = (await c.list_tools()).tools
    assert len(herramientas) == len(ESPERADAS)
    vacias = [
        t.name
        for t in herramientas
        if not ((t.output_schema or {}).get("properties") or (t.output_schema or {}).get("items"))
    ]
    assert not vacias, f"estas herramientas no declaran su salida: {vacias}"


async def test_la_respuesta_no_se_recorta_a_lo_declarado():
    async with Client(servidor) as c:
        r = await c.call_tool("semana", {"fecha": "2026-10-09"})
    assert not r.is_error
    assert set(r.structured_content) >= {"etiqueta", "etiqueta_con_anio", "desde", "hasta", "de_total", "nota"}


async def test_diagnostico_sin_cache_no_falla(monkeypatch, tmp_path):
    monkeypatch.setenv("MCP_URUGUAY_CACHE", str(tmp_path))
    async with Client(servidor) as c:
        r = await c.call_tool("diagnostico", {})
    assert not r.is_error
    assert r.structured_content["copias"] == 0 and "archivos" not in r.structured_content


async def test_diagnostico_agrupa_por_fuente_y_solo_fecha_el_dato_que_sabe(monkeypatch, tmp_path):
    """`ultimo_dato` se llena solo cuando el disco lo dice: el mes del BCU va en el nombre del archivo.
    La fecha de la copia no es la fecha del dato (el archivo de ANCAP puede ser de hoy y terminar
    dos meses antes), así que en el resto va `null` con el motivo."""
    monkeypatch.setenv("MCP_URUGUAY_CACHE", str(tmp_path))
    (tmp_path / "bcu").mkdir()
    (tmp_path / "bcu" / "2225_2026-09.xml").write_bytes(b"<x/>")
    (tmp_path / "bcu" / "2225_2026-10.xml").write_bytes(b"<x/>")
    (tmp_path / "ina").mkdir()
    (tmp_path / "ina" / "serie_79_2024-01.xml").write_bytes(b"<x/>")  # el nombre no es del BCU
    (tmp_path / "ancap.csv").write_bytes(b"a,b\n")
    async with Client(servidor) as c:
        r = await c.call_tool("diagnostico", {})
    datos = r.structured_content
    assert datos["version"]
    fuentes = {f["fuente"]: f for f in datos["fuentes"]}
    assert (fuentes["bcu"]["archivos"], fuentes["bcu"]["ultimo_dato"]) == (2, "2026-10")
    assert fuentes["bcu"]["bytes"] == 8 and "nombre del archivo" in fuentes["bcu"]["nota"]
    assert fuentes["ina"]["ultimo_dato"] is None
    assert (fuentes["ancap"]["archivos"], fuentes["ancap"]["ultimo_dato"]) == (1, None)
    assert "no dice" in fuentes["ancap"]["nota"]
    assert all(f["dias_desde_la_copia"] >= 0 for f in datos["fuentes"])


async def test_diagnostico_muestra_lo_que_hay_y_de_cuando(monkeypatch, tmp_path):
    monkeypatch.setenv("MCP_URUGUAY_CACHE", str(tmp_path))
    (tmp_path / "bcu").mkdir()
    (tmp_path / "bcu" / "2225_2026-10.xml").write_bytes(b"<x/>")
    (tmp_path / "a-medio.nuevo").write_bytes(b"a medias")
    (tmp_path / ".bcu.2225_2026-10.xml.k2j4h.nuevo").write_bytes(b"a medias")  # temporal de `_temporal`
    (tmp_path / ".nuevo-xyz").mkdir()
    (tmp_path / ".nuevo-xyz" / "2225_2026-09.xml").write_bytes(b"<x/>")  # carpeta de `_refrescar_mes_bcu`
    async with Client(servidor) as c:
        r = await c.call_tool("diagnostico", {"archivos": True})
    assert not r.is_error
    archivos = [a["archivo"] for a in r.structured_content["archivos"]]
    assert archivos == ["bcu/2225_2026-10.xml"]  # el .nuevo no cuenta: es una descarga en curso
    (uno,) = r.structured_content["archivos"]
    assert uno["bytes"] == 4 and uno["bajado"]


@pytest.mark.red
async def test_clima_en_vivo_trae_datos_reales_o_el_error_de_red():
    """Sale a internet: baja la serie de INIA (unos 57 archivos). Por eso va con `-m red`.

    La aserción vieja (`not is_error or "No se pudo consultar" in ...`) pasaba aunque la
    herramienta fallara siempre: éxito y fracaso cumplían lo mismo. Ahora, si la fuente
    contesta, la respuesta tiene que traer contenido real: la tendencia con su período y
    al menos un día medido, y el rango, días con su fecha. Si la red no acompaña, lo que
    llega es el error de red con su motivo.
    """
    async with Client(servidor) as c:
        r = await c.call_tool("clima", {})
        if r.is_error:
            assert "No se pudo consultar" in r.content[0].text
        else:
            datos = r.structured_content
            assert datos["dias"] >= 1, "la tendencia sobre la serie completa no puede venir con cero días"
            assert datos["periodo"], "sin período no hay forma de citar la cobertura de la serie"
        r = await c.call_tool("clima", {"desde": "2025-06-01", "hasta": "2025-06-07"})
        if r.is_error:
            assert "No se pudo consultar" in r.content[0].text
        else:
            dias = r.structured_content["dias"]
            assert dias, "un rango dentro de la serie no puede volver sin días"
            assert all("fecha" in d for d in dias), "cada día del clima lleva su fecha"


async def test_clima_con_una_fuente_vacia_no_inventa_un_exito(monkeypatch):
    """Sin red: la fuente entrega sus archivos sin una sola fila de datos.

    Un éxito con `dias` vacío o en cero sería inventar una serie que no existe: la herramienta
    tiene que rechazar. Esta es la rotura que la aserción vieja del test en vivo no podía atrapar.
    """
    from uydatos import inia

    def pronostico_vacio(carpeta):
        (carpeta / "ppt_tmax_tmin_sg_2026.csv").write_text(
            "fecha,temperaturaMaxima,temperaturaMinima,pluviometro\n", encoding="utf-8"
        )
        return []

    monkeypatch.setattr(inia, "descargar", pronostico_vacio)
    async with Client(servidor) as c:
        r = await c.call_tool("clima", {})
    assert r.is_error, "un pronóstico vacío no es un éxito sin días: tiene que volver un rechazo con motivo"


async def test_clima_con_la_fuente_caida_vuelve_el_error_de_red(monkeypatch):
    """Sin red: la fuente no responde y el error es el de red («No se pudo consultar»), no uno genérico."""
    from uydatos import inia

    def caida(carpeta):
        raise OSError("sin red (simulado en el test)")

    monkeypatch.setattr(inia, "descargar", caida)
    async with Client(servidor) as c:
        r = await c.call_tool("clima", {})
    assert r.is_error
    assert "No se pudo consultar" in r.content[0].text


async def test_clima_con_una_sola_fecha_completa_el_otro_extremo(monkeypatch):
    from datetime import date

    from mcp_uruguay.herramientas import rio_y_clima as rc

    capturado: dict = {}
    monkeypatch.setattr(
        rc,
        "_clima",
        lambda: ([{"fecha": date(2026, 1, 1)}, {"fecha": date(2026, 1, 31)}], "2026-01-31T10:00-03:00"),
    )

    def falso_salto(desde: str, hasta: str) -> dict:
        capturado["rango"] = (desde, hasta)
        return {
            "dias": [],
            "ultimo_dato": "2026-01-31",
            "nota": "x",
            "fuente": "INIA",
            "bajado": "2026-01-31T10:00-03:00",
        }

    monkeypatch.setattr(rc, "clima_salto", falso_salto)
    async with Client(servidor) as c:
        r = await c.call_tool("clima", {"desde": "2026-01-10"})
    assert not r.is_error, r.content
    assert capturado["rango"] == ("2026-01-10", "2026-01-31")


def test_el_servidor_valida_tls_con_el_almacen_del_sistema(monkeypatch):
    """En Windows, Python no ve las raíces que el sistema baja a demanda (pasó con OSE el 16/11/2026)."""
    import truststore

    from mcp_uruguay import servidor as modulo

    orden = []
    monkeypatch.setattr(truststore, "inject_into_ssl", lambda: orden.append("truststore"))
    monkeypatch.setattr(type(modulo.servidor), "run", lambda self: orden.append("run"))
    modulo.main()
    assert orden == ["truststore", "run"]


async def test_una_copia_vencida_servida_lo_dice_en_la_respuesta(monkeypatch, cache_temporal):
    """M3: si no se pudo refrescar y se usó la copia vieja, la respuesta lleva `copia_vencida` y `aviso`."""
    import os
    from datetime import date, datetime

    from conftest import BcuFalso
    from uydatos import bcu

    from mcp_uruguay import cache

    monkeypatch.setattr(bcu, "descargar", BcuFalso())
    cache.bcu_serie(2225, date(2026, 8, 1), date(2026, 8, 31), hoy=date(2026, 10, 9))
    t = datetime(2026, 8, 15, 12, tzinfo=cache._zona()).timestamp()  # bajado a mitad de mes: incompleto, toca refrescar
    os.utime(cache_temporal / "bcu" / "2225_2026-08.xml", (t, t))

    def cortada(*args, **kwargs):
        raise OSError("sin red")

    monkeypatch.setattr(bcu, "descargar", cortada)
    async with Client(servidor) as c:
        r = await c.call_tool("cotizacion", {"moneda": "USD", "fecha": "2026-08-10"})
    assert not r.is_error
    datos = r.structured_content
    assert datos["copia_vencida"] is True
    assert "No se pudo refrescar" in datos["aviso"] and "2026-08-15" in datos["aviso"]
    assert datos["valor_en_pesos"] == 40.0  # el dato sigue llegando


async def test_un_mes_en_curso_vacio_no_reemplaza_cotizaciones_validas(monkeypatch, cache_temporal):
    import os
    import time
    from datetime import date, datetime

    from conftest import BcuFalso
    from uydatos import bcu

    from mcp_uruguay import cache

    hoy = date(2026, 10, 9)
    inicio = hoy.replace(day=1)
    monkeypatch.setattr(cache, "ahora", lambda: datetime(2026, 10, 9, 12, tzinfo=cache._zona()))
    monkeypatch.setattr(bcu, "descargar", BcuFalso(hasta=hoy))
    esperada, _ = cache.bcu_serie(2225, inicio, hoy, hoy=hoy)
    assert len(esperada) == 7 and esperada[hoy] == 40.0
    ruta = cache_temporal / "bcu" / "2225_2026-10.xml"
    t = time.time() - 4 * cache.HORA
    os.utime(ruta, (t, t))
    anteriores = ruta.read_bytes()
    mtime = ruta.stat().st_mtime_ns
    sello = cache.sello(ruta)
    vacio = BcuFalso(hasta=date(2026, 9, 30))
    monkeypatch.setattr(bcu, "descargar", vacio)
    pedido = {"moneda": "USD", "fecha": hoy.isoformat()}
    async with Client(servidor) as c:
        r = await c.call_tool("cotizacion", pedido)
        assert not r.is_error
        datos = r.structured_content
        assert datos["valor_en_pesos"] == 40.0
        assert datos["fecha_cotizacion"] == hoy.isoformat()
        assert datos["copia_vencida"] is True
        assert sello in datos["aviso"]
        assert datos["bajado"] == sello
        assert ruta.read_bytes() == anteriores
        assert ruta.stat().st_mtime_ns == mtime
        assert bcu.leer_crudo(ruta, 2225) == esperada
        assert vacio.bajadas == ["2026-10"]
        assert not list(ruta.parent.glob(".nuevo-*"))

        recuperada = BcuFalso(valor=lambda _: 41.0, hasta=hoy)
        monkeypatch.setattr(bcu, "descargar", recuperada)
        r = await c.call_tool("cotizacion", pedido)
        assert not r.is_error
        assert r.structured_content["valor_en_pesos"] == 41.0
        assert "copia_vencida" not in r.structured_content
        assert recuperada.bajadas == ["2026-10"]
        assert ruta.stat().st_mtime_ns > mtime


async def test_una_respuesta_normal_no_trae_aviso(monkeypatch):
    from conftest import BcuFalso
    from uydatos import bcu

    monkeypatch.setattr(bcu, "descargar", BcuFalso())
    async with Client(servidor) as c:
        r = await c.call_tool("cotizacion", {"moneda": "USD", "fecha": "2026-08-10"})
    assert "copia_vencida" not in r.structured_content and "aviso" not in r.structured_content


async def test_el_contexto_no_aparece_en_el_esquema_de_entrada():
    """El `ctx` del latido lo inyecta el SDK: no es un argumento que el cliente tenga que pasar."""
    async with Client(servidor) as c:
        herramientas = (await c.list_tools()).tools
    assert herramientas
    for t in herramientas:
        assert "ctx" not in t.input_schema.get("properties", {}), t.name
        assert "ctx" not in t.input_schema.get("required", []), t.name


def _lenta(monkeypatch, segundos):
    """`validar_documento` real, pero que tarda: lo que `clima` o `leyes` hacen con la caché fría."""
    import time

    from mcp_uruguay import herramientas as h

    real = h.validar_documento

    def con_espera(*args, **kwargs):
        time.sleep(segundos)
        return real(*args, **kwargs)

    monkeypatch.setattr(h, "validar_documento", con_espera)


async def test_una_herramienta_lenta_avisa_que_sigue_trabajando(monkeypatch):
    """M7: con la caché fría una primera llamada tarda de 40 a 75 s; sin avisos no se distingue de una colgada."""
    from mcp_uruguay import servidor as modulo

    _lenta(monkeypatch, 0.5)
    monkeypatch.setattr(modulo, "LATIDO_S", 0.1)
    avisos = []

    async def al_progreso(progreso, total, mensaje):
        avisos.append((progreso, mensaje))

    async with Client(servidor) as c:
        r = await c.call_tool(
            "validar_documento", {"numero": "1.234.567-2", "tipo": "ci"}, progress_callback=al_progreso
        )
    assert not r.is_error
    assert len(avisos) >= 2
    assert [a[0] for a in avisos] == sorted(a[0] for a in avisos)  # el progreso solo avanza
    assert all("validar_documento" in a[1] for a in avisos)


async def test_una_herramienta_rapida_no_manda_avisos(monkeypatch):
    from mcp_uruguay import servidor as modulo

    monkeypatch.setattr(modulo, "LATIDO_S", 5.0)
    avisos = []

    async def al_progreso(progreso, total, mensaje):
        avisos.append(progreso)

    async with Client(servidor) as c:
        r = await c.call_tool(
            "validar_documento", {"numero": "1.234.567-2", "tipo": "ci"}, progress_callback=al_progreso
        )
    assert not r.is_error and avisos == []


async def test_sin_pedir_progreso_la_herramienta_lenta_responde_igual(monkeypatch):
    from mcp_uruguay import servidor as modulo

    _lenta(monkeypatch, 0.3)
    monkeypatch.setattr(modulo, "LATIDO_S", 0.05)
    async with Client(servidor) as c:
        r = await c.call_tool("validar_documento", {"numero": "1.234.567-2", "tipo": "ci"})
    assert not r.is_error and r.structured_content["valido"] is True


async def test_un_error_de_una_herramienta_lenta_sigue_saliendo_con_su_motivo(monkeypatch):
    """El latido no puede tragarse ni envolver el error: sigue siendo un `ToolError` con el motivo."""
    import time

    from mcp_uruguay import herramientas as h
    from mcp_uruguay import servidor as modulo

    def lenta_y_rota(*args, **kwargs):
        time.sleep(0.3)
        raise ValueError("producto inexistente")

    monkeypatch.setattr(h, "compras_estado", lenta_y_rota)
    monkeypatch.setattr(modulo, "LATIDO_S", 0.05)
    async with Client(servidor) as c:
        r = await c.call_tool("compras_estado", {"anio": 2025})
    assert r.is_error and "producto inexistente" in r.content[0].text


async def test_la_respuesta_lleva_el_sha256_de_la_copia_que_la_respalda(monkeypatch, tmp_path):
    """R2: con la copia y su hash, un número se puede verificar contra los bytes que leyó el servidor."""
    import hashlib

    monkeypatch.setenv("MCP_URUGUAY_CACHE", str(tmp_path))
    csv = "\ufeff\ufeffAño;Mes;Producto;Unidad;Valor\n2026;7;SUPER 95 *;75,10;$/lt\n"
    (tmp_path / "ancap.csv").write_text(csv, encoding="utf-8-sig")
    async with Client(servidor) as c:
        r = await c.call_tool("combustible_ancap", {"producto": "SUPER 95 *"})
    assert not r.is_error
    (copia,) = r.structured_content["procedencia"]
    assert copia["archivo"] == "ancap.csv"
    assert copia["sha256"] == hashlib.sha256((tmp_path / "ancap.csv").read_bytes()).hexdigest()
    assert copia["bytes"] == (tmp_path / "ancap.csv").stat().st_size


async def test_una_herramienta_sin_cache_declara_que_no_descarga_nada():
    """Un cálculo local también cita su procedencia: sin copias del disco, un solo bloque que declara
    lo que falta (no hay descarga, URL ni licencia) en vez de omitir el campo."""
    async with Client(servidor) as c:
        r = await c.call_tool("validar_documento", {"numero": "1.234.567-2", "tipo": "ci"})
    assert not r.is_error
    (bloque,) = r.structured_content["procedencia"]
    assert "archivo" not in bloque and "sha256" not in bloque
    assert bloque["descargado"] is None and set(bloque["faltantes"]) >= {"descargado", "url", "licencia"}


async def test_los_esquemas_declarados_anuncian_la_procedencia():
    """El SDK descarta las claves que el esquema no declara: sin esto el campo no llegaría al cliente."""
    async with Client(servidor) as c:
        esquemas = {t.name: t.output_schema or {} for t in (await c.list_tools()).tools}
    con_cache = [
        "cotizacion",
        "cotizacion_mensual",
        "pesos_constantes",
        "ipc_argentina",
        "ipca_brasil",
        "ipc_uruguay",
        "desempleo_ine",
        "costo_construccion",
        "indice_salarios",
        "remision_leche",
        "balance_hidrico",
        "precio_hacienda",
        "precio_racion",
        "costo_ute",
        "agenda_comisiones",
        "comision_parlamentaria",
        "llamados_abiertos",
        "adjudicaciones_recientes",
        "adjudicacion",
        "proyectos_fdi",
        "debida_diligencia",
        "combustible_ancap",
        "ventas_combustible",
        "paridad_combustibles",
        "clima",
        "observaciones_inumet",
        "estaciones_cercanas",
        "nivel_rio",
        "nivel_rio_comparado",
        "nivel_rio_ina",
        "rios_del_pais",
        "ajuste_alquiler",
        "vencimientos_dgi",
        "tasas_dgi",
        "valor_bps",
        "bps_menu",
        "bps_paneles",
        "bps_indicador",
        "precio_tierra",
        "stock_ganadero",
        "poder_compra_leche",
        "precio_industria_lactea",
        "avisos_inumet",
        "calidad_agua",
        "variacion_real",
        "ubicar_punto",
        "capa_geografica",
        "cercania",
        "localidad",
        "resultados_electorales",
        "compras_estado",
        "asistencia_parlamentaria",
        "pedidos_de_informes",
        "leyes",
        "norma_impo",
        "proyectos_parlamento",
        "indicador_social",
        "buscar_indicador_social",
    ]
    sin_procedencia = sorted(n for n in con_cache if "procedencia" not in esquemas[n].get("properties", {}))
    assert not sin_procedencia, f"estos esquemas no declaran procedencia: {sin_procedencia}"
    # el contrato de procedencia cubre las 33 herramientas, también las que no leen copias del disco
    assert "procedencia" in esquemas["validar_documento"]["properties"]


async def test_norma_impo_dice_como_se_pide_el_codigo_general_del_proceso():
    async with Client(servidor) as cliente:
        descripcion = next(t.description for t in (await cliente.list_tools()).tools if t.name == "norma_impo")
    for dato in ("`codigo-general-proceso`", "`15982`", "`1988`"):
        assert dato in descripcion
    # `codigos` is not an IMPO base: it answers 500, and offering it sent an agent there.
    assert "`codigos`" not in descripcion


def test_la_copia_vencida_no_borra_el_aviso_propio_de_la_herramienta():
    """`compras_estado` trae su propio `aviso` (un ítem domina el total). Si además se sirvió una
    copia vencida, la respuesta tiene que conservar los dos: antes el de la copia pisaba al otro."""
    from mcp_uruguay.servidor import _con_aviso_de_copia

    propio = "Atención: un solo ítem es el 28.7% del total."
    r = _con_aviso_de_copia({"total": 1, "aviso": propio}, ["2026-10-11T18:49-03:00"])
    assert r["copia_vencida"] is True
    assert propio in r["aviso"]
    assert "No se pudo refrescar" in r["aviso"] and "2026-10-11T18:49-03:00" in r["aviso"]


def test_un_aviso_propio_vacio_no_deja_separadores_sueltos():
    from mcp_uruguay.servidor import _con_aviso_de_copia

    r = _con_aviso_de_copia({"aviso": ""}, ["2026-10-11T18:49-03:00"])
    assert r["aviso"].startswith("No se pudo refrescar")
