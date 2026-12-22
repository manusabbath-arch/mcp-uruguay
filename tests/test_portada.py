"""Los números de la portada que no eran tabla: herramientas, caracteres, prompts y recursos.

La tabla de herramientas ya está cubierta (`test_docs`). Esto cubre los conteos escritos en prosa, que en
la 0.31.0 decían «56 herramientas» cuando el paquete tenía 61 y «15 prompts» cuando había 16: ningún test
los miraba, así que la portada publicada en PyPI mintió sin que nada se pusiera rojo.

La forma es la misma que usa `test_skills`: se arma la frase esperada con lo medido y se la busca tal cual.
Si alguien reescribe la frase, el test falla y hay que venir a ver cuál es el número de verdad.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import anyio
import pytest
from mcp import Client

from mcp_uruguay import guias
from mcp_uruguay import servidor as srv
from mcp_uruguay.servidor import servidor

RAIZ = Path(__file__).resolve().parents[1]


def _texto(nombre: str) -> str:
    return (RAIZ / nombre).read_text(encoding="utf-8")


async def _conteos() -> dict:
    async with Client(servidor) as c:
        tools = (await c.list_tools()).tools
    completa = sum(len(json.dumps(t.model_dump(exclude_none=True), ensure_ascii=False)) for t in tools)
    async with Client(srv.construir_servidor("nucleo")) as c:
        nucleo_tools = (await c.list_tools()).tools
    nucleo = sum(len(json.dumps(t.model_dump(exclude_none=True), ensure_ascii=False)) for t in nucleo_tools)
    return {
        "herramientas": len(tools),
        "caracteres": completa,
        "nucleo": len(nucleo_tools),
        "nucleo_caracteres": nucleo,
        "prompts": len(guias.PROMPTS),
        "recursos": len(guias.RECURSOS),
    }


def _miles(n: int) -> str:
    """Como se escribe en la prosa: 154.290 → «154.000» (redondeo a mil, con punto de miles)."""
    return f"{round(n, -3):,.0f}".replace(",", ".")


@pytest.fixture(scope="module")
def conteos():
    return anyio.run(_conteos)


def test_el_readme_dice_las_herramientas_y_los_caracteres_que_hay(conteos):
    es = _texto("README.md")
    n, miles = conteos["herramientas"], _miles(conteos["caracteres"])
    assert f"**Con las {n} herramientas**" in es, f"README.md: el conteo no es {n}"
    assert f"las {n} pesan unos {miles} caracteres" in es, f"README.md: no dice {miles}"


def test_el_readme_en_ingles_dice_las_herramientas_que_hay(conteos):
    en = _texto("README.en.md")
    n = conteos["herramientas"]
    assert f"**With all {n} tools**" in en, f"README.en.md: el conteo no es {n}"


def test_superficie_dice_lo_mismo_que_mide_el_servidor(conteos):
    doc = _texto("docs/superficie.md")
    n, miles = conteos["herramientas"], _miles(conteos["caracteres"])
    assert f"las {n} pesan unos {miles} caracteres" in doc
    assert f"Las {n} herramientas" in doc
    nucleo, caracteres = conteos["nucleo"], conteos["nucleo_caracteres"]
    # El esquema pesa distinto según la versión de Python: 32 caracteres entre 3.10 y 3.13. La prosa cita
    # el peor caso y el test tolera esa diferencia, si no falla solo en el CI (pasó en la 0.32.0).
    declarado = re.search(rf"{nucleo} herramientas y ([\d.]+) caracteres", doc)
    assert declarado, f"superficie.md no dice cuántos caracteres pesa el núcleo de {nucleo}"
    escrito = int(declarado.group(1).replace(".", ""))
    assert abs(escrito - caracteres) <= 40, f"superficie.md dice {escrito} y el servidor mide {caracteres}"
    pct = 100 - round(100 * caracteres / conteos["caracteres"])
    assert f"(−{pct} %)" in doc, f"superficie.md: el porcentaje no es −{pct} %"


def test_los_flujos_dicen_los_prompts_y_los_recursos_que_hay(conteos):
    prompts, recursos = conteos["prompts"], conteos["recursos"]
    esperado = f"los {prompts} prompts y los {recursos} recursos"
    assert esperado in _texto("docs/flujos.md")
    assert esperado in _texto("README.md")
    assert f"the {prompts} prompts and the {recursos} resources" in _texto("README.en.md")


def test_los_conteos_se_pueden_leer_del_nombre_de_la_seccion_de_flujos(conteos):
    """La sección de `docs/flujos.md` se llama con los números: si crecen, el título lo sigue."""
    titulo = _texto("docs/flujos.md").splitlines()[0]
    assert re.search(rf"los {conteos['prompts']} prompts", titulo)
