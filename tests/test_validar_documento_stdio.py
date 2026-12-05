"""Contrato de validar_documento en el transporte stdio, no solo en el adaptador Python."""

from __future__ import annotations

import os
import sys
from importlib.metadata import version

import pytest
from mcp import Client
from mcp.client.stdio import StdioServerParameters

pytestmark = pytest.mark.anyio


def _cliente(cache_temporal):
    env = {"MCP_URUGUAY_CACHE": str(cache_temporal)}
    if "PYTHONPATH" in os.environ:
        env["PYTHONPATH"] = os.environ["PYTHONPATH"]
    return Client(StdioServerParameters(command=sys.executable, args=["-m", "mcp_uruguay.servidor"], env=env))


async def test_el_esquema_de_documento_anuncia_normalizado_texto_o_nulo(cache_temporal):
    async with _cliente(cache_temporal) as cliente:
        respuesta = await cliente.list_tools()
    herramienta = next(t for t in respuesta.tools if t.name == "validar_documento")
    esquema = herramienta.output_schema
    assert esquema and "normalizado" in esquema["required"]
    tipos = {alternativa["type"] for alternativa in esquema["properties"]["normalizado"].get("anyOf", [])}
    assert tipos == {"string", "null"}


async def test_validar_documento_devuelve_resultados_de_dominio_por_stdio(cache_temporal):
    casos = [
        ("rut", "210000000019", True, "valido", "210000000019"),
        ("rut", "21.000.000.001-9", True, "valido", "210000000019"),
        ("ci", "12345672", True, "valido", "12345672"),
        ("ci", "1.234.567-2", True, "valido", "12345672"),
        ("rut", "210000000018", False, "dv_no_valida", "210000000018"),
        ("ci", "1.234.567-3", False, "dv_no_valida", "12345673"),
        ("rut", "abc", False, "no_numerico", None),
        ("rut", "", False, "vacio_o_cero", None),
        ("ci", "", False, "vacio_o_cero", None),
    ]
    # La corrección de esquema también funciona con el pin anterior. No le atribuimos al
    # adaptador el cambio de semántica que solo llegó con uydatos 0.21.1.
    if version("uydatos") == "0.21.0":
        casos += [
            ("rut", "-210000000019", True, "valido", "210000000019"),
            ("ci", "-1.234.567-2", True, "valido", "12345672"),
            ("rut", "0.0", True, "valido", "000000000000"),
        ]
    else:
        casos += [
            ("rut", "-210000000019", False, "negativo", None),
            ("ci", "-1.234.567-2", False, "negativo", None),
            ("rut", "0.0", False, "vacio_o_cero", None),
        ]
    async with _cliente(cache_temporal) as cliente:
        for tipo, numero, valido, estado, normalizado in casos:
            respuesta = await cliente.call_tool("validar_documento", {"tipo": tipo, "numero": numero})
            assert not respuesta.is_error, (tipo, numero, respuesta.content)
            datos = respuesta.structured_content
            assert datos is not None
            assert datos["tipo"] == tipo and datos["valido"] is valido
            assert datos["estado"] == estado and datos["normalizado"] == normalizado
        # Un pedido que no se puede ejecutar sigue siendo un error del protocolo.
        error = await cliente.call_tool("semana", {"fecha": "09/10/2026"})
        assert error.is_error
        assert "AAAA-MM-DD" in error.content[0].text
