"""Criterios de uso: lo que un profesional tiene que saber antes de usar un número, servido junto al número.

Ver `docs/criterios.md`. Un criterio no es una trampa de la fuente (eso es `uru://trampas`): es cómo se
usa el dato en un trabajo, con su fuente o autor y su fecha de revisión.
"""

from __future__ import annotations

import re
from datetime import date
from pathlib import Path

import anyio
import pytest
from conftest import BcuFalso
from mcp import Client

from mcp_uruguay import criterios
from mcp_uruguay.servidor import servidor


def _herramientas() -> dict:
    async def listar():
        async with Client(servidor) as c:
            return {t.name: t for t in (await c.list_tools()).tools}

    return anyio.run(listar)


def test_cada_criterio_esta_bien_formado():
    ids = [c["id"] for c in criterios.CRITERIOS]
    assert len(ids) == len(set(ids)), "ids repetidos"
    publicadas = _herramientas()
    for c in criterios.CRITERIOS:
        assert re.fullmatch(r"crit-[a-z0-9-]+", c["id"]), c["id"]
        assert c["herramientas"], c["id"]
        for nombre in c["herramientas"]:
            assert nombre in publicadas, f"{c['id']} nombra {nombre}, que no es una herramienta"
        oraciones = [o for o in re.split(r"(?<=[.!?])\s+", c["texto"].strip()) if o]
        assert 1 <= len(oraciones) <= 3, f"{c['id']}: el texto tiene que ser de 1 a 3 oraciones"
        assert c["fuente"].strip(), c["id"]
        date.fromisoformat(c["revisado"])


def test_el_documento_lista_cada_criterio():
    documento = (Path(__file__).resolve().parents[1] / "docs" / "criterios.md").read_text(encoding="utf-8")
    for c in criterios.CRITERIOS:
        assert c["id"] in documento, f"{c['id']} falta en docs/criterios.md"


def test_aplicables_filtra_por_herramienta_y_condicion():
    usd = [c["id"] for c in criterios.aplicables("cotizacion", {"moneda": "USD"}, {})]
    ui = [c["id"] for c in criterios.aplicables("cotizacion", {"moneda": "UI"}, {})]
    assert "crit-cotizacion-fiscal-dgi" in usd
    assert "crit-cotizacion-fiscal-dgi" not in ui
    assert (
        "crit-tipo-de-cambio-lo-decide-el-profesional" in usd and "crit-tipo-de-cambio-lo-decide-el-profesional" in ui
    )
    assert criterios.aplicables("semana", {"fecha": "2026-12-18"}, {}) == []


@pytest.mark.anyio
async def test_la_cotizacion_trae_el_criterio_fiscal_en_la_misma_respuesta(monkeypatch):
    from uydatos import bcu

    monkeypatch.setattr(bcu, "descargar", BcuFalso())
    async with Client(servidor) as c:
        r = await c.call_tool("cotizacion", {"moneda": "USD", "fecha": "2026-08-10"})
    assert not r.is_error
    datos = r.structured_content
    por_id = {c["id"]: c for c in datos["criterios"]}
    fiscal = por_id["crit-cotizacion-fiscal-dgi"]
    assert "Operaciones en moneda extranjera" in fiscal["texto"]
    assert set(fiscal) == {"id", "texto", "fuente", "revisado"}
    # El criterio no se repite en la nota: la nota es de este día, el criterio de cómo se usa el dato.
    assert "Uso fiscal" not in datos["nota"]


@pytest.mark.anyio
async def test_una_herramienta_sin_criterios_no_trae_la_clave(monkeypatch):
    async with Client(servidor) as c:
        r = await c.call_tool("semana", {"fecha": "2026-12-18"})
    assert "criterios" not in r.structured_content


def test_solo_publican_criterios_en_el_esquema_las_herramientas_que_tienen():
    """Cada clave del esquema de salida viaja en cada `tools/list`: no se paga donde no hay criterios."""
    publicadas = _herramientas()
    con_criterios = {n for c in criterios.CRITERIOS for n in c["herramientas"]}
    for nombre, herramienta in publicadas.items():
        propiedades = (herramienta.output_schema or {}).get("properties", {})
        assert ("criterios" in propiedades) == (nombre in con_criterios), nombre


def test_el_criterio_de_habiles_solo_aplica_a_un_rango():
    """Con `anio`, `feriados` devuelve la lista del año: no hay rango ni días hábiles que contar."""
    con_rango = criterios.aplicables("feriados", {"desde": "2026-12-01", "hasta": "2026-12-31"}, {})
    del_anio = criterios.aplicables("feriados", {"anio": 2026}, {})
    assert [c["id"] for c in con_rango] == ["crit-habiles-no-son-plazos-procesales"]
    assert del_anio == []
