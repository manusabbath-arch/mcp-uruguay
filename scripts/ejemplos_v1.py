#!/usr/bin/env python3
"""Graba una respuesta HTTP real de `/v1` como ejemplo OpenAPI versionado.

Uso, con el servidor local o público ya levantado:
  python scripts/ejemplos_v1.py calidad_agua --base http://127.0.0.1:8420

Toma los valores `example` de los parámetros publicados en `/v1/openapi.json`. Para
ajustar una consulta, se pueden quitar los ejemplos incompatibles (`--quitar`) o agregar
un valor explícito (`--parametro`). No recorta series ni modifica la respuesta.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

RAIZ = Path(__file__).resolve().parents[1]
DIRECTORIO = RAIZ / "src" / "mcp_uruguay" / "ejemplos_v1"
TIEMPO_MAXIMO = 300


def leer(url: str) -> tuple[int, dict]:
    try:
        with urlopen(Request(url, headers={"Accept": "application/json"}), timeout=TIEMPO_MAXIMO) as respuesta:
            return respuesta.status, json.load(respuesta)
    except HTTPError as error:
        return error.code, json.load(error)


def argumentos(operacion: str, spec: dict, quitar: set[str], agregar: dict[str, str]) -> dict[str, str]:
    ruta = f"/v1/{operacion}"
    if ruta not in spec.get("paths", {}):
        raise ValueError(f"{operacion!r} no es una operación de /v1")
    parametros = {p["name"]: p["example"] for p in spec["paths"][ruta]["get"]["parameters"]}
    desconocidos = (quitar | set(agregar)) - set(parametros)
    if desconocidos:
        raise ValueError(f"Parámetros desconocidos para {operacion}: {sorted(desconocidos)}")
    valores = {k: v for k, v in parametros.items() if k not in quitar}
    valores.update(agregar)
    return {k: str(v).lower() if isinstance(v, bool) else str(v) for k, v in valores.items()}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operacion")
    parser.add_argument("--base", default="http://127.0.0.1:8420")
    parser.add_argument("--quitar", action="append", default=[])
    parser.add_argument("--parametro", action="append", default=[], metavar="NOMBRE=VALOR")
    args = parser.parse_args()
    base = args.base.rstrip("/")
    try:
        if any("=" not in elemento for elemento in args.parametro):
            raise ValueError("--parametro requiere la forma NOMBRE=VALOR")
        agregar = dict(elemento.split("=", 1) for elemento in args.parametro)
        estado, spec = leer(base + "/v1/openapi.json")
        if estado != 200:
            raise ValueError(f"OpenAPI respondió HTTP {estado}")
        parametros = argumentos(args.operacion, spec, set(args.quitar), agregar)
        url = base + f"/v1/{args.operacion}?" + urlencode(parametros)
        estado, respuesta = leer(url)
    except (ValueError, URLError, TimeoutError) as error:
        print(f"No se grabó el ejemplo: {error}", file=sys.stderr)
        return 1
    if estado != 200 or not isinstance(respuesta, dict) or not respuesta.get("bajado"):
        motivo = respuesta.get("mensaje") if isinstance(respuesta, dict) else None
        print(f"No se grabó el ejemplo: HTTP {estado}; {motivo or 'respuesta sin bajado'}", file=sys.stderr)
        return 1
    DIRECTORIO.mkdir(parents=True, exist_ok=True)
    destino = DIRECTORIO / f"{args.operacion}.json"
    temporal = destino.with_suffix(".json.tmp")
    temporal.write_text(json.dumps(respuesta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(temporal, destino)
    print(f"{args.operacion}: HTTP 200, bajado {respuesta['bajado']}; guardado en {destino.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
