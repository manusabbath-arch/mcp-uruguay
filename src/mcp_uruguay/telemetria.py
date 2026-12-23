"""Telemetría del servidor público: cuántos pedidos recibe cada herramienta por día y cómo terminan.

Se cuenta solo lo que promete `docs/privacidad-servidor-remoto.md`: un archivo por día con pedidos por
herramienta y resultado, y pedidos por familia de cliente (Claude, ChatGPT, Mistral). No se guarda la IP,
los argumentos, el texto de la respuesta, el User-Agent completo ni ningún identificador de persona:
con eso no se puede saber quién preguntó qué, y tampoco si alguien volvió. Esa segunda medida sale del
seguimiento de los pilotos, no de acá.

Solo escribe el piloto HTTP (`servidor_piloto`); la instalación local por stdio no cuenta nada. Un
fallo al escribir se registra en el log y la herramienta responde igual: la telemetría nunca rompe una
respuesta.

Uso:
    python -m mcp_uruguay.telemetria 2026-W51     # el resumen de una semana ISO, en JSON
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import re
import sys
import threading
from datetime import date, timedelta
from pathlib import Path
from typing import Optional, Sequence

from mcp_uruguay import cache

#: Cómo terminó un pedido: respondió, rechazó el pedido con motivo (`ValueError`), la fuente no respondió
#: (`OSError`) o falló el servidor (cualquier otra excepción).
RESULTADOS = ("ok", "rechazo", "fuente", "interno")

#: Familias de cliente que se distinguen, por una marca en el User-Agent. El orden importa: la primera
#: que aparece gana. Lo que no coincide es "otro"; el User-Agent completo no se guarda nunca.
_FAMILIAS = (
    ("chatgpt", ("openai", "chatgpt")),
    ("claude", ("claude", "anthropic")),
    ("mistral", ("mistral",)),
)

#: Un candado para todo el proceso: dos `Telemetria` sobre la misma carpeta no se pisan.
_CANDADO = threading.Lock()

_SEMANA = re.compile(r"^(\d{4})-W(\d{2})$")


def familia_cliente(agente: Optional[str]) -> str:
    """La familia del programa cliente a partir del User-Agent, sin conservar el texto original."""
    if not agente or not agente.strip():
        return "sin_dato"
    minusculas = agente.lower()
    for familia, marcas in _FAMILIAS:
        if any(marca in minusculas for marca in marcas):
            return familia
    return "otro"


def activa() -> bool:
    """`MCP_URUGUAY_TELEMETRIA=0` la apaga; por defecto el piloto HTTP cuenta."""
    return os.environ.get("MCP_URUGUAY_TELEMETRIA", "1").strip() != "0"


def directorio() -> Path:
    """`MCP_URUGUAY_TELEMETRIA_DIR`, o una carpeta al lado de la caché (nunca adentro).

    `diagnostico` lista en público cada archivo de la caché: si la telemetría viviera ahí, sus nombres
    saldrían en una respuesta del servidor remoto.
    """
    elegido = os.environ.get("MCP_URUGUAY_TELEMETRIA_DIR")
    if elegido:
        return Path(elegido)
    return cache.directorio().parent / "mcp-uruguay-telemetria"


class Telemetria:
    """Los agregados diarios en `<directorio>/AAAA-MM-DD.json`, con el día de Montevideo.

    Un solo proceso escribe (el remoto corre con un worker); `_CANDADO` cubre los hilos de ese proceso.
    Cada escritura reemplaza el archivo de forma atómica: un corte a mitad deja el día anterior entero.
    """

    def __init__(self, carpeta: Path) -> None:
        self.carpeta = Path(carpeta)

    def _archivo(self, dia: date) -> Path:
        return self.carpeta / f"{dia.isoformat()}.json"

    def _leer(self, dia: date) -> dict:
        archivo = self._archivo(dia)
        if not archivo.exists():
            return {"dia": dia.isoformat(), "herramientas": {}, "clientes": {}}
        return json.loads(archivo.read_text(encoding="utf-8"))

    def registrar(self, herramienta: str, resultado: str, cliente: str, dia: Optional[date] = None) -> None:
        if resultado not in RESULTADOS:
            raise ValueError(f"resultado desconocido {resultado!r}: tiene que ser uno de {', '.join(RESULTADOS)}")
        dia = dia or cache.hoy()
        with _CANDADO:
            datos = self._leer(dia)
            por_resultado = datos["herramientas"].setdefault(herramienta, {})
            por_resultado[resultado] = por_resultado.get(resultado, 0) + 1
            datos["clientes"][cliente] = datos["clientes"].get(cliente, 0) + 1
            self.carpeta.mkdir(parents=True, exist_ok=True)
            temporal = self._archivo(dia).with_suffix(".tmp")
            temporal.write_text(json.dumps(datos, ensure_ascii=False, sort_keys=True), encoding="utf-8")
            os.replace(temporal, self._archivo(dia))

    def resumen(self, semana: str) -> dict:
        """Suma los días de una semana ISO (`AAAA-Www`): pedidos, herramientas, resultados y clientes."""
        coincide = _SEMANA.match(semana.strip())
        if not coincide:
            raise ValueError(f"la semana se escribe AAAA-Www (por ejemplo 2026-W51); llegó {semana!r}")
        lunes = date.fromisocalendar(int(coincide.group(1)), int(coincide.group(2)), 1)
        herramientas: dict[str, dict[str, int]] = {}
        clientes: dict[str, int] = {}
        dias_con_uso = 0
        for desplazamiento in range(7):
            dia = lunes + timedelta(days=desplazamiento)
            if not self._archivo(dia).exists():
                continue
            datos = self._leer(dia)
            dias_con_uso += 1
            for herramienta, por_resultado in datos["herramientas"].items():
                destino = herramientas.setdefault(herramienta, {})
                for resultado, cuenta in por_resultado.items():
                    destino[resultado] = destino.get(resultado, 0) + cuenta
            for cliente, cuenta in datos["clientes"].items():
                clientes[cliente] = clientes.get(cliente, 0) + cuenta
        return {
            "semana": semana.strip(),
            "desde": lunes.isoformat(),
            "hasta": (lunes + timedelta(days=6)).isoformat(),
            "dias_con_uso": dias_con_uso,
            "pedidos": sum(clientes.values()),
            "herramientas": herramientas,
            "clientes": clientes,
        }


def registrar(herramienta: str, resultado: str, agente: Optional[str]) -> None:
    """Lo que llama el piloto HTTP: cuenta un pedido y nunca deja salir un error."""
    if not activa():
        return
    try:
        Telemetria(directorio()).registrar(herramienta, resultado, familia_cliente(agente))
    except (OSError, ValueError) as e:
        logging.getLogger("uvicorn.error").warning("telemetría sin escribir (%s): %s", type(e).__name__, e)


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Resumen semanal de la telemetría del servidor público.")
    parser.add_argument("semana", help="semana ISO, AAAA-Www (por ejemplo 2026-W51)")
    args = parser.parse_args(argv)
    try:
        resumen = Telemetria(directorio()).resumen(args.semana)
    except ValueError as e:
        print(e, file=sys.stderr)
        return 2
    print(json.dumps(resumen, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
