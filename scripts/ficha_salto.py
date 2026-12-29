"""Ficha web de Salto: una página estática y citable con el caso de `demo_salto.py`.

    uv run python scripts/ficha_salto.py --version 2026-12-29

consulta las fuentes y escribe `docs/fichas/salto/2023-2025/<versión>/` con `index.html` y `datos.json`.
Una versión escrita no se pisa. Para mirar la página sin red, con respuestas ya guardadas:

    uv run python scripts/ficha_salto.py --version 2026-12-29 \
        --respuestas tests/fixtures/demo_salto_respuestas.json --destino <carpeta>

Las cifras son las de `demo_salto.armar`: acá no se calcula ninguna serie.
"""

from __future__ import annotations

import re
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import demo_salto  # noqa: E402

from mcp_uruguay import comercial  # noqa: E402

DATASET = "https://catalogodatos.gub.uy/dataset/"
#: De los conjuntos que declara la nota de origen de cada herramienta, el que usa esta ficha.
CONJUNTOS = {
    "precio_tierra": "mgap-serie-precio-de-la-tierra-arrendamientos",
    "clima": "inia-precipitacion-temps-extremas-sg",
    "balance_hidrico": "inia-pad-por-grilla",
    "observaciones_inumet": "inumet-observaciones-meteorologicas-precipitacion-puntual-en-el-uruguay",
}


def _version(texto: str) -> str:
    try:
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", texto):
            return date.fromisoformat(texto).isoformat()
    except ValueError:
        pass
    raise ValueError(f"versión {texto!r}: se espera una fecha AAAA-MM-DD")


def _fuente(clave: str, herramienta: str, respuesta: dict) -> dict:
    """Atribución de una consulta. Lo que la respuesta no trae queda en `None`, y la ruta local no sale."""
    nota = comercial.NOTAS[herramienta]
    procedencia = (respuesta.get("procedencia") or [{}])[0]
    return {
        "clave": clave,
        "herramienta": herramienta,
        "proveedor": nota["proveedor"],
        "conjunto_url": DATASET + CONJUNTOS[herramienta],
        "archivo_url": procedencia.get("url"),
        "licencia": dict(nota["licencia"]),
        "cambios": nota["cambios"],
        "periodo": procedencia.get("periodo"),
        "descargado": respuesta.get("bajado"),
        "sha256": procedencia.get("sha256"),
        "cita": respuesta.get("cita"),
    }


def _avisos(clave: str, herramienta: str, respuesta: dict) -> list[str]:
    avisos = []
    if respuesta.get("desactualizado") or respuesta.get("copia_vencida"):
        avisos.append(f"{herramienta} ({clave}): la copia de la fuente está vencida; se bajó {respuesta.get('bajado')}.")
    if respuesta.get("aviso"):
        avisos.append(f"{herramienta} ({clave}): {respuesta['aviso']}")
    return avisos


def datos(respuestas: dict[str, dict], version: str) -> dict:
    """Todo lo que muestra la ficha. Es también el contenido de `datos.json`."""
    version = _version(version)
    caso = demo_salto.armar(respuestas)
    del caso["fuentes"]  # va abajo, con la atribución completa
    desde, hasta = caso["anios"][0], caso["anios"][-1]
    consultas = [(clave, herramienta) for clave, herramienta, _ in demo_salto.llamadas()]
    return {
        "titulo": f"Tierra, lluvia y agua en el suelo en Salto, {desde} a {hasta}",
        "periodo": {"desde": desde, "hasta": hasta},
        "version": version,
        "caso": caso,
        "fuentes": [_fuente(clave, herramienta, respuestas[clave]) for clave, herramienta in consultas],
        "avisos": [a for clave, herramienta in consultas for a in _avisos(clave, herramienta, respuestas[clave])],
    }
