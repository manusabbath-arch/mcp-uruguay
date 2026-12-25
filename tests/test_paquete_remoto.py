"""El paquete remoto atraviesa los mismos wrappers que el piloto existente."""

import pytest

pytest.importorskip("starlette")

from starlette.testclient import TestClient  # noqa: E402

from mcp_uruguay import herramientas as h  # noqa: E402
from mcp_uruguay.remoto import construir_app  # noqa: E402
from mcp_uruguay.servidor import servidor_piloto  # noqa: E402


@pytest.mark.parametrize(
    "nombre,argumentos",
    [
        ("rios_del_pais", {}),
        ("nivel_rio_comparado", {}),
        ("nivel_rio_ina", {}),
        ("estaciones_cercanas", {"lat": -31.39, "lon": -57.96}),
        ("observaciones_inumet", {"variable": "temperatura"}),
        ("avisos_inumet", {}),
        ("balance_hidrico", {"lat": -31.39, "lon": -57.96}),
        ("precio_tierra", {}),
        ("remision_leche", {}),
        ("stock_ganadero", {}),
        ("poder_compra_leche", {}),
        ("precio_industria_lactea", {}),
    ],
)
def test_nuevas_herramientas_ocultan_errores_del_disco(nombre, argumentos, monkeypatch, tmp_path):
    llamadas = []

    def falla(*args, **kwargs):
        llamadas.append((args, kwargs))
        raise OSError(str(tmp_path))

    monkeypatch.setattr(h, nombre, falla)
    with TestClient(construir_app(servidor_piloto), base_url="http://127.0.0.1:8420") as cliente:
        respuesta = cliente.post(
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
    assert respuesta.status_code == 200
    assert respuesta.json()["result"]["isError"] is True
    assert len(llamadas) == 1
    assert str(tmp_path) not in respuesta.text
    assert "No se pudo consultar la fuente" in respuesta.text
