"""La API JSON usa la ejecución MCP pública, sin exponer el registro stdio."""

import copy

import anyio
import pytest

pytest.importorskip("starlette")

from starlette.testclient import TestClient  # noqa: E402

from mcp_uruguay import herramientas as h  # noqa: E402
from mcp_uruguay.api import _atribucion  # noqa: E402
from mcp_uruguay.remoto import construir_app  # noqa: E402
from mcp_uruguay.servidor import servidor_piloto  # noqa: E402

PAQUETE = {
    "calidad_agua",
    "rios_del_pais",
    "nivel_rio",
    "nivel_rio_comparado",
    "nivel_rio_ina",
    "estaciones_cercanas",
    "clima",
    "observaciones_inumet",
    "avisos_inumet",
    "balance_hidrico",
    "precio_tierra",
    "stock_ganadero",
    "poder_compra_leche",
    "precio_industria_lactea",
    "remision_leche",
}


@pytest.fixture
def cliente(monkeypatch):
    monkeypatch.setenv("MCP_URUGUAY_RATE_LIMIT_RAFAGA", "100")
    with TestClient(construir_app(servidor_piloto), base_url="http://127.0.0.1:8420") as c:
        yield c


def rpc(cliente, nombre, argumentos):
    return cliente.post(
        "/mcp",
        json={
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {
                "name": nombre,
                "arguments": argumentos,
            },
        },
        headers={"Accept": "application/json, text/event-stream"},
    )


def test_openapi_quince_operaciones_y_esquemas_mcp(cliente):
    respuesta = cliente.get("/v1/openapi.json")
    assert respuesta.status_code == 200
    documento = respuesta.json()
    assert documento["openapi"] == "3.1.0"
    assert set(documento["paths"]) == {f"/v1/{n}" for n in PAQUETE}
    herramientas = {t.name: t for t in anyio.run(servidor_piloto.list_tools)}
    for nombre in PAQUETE:
        herramienta = herramientas[nombre]
        operacion = documento["paths"][f"/v1/{nombre}"]["get"]
        assert operacion["operationId"] == nombre
        parametros = operacion["parameters"]
        esquema = herramienta.input_schema
        assert {p["name"] for p in parametros} == set(esquema["properties"])
        for p in parametros:
            assert p["in"] == "query"
            assert p["required"] == (p["name"] in esquema.get("required", []))
            assert p["schema"] == esquema["properties"][p["name"]]
        salida = operacion["responses"]["200"]["content"]["application/json"]["schema"]
        ref = next(parte["$ref"] for parte in salida["allOf"] if "$ref" in parte)
        clave = ref.rsplit("/", 1)[1]
        assert {"attribution", "licence_url", "source_url", "observed_at_ms"} <= set(salida["allOf"][1]["required"])
        original = copy.deepcopy(documento["components"]["schemas"][clave])

        def deslocalizar(nodo):
            if isinstance(nodo, dict):
                for k, v in nodo.items():
                    if k == "$ref":
                        nodo[k] = v.replace(f"#/components/schemas/{clave}/$defs/", "#/$defs/")
                    else:
                        deslocalizar(v)
            elif isinstance(nodo, list):
                for v in nodo:
                    deslocalizar(v)

        deslocalizar(original)
        assert original == herramienta.output_schema

    def verificar_refs(nodo):
        if isinstance(nodo, dict):
            if "$ref" in nodo:
                destino = documento
                for parte in nodo["$ref"].removeprefix("#/").split("/"):
                    destino = destino[parte.replace("~1", "/").replace("~0", "~")]
            for v in nodo.values():
                verificar_refs(v)
        elif isinstance(nodo, list):
            for v in nodo:
                verificar_refs(v)

    verificar_refs(documento)
    assert "no-store" in respuesta.headers["cache-control"]


def test_openapi_metadatos_validos(cliente, monkeypatch):
    from importlib.metadata import version

    from openapi_spec_validator import OpenAPIV31SpecValidator

    monkeypatch.delenv("MCP_URUGUAY_API_URL", raising=False)
    documento = cliente.get("/v1/openapi.json").json()
    assert documento["servers"] == [{"url": "https://mcp.cuantocuestauruguay.com"}]
    assert documento["info"]["version"] == version("mcp-uruguay")
    assert documento["info"]["contact"]["url"].endswith("/issues")
    assert documento["info"]["license"]["identifier"] == "MIT"
    assert "missing measurements are never zero" in documento["info"]["description"].lower()
    tags = {tag["name"] for tag in documento["tags"]}
    assert tags == {"Water", "Weather", "Agriculture"}
    for ruta in documento["paths"].values():
        assert set(ruta["get"]["tags"]) <= tags
        assert {"200", "400", "404", "421", "429", "500"} <= ruta["get"]["responses"].keys()
    OpenAPIV31SpecValidator(documento).validate()


def test_openapi_url_configurable(cliente, monkeypatch):
    monkeypatch.setenv("MCP_URUGUAY_API_URL", "http://127.0.0.1:8420")
    assert cliente.get("/v1/openapi.json").json()["servers"] == [{"url": "http://127.0.0.1:8420"}]


def test_openapi_descripciones_en_ingles_separadas_de_mcp(cliente):
    operaciones = cliente.get("/v1/openapi.json").json()["paths"]
    fichas = {t.name: t for t in anyio.run(servidor_piloto.list_tools)}
    for nombre in PAQUETE:
        operacion = operaciones[f"/v1/{nombre}"]["get"]
        assert operacion["summary"] and operacion["summary"].isascii()
        assert operacion["summary"] != fichas[nombre].title
        pregunta, separador, alcance = operacion["description"].partition("?")
        assert pregunta.startswith(("What ", "How ", "Which ", "Is ", "Where ", "Are ")) and separador
        assert "not " in alcance.lower() or "no " in alcance.lower()
        assert "Missing measurements are never zero." in alcance
        assert "procedencia" in alcance
    assert "/v1/precio_hacienda" not in operaciones


def test_openapi_documenta_todos_los_parametros(cliente):
    from jsonschema import Draft202012Validator

    operaciones = cliente.get("/v1/openapi.json").json()["paths"]
    for ruta, ficha in operaciones.items():
        for param in ficha["get"]["parameters"]:
            assert param["description"].strip(), (ruta, param["name"])
            Draft202012Validator(param["schema"]).validate(param["example"])


def test_ejemplos_http_versionados_validan_contra_esquema_y_estan_en_openapi(cliente):
    import json
    from pathlib import Path

    from jsonschema import Draft202012Validator
    from referencing import Registry, Resource
    from referencing.jsonschema import DRAFT202012

    from mcp_uruguay import api

    documento = cliente.get("/v1/openapi.json").json()
    directorio = Path(api.__file__).with_name("ejemplos_v1")
    archivos = sorted(directorio.glob("*.json"))
    assert archivos
    registro = Registry().with_resource(
        "urn:openapi", Resource.from_contents(documento, default_specification=DRAFT202012)
    )
    for archivo in archivos:
        nombre = archivo.stem
        ejemplo = json.loads(archivo.read_text(encoding="utf-8"))
        assert ejemplo["bajado"], nombre
        ruta = f"/v1/{nombre}"
        assert ruta in documento["paths"], nombre
        schema = {"$ref": f"urn:openapi#/paths/~1v1~1{nombre}/get/responses/200/content/application~1json/schema"}
        Draft202012Validator(schema, registry=registro).validate(ejemplo)
        publicado = documento["paths"][ruta]["get"]["responses"]["200"]["content"]["application/json"]
        assert publicado["example"] == ejemplo


def test_get_devuelve_el_mismo_json_y_procedencia_que_mcp(cliente, monkeypatch):
    monkeypatch.setattr(
        h,
        "avisos_inumet",
        lambda **kwargs: {
            "avisos": [],
            "hoy": "2026-12-13",
            "vigentes": 0,
            "nota": "Fixture sin avisos.",
            "fuente": "INUMET (fixture)",
            "bajado": "2026-12-13T12:00:00-03:00",
        },
    )
    esperado = rpc(cliente, "avisos_inumet", {}).json()["result"]
    assert not esperado.get("isError")
    respuesta = cliente.get("/v1/avisos_inumet")
    assert respuesta.status_code == 200
    assert respuesta.json() == {
        **esperado["structuredContent"],
        "attribution": "INUMET, avisos meteorológicos vigentes, sitio web",
        "licence_url": None,
        "source_url": esperado["structuredContent"]["procedencia"][0]["url"],
        "observed_at_ms": 1797174000000,
    }
    assert respuesta.json()["procedencia"]
    assert respuesta.headers["content-type"].startswith("application/json")


@pytest.mark.parametrize(
    "nombre,query",
    [
        ("calidad_agua", "localidad=Salto"),
        ("rios_del_pais", "buscar=salto"),
        ("nivel_rio", ""),
        ("nivel_rio_comparado", ""),
        ("nivel_rio_ina", ""),
        ("estaciones_cercanas", "lat=-31&lon=-57"),
        ("clima", ""),
        ("observaciones_inumet", "variable=temperatura"),
        ("avisos_inumet", ""),
        ("balance_hidrico", "lat=-31&lon=-57"),
        ("precio_tierra", ""),
        ("stock_ganadero", "departamento=Salto"),
        ("remision_leche", ""),
        ("poder_compra_leche", ""),
        ("precio_industria_lactea", ""),
    ],
)
def test_las_quince_operaciones_exponen_atribucion_http(cliente, monkeypatch, nombre, query):
    from mcp.types import CallToolResult

    async def respuesta_falsa(nombre, argumentos):
        return CallToolResult(
            content=[],
            structured_content={
                "fuente": "Fixture",
                "bajado": "2026-12-13T12:00:00-03:00",
                "procedencia": [
                    {
                        "fuente": "Organismo, conjunto",
                        "url": "https://example.org/datos",
                        "licencia": None,
                    }
                ],
            },
        )

    monkeypatch.setattr(servidor_piloto, "call_tool", respuesta_falsa)
    datos = cliente.get(f"/v1/{nombre}?{query}").json()
    assert datos["attribution"] == "Organismo, conjunto"
    assert datos["licence_url"] is None
    assert datos["source_url"] == "https://example.org/datos"
    assert datos["observed_at_ms"] == 1797174000000
    assert datos["procedencia"][0]["fuente"] == "Organismo, conjunto"


def test_atribucion_solo_enlaza_licencias_verificadas():
    from mcp_uruguay.contrato import LICENCIAS_VERIFICADAS

    datos = {
        "bajado": "2026-12-13T12:00:00-03:00",
        "procedencia": [
            {
                "fuente": "OSE, calidad de agua",
                "url": "https://datos.ose.com.uy/dataset/calidad-de-agua",
                "licencia": LICENCIAS_VERIFICADAS["dag-uy"],
            }
        ],
    }
    assert _atribucion(datos)["licence_url"].startswith("https://www.gub.uy/")
    datos["procedencia"][0]["licencia"] = "Licencia sin verificar"
    assert _atribucion(datos)["licence_url"] is None
    assert _atribucion({**datos, "bajado": None})["observed_at_ms"] is None


@pytest.mark.parametrize(
    "nombre,query",
    [
        ("calidad_agua", "localidad=Salto"),
        ("rios_del_pais", ""),
        ("nivel_rio", ""),
        ("nivel_rio_comparado", ""),
        ("nivel_rio_ina", ""),
        ("estaciones_cercanas", "lat=-31&lon=-57"),
        ("clima", ""),
        ("observaciones_inumet", "variable=temperatura"),
        ("avisos_inumet", ""),
        ("balance_hidrico", "lat=-31&lon=-57"),
        ("precio_tierra", ""),
        ("stock_ganadero", "departamento=Salto"),
        ("remision_leche", ""),
        ("poder_compra_leche", ""),
        ("precio_industria_lactea", ""),
    ],
)
def test_cada_get_ejecuta_su_lector_y_conserva_el_motivo(cliente, monkeypatch, nombre, query):
    llamadas = []

    def rechazar(*args, **kwargs):
        llamadas.append((args, kwargs))
        raise ValueError("Rechazo controlado de la fuente de prueba")

    monkeypatch.setattr(h, nombre, rechazar)
    respuesta = cliente.get(f"/v1/{nombre}?{query}")
    assert respuesta.status_code == 400
    assert len(llamadas) == 1
    assert "Rechazo controlado de la fuente de prueba" in respuesta.json()["mensaje"]


@pytest.mark.parametrize("ruta", ["diagnostico", "semana", "usar_herramienta", "inexistente"])
def test_get_no_publica_otras_herramientas(cliente, ruta):
    assert cliente.get(f"/v1/{ruta}").status_code == 404


@pytest.mark.parametrize(
    "consulta",
    [
        "lat=abc&lon=-57",
        "lat=nan&lon=-57",
        "lat=inf&lon=-57",
        "lat=-31&lon=-57&cantidad=1.2",
        "lat=-31&lon=-57&cantidad=1&cantidad=2",
        "lat=-31&lon=-57&inventado=1",
        "lon=-57",
    ],
)
def test_argumentos_invalidos_no_ejecutan_la_fuente(cliente, monkeypatch, consulta):
    def no_llamar(*args, **kwargs):
        pytest.fail("La consulta inválida alcanzó el lector")

    monkeypatch.setattr(h, "estaciones_cercanas", no_llamar)
    respuesta = cliente.get(f"/v1/estaciones_cercanas?{consulta}")
    assert respuesta.status_code == 400
    assert respuesta.json()["mensaje"]


def test_numeros_llegan_tipados_y_se_conserva_el_motivo(cliente, monkeypatch):
    llamadas = []

    def rechazar(lat, lon, cantidad):
        llamadas.append((lat, lon, cantidad))
        raise ValueError("El punto no tiene cobertura")

    monkeypatch.setattr(h, "estaciones_cercanas", rechazar)
    respuesta = cliente.get("/v1/estaciones_cercanas?lat=-31.39&lon=-57.96&cantidad=3")
    assert respuesta.status_code == 400
    assert llamadas == [(-31.39, -57.96, 3)]
    assert "El punto no tiene cobertura" in respuesta.json()["mensaje"]


@pytest.mark.parametrize("error,estado", [(OSError, 400), (RuntimeError, 500)])
def test_errores_no_exponen_rutas(cliente, monkeypatch, tmp_path, error, estado):
    def falla(**kwargs):
        raise error(str(tmp_path))

    monkeypatch.setattr(h, "avisos_inumet", falla)
    respuesta = cliente.get("/v1/avisos_inumet")
    assert respuesta.status_code == estado
    assert str(tmp_path) not in respuesta.text
    assert respuesta.json()["mensaje"]


def test_api_conserva_host_cupo_compartido_y_post_mcp(monkeypatch):
    monkeypatch.setenv("MCP_URUGUAY_RATE_LIMIT_RAFAGA", "2")
    with TestClient(construir_app(servidor_piloto), base_url="http://127.0.0.1:8420") as c:
        assert c.get("/v1/openapi.json", headers={"Host": "host-ajeno.example"}).status_code == 421
        assert c.get("/v1/openapi.json").status_code == 200
        assert c.get("/mcp").status_code == 405
        limitada = c.get("/v1/openapi.json")
        assert limitada.status_code == 429
        assert int(limitada.headers["Retry-After"]) >= 1
        from mcp_uruguay import SCHEMA_VERSION, __version__

        assert c.get("/health").json() == {
            "estado": "ok",
            "version": __version__,
            "schema_version": SCHEMA_VERSION,
        }


def test_un_error_de_la_api_trae_el_sobre_completo(cliente, monkeypatch):
    def rechazar(*args, **kwargs):
        raise ValueError("El punto no tiene cobertura")

    monkeypatch.setattr(h, "estaciones_cercanas", rechazar)
    respuesta = cliente.get("/v1/estaciones_cercanas?lat=-31.39&lon=-57.96&cantidad=3")
    assert respuesta.status_code == 400
    cuerpo = respuesta.json()
    assert cuerpo["mensaje"] == "El punto no tiene cobertura"
    assert cuerpo["codigo"] == "PARAMETRO_INVALIDO"
    assert cuerpo["sugerencia"]
    assert cuerpo["ultimo_intento"]
    assert "detalle_tecnico" in cuerpo


def test_get_no_acepta_post(cliente):
    assert cliente.post("/v1/avisos_inumet").status_code == 405
