"""El endpoint público corre servidor_piloto: también tiene que exponer recursos y prompts."""

from __future__ import annotations

import pytest
from mcp import Client

from mcp_uruguay import guias
from mcp_uruguay.servidor import servidor_piloto

pytestmark = pytest.mark.anyio


async def test_el_piloto_expone_recursos_y_prompts():
    async with Client(servidor_piloto) as c:
        recursos = {str(r.uri) for r in (await c.list_resources()).resources}
        prompts = {p.name for p in (await c.list_prompts()).prompts}
        plantillas = {str(t.uri_template) for t in (await c.list_resource_templates()).resource_templates}
    assert recursos == set(guias.RECURSOS)
    assert prompts == set(guias.PROMPTS) - {"escribania"}
    assert "uru://feriados/{anio}" in plantillas
