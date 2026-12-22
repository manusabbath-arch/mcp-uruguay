"""El estado es evidencia de respuestas, no una descarga ni una promesa de actualidad."""

import json

import pytest
from mcp import Client
from starlette.testclient import TestClient

from mcp_uruguay import herramientas as h
from mcp_uruguay.remoto import construir_app
from mcp_uruguay.servidor import servidor_comercial, servidor_piloto


def rpc(cliente, metodo, params=None):
    return cliente.post(
        "/mcp",
        json={"jsonrpc": "2.0", "id": 1, "method": metodo, "params": params or {}},
        headers={"Accept": "application/json, text/event-stream"},
    )


@pytest.fixture
def cliente(monkeypatch):
    # El import va dentro del fixture para que el RED inicial pruebe el endpoint inexistente.
    from mcp_uruguay.estado_comercial import RegistroEstado

    monkeypatch.setattr(servidor_comercial, "estado_datos", RegistroEstado())
    monkeypatch.setenv("MCP_URUGUAY_HTTP_PAQUETE", "comercial")
    monkeypatch.setenv("MCP_URUGUAY_RATE_LIMIT_RAFAGA", "100")
    with TestClient(construir_app(servidor_piloto), base_url="http://127.0.0.1:8420") as c:
        yield c


def test_el_estado_existe_sin_consultar_ninguna_fuente(monkeypatch):
    monkeypatch.setenv("MCP_URUGUAY_HTTP_PAQUETE", "comercial")
    monkeypatch.setattr(h, "balance_hidrico", lambda *args: pytest.fail("El estado salió a la fuente"))
    with TestClient(construir_app(servidor_piloto), base_url="http://127.0.0.1:8420") as c:
        r = c.get("/v1/estado-datos.json")
        assert r.status_code == 200
        assert r.headers["cache-control"] == "no-store"
        assert len(r.json()["funciones"]) == 5
        assert c.get("/health").status_code == 200


def test_sin_observacion_no_inventa_cero_ni_fecha(cliente):
    documento = cliente.get("/v1/estado-datos.json").json()
    assert documento["alcance"] == "ultima_respuesta_del_proceso"
    assert all(f["estado"] == "sin_observaciones" and f["ultima_respuesta"] is None for f in documento["funciones"])
    assert all(f["proveedor"] for f in documento["funciones"])
    assert "No consulta" in documento["nota"]
    recursos = rpc(cliente, "resources/read", {"uri": "uru://estado-comercial"}).json()["result"]
    assert json.loads(recursos["contents"][0]["text"]) == documento


def muestra():
    return {
        "variable": "ibh",
        "anio": 2025,
        "unidad": "%",
        "celda": {"lat": -31.3335, "lon": -58.0, "id": 54, "distancia_km": 7.34},
        "meses": [
            {
                "mes": "2025-01",
                "promedio": 0.0,
                "decadas": [{"decada": 1, "valor": 0.0}, {"decada": 2, "valor": 0.0}, {"decada": 3, "valor": 0.0}],
            }
        ],
        "nota": "Nota del lector",
        "fuente": "INIA-GRAS",
        "bajado": "2026-12-14T00:00-03:00",
    }


def ficha(cliente, nombre="balance_hidrico"):
    return next(f for f in cliente.get("/v1/estado-datos.json").json()["funciones"] if f["funcion"] == nombre)


def test_periodo_descarga_y_cobertura_son_distintos_y_no_cambian_el_json(cliente, monkeypatch):
    monkeypatch.setattr(h, "balance_hidrico", lambda *args: muestra())
    args = {"lat": -31.39, "lon": -57.96, "anio": 2025}
    mcp = rpc(cliente, "tools/call", {"name": "balance_hidrico", "arguments": args}).json()["result"]
    assert not mcp.get("isError")
    respuesta = cliente.get("/v1/balance_hidrico", params=args)
    assert respuesta.status_code == 200
    assert respuesta.json() == mcp["structuredContent"]
    resumen = ficha(cliente)["ultima_respuesta"]
    assert resumen["periodo_respuesta"] == {"desde": "2025-01", "hasta": "2025-01", "precision": "mes"}
    assert resumen["descargas_declaradas"] == ["2026-12-14T00:00-03:00"]
    assert resumen["cobertura"] == {"coleccion": "meses", "registros": 1, "valores_nulos": 0}
    assert resumen["ultimo_dato_fuente"] is None and "ultimo_dato_fuente" in resumen["faltantes"]
    assert "cobertura completa" in " ".join(resumen["advertencias"])
    publico = json.dumps(ficha(cliente))
    assert "-31.3335" not in publico and "-57.96" not in publico and "distancia_km" not in publico
    assert respuesta.headers["Link"] == '</v1/origen.json>; rel="describedby"'


def test_un_error_no_borra_la_ultima_respuesta_ni_publica_su_detalle(cliente, monkeypatch):
    monkeypatch.setattr(h, "balance_hidrico", lambda *args: muestra())
    url = "/v1/balance_hidrico?lat=-31&lon=-57&anio=2025"
    assert cliente.get(url).status_code == 200
    anterior = ficha(cliente)

    def falla(*args):
        raise OSError("/ruta/privada/credenciales")

    monkeypatch.setattr(h, "balance_hidrico", falla)
    assert cliente.get(url).status_code == 400
    assert ficha(cliente) == anterior
    assert "credenciales" not in json.dumps(ficha(cliente))


def test_el_sdk_rechaza_salida_invalida_antes_de_registrarla(cliente, monkeypatch):
    monkeypatch.setattr(h, "balance_hidrico", lambda *args: {"fuente": "INIA-GRAS"})
    assert cliente.get("/v1/balance_hidrico?lat=-31&lon=-57").status_code == 500
    assert ficha(cliente)["ultima_respuesta"] is None


def test_el_estado_no_se_publica_en_el_modo_general(monkeypatch):
    monkeypatch.delenv("MCP_URUGUAY_HTTP_PAQUETE", raising=False)
    with TestClient(construir_app(servidor_piloto), base_url="http://127.0.0.1:8420") as c:
        assert c.get("/v1/estado-datos.json").status_code == 404
        assert "uru://estado-comercial" not in str(rpc(c, "resources/list").json())


def test_el_estado_comparte_host_cupo_y_solo_lectura(monkeypatch):
    monkeypatch.setenv("MCP_URUGUAY_HTTP_PAQUETE", "comercial")
    monkeypatch.setenv("MCP_URUGUAY_RATE_LIMIT_RAFAGA", "2")
    with TestClient(construir_app(servidor_piloto), base_url="http://127.0.0.1:8420") as c:
        assert c.get("/v1/estado-datos.json", headers={"Host": "ajeno.example"}).status_code == 421
        assert c.post("/v1/estado-datos.json").status_code == 405
        assert c.get("/v1/estado-datos.json").status_code == 200
        assert c.get("/v1/origen.json").status_code == 429


def test_un_cliente_mcp_directo_tambien_actualiza_estado(cliente, monkeypatch):
    import anyio

    monkeypatch.setattr(h, "balance_hidrico", lambda *args: muestra())

    async def probar():
        async with Client(servidor_comercial) as c:
            resultado = await c.call_tool("balance_hidrico", {"lat": -31, "lon": -57, "anio": 2025})
            assert not resultado.is_error
            assert len((await c.list_tools()).tools) == 5
            contenido = await c.read_resource("uru://estado-comercial")
            from mcp.types import TextResourceContents

            assert isinstance(contenido.contents[0], TextResourceContents)
            documento = json.loads(contenido.contents[0].text)
            assert next(f for f in documento["funciones"] if f["funcion"] == "balance_hidrico")["ultima_respuesta"]

    anyio.run(probar)


def test_el_registro_es_acotado_y_las_lecturas_no_mutan_su_memoria():
    from mcp_uruguay.estado_comercial import RegistroEstado

    registro = RegistroEstado()
    registro.anotar("balance_hidrico", muestra())
    registro.anotar("no_publicada", {"secreto": "no guardar"})
    primera = registro.leer()
    primera["funciones"].clear()
    assert len(registro.leer()["funciones"]) == 5
