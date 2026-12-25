"""Extremo a extremo: un cliente MCP contra el servidor en otro proceso, por stdio.

Las fuentes son falsas (`servidor_sin_red.py`); el registro, el sobre de cada herramienta, la
procedencia, la validación de salida y el transporte son los de producción.
"""

from __future__ import annotations

import os
import sys
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

import anyio
import pytest
from mcp import Client
from mcp.client.stdio import StdioServerParameters
from test_contrato_procedencia import MUESTRAS

pytestmark = pytest.mark.anyio

SERVIDOR = str(Path(__file__).with_name("servidor_sin_red.py"))
PLAZO = 60


@asynccontextmanager
async def _cliente(cache_temporal: Path) -> AsyncIterator[Client]:
    env = {"MCP_URUGUAY_CACHE": str(cache_temporal)}
    if "PYTHONPATH" in os.environ:
        env["PYTHONPATH"] = os.environ["PYTHONPATH"]
    with anyio.fail_after(PLAZO):  # un servidor colgado falla el caso en vez de colgar la corrida
        async with Client(StdioServerParameters(command=sys.executable, args=[SERVIDOR], env=env)) as cliente:
            yield cliente


async def test_el_servidor_publica_todas_las_herramientas(cache_temporal):
    async with _cliente(cache_temporal) as cliente:
        herramientas = (await cliente.list_tools()).tools
    assert {t.name for t in herramientas} == set(MUESTRAS)


@pytest.mark.parametrize("detalle", ["completo", "minimo"])
@pytest.mark.parametrize(
    "herramienta,argumentos",
    [
        ("semana", {"fecha": "2026-10-11"}),
        ("cotizacion", {"moneda": "USD", "fecha": "2026-03-10"}),
        ("cotizacion_mensual", {"moneda": "USD", "desde": "2025-01", "hasta": "2025-02"}),
        ("cotizacion_mensual", {"moneda": "USD", "desde": "2025-01", "hasta": "2025-12"}),
    ],
)
async def test_una_llamada_responde_por_stdio(cache_temporal, herramienta, argumentos, detalle):
    async with _cliente(cache_temporal) as cliente:
        respuesta = await cliente.call_tool(herramienta, {**argumentos, "detalle": detalle})

    assert not respuesta.is_error, respuesta.content[0].text
    assert respuesta.structured_content["procedencia"]
    assert respuesta.structured_content["cita"]
