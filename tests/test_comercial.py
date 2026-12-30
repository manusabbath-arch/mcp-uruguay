"""El paquete comercial no ofrece fuentes con permisos pendientes."""

import json

import pytest

pytest.importorskip("starlette")

from starlette.testclient import TestClient  # noqa: E402

from mcp_uruguay import herramientas as h  # noqa: E402
from mcp_uruguay.remoto import construir_app  # noqa: E402
from mcp_uruguay.servidor import servidor_piloto  # noqa: E402

COMERCIALES = {"calidad_agua", "clima", "observaciones_inumet", "balance_hidrico", "precio_tierra"}


def rpc(cliente, metodo, params=None):
    return cliente.post(
        "/mcp",
        json={"jsonrpc": "2.0", "id": 1, "method": metodo, "params": params or {}},
        headers={"Accept": "application/json, text/event-stream"},
    )


@pytest.fixture
def cliente(monkeypatch):
    monkeypatch.setenv("MCP_URUGUAY_HTTP_PAQUETE", "comercial")
    monkeypatch.setenv("MCP_URUGUAY_RATE_LIMIT_RAFAGA", "100")
    with TestClient(construir_app(servidor_piloto), base_url="http://127.0.0.1:8420") as cliente:
        yield cliente


def test_mcp_y_openapi_publican_solo_las_cinco(cliente):
    herramientas = rpc(cliente, "tools/list").json()["result"]["tools"]
    assert {t["name"] for t in herramientas} == COMERCIALES
    respuesta = cliente.get("/v1/openapi.json")
    assert respuesta.status_code == 200
    documento = respuesta.json()
    assert set(documento["paths"]) == {f"/v1/{n}" for n in COMERCIALES}
    assert "5 water, weather and agriculture operations" in documento["info"]["description"]
    assert "13" not in documento["info"]["description"]
    for operacion in documento["paths"].values():
        respuesta = operacion["get"]["responses"]["200"]
        esquema = respuesta["content"]["application/json"]["schema"]
        assert "$ref" in esquema and "allOf" not in esquema
        assert "Link" in respuesta["headers"]
        ejemplo = respuesta["content"]["application/json"].get("example")
        if ejemplo:
            assert not {"attribution", "licence_url", "source_url", "observed_at_ms"} & set(ejemplo)


@pytest.mark.parametrize(
    "nombre",
    [
        "precio_hacienda",
        "remision_leche",
        "nivel_rio",
        "nivel_rio_comparado",
        "nivel_rio_ina",
        "estaciones_cercanas",
        "rios_del_pais",
        "avisos_inumet",
        "diagnostico",
        "usar_herramienta",
        "buscar_herramientas",
        "recursos_catalogo",
        "buscar_datasets_catalogo",
        "cotizacion",
        "que_puedo_consultar",
        "vencimientos_dgi",
        "tasas_dgi",
        "valor_bps",
        "variacion_real",
    ],
)
def test_no_hay_acceso_directo_ni_por_pasarela_a_las_otras(cliente, monkeypatch, nombre):
    def no_llamar(*args, **kwargs):
        pytest.fail("El modo comercial ejecutó una fuente excluida")

    monkeypatch.setattr(h, "precio_hacienda", no_llamar)
    assert cliente.get(f"/v1/{nombre}?nombre=precio_hacienda").status_code == 404
    resultado = rpc(
        cliente,
        "tools/call",
        {
            "name": nombre,
            "arguments": {"nombre": "precio_hacienda", "argumentos": {}},
        },
    ).json()["result"]
    assert resultado["isError"] is True


def test_origen_tiene_proveedor_conjuntos_licencia_y_cambios_por_funcion(cliente):
    respuesta = cliente.get("/v1/origen.json")
    assert respuesta.status_code == 200
    notas = respuesta.json()
    assert set(notas) == COMERCIALES
    for nota in notas.values():
        assert nota["proveedor"]
        assert nota["conjuntos"] and all(c["nombre"] and c["url"].startswith("https://") for c in nota["conjuntos"])
        assert nota["licencia"]["nombre"] == "Licencia de Datos Abiertos - Uruguay"
        assert nota["licencia"]["url"].startswith("https://www.gub.uy/")
        assert nota["cambios"]
    recursos = rpc(cliente, "resources/list").json()["result"]["resources"]
    assert {r["uri"] for r in recursos} == {"uru://origen-comercial", "uru://estado-comercial"}
    recurso = rpc(cliente, "resources/read", {"uri": "uru://origen-comercial"}).json()["result"]
    assert json.loads(recurso["contents"][0]["text"]) == notas
    assert rpc(cliente, "prompts/list").json()["result"].get("prompts", []) == []


def test_datos_conservan_el_json_y_enlazan_la_nota_de_origen(cliente, monkeypatch):
    muestra = {
        "variable": "ibh",
        "anio": 2025,
        "unidad": "%",
        "celda": {"lat": -31.3335, "lon": -58.0, "id": 54, "distancia_km": 7.34},
        "meses": [
            {
                "mes": "2025-01",
                "promedio": 31.77,
                "decadas": [{"decada": 1, "valor": 30.4}, {"decada": 2, "valor": 30.1}, {"decada": 3, "valor": 34.5}],
            }
        ],
        "nota": "Modelo de prueba",
        "fuente": "INIA-GRAS",
        "bajado": "2026-12-14T00:00-03:00",
    }
    monkeypatch.setattr(h, "balance_hidrico", lambda *args: muestra)
    argumentos = {"lat": -31.39, "lon": -57.96, "variable": "ibh", "anio": 2025}
    mcp = rpc(cliente, "tools/call", {"name": "balance_hidrico", "arguments": argumentos}).json()["result"]
    assert not mcp.get("isError")
    respuesta = cliente.get("/v1/balance_hidrico", params=argumentos)
    assert respuesta.status_code == 200
    assert respuesta.json() == mcp["structuredContent"]
    assert respuesta.headers["Link"] == '</v1/origen.json>; rel="describedby"'
    assert respuesta.json()["procedencia"][0]["licencia"] == "Licencia de DAG de Uruguay (odc-uy)"


@pytest.mark.parametrize("valor", ["", "Comercial", "comerciall", " comercial "])
def test_configuracion_desconocida_no_abre_el_modo_general(monkeypatch, valor):
    monkeypatch.setenv("MCP_URUGUAY_HTTP_PAQUETE", valor)
    with pytest.raises(SystemExit, match="MCP_URUGUAY_HTTP_PAQUETE"):
        construir_app(servidor_piloto)


@pytest.mark.parametrize("paquete", [None, "general"])
def test_el_modo_general_no_pierde_herramientas_ni_agrega_origen(monkeypatch, paquete):
    if paquete is None:
        monkeypatch.delenv("MCP_URUGUAY_HTTP_PAQUETE", raising=False)
    else:
        monkeypatch.setenv("MCP_URUGUAY_HTTP_PAQUETE", paquete)
    with TestClient(construir_app(servidor_piloto), base_url="http://127.0.0.1:8420") as c:
        nombres = {t["name"] for t in rpc(c, "tools/list").json()["result"]["tools"]}
        assert len(nombres) == 27
        assert {"que_puedo_consultar", "vencimientos_dgi", "tasas_dgi", "variacion_real"} <= nombres
        assert "valor_bps" not in nombres
        assert len(c.get("/v1/openapi.json").json()["paths"]) == 15
        assert c.get("/v1/origen.json").status_code == 404


def test_comercial_conserva_host_cupo_y_metodo_mcp(monkeypatch):
    monkeypatch.setenv("MCP_URUGUAY_HTTP_PAQUETE", "comercial")
    monkeypatch.setenv("MCP_URUGUAY_RATE_LIMIT_RAFAGA", "2")
    with TestClient(construir_app(servidor_piloto), base_url="http://127.0.0.1:8420") as c:
        assert c.get("/v1/origen.json", headers={"Host": "ajeno.example"}).status_code == 421
        assert c.get("/v1/origen.json").status_code == 200
        assert c.get("/mcp").status_code == 405
        limitada = c.get("/v1/openapi.json")
        assert limitada.status_code == 429 and int(limitada.headers["Retry-After"]) >= 1
        assert c.get("/health").status_code == 200


def test_comercial_conserva_sobre_de_error_sin_enlace_de_exito(cliente, monkeypatch):
    def rechazar(*args, **kwargs):
        raise ValueError("El punto no tiene cobertura")

    monkeypatch.setattr(h, "balance_hidrico", rechazar)
    respuesta = cliente.get("/v1/balance_hidrico?lat=-31.39&lon=-57.96&variable=ibh&anio=2025")
    assert respuesta.status_code == 400
    cuerpo = respuesta.json()
    assert cuerpo["mensaje"] == "El punto no tiene cobertura"
    assert cuerpo["codigo"] == "PARAMETRO_INVALIDO"
    assert cuerpo["fuente"] == "balance_hidrico"
    assert cuerpo["sugerencia"] and cuerpo["ultimo_intento"]
    assert cuerpo["detalle_tecnico"] is None
    assert "Link" not in respuesta.headers
