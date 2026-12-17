"""La puerta de una release: no publica nada, se niega a autorizar desde una línea vieja.

Motivo: la 0.31.0 salió publicada desde una línea que no tenía cuatro sesiones de trabajo, y su portada
decía «56 herramientas» cuando el paquete tenía 61. Ni un test ni un script miraban esas dos cosas.

Uso, desde el árbol de integración:

    uv run --no-project python scripts/release.py comprobar

Devuelve 0 si no hay nada que objetar y 1 con la lista de lo que falta. No hace `push`, `tag` ni publica:
eso lo decide una persona. Lo que sí hace es no dejar pasar una release que dejaría trabajo afuera.
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path
from typing import Iterable

RAIZ = Path(__file__).resolve().parents[1]


def version_del_paquete(raiz: Path = RAIZ) -> str:
    """La versión de `pyproject.toml`, leída sin `tomllib` (el paquete soporta Python 3.10)."""
    texto = (raiz / "pyproject.toml").read_text(encoding="utf-8")
    encontrada = re.search(r'^version = "([^"]+)"', texto, re.MULTILINE)
    if not encontrada:
        raise SystemExit("pyproject.toml: no encontré la línea «version = …»")
    return encontrada.group(1)


def seccion_del_changelog(texto: str, version: str) -> str | None:
    """El cuerpo de la sección de esa versión, sin el encabezado; None si no hay sección."""
    encabezado = re.search(rf"^## {re.escape(version)}(\s|$).*$", texto, re.MULTILINE)
    if not encabezado:
        return None
    resto = texto[encabezado.end() :]
    siguiente = re.search(r"^## ", resto, re.MULTILINE)
    return resto[: siguiente.start()] if siguiente else resto


def secciones(texto: str) -> list[str]:
    """Los títulos `## …` en el orden en que aparecen."""
    return re.findall(r"^## (.+)$", texto, re.MULTILINE)


def tiene_contenido(cuerpo: str | None) -> bool:
    """Una sección cuenta si tiene al menos una viñeta: un título sin nada abajo no es una release."""
    return bool(cuerpo) and any(linea.lstrip().startswith("- ") for linea in cuerpo.splitlines())


def problemas_del_changelog(texto: str, version: str, etiquetas: Iterable[str]) -> list[str]:
    """Lo que impide publicar `version`, mirando solo el CHANGELOG y las etiquetas."""
    problemas = []
    cuerpo = seccion_del_changelog(texto, version)
    if cuerpo is None:
        problemas.append(
            f"el CHANGELOG no tiene una sección «## {version}»: cambiá el título de «Sin publicar» por la versión"
        )
    elif not tiene_contenido(cuerpo):
        problemas.append(f"la sección «## {version}» del CHANGELOG está vacía")
    else:
        primera = secciones(texto)[0].split()[0]
        if primera != version:
            problemas.append(
                f"«## {version}» no es la primera sección del CHANGELOG: arriba hay «## {primera}», y lo que "
                "está ahí quedaría sin nota de release"
            )
    if f"v{version}" in set(etiquetas):
        problemas.append(f"la etiqueta v{version} ya existe: esa versión ya salió, subí el número")
    return problemas


def problema_de_publicacion(head: str, origen: str, adelante: int, atras: int) -> list[str]:
    """Publicar exige que el commit ya esté en el remoto: si no, la etiqueta apunta a algo que nadie tiene."""
    if not head or not origen or head == origen:
        return []
    return [
        f"el HEAD no es origin/main ({adelante} commits sin empujar, {atras} sin traer): publicá desde lo que "
        "está en el remoto, si no la etiqueta apunta a un commit que no está publicado"
    ]


def problemas_de_publicacion() -> list[str]:
    problemas = problemas_del_repo()
    head = _git("rev-parse", "HEAD")[1]
    origen = _git("rev-parse", "origin/main")[1]
    adelante = int(_git("rev-list", "--count", "origin/main..HEAD")[1] or 0)
    atras = int(_git("rev-list", "--count", "HEAD..origin/main")[1] or 0)
    problemas.extend(problema_de_publicacion(head, origen, adelante, atras))
    return problemas


def _git(*argumentos: str) -> tuple[int, str]:
    proceso = subprocess.run(["git", *argumentos], cwd=RAIZ, capture_output=True, text=True)
    return proceso.returncode, (proceso.stdout or proceso.stderr).strip()


def problemas_del_repo() -> list[str]:
    """Las condiciones de proceso: árbol limpio, línea al día y CHANGELOG con la versión nueva."""
    problemas = []
    if _git("status", "--porcelain")[1]:
        problemas.append("el árbol tiene cambios sin commitear: la release sale de un commit, no de un árbol sucio")
    if _git("rev-parse", "--verify", "origin/main")[0] != 0:
        problemas.append("no hay origin/main: configurá el remoto, si no no se sabe qué línea se publica")
    elif _git("merge-base", "--is-ancestor", "origin/main", "HEAD")[0] != 0:
        problemas.append(
            "origin/main tiene commits que este HEAD no tiene: publicar desde acá dejaría ese trabajo afuera "
            "(fue exactamente lo que pasó con la 0.31.0). Actualizá, verificá y volvé"
        )
    version = version_del_paquete()
    texto = (RAIZ / "CHANGELOG.md").read_text(encoding="utf-8")
    etiquetas = [t for t in _git("tag", "--list")[1].splitlines() if t]
    problemas.extend(problemas_del_changelog(texto, version, etiquetas))
    return problemas


def main(argumentos: list[str] | None = None) -> int:
    argumentos = list(sys.argv[1:] if argumentos is None else argumentos)
    if argumentos not in (["comprobar"], [], ["publicar"]):
        print(__doc__.strip().splitlines()[-3].strip(), file=sys.stderr)
        return 2
    publicando = argumentos == ["publicar"]
    problemas = problemas_de_publicacion() if publicando else problemas_del_repo()
    version = version_del_paquete()
    if problemas:
        print(f"No se puede publicar la {version}:", file=sys.stderr)
        for problema in problemas:
            print(f"  - {problema}", file=sys.stderr)
        return 1
    if not publicando:
        print(f"OK: la {version} se puede preparar. Empujá, etiquetá y publicá a mano.")
        return 0
    print(f"OK: la {version} está lista para publicar. Los pasos, a mano:")
    for paso in (
        "uv build",
        "uvx twine check dist/*",
        f"git tag -a v{version} -m '{version}' && git push origin v{version}",
        "uv publish   # o: uvx twine upload dist/*",
    ):
        print(f"  {paso}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
