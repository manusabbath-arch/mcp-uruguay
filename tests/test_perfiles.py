"""`que_puedo_consultar`: el punto de entrada de quien no sabe qué preguntar.

Cada perfil nombra herramientas que existen, y cada pregunta modelo nombra herramientas del perfil. Un
nombre que deja de existir rompe el test, no la guía de quien la usa.
"""

from __future__ import annotations

import anyio
import pytest
from mcp import Client

from mcp_uruguay import perfiles
from mcp_uruguay.servidor import _ENTRADAS, _HERRAMIENTAS_PILOTO, servidor, servidor_piloto

PERFILES = ("escribano", "contador", "periodista", "investigador")


def test_los_cuatro_perfiles_del_plan():
    assert tuple(perfiles.PERFILES) == PERFILES


@pytest.mark.parametrize("perfil", PERFILES)
def test_cada_perfil_nombra_herramientas_que_existen_y_tres_preguntas(perfil):
    datos = perfiles.PERFILES[perfil]
    nombres = [h for h, _ in datos["herramientas"]]
    assert nombres and len(nombres) == len(set(nombres))
    assert set(nombres) <= set(_ENTRADAS), set(nombres) - set(_ENTRADAS)
    assert len(datos["preguntas"]) == 3
    for pregunta, usadas in datos["preguntas"]:
        assert pregunta.strip() and usadas
        assert set(usadas) <= set(nombres), (pregunta, set(usadas) - set(nombres))


@pytest.mark.parametrize("perfil", PERFILES)
def test_marca_lo_que_atiende_la_url_publica(perfil):
    r = perfiles.consultar(perfil, _HERRAMIENTAS_PILOTO)
    assert r["perfil"] == perfil
    for h in r["herramientas"]:
        assert h["en_remoto"] == (h["nombre"] in _HERRAMIENTAS_PILOTO)
        assert h["para_que"].strip()
    assert len(r["preguntas"]) == 3
    for p in r["preguntas"]:
        assert p["en_remoto"] == all(n in _HERRAMIENTAS_PILOTO for n in p["herramientas"])
    # Quien entra por la URL pública tiene al menos una pregunta que puede hacer ahí mismo.
    assert any(p["en_remoto"] for p in r["preguntas"])


def test_un_perfil_desconocido_se_rechaza_con_los_validos():
    with pytest.raises(ValueError, match="escribano, contador, periodista, investigador"):
        perfiles.consultar("abogado", _HERRAMIENTAS_PILOTO)


@pytest.mark.parametrize("srv", [servidor, servidor_piloto], ids=["stdio", "remoto"])
def test_se_publica_en_los_dos_servidores_con_procedencia(srv):
    async def llamar():
        async with Client(srv) as c:
            return await c.call_tool("que_puedo_consultar", {"perfil": "contador"})

    r = anyio.run(llamar)
    datos = r.structured_content
    assert datos["perfil"] == "contador"
    assert datos["procedencia"][0]["fuente"].startswith("mcp-uruguay")
    assert {p["en_remoto"] for p in datos["preguntas"]} <= {True, False}


def test_un_perfil_desconocido_por_el_cliente_vuelve_como_error_con_los_validos():
    async def llamar():
        async with Client(servidor) as c:
            return await c.call_tool("que_puedo_consultar", {"perfil": "abogado"})

    r = anyio.run(llamar)
    assert r.is_error
    assert "escribano" in r.content[0].text
