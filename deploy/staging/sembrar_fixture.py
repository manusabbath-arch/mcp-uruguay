"""Siembra un histórico sintético de Salto en un volumen vacío, sin consultar fuentes."""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timedelta
from pathlib import Path

INICIO = datetime(2026, 9, 1)
FIN = datetime(2026, 9, 3, 23, 45)


def _descargar_sintetico(estacion, desde, hasta, destino):
    instante = max(datetime.combine(desde, datetime.min.time()), INICIO)
    fin = min(datetime.combine(hasta, datetime.max.time()), FIN)
    filas = []
    while instante <= fin:
        filas.append(f"<item><Fecha>{instante:%Y-%m-%d %H:%M:%S}</Fecha><P>0</P><H>5.0</H><Q>-999</Q></item>")
        instante += timedelta(minutes=15)
    contenido = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<SOAP-ENV:Envelope xmlns:SOAP-ENV="http://schemas.xmlsoap.org/soap/envelope/" '
        'xmlns:ns1="https://www.saltogrande.org/ws.php"><SOAP-ENV:Body><ns1:R><return>'
        + "".join(filas)
        + "</return></ns1:R></SOAP-ENV:Body></SOAP-ENV:Envelope>"
    )
    ruta = Path(destino)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(contenido, encoding="utf-8")
    return ruta


def sembrar(estaciones: Path) -> dict:
    from uydatos import salto_grande

    from mcp_uruguay import cache, herramientas

    directorio = cache.directorio()
    if any(archivo.name != ".keep" for archivo in directorio.iterdir()):
        raise RuntimeError("la caché de staging debe estar vacía")
    (directorio / "salto_grande.xml").write_bytes(estaciones.read_bytes())
    original = salto_grande.descargar_datos
    salto_grande.descargar_datos = _descargar_sintetico
    try:
        resultado = herramientas.nivel_rio("Salto", "2026-09-01", "2026-09-03")
    finally:
        salto_grande.descargar_datos = original
    if resultado["cobertura"]["con_H"] != 288:
        raise RuntimeError("cobertura sintética inesperada")
    return {"estado": "ok", "con_H": 288}


def _sin_red(event: str, args: tuple) -> None:
    if event.startswith("socket."):
        raise PermissionError("la siembra sintética no permite red")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("estaciones", type=Path, help="XML de estaciones del fixture local")
    args = parser.parse_args()
    if (
        os.environ.get("MCP_URUGUAY_CACHE") != "/var/cache/mcp-uruguay"
        or os.environ.get("MCP_URUGUAY_HTTP_PAQUETE") != "general"
        or os.getuid() != 10001
        or os.getgid() != 10001
    ):
        raise SystemExit("ejecutar únicamente en el contenedor de staging local")
    sys.addaudithook(_sin_red)
    print(json.dumps(sembrar(args.estaciones)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
