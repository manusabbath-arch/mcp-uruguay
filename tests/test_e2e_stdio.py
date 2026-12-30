"""Extremo a extremo: un cliente MCP contra el servidor en otro proceso, por stdio.

Las fuentes son falsas (`servidor_sin_red.py`); el registro, el sobre de cada herramienta, la
procedencia, la validación de salida y el transporte son los de producción.
"""

from __future__ import annotations

import os
import socket
import sys
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

import anyio
import pytest
from mcp import Client
from mcp.client.stdio import StdioServerParameters
from servidor_sin_red import cortar_red
from test_contrato_procedencia import MUESTRAS

from mcp_uruguay import superficie as sup

pytestmark = pytest.mark.anyio

SERVIDOR = str(Path(__file__).with_name("servidor_sin_red.py"))
PLAZO = 60


@asynccontextmanager
async def _cliente(cache_temporal: Path, superficie: str | None = "completa") -> AsyncIterator[Client]:
    env = {"MCP_URUGUAY_CACHE": str(cache_temporal)}
    if superficie is not None:
        env["MCP_URUGUAY_SUPERFICIE"] = superficie
    if "PYTHONPATH" in os.environ:
        env["PYTHONPATH"] = os.environ["PYTHONPATH"]
    with anyio.fail_after(PLAZO):  # un servidor colgado falla el caso en vez de colgar la corrida
        async with Client(StdioServerParameters(command=sys.executable, args=[SERVIDOR], env=env)) as cliente:
            yield cliente


def test_el_corte_de_red_deja_pasar_el_loopback(monkeypatch):
    """En Windows asyncio arma su canal interno conectándose a 127.0.0.1: cortarlo mata el servidor al arrancar."""
    # Se «reemplaza» cada atributo por sí mismo para que monkeypatch lo restaure: sin esto, el resto de la
    # corrida quedaría con la red cortada.
    monkeypatch.setattr(socket.socket, "connect", socket.socket.connect)
    monkeypatch.setattr(socket, "create_connection", socket.create_connection)
    cortar_red()

    with socket.socket() as escucha, socket.socket() as cliente:
        escucha.bind(("127.0.0.1", 0))
        escucha.listen()
        cliente.connect(escucha.getsockname())
        socket.create_connection(escucha.getsockname(), timeout=5).close()
    with pytest.raises(OSError, match="sin red"):
        socket.create_connection(("192.0.2.1", 80), timeout=5)
    with socket.socket() as afuera, pytest.raises(OSError, match="sin red"):
        afuera.connect(("192.0.2.1", 80))


async def test_el_servidor_publica_todas_las_herramientas(cache_temporal):
    async with _cliente(cache_temporal) as cliente:
        herramientas = (await cliente.list_tools()).tools
    assert {t.name for t in herramientas} == set(MUESTRAS)


async def test_sin_configurar_nada_por_stdio_publica_el_nucleo(cache_temporal):
    """El valor por defecto se ve en el proceso real: 12 herramientas del núcleo y las dos de búsqueda."""
    async with _cliente(cache_temporal, superficie=None) as cliente:
        nombres = {t.name for t in (await cliente.list_tools()).tools}
    assert nombres == set(sup.NUCLEO) | {"buscar_herramientas", "usar_herramienta"}
    assert len(nombres) == 14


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

    assert not respuesta.is_error, respuesta.content
    assert respuesta.structured_content["procedencia"]
    assert respuesta.structured_content["cita"]
