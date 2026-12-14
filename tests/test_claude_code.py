"""La variante que corre por el CLI de Claude Code: cómo se lee su `stream-json`, sin red ni cuota."""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "evals"))
import anclajes  # noqa: E402
import claude_code  # noqa: E402
import evaluar  # noqa: E402


def _linea(evento: dict) -> str:
    return json.dumps(evento, ensure_ascii=False)


def _asistente(*bloques) -> str:
    return _linea({"type": "assistant", "message": {"role": "assistant", "content": list(bloques)}})


def _final(texto, **extra) -> str:
    uso = {
        "input_tokens": 2,
        "cache_creation_input_tokens": 1000,
        "cache_read_input_tokens": 4000,
        "output_tokens": 175,
    }
    return _linea(
        {"type": "result", "subtype": "success", "result": texto, "usage": uso, "total_cost_usd": 0.4, **extra}
    )


def test_el_nombre_de_la_herramienta_pierde_el_prefijo_del_servidor():
    lineas = [
        _asistente({"type": "tool_use", "id": "t1", "name": "mcp__uruguay__cotizacion", "input": {"moneda": "UI"}}),
        _final("El 1 de enero la UI valía $ 6,1697.\nRESPUESTA: 6,1697"),
    ]
    m = claude_code.leer_eventos(lineas)
    assert m["llamadas"] == ["cotizacion"]
    assert m["usadas"] == []
    assert m["texto"].endswith("RESPUESTA: 6,1697")


def test_en_la_superficie_chica_cuenta_la_herramienta_de_adentro():
    lineas = [
        _asistente(
            {"type": "tool_use", "id": "t1", "name": "mcp__uruguay__buscar_herramientas", "input": {"consulta": "x"}},
            {
                "type": "tool_use",
                "id": "t2",
                "name": "mcp__uruguay__usar_herramienta",
                "input": {"nombre": "resultados_electorales", "argumentos": {"anio": 2024}},
            },
        ),
        _final("RESPUESTA: 49.77"),
    ]
    m = claude_code.leer_eventos(lineas)
    assert m["llamadas"] == ["buscar_herramientas", "usar_herramienta"]
    assert m["usadas"] == ["resultados_electorales"]


def test_el_mismo_tool_use_repetido_con_metadatos_cuenta_una_vez():
    bloque = {"type": "tool_use", "id": "t1", "name": "mcp__uruguay__clima", "input": {}}
    m = claude_code.leer_eventos([_asistente(bloque), _asistente(bloque), _final("RESPUESTA: SIN DATO")])
    assert m["llamadas"] == ["clima"]


def test_los_tokens_suman_lo_cacheado_y_el_error_del_cli_gana():
    lineas = [
        _linea({"type": "user", "message": {"content": [{"type": "tool_result", "is_error": True}]}}),
        _linea(
            {
                "type": "rate_limit_event",
                "rate_limit_info": {"unifiedWindows": {"five_hour": {"utilization": 0.07}}},
            }
        ),
        _final("RESPUESTA: SIN DATO", is_error=True),
    ]
    m = claude_code.leer_eventos(lineas)
    assert (m["tokens_entrada"], m["tokens_cache_leidos"], m["tokens_salida"]) == (1002, 4000, 175)
    assert (m["errores_herramienta"], m["ventana_5h"], m["motivo_fin"]) == (1, 0.07, "error_cli")
    assert m["costo_usd"] == 0.4


def test_una_linea_que_no_es_json_no_corta_la_lectura():
    m = claude_code.leer_eventos(["aviso del CLI", _final("RESPUESTA: 1")])
    assert m["texto"] == "RESPUESTA: 1"


def test_la_configuracion_monta_el_servidor_con_la_superficie():
    config = claude_code.config_mcp("nucleo", python="C:/py/python.exe")["mcpServers"][claude_code.SERVIDOR]
    assert config["command"] == "C:/py/python.exe"
    assert config["args"] == ["-m", "mcp_uruguay"]
    assert config["env"] == {"MCP_URUGUAY_SUPERFICIE": "nucleo"}


def test_la_fila_del_cli_usa_la_verificacion_y_la_eleccion_de_evaluar():
    """Lo único que cambia es el arnés; la nota de la respuesta y la elección son las mismas."""
    p = next(q for q in evaluar.cargar() if q["id"] == "ui-2025-01-01")
    m = claude_code.leer_eventos(
        [
            _asistente({"type": "tool_use", "id": "t1", "name": "mcp__uruguay__cotizacion", "input": {}}),
            _final("RESPUESTA: 6,1697"),
        ]
    )
    assert evaluar.verificar(p, m["texto"])["correcta"] is True
    assert evaluar.eleccion(p, [*m["llamadas"], *m["usadas"]])["herramienta_correcta"] is True


# --- El brazo del vecino por HTTP -------------------------------------------------------------------


def test_la_configuracion_http_es_otro_servidor_y_no_una_superficie():
    config = claude_code.config_mcp_http("https://mcp.cambio-uruguay.com/mcp/ine")
    assert config == {
        "mcpServers": {
            "ine": {"type": "http", "url": "https://mcp.cambio-uruguay.com/mcp/ine"},
        }
    }
    assert "uruguay" not in config["mcpServers"]
    assert "MCP_URUGUAY_SUPERFICIE" not in json.dumps(config)
    # La configuración local sigue byte a byte como estaba.
    local = claude_code.config_mcp("nucleo", python="C:/py/python.exe")
    assert local == {
        "mcpServers": {
            "uruguay": {
                "command": "C:/py/python.exe",
                "args": ["-m", "mcp_uruguay"],
                "env": {"MCP_URUGUAY_SUPERFICIE": "nucleo"},
            }
        }
    }


def test_el_prefijo_del_vecino_se_quita_y_se_conserva_el_nombre_original():
    lineas = [
        _asistente(
            {"type": "tool_use", "id": "t1", "name": "mcp__ine__ine_listar_operaciones", "input": {}},
            {"type": "tool_use", "id": "t2", "name": "mcp__uruguay__cotizacion", "input": {}},
        ),
        _final("RESPUESTA: 120,18978447"),
    ]
    m = claude_code.leer_eventos(lineas, prefijo=claude_code.PREFIJO_EXTERNO)
    assert m["llamadas"] == ["ine_listar_operaciones"]
    assert m["nombres_originales"] == ["mcp__ine__ine_listar_operaciones"]
    # El prefijo local no se cuela en el brazo externo.
    assert "cotizacion" not in m["llamadas"]


def test_la_fila_externa_no_puntua_la_eleccion_contra_las_herramientas_locales(monkeypatch):
    def falso(_pregunta, _url, _modelo, _servidor=claude_code.SERVIDOR_EXTERNO):
        return {
            "texto": "RESPUESTA: 120,18978447",
            "llamadas": ["ine_consultar"],
            "nombres_originales": ["mcp__ine__ine_consultar"],
            "usadas": [],
            "errores_herramienta": 0,
            "tokens_entrada": 100,
            "tokens_salida": 20,
            "tokens_cache_leidos": 0,
            "costo_usd": 0.01,
            "ventana_5h": None,
            "motivo_fin": "success",
            "segundos": 1.0,
        }

    monkeypatch.setattr(claude_code, "preguntar_externo", falso)
    pregunta = {
        "id": "x",
        "conjunto": "desarrollo",
        "tipo": "numero",
        "esperado": 120.18978447,
        "tolerancia": 0.0001,
        "pregunta": "¿índice?",
        "herramientas_esperadas": ["ipc_uruguay"],
    }
    (fila,) = claude_code.correr_externo([pregunta], modelo="m")
    assert fila["modo"] == "ine" and fila["correcta"] is True
    assert "herramienta_correcta" not in fila
    assert "| ine |" in evaluar.resumen([fila])


def test_el_banco_de_comparacion_tiene_la_forma_y_los_anclajes():
    ruta = Path(__file__).resolve().parents[1] / "evals" / "ine_comparacion.json"
    casos = json.loads(ruta.read_text(encoding="utf-8"))["preguntas"]
    assert casos and all(c["conjunto"] == "desarrollo" for c in casos)
    assert len({c["id"] for c in casos}) == len(casos)
    for c in casos:
        assert c["fuente"]["organismo"] and c["fuente"]["cita"] and c["fuente"].get("anclaje"), c["id"]
        assert c["fuente"]["confirmada_en_fuente"] is True, c["id"]
        if c["tipo"] == "numero":
            assert isinstance(c["esperado"], (int, float)) and c["tolerancia"] >= 0, c["id"]
        else:
            assert c["tipo"] == "comportamiento" and c["debe_mencionar"], c["id"]
    # Las herramientas que se esperan del servidor local tienen que existir de verdad.
    import anyio
    from mcp import Client

    from mcp_uruguay.servidor import servidor

    async def _registradas():
        async with Client(servidor) as c:
            return {t.name for t in (await c.list_tools()).tools}

    locales = anyio.run(_registradas)
    for c in casos:
        assert set(c["herramientas_esperadas"]) <= locales, c["id"]
    rotos = [e["detalle"] for e in anclajes.verificar([ruta]) if e["detalle"] != "ok"]
    assert not rotos, rotos
