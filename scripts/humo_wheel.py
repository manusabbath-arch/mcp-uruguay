"""Prueba de humo del wheel construido, antes de publicarlo: el ejecutable instalado, por stdio y sin red.

    uv build --wheel
    uv run --isolated --no-project --with dist/*.whl python scripts/humo_wheel.py

`humo.py` prueba lo ya publicado contra las fuentes reales; esto prueba que el paquete arranca y
responde antes de que llegue a PyPI. Solo llama herramientas que no salen a la red.
"""

from __future__ import annotations

import os
import shutil

import anyio
from mcp import Client
from mcp.client.stdio import StdioServerParameters

from mcp_uruguay import contrato, superficie

#: Segundos para arrancar y responder todo: sin esto un servidor colgado retiene el job de publicación.
PLAZO = 120

LLAMADAS = [
    ("validar_documento", {"numero": "1.234.567-2", "tipo": "ci"}),
    ("semana", {"fecha": "2026-10-11"}),
    ("feriados", {"anio": 2027, "detalle": "minimo"}),
]


async def probar() -> None:
    ejecutable = shutil.which("mcp-uruguay")
    if ejecutable is None:
        raise SystemExit("el paquete instalado no trae el ejecutable mcp-uruguay")
    with anyio.fail_after(PLAZO):
        async with Client(StdioServerParameters(command=ejecutable)) as cliente:
            por_defecto = {t.name for t in (await cliente.list_tools()).tools}
            esperado = set(superficie.NUCLEO) | {"buscar_herramientas", "usar_herramienta"}
            if por_defecto != esperado:
                raise SystemExit(f"el núcleo por defecto no da lo esperado: {por_defecto ^ esperado}")
            print(f"{len(por_defecto)} herramientas por defecto (núcleo)")
        completa = {**os.environ, "MCP_URUGUAY_SUPERFICIE": "completa"}
        async with Client(StdioServerParameters(command=ejecutable, env=completa)) as cliente:
            publicadas = {t.name for t in (await cliente.list_tools()).tools}
            if publicadas != set(contrato.ESPECIFICACIONES):
                raise SystemExit(f"herramientas distintas del contrato: {publicadas ^ set(contrato.ESPECIFICACIONES)}")
            for nombre, argumentos in LLAMADAS:
                respuesta = await cliente.call_tool(nombre, argumentos)
                if respuesta.is_error:
                    raise SystemExit(f"ERROR {nombre}: {respuesta.content}")
                print(f"OK {nombre}")
        print(f"{len(publicadas)} herramientas publicadas por stdio con MCP_URUGUAY_SUPERFICIE=completa")


if __name__ == "__main__":
    anyio.run(probar)
