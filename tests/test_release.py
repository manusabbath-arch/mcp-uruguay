"""La puerta de la release: lo que impide publicar desde una línea vieja o sin notas.

La 0.31.0 se publicó con cuatro sesiones de trabajo afuera y con «56 herramientas» en la portada cuando el
paquete tenía 61. El script existe para que eso no dependa de acordarse; estos tests, para que el script no
se afloje solo.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]

_especificacion = importlib.util.spec_from_file_location("release", RAIZ / "scripts" / "release.py")
release = importlib.util.module_from_spec(_especificacion)
_especificacion.loader.exec_module(release)

CHANGELOG = """# Cambios

## 0.32.0 - 2026-12-17

- Lo que cambió en esta versión.

## 0.31.0 - 2026-12-14

- Lo de la anterior.
"""


def test_la_version_sale_del_pyproject():
    assert release.version_del_paquete().count(".") >= 1


def test_una_seccion_con_vinetas_alcanza():
    cuerpo = release.seccion_del_changelog(CHANGELOG, "0.32.0")
    assert release.tiene_contenido(cuerpo)
    assert "Lo que cambió en esta versión" in cuerpo


def test_una_seccion_sin_vinetas_no_es_una_release():
    texto = "# Cambios\n\n## 0.32.0 - 2026-12-17\n\n## 0.31.0 - 2026-12-14\n\n- algo\n"
    cuerpo = release.seccion_del_changelog(texto, "0.32.0")
    assert cuerpo is not None and not release.tiene_contenido(cuerpo)
    assert release.problemas_del_changelog(texto, "0.32.0", [])


def test_sin_seccion_se_avisa_que_es_lo_que_hay_que_hacer():
    problemas = release.problemas_del_changelog(CHANGELOG, "0.33.0", [])
    assert any("Sin publicar" in p and "0.33.0" in p for p in problemas)


def test_si_hay_una_version_mas_nueva_arriba_se_avisa():
    """El caso real: quedó «Sin publicar» con trabajo dentro y la versión nueva abajo."""
    texto = "# Cambios\n\n## Sin publicar\n\n- algo nuevo.\n\n## 0.32.0 - 2026-12-17\n\n- lo de la versión.\n"
    problemas = release.problemas_del_changelog(texto, "0.32.0", [])
    assert any("no es la primera sección" in p for p in problemas)


def test_una_version_ya_etiquetada_no_se_vuelve_a_publicar():
    problemas = release.problemas_del_changelog(CHANGELOG, "0.31.0", ["v0.30.0", "v0.31.0"])
    assert any("v0.31.0 ya existe" in p for p in problemas)


def test_con_todo_en_orden_no_hay_objectones():
    assert release.problemas_del_changelog(CHANGELOG, "0.32.0", ["v0.30.0", "v0.31.0"]) == []


def test_el_script_corre_sobre_el_repo_y_no_se_rompe():
    """Sin red y sin tocar nada: informa y sale con 0 o 1, nunca con una traza."""
    assert release.main(["comprobar"]) in (0, 1)


def test_un_argumento_que_no_existe_se_rechaza():
    assert release.main(["empujar"]) == 2


def test_publicar_exige_que_el_commit_este_en_el_remoto():
    """El espejo del error de la 0.31.0: ahí se publicó sin trabajo ajeno; acá no se publica sin el propio."""
    assert release.problema_de_publicacion("abc", "abc", 0, 0) == []
    problemas = release.problema_de_publicacion("abc", "def", 7, 0)
    assert problemas and "7 commits sin empujar" in problemas[0]
    assert "no está publicado" in problemas[0]
