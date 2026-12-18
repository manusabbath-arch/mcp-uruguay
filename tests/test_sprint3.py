"""Sprint 3: CKAN a nivel de archivo, vista previa, recursos nuevos y unidades inferidas."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest
from mcp import Client
from uydatos import catalogo

from mcp_uruguay import guias
from mcp_uruguay import herramientas as h
from mcp_uruguay.servidor import servidor

FIXTURES = Path(__file__).parent / "fixtures"

pytestmark = pytest.mark.anyio


async def test_buscar_recursos_filtra_formato_y_saca_el_anio(monkeypatch):
    def falso(accion, **parametros):
        assert accion == "resource_search" and parametros["q"] == "turbidez"
        return {
            "count": 2,
            "results": [
                {
                    "id": "r1",
                    "package_id": "calidad-de-agua",
                    "name": "Turbidez 2024",
                    "format": "CSV",
                    "url": "https://datos.example/turbidez.csv",
                    "last_modified": "2025-03-04T10:00:00",
                },
                {
                    "id": "r2",
                    "package_id": "calidad-de-agua",
                    "name": "Turbidez 2024",
                    "format": "XLSX",
                    "url": "https://datos.example/2024/turbidez.xlsx",
                },
            ],
        }

    monkeypatch.setattr(catalogo, "accion", falso)
    r = h.buscar_recursos("turbidez", formato="csv")
    assert r["total"] == 2 and len(r["recursos"]) == 1
    (recurso,) = r["recursos"]
    assert recurso["recurso"] == "r1" and recurso["dataset"] == "calidad-de-agua"
    assert recurso["anio"] == "2025" and recurso["formato"] == "CSV"
    assert "filtro de formato" in r["nota"]


async def test_vista_previa_usa_el_recurso_del_datastore(monkeypatch):
    def falso(accion, **parametros):
        if accion == "package_show":
            assert parametros["id"] == "calidad-de-agua"
            return {
                "resources": [
                    {"id": "sin", "name": "zip", "format": "ZIP", "url": "https://x/a.zip", "datastore_active": False},
                    {
                        "id": "con",
                        "name": "turbidez.csv",
                        "format": "CSV",
                        "url": "https://x/turbidez.csv",
                        "datastore_active": True,
                    },
                ]
            }
        raise AssertionError(accion)

    def falso_search(recurso, limite=100, desde=0, filtros=None):
        assert recurso == "con" and limite == 2
        return {"total": 3, "campos": ["fecha", "valor"], "filas": [{"fecha": "2026-01", "valor": "0.4"}]}

    monkeypatch.setattr(catalogo, "accion", falso)
    monkeypatch.setattr(catalogo, "datastore_search", falso_search)
    r = h.vista_previa("calidad-de-agua", filas=2)
    assert r["recurso"]["id"] == "con" and r["campos"] == ["fecha", "valor"]
    assert r["filas"] == [{"fecha": "2026-01", "valor": "0.4"}] and r["total"] == 3


async def test_vista_previa_sin_datastore_explica_qué_hacer(monkeypatch):
    monkeypatch.setattr(
        catalogo,
        "accion",
        lambda accion, **p: {"resources": [{"id": "a", "name": "x", "format": "ZIP", "url": "u"}]},
    )
    with pytest.raises(ValueError, match="recursos_catalogo"):
        h.vista_previa("sin-datastore")


async def test_el_recurso_de_normas_cita_el_decreto_sin_veredicto():
    async with Client(servidor) as c:
        r = await c.read_resource("uru://normas")
    texto = r.contents[0].text
    assert "Decreto 375/011" in texto and "3,0 NTU" in texto and "no dictamina" in texto
    assert "impo.com.uy/bases/decretos/375-2011" in texto
    assert "verificar en el anexo" not in texto
    assert "6,5 a 8,5" not in texto and "2,5 mg/l" not in texto


async def test_recetas_y_docs_en_se_publican():
    async with Client(servidor) as c:
        recetas = (await c.read_resource("uru://recetas")).contents[0].text
        docs = (await c.read_resource("uru://docs/en")).contents[0].text
        recursos = {str(r.uri) for r in (await c.list_resources()).resources}
        plantillas = {str(t.uri_template) for t in (await c.list_resource_templates()).resource_templates}
    assert "nivel_rio_comparado" in recetas and "calidad_agua" in recetas
    assert "Compact mode" in docs and "uru://normas" in docs
    assert "uru://estaciones/salto-grande" in recursos
    assert "uru://feriados/{anio}" in plantillas


async def test_la_plantilla_de_feriados_responde_por_anio():
    async with Client(servidor) as c:
        r = await c.read_resource("uru://feriados/2026")
    texto = r.contents[0].text
    assert "Feriados de 2026" in texto and "2026-01-01" in texto


async def test_estaciones_cercanas_declara_unidades_inferidas(cache_temporal):
    cache_temporal.mkdir(parents=True, exist_ok=True)
    shutil.copy(FIXTURES / "salto_grande_estaciones_recorte.xml", cache_temporal / "salto_grande.xml")
    r = h.estaciones_cercanas(-31.39, -57.96, 1)
    assert r["unidades"] == {"P": "mm", "H": "m", "Q": "m³/s"}
    assert "infiere" in r["nota"]


def test_el_glosario_aclara_el_cero_de_las_escalas():
    texto = guias.RECURSOS["uru://glosario"][0]()
    assert "no comparten cero" in texto and "no se restan alturas" in texto
