"""mcp-uruguay — servidor MCP con datos públicos de Uruguay y la región, sobre `uydatos`."""

from __future__ import annotations

import json
import re
from importlib.metadata import PackageNotFoundError, distribution, version

# La versión sale del paquete instalado, no de una constante: de la 0.7.0 a la 0.10.0 la constante
# quedó en "0.7.0" y el servidor se anunciaba con esa versión a los clientes, fuera cual fuera la
# instalada. `tests/test_version.py` la ata a `pyproject.toml`.
try:
    __version__ = version("mcp-uruguay")
except PackageNotFoundError:  # corriendo desde el código sin instalar
    __version__ = "0+sin-instalar"

#: Versión del contrato de herramientas (nombres, esquemas de entrada/salida y campos comunes). Se
#: sube cuando cambia algo que un cliente programó contra el servidor; no sigue a `__version__`.
SCHEMA_VERSION = "1.0"


def _sha(valor: object) -> str | None:
    # Nunca publicar rutas, URLs ni texto libre de los metadatos en /health.
    if isinstance(valor, str) and re.fullmatch(r"[0-9a-fA-F]{40}(?:[0-9a-fA-F]{24})?", valor):
        return valor.lower()
    return None


def _revision_desde_direct_url() -> str | None:
    """Una instalación desde Git puede declarar el commit en los metadatos PEP 610."""
    try:
        directo = distribution("mcp-uruguay").read_text("direct_url.json")
        if directo:
            return _sha(json.loads(directo).get("vcs_info", {}).get("commit_id"))
    except (OSError, PackageNotFoundError, ValueError, AttributeError, RecursionError):
        pass  # Metadatos opcionales: su ausencia o formato inválido no impide arrancar.
    return None


def _resolver_revision() -> str | None:
    try:
        from mcp_uruguay._revision import REVISION as generada
    except (ImportError, SyntaxError, OSError):
        generada = None
    return _sha(generada) or _revision_desde_direct_url()


REVISION = _resolver_revision()
