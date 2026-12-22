"""Sprint 1 del plan de mejora: errores con sobre, frescura uniforme, manifiesto, cita y estado.

Sin red: las copias se arman en la caché temporal y las fuentes se sustituyen cuando hace falta.
"""

from __future__ import annotations

import json
import os
import time
from datetime import timedelta

import pytest
from mcp import Client

from mcp_uruguay import cache, contrato, errores, frescura
from mcp_uruguay import herramientas as h
from mcp_uruguay.servidor import servidor

pytestmark = pytest.mark.anyio


def _copia(archivo: str, bajado: str = "2026-12-17T10:00-03:00") -> dict:
    return {"archivo": archivo, "url": None, "sha256": "a" * 64, "bajado": bajado, "bytes": 10}


# --- 2.1 manifiesto -----------------------------------------------------------------------------------


def test_el_manifiesto_agrupa_56_archivos_en_un_bloque():
    copias = [_copia(f"inia/ppt_tmax_tmin_sg_{anio}.csv") for anio in range(1971, 2027)]
    resultado = {"periodo": "1971-01-01 a 2025-12-31", "dias": 20000, "bajado": "2026-12-17T10:00-03:00"}
    bloques = contrato.completar("clima", resultado, {}, copias)
    assert len(bloques) == 1
    (bloque,) = bloques
    assert len(bloque["archivos"]) == 56
    assert all({"archivo", "sha256", "bytes", "bajado"} <= set(a) for a in bloque["archivos"])


def test_el_detalle_minimo_de_clima_baja_de_2kb():
    copias = [_copia(f"inia/ppt_tmax_tmin_sg_{anio}.csv") for anio in range(1971, 2027)]
    resultado = {"periodo": "1971-01-01 a 2025-12-31", "dias": 20000, "bajado": "2026-12-17T10:00-03:00"}
    bloques = contrato.completar("clima", resultado, {}, copias, detalle="minimo")
    assert len(bloques) == 1
    resumen = bloques[0]["archivos"]
    assert resumen == {
        "cantidad": 56,
        "prefijo": "ppt_tmax_tmin_sg_",
        "sufijo": ".csv",
        "primero": "1971",
        "ultimo": "2026",
    }
    assert len(json.dumps(bloques, ensure_ascii=False, separators=(",", ":"))) < 1200


def test_la_respuesta_de_clima_con_detalle_minimo_entra_en_2kb():
    from mcp_uruguay.servidor import _con_procedencia

    copias = [_copia(f"inia/ppt_tmax_tmin_sg_{anio}.csv") for anio in range(1971, 2027)]
    resultado = {
        "periodo": "1971-01-01 a 2025-12-31",
        "dias": 20000,
        "tendencia_c_por_decada": {
            "tmax": {"por_decada": 0.31, "error_estandar": 0.02, "anios": 55},
            "tmin": {"por_decada": 0.28, "error_estandar": 0.03, "anios": 55},
        },
        "nota": (
            "Regresión lineal de las medias anuales de tmax y de tmin, solo años completos 1971-2025. "
            "El día de INIA va de 9:00 a 9:00; null = sin dato, no cero."
        ),
        "fuente": "INIA Salto Grande",
        "bajado": "2026-12-17T10:00-03:00",
    }
    r = _con_procedencia("clima", {}, resultado, copias, detalle="minimo")
    assert len(json.dumps(r, ensure_ascii=False, separators=(",", ":"))) < 2000


def test_el_manifiesto_deja_afuera_los_metadatos_internos():
    copias = [_copia("ina/serie_29_2026-01-01_2026-01-31.csv"), _copia("ina/meta_79.json")]
    resultado = {"puntos": [{"periodo": "2026-01-01"}], "bajado": "2026-12-17T10:00-03:00"}
    bloques = contrato.completar("nivel_rio_ina", resultado, {}, copias)
    assert [b["fuente"] for b in bloques if b["fuente"] == contrato.FUENTE_NO_RECONOCIDA] == []
    assert all("meta_" not in json.dumps(b) for b in bloques)


# --- 2.2 cita ------------------------------------------------------------------------------------------


def test_la_cita_nombra_fuente_periodo_descarga_y_sha256():
    bloques = [
        {
            "fuente": "BCU, cotizaciones",
            "periodo": "2026-03-10",
            "descargado": "2026-12-17T10:00-03:00",
            "sha256": "b" * 64,
        }
    ]
    from mcp_uruguay.servidor import _cita_de

    cita = _cita_de(bloques)
    assert "BCU, cotizaciones" in cita and "2026-03-10" in cita
    assert "descargado 2026-12-17T10:00-03:00" in cita and "sha256 bbbbbbbb…" in cita


# --- 1.2 frescura --------------------------------------------------------------------------------------


def test_una_copia_vieja_se_marca_desactualizada_con_aviso_y_vigencia():
    viejo = (cache.ahora() - timedelta(hours=30)).isoformat(timespec="minutes")
    copia = _copia("bcu/2225_2026-12.csv", viejo)
    r = frescura.enriquecer("cotizacion", {"fecha_cotizacion": "2026-12-16", "bajado": viejo}, [copia])
    assert r["desactualizado"] is True and r["copia_vencida"] is True
    assert r["edad_horas"] >= 29.5
    assert r["datos_hasta"] == "2026-12-16"
    assert r["vigente_hasta"]
    assert "umbral de frescura" in r["aviso"]


def test_una_copia_fresca_no_se_marca_vencida():
    reciente = (cache.ahora() - timedelta(hours=1)).isoformat(timespec="minutes")
    copia = _copia("bcu/2225_2026-12.xml", reciente)
    r = frescura.enriquecer("cotizacion", {"bajado": reciente}, [copia])
    assert r["desactualizado"] is False and "copia_vencida" not in r
    assert r["edad_horas"] <= 1.1 and r["vigente_hasta"]


async def test_la_herramienta_real_trae_frescidad_y_cita(monkeypatch, cache_temporal, tmp_path):
    from uydatos import ancap

    def sin_red(destino):
        raise OSError("https://catalogodatos.gub.uy/x: timeout")

    monkeypatch.setattr(ancap, "descargar", sin_red)
    csv = "\ufeffAño;Mes;Producto;Unidad;Valor\n2026;7;SUPER 95 *;75,10;$/lt\n"
    ruta = cache_temporal / "ancap.csv"
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(csv, encoding="utf-8-sig")
    viejo = time.time() - 40 * 86400
    os.utime(ruta, (viejo, viejo))
    async with Client(servidor) as c:
        r = await c.call_tool("combustible_ancap", {"producto": "SUPER 95 *"})
    assert not r.is_error, r.content
    d = r.structured_content
    assert {"edad_horas", "desactualizado", "vigente_hasta", "cita", "procedencia"} <= set(d)
    assert d["desactualizado"] is True and d["copia_vencida"] is True
    import re

    assert re.search(r"sha256 [0-9a-f]{8}…", d["cita"])


# --- 1.1 sobre de error -------------------------------------------------------------------------------


async def test_un_error_de_parametro_viene_en_sobre_json(monkeypatch):
    async with Client(servidor) as c:
        r = await c.call_tool("semana", {"fecha": "no-es-fecha"})
    assert r.is_error
    texto = r.content[0].text
    sobre = json.loads(texto[texto.index("{") : texto.rindex("}") + 1])
    assert sobre["codigo"] == errores.PARAMETRO_INVALIDO
    assert "no es una fecha" in sobre["mensaje"] and sobre["sugerencia"]
    assert sobre["ultimo_intento"] and "detalle_tecnico" in sobre


async def test_un_error_de_red_dice_fuente_url_y_reintento(monkeypatch):
    url = "https://catalogodatos.gub.uy/api/3/action/package_search"

    def rota(*args, **kwargs):
        raise OSError(f"{url}: el servidor no respondió (timeout)")

    monkeypatch.setattr(h, "buscar_datasets_catalogo", rota)
    async with Client(servidor) as c:
        r = await c.call_tool("buscar_datasets_catalogo", {"consulta": "salud"})
    assert r.is_error
    texto = r.content[0].text
    sobre = json.loads(texto[texto.index("{") : texto.rindex("}") + 1])
    assert sobre["codigo"] == errores.FUENTE_CAIDA
    assert sobre["url_fallida"] == url
    assert sobre["reintentar_en"] == 60
    assert "Probar de nuevo más tarde" in sobre["mensaje"]
    assert sobre["detalle_tecnico"] and "timeout" in sobre["detalle_tecnico"]


def test_el_sobre_de_red_omite_detalle_cuando_es_http():
    texto = errores.para_red(
        "buscar_datasets_catalogo",
        "No se pudo consultar la fuente. Probar de nuevo más tarde.",
        OSError("https://x.example/a: ruta /home/secreta"),
        reintentar=True,
        con_detalle=False,
        codigo_http=503,
    )
    sobre = json.loads(texto)
    assert sobre["detalle_tecnico"] == "HTTP 503" and "secreta" not in texto


# --- 1.3 estado_fuentes -------------------------------------------------------------------------------


async def test_estado_fuentes_resume_copias_y_ultimo_fallo(cache_temporal):
    (cache_temporal / "bcu").mkdir(parents=True, exist_ok=True)
    (cache_temporal / "bcu" / "2225_2026-12.xml").write_text("<x/>", encoding="utf-8")
    cache.registrar_fallo("cotizacion", "timeout", url="https://cotizaciones.bcu.gub.uy/x", codigo_http=503)
    async with Client(servidor) as c:
        r = await c.call_tool("estado_fuentes", {})
    assert not r.is_error, r.content
    d = r.structured_content
    (bcu,) = [f for f in d["fuentes"] if f["fuente"] == "bcu"]
    assert bcu["cache_disponible"] is True and bcu["archivos"] == 1
    assert bcu["umbral_frescura_horas"] == 24
    assert bcu["ultimo_intento_fallido"] and bcu["url_fallida"] == "https://cotizaciones.bcu.gub.uy/x"
    assert d["ultimos_fallos"][-1]["herramienta"] == "cotizacion"


async def test_el_recurso_de_estado_se_publica():
    async with Client(servidor) as c:
        recursos = (await c.list_resources()).resources
        prompt = (await c.list_prompts()).prompts
    uris = {str(r.uri) for r in recursos}
    assert "uru://estado" in uris and prompt


def test_parsear_encuentra_el_sobre_aunque_el_sdk_lo_envuelva():
    texto = 'Tool \'semana\' failed: \'Error executing tool semana: {"codigo":"PARAMETRO_INVALIDO","mensaje":"x"}\''
    assert errores.parsear(texto)["codigo"] == errores.PARAMETRO_INVALIDO
    assert errores.parsear("texto sin json") is None


async def test_un_error_de_combinacion_de_argumentos_es_validacion():
    async with Client(servidor) as c:
        r = await c.call_tool("feriados", {"anio": 2026, "desde": "2026-01-01"})
    assert r.is_error
    texto = r.content[0].text
    sobre = json.loads(texto[texto.index("{") : texto.rindex("}") + 1])
    assert sobre["codigo"] == errores.VALIDACION
