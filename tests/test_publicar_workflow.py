"""El flujo de publicación: lo que tiene que seguir cierto en `.github/workflows/publicar.yml`."""

from __future__ import annotations

import re
from pathlib import Path

FLUJO = Path(__file__).resolve().parents[1] / ".github" / "workflows" / "publicar.yml"


def _sin_comentarios(texto: str) -> str:
    """Las líneas que son solo un comentario no cuentan: un paso comentado no corre."""
    return "\n".join(linea for linea in texto.splitlines() if not linea.lstrip().startswith("#"))


def test_las_atestaciones_se_generan_antes_de_publicar_en_pypi():
    """`uv publish` sube las atestaciones PEP 740 que encuentra en `dist/`, pero no las genera: sin el
    paso que las crea, PyPI recibe los archivos con `provenance: null`, como pasó hasta la 0.36.0."""
    texto = _sin_comentarios(FLUJO.read_text(encoding="utf-8"))
    # El trabajo que publica: hasta el siguiente trabajo, que empieza con dos espacios de sangría.
    trabajo = re.split(r"\n  (?=\w[\w-]*:\n)", texto.split("\njobs:\n", 1)[1])[0]
    assert "id-token: write" in trabajo, "las atestaciones se firman con el OIDC del trabajo que publica"
    atestar = re.search(r"^\s+uses: astral-sh/attest-action@[0-9a-f]{40}\b", trabajo, flags=re.MULTILINE)
    assert atestar, "falta el paso astral-sh/attest-action fijado por SHA completo"
    construir, publicar = trabajo.index("run: uv build"), trabajo.index("run: uv publish")
    assert construir < atestar.start() < publicar, "las atestaciones van después de construir y antes de publicar"
    assert "--no-attestations" not in trabajo
