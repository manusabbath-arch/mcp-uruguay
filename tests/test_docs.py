"""La lista de herramientas y su documento no se pueden separar."""

from __future__ import annotations

import os

import anyio

from mcp_uruguay import documentar


def test_el_documento_dice_lo_mismo_que_el_servidor():
    """Si falla, el documento quedo viejo: correr `python -m mcp_uruguay.documentar`."""
    if not documentar.RUTA.exists():
        raise AssertionError(f"falta {documentar.RUTA}: correr `python -m mcp_uruguay.documentar`")
    en_disco = documentar.RUTA.read_text(encoding="utf-8")
    assert en_disco == anyio.run(documentar.markdown), "correr `python -m mcp_uruguay.documentar`"


def test_regenerar_el_documento_no_toca_el_archivo(tmp_path):
    """Dos corridas seguidas dejan bytes y mtime iguales: un generador determinista no ensucia el árbol.

    Reescribir los mismos bytes mueve el mtime aunque el contenido sea idéntico, y con él la fecha
    que ve quien mira el archivo.
    """
    ruta = tmp_path / "herramientas.md"
    documentar.escribir(ruta)
    viejo = 1_600_000_000_000_000_000
    os.utime(ruta, ns=(viejo, viejo))
    documentar.escribir(ruta)
    assert ruta.stat().st_mtime_ns == viejo
    assert ruta.read_text(encoding="utf-8") == anyio.run(documentar.markdown)
    assert sorted(p.name for p in tmp_path.iterdir()) == ["herramientas.md"]  # sin temporales


def test_un_cambio_en_lo_generado_si_reemplaza_el_documento(tmp_path):
    """El otro lado de la regla: si el contenido cambió, el archivo se reemplaza."""
    ruta = tmp_path / "herramientas.md"
    ruta.write_text("viejo\n", encoding="utf-8")
    documentar.escribir(ruta)
    assert ruta.read_text(encoding="utf-8") == anyio.run(documentar.markdown)
    assert sorted(p.name for p in tmp_path.iterdir()) == ["herramientas.md"]


def test_la_tabla_del_readme_lista_las_mismas_herramientas():
    """La tabla del README es lo que se ve en GitHub y en PyPI: no puede listar herramientas que ya no
    existen ni faltarle las nuevas (pasó en la 0.3.0)."""
    import re
    from pathlib import Path

    from mcp import Client

    from mcp_uruguay.servidor import servidor

    readme = (Path(__file__).resolve().parents[1] / "README.md").read_text(encoding="utf-8")
    # Solo la seccion de herramientas: los prompts y los recursos tienen sus propias tablas.
    seccion = readme.split("## Herramientas", 1)[1].split("\n## ", 1)[0]
    en_tabla = set(re.findall(r"^\| `([a-z_]+)` \|", seccion, flags=re.M))

    async def registradas():
        async with Client(servidor) as c:
            return {t.name for t in (await c.list_tools()).tools}

    assert en_tabla == anyio.run(registradas)


def test_la_politica_de_estabilidad_esta_escrita_y_enlazada():
    """Un área de informática la pide antes de instalar: si el documento desaparece o el README deja
    de mandar a él, el compromiso deja de existir sin que nadie lo note."""
    from pathlib import Path

    raiz = Path(__file__).resolve().parents[1]
    doc = (raiz / "docs" / "estabilidad.md").read_text(encoding="utf-8")
    for regla in ("versionado semántico", "versión de margen", "additionalProperties", "No se promete"):
        assert regla in doc, regla
    assert "docs/estabilidad.md" in (raiz / "README.md").read_text(encoding="utf-8")


def test_el_rango_de_uydatos_de_la_politica_es_el_de_pyproject():
    """La política promete qué lector se probó. Decía `>=0.21.1,<0.22` con pyproject pidiendo 0.22.12:
    un documento que vende trazabilidad no puede equivocarse en su propia dependencia."""
    import re
    from pathlib import Path

    raiz = Path(__file__).resolve().parents[1]
    en_pyproject = re.search(r'"uydatos[^"]*?"', (raiz / "pyproject.toml").read_text(encoding="utf-8"))
    assert en_pyproject, "pyproject.toml no declara la dependencia de uydatos"
    requisito = en_pyproject.group(0).strip('"')
    doc = (raiz / "docs" / "estabilidad.md").read_text(encoding="utf-8")
    assert requisito in doc, f"docs/estabilidad.md no dice {requisito}"
