"""Contrato de validar_documento en el transporte stdio, no solo en el adaptador Python."""

from __future__ import annotations

import os
import sys
from importlib.metadata import version

import pytest
from mcp import Client
from mcp.client.stdio import StdioServerParameters

pytestmark = pytest.mark.anyio


def _cliente(cache_temporal, args=None):
    env = {"MCP_URUGUAY_CACHE": str(cache_temporal)}
    if "PYTHONPATH" in os.environ:
        env["PYTHONPATH"] = os.environ["PYTHONPATH"]
    return Client(StdioServerParameters(command=sys.executable, args=args or ["-m", "mcp_uruguay.servidor"], env=env))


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


async def test_validar_documento_distingue_argumento_invalido_de_fallo_interno(cache_temporal):
    # Inyecta el fallo solo en el proceso hijo del test, después de aceptar argumentos válidos.
    marca = cache_temporal.parent / "llamada_interna"
    guion = """
import sys
from pathlib import Path

from mcp_uruguay import herramientas
from mcp_uruguay.servidor import main

def fallar(numero, tipo):
    assert (numero, tipo) == ("210000000019", "rut")
    Path(sys.argv[1]).write_text("alcanzado", encoding="utf-8")
    raise RuntimeError("fallo interno inyectado en validar_documento")

herramientas.validar_documento = fallar
main()
"""
    async with _cliente(cache_temporal, ["-c", guion, str(marca)]) as cliente:
        argumento = await cliente.call_tool("validar_documento", {"tipo": "otro", "numero": "210000000019"})
        assert argumento.is_error and argumento.structured_content is None
        mensaje = argumento.content[0].text
        assert "tipo" in mensaje and "rut" in mensaje and "ci" in mensaje
        assert not marca.exists()
        fallo = await cliente.call_tool("validar_documento", {"tipo": "rut", "numero": "210000000019"})
    assert fallo.is_error and fallo.structured_content is None
    assert fallo.content[0].text == "Error executing tool validar_documento"
    assert marca.read_text(encoding="utf-8") == "alcanzado"
