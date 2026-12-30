"""La vitrina (docs/vitrina.html) no puede envejecer sola: sus números salen del servidor."""

from __future__ import annotations

import re
from pathlib import Path

import anyio
from mcp import Client

from mcp_uruguay.servidor import _HERRAMIENTAS_PILOTO, servidor

RAIZ = Path(__file__).resolve().parents[1]
VITRINA = RAIZ / "docs" / "vitrina.html"


def _html() -> str:
    return VITRINA.read_text(encoding="utf-8")


def _seccion_herramientas() -> str:
    return _html().split('id="tools"', 1)[1].split("</section>", 1)[0]


def test_la_vitrina_lista_las_mismas_herramientas_que_el_servidor():
    async def registradas() -> set[str]:
        async with Client(servidor) as c:
            return {t.name for t in (await c.list_tools()).tools}

    reales = anyio.run(registradas)
    html = _html()
    en_vitrina = set(re.findall(r"<code>([a-z_]+)</code>", _seccion_herramientas()))
    assert en_vitrina == reales
    total = len(reales)
    assert f"<b>{total}</b>herramientas en total" in html
    assert f"Las {total} herramientas de mcp-uruguay" in html
    assert f"en vez de {total}" in html
    assert f"Para las {total}, instalalo" in html


def test_la_vitrina_marca_exactamente_las_herramientas_de_la_url_publica():
    sec = _seccion_herramientas()
    marcadas: set[str] = set()
    for li in re.findall(r'<li[^>]*data-url="1"[^>]*>(.*?)</li>', sec, flags=re.S):
        marcadas.update(re.findall(r"<code>([a-z_]+)</code>", li))
    publicas = set(_HERRAMIENTAS_PILOTO)
    total = len(set(re.findall(r"<code>([a-z_]+)</code>", sec)))
    html = _html()
    assert marcadas == publicas
    assert f"Solo las de la URL pública ({len(publicas)})" in html
    assert f"Sin instalar · {len(publicas)} herramientas" in html
    assert f"La URL pública trae {len(publicas)}; las otras {total - len(publicas)}" in html
    assert f"La instancia pública trae {len(publicas)} herramientas" in html


def test_los_ejemplos_copian_su_pregunta_y_cubren_los_oficios():
    html = _html()
    tarjetas = re.findall(
        r'<button type="button" class="card chat" data-job="([a-z]+)" '
        r'data-copy="([^"]+)">\s*<div class="q">([^<]+)</div>',
        html,
    )
    assert tarjetas, "no hay tarjetas de ejemplo"
    for oficio, copia, pregunta in tarjetas:
        assert copia == pregunta, oficio
    oficios = {o for o, _, _ in tarjetas}
    chips = set(re.findall(r'class="chip" data-job="([a-z]+)"', html)) - {"todos"}
    assert chips <= oficios


def test_los_lectores_de_la_vitrina_son_los_de_uydatos_instalado():
    """La descripción contaba 46 lectores cuando uydatos traía otra cantidad (#89). La cifra sale de la
    versión instalada; el botón lleva a `main`, que puede tener más, y por eso no lleva número."""
    from uydatos import fuentes

    html = _html()
    cifras = {int(n) for n in re.findall(r"(\d+) lectores", html)}
    assert cifras == {len(fuentes.FUENTES)}
    assert "Ver los lectores en GitHub" in html


def _esquemas_publicos() -> dict[str, set[str]]:
    async def lista() -> dict[str, set[str]]:
        async with Client(servidor) as c:
            tools = (await c.list_tools()).tools
        out: dict[str, set[str]] = {}
        for t in tools:
            schema = t.input_schema
            if hasattr(schema, "model_dump"):
                schema = schema.model_dump(by_alias=True)
            out[t.name] = set(schema.get("properties", {}))
        return out

    return anyio.run(lista)


def test_las_recetas_del_playground_son_herramientas_del_piloto():
    html = _html()
    tools = set(re.findall(r'data-tool="([a-z_]+)"', html))
    assert tools, "el playground no declara recetas"
    assert tools <= set(_HERRAMIENTAS_PILOTO), tools - set(_HERRAMIENTAS_PILOTO)


def test_las_recetas_declaran_argumentos_validos():
    esquemas = _esquemas_publicos()
    html = _html()
    tags = re.findall(r'<div[^>]*data-tool="[a-z_]+"[^>]*>', html)
    assert tags, "no hay recetas"
    for tag in tags:
        tool = re.search(r'data-tool="([a-z_]+)"', tag).group(1)
        args = set(re.findall(r"data-arg-([a-z_]+)=", tag))
        props = esquemas[tool]
        assert args <= props, f"{tool}: argumentos {args - props} no están en su esquema"


def test_existe_la_seccion_probar_con_recetas_y_boton_ejecutar():
    html = _html()
    assert 'id="probar"' in html
    sec = html.split('id="probar"', 1)[1].split("</section>", 1)[0]
    n_recetas = len(re.findall(r'data-tool="[a-z_]+"', sec))
    assert n_recetas >= 5, f"solo {n_recetas} recetas"
    assert sec.count("Ejecutar") >= 5
