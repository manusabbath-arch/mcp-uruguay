"""Mide cuánto tardan las quince operaciones de agua y agro, con la caché vacía y con la caché llena.

    uv run python scripts/linea_base.py --repeticiones 10 --informe docs/AAAA-MM-DD-linea-base-rendimiento.md

`scripts/sonda.py` guarda qué responde cada herramienta en una pasada; este script repite casos fijos
para sacar mediana y p95, y separa la primera llamada (que baja la fuente) de las siguientes.
**Sale a la red**: la pasada fría descarga cada fuente una vez, en una caché temporal propia que no
toca la del usuario. No entra en `pytest`: los tests cubren el cálculo y el informe, no la medición.

Los números son de la máquina donde corre. Sirven para comparar una corrida con otra hecha en las
mismas condiciones, no como dato de un servicio en producción.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import platform
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Optional

#: La meta del plan para la latencia con caché: p95 por debajo de dos segundos.
META_P95_S = 2.0

_SALTO = {"lat": -31.39, "lon": -57.96}
_ANIO_LACTEO = {"desde": "2025-01", "hasta": "2025-12"}

#: Dos casos por operación: uno con los argumentos por defecto o más comunes y otro más cargado.
#: Las fechas son fijas para que dos corridas pidan lo mismo.
CASOS: tuple[tuple[str, dict[str, Any]], ...] = (
    ("calidad_agua", {"localidad": "Salto", "desde": "2024", "hasta": "2024"}),
    ("calidad_agua", {"localidad": "Salto", "parametro": "turbidez", "desde": "2024-T3", "hasta": "2024-T4"}),
    ("clima", {"desde": "2025-01-01", "hasta": "2025-01-31"}),
    ("clima", {"desde": "2023", "hasta": "2025", "agregacion": "anio"}),
    ("observaciones_inumet", {"variable": "precipitacion"}),
    (
        "observaciones_inumet",
        {
            "variable": "precipitacion",
            "estacion": "Salto",
            "desde": "2025-01-01",
            "hasta": "2025-01-31",
            "agregacion": "suma",
        },
    ),
    ("balance_hidrico", {**_SALTO, "variable": "pad", "anio": 2025}),
    ("balance_hidrico", {**_SALTO, "anio": 2024}),
    ("precio_tierra", {"departamento": "Salto", "desde": 2023, "hasta": 2025}),
    ("precio_tierra", {"tipo": "compraventas"}),
    ("rios_del_pais", {"buscar": "paso de los toros"}),
    ("rios_del_pais", {**_SALTO, "cantidad": 3}),
    ("nivel_rio", {}),
    ("nivel_rio", {"estacion": "Salto", "desde": "2026-11-01", "hasta": "2026-11-30"}),
    ("nivel_rio_comparado", {}),
    ("nivel_rio_comparado", {"dias": 30}),
    ("nivel_rio_ina", {}),
    ("nivel_rio_ina", {"variable": "Q", "agregacion": "mensual", "desde": "2025-01-01", "hasta": "2025-12-31"}),
    ("estaciones_cercanas", {**_SALTO, "cantidad": 3}),
    ("estaciones_cercanas", {"localidad": "Salto"}),
    ("avisos_inumet", {}),
    ("avisos_inumet", {"incluir_vencidos": True}),
    ("stock_ganadero", {}),
    ("stock_ganadero", {"departamento": "Salto"}),
    ("remision_leche", {}),
    ("remision_leche", dict(_ANIO_LACTEO)),
    ("poder_compra_leche", {}),
    ("poder_compra_leche", dict(_ANIO_LACTEO)),
    ("precio_industria_lactea", {}),
    ("precio_industria_lactea", dict(_ANIO_LACTEO)),
)

_RECHAZOS = ("PARAMETRO_INVALIDO", "VALIDACION", "SIN_DATOS")
_RESPONDIO = ("datos", "vacio")


def percentil(valores: list[float], p: float) -> float:
    """El valor medido en el rango `p` (rango más cercano): nunca un número que no se observó."""
    if not valores:
        raise ValueError("percentil sin mediciones")
    orden = sorted(valores)
    return orden[max(1, math.ceil(p / 100 * len(orden))) - 1]


def _listas(dato: dict) -> list[list]:
    """Las listas de registros de una respuesta: las de primer nivel y los `dias` de cada serie."""
    listas = []
    for clave, valor in dato.items():
        if clave == "procedencia" or not isinstance(valor, list):
            continue
        dias = [e["dias"] for e in valor if isinstance(e, dict) and isinstance(e.get("dias"), list)]
        listas.extend(dias or [valor])
    return listas


def clasificar(es_error: bool, texto: str) -> str:
    """`datos`, `vacio` (respondió sin registros), `rechazo` (el pedido) o `fuente` (no se pudo servir)."""
    if es_error:
        return "rechazo" if any(f'"codigo":"{c}"' in texto for c in _RECHAZOS) else "fuente"
    try:
        dato = json.loads(texto)
    except ValueError:
        return "fuente"
    if not isinstance(dato, dict):
        return "fuente"
    listas = _listas(dato)
    return "vacio" if listas and not any(listas) else "datos"


def resumir(mediciones: list[dict]) -> list[dict]:
    """Una fila por caso, en el orden en que se midió. Los tiempos son solo de las llamadas que respondieron."""
    grupos: dict[tuple[str, str], list[dict]] = {}
    for m in mediciones:
        grupos.setdefault((m["herramienta"], json.dumps(m["argumentos"], sort_keys=True)), []).append(m)
    filas = []
    for (herramienta, _), grupo in grupos.items():
        frias = [m["segundos"] for m in grupo if m["fase"] == "fria"]
        calientes = [m for m in grupo if m["fase"] == "caliente"]
        tiempos = [m["segundos"] for m in calientes if m["resultado"] in _RESPONDIO]
        resultados: dict[str, int] = {}
        for m in calientes:
            resultados[m["resultado"]] = resultados.get(m["resultado"], 0) + 1
        p95 = percentil(tiempos, 95) if tiempos else None
        filas.append(
            {
                "herramienta": herramienta,
                "argumentos": grupo[0]["argumentos"],
                "fria_s": frias[0] if frias else None,
                "repeticiones": len(calientes),
                "mediana_s": percentil(tiempos, 50) if tiempos else None,
                "p95_s": p95,
                "max_s": max(tiempos) if tiempos else None,
                "kb": max((m["kb"] for m in grupo), default=None),
                "resultados": resultados,
                "cumple_meta": None if p95 is None else p95 < META_P95_S,
            }
        )
    return filas


def _n(valor: Optional[float], decimales: int = 1) -> str:
    return "sin dato" if valor is None else f"{valor:.{decimales}f}".replace(".", ",")


def _fria(fila: dict) -> str:
    """Solo el primer caso de cada operación se mide en frío: en los demás no aplica."""
    return "no aplica" if fila["fria_s"] is None else _n(fila["fria_s"])


def _meta(fila: dict) -> str:
    return {True: "sí", False: "no", None: "sin medición"}[fila["cumple_meta"]]


def redactar(resumen: list[dict], condiciones: dict) -> str:
    """El informe en Markdown. No promedia entre casos ni esconde los que no cumplen la meta."""
    medidos = [f for f in resumen if f["cumple_meta"] is not None]
    cumplen = [f for f in medidos if f["cumple_meta"]]
    lineas = [
        "# Línea base de rendimiento: agua y agro",
        "",
        f"Fecha: {condiciones['fecha']}. Commit medido: `{condiciones['commit']}`. "
        f"Máquina: {condiciones['maquina']}. Repeticiones con caché: {condiciones['repeticiones']} por caso.",
        "",
        "## Resultado",
        "",
        f"Con la caché llena, {len(cumplen)} de {len(medidos)} casos quedan por debajo de la meta de "
        f"{_n(META_P95_S, 0)} s en p95.",
        "",
        "| Operación | Argumentos | Fría (s) | Mediana (s) | p95 (s) | Máximo (s) | Tamaño (kB) | Resultados | Meta |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | --- | --- |",
    ]
    for f in resumen:
        argumentos = json.dumps(f["argumentos"], ensure_ascii=False) if f["argumentos"] else "por defecto"
        resultados = ", ".join(f"{k}: {v}" for k, v in sorted(f["resultados"].items())) or "sin repeticiones"
        lineas.append(
            f"| `{f['herramienta']}` | `{argumentos}` | {_fria(f)} | {_n(f['mediana_s'], 2)} | "
            f"{_n(f['p95_s'], 2)} | {_n(f['max_s'], 2)} | {_n(f['kb'], 0)} | {resultados} | {_meta(f)} |"
        )
    lineas += [
        "",
        "## Cómo leerlo",
        "",
        "- **Fría** es la primera llamada de cada operación en un proceso nuevo y con la caché vacía: incluye",
        "  la descarga de la fuente. Se mide una vez. Si otra operación ya bajó la misma fuente, la segunda",
        "  no la vuelve a bajar: el orden de la tabla es el orden de medición.",
        "- **Mediana, p95 y máximo** salen de las repeticiones siguientes, en el mismo proceso. Cada valor es",
        "  una medición observada, sin interpolar. Con pocas repeticiones el p95 coincide con el máximo.",
        "- Una fuente con vigencia corta puede volver a bajarse durante las repeticiones: ese tiempo cuenta,",
        "  porque es lo que vería quien llama.",
        "- **Resultados** cuenta las repeticiones por tipo: `datos`, `vacio` (respondió sin registros),",
        "  `rechazo` (el pedido) y `fuente` (no se pudo servir). Los tiempos solo usan `datos` y `vacio`.",
        "- La medición es en proceso, con el cliente MCP en memoria: no incluye red entre cliente y servidor",
        "  ni el transporte HTTP.",
        "",
        "## Alcance",
        "",
        "Es la medición de una máquina de desarrollo en un momento dado. Sirve para comparar contra una",
        "corrida posterior hecha del mismo modo, no como latencia de un servicio en producción. Se regenera",
        "con `scripts/linea_base.py`.",
        "",
    ]
    return "\n".join(lineas)


async def recoger(repeticiones: int) -> list[dict]:
    """Llama cada caso una vez en frío y `repeticiones` veces más. **Sale a la red.**"""
    from mcp import Client

    from mcp_uruguay.servidor import servidor

    mediciones: list[dict] = []
    vistas: set[str] = set()

    async def medir(cliente: Any, herramienta: str, argumentos: dict, fase: str) -> None:
        inicio = time.perf_counter()
        try:
            r = await cliente.call_tool(herramienta, argumentos)
            texto = "".join(getattr(b, "text", "") for b in r.content)
            resultado = clasificar(bool(r.is_error), texto)
        except Exception as e:  # noqa: BLE001  una herramienta que revienta también se mide
            texto, resultado = str(e), clasificar(True, str(e))
        segundos = time.perf_counter() - inicio
        mediciones.append(
            {
                "herramienta": herramienta,
                "argumentos": argumentos,
                "fase": fase,
                "segundos": round(segundos, 3),
                "resultado": resultado,
                "kb": round(len(texto.encode("utf-8")) / 1024, 1),
            }
        )
        print(f"{fase:8s} {segundos:7.2f}s {resultado:8s} {herramienta} {argumentos}", flush=True)

    async with Client(servidor) as cliente:
        for herramienta, argumentos in CASOS:
            fase = "caliente" if herramienta in vistas else "fria"
            vistas.add(herramienta)
            if fase == "fria":
                await medir(cliente, herramienta, argumentos, "fria")
            for _ in range(repeticiones):
                await medir(cliente, herramienta, argumentos, "caliente")
    return mediciones


def _commit() -> str:
    try:
        return subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, check=True
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "desconocido"


def main(argv: Optional[list[str]] = None) -> int:
    import anyio

    from mcp_uruguay import cache

    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--repeticiones", type=int, default=10, help="llamadas con caché por caso (por defecto 10)")
    ap.add_argument("--informe", type=Path, required=True, help="Markdown de salida")
    ap.add_argument("--crudo", type=Path, help="JSON con cada medición (opcional)")
    args = ap.parse_args(argv)
    if args.repeticiones < 1:
        ap.error("--repeticiones debe ser 1 o más")
    with tempfile.TemporaryDirectory(prefix="linea-base-") as carpeta:
        # Caché propia y vacía: la pasada fría tiene que bajar, y la del usuario no se toca.
        os.environ["MCP_URUGUAY_CACHE"] = carpeta
        mediciones = anyio.run(recoger, args.repeticiones)
    condiciones = {
        "fecha": cache.hoy().isoformat(),
        "commit": _commit(),
        "repeticiones": args.repeticiones,
        "maquina": f"{platform.system()} {platform.release()}, Python {platform.python_version()}",
    }
    if args.crudo:
        args.crudo.write_text(json.dumps(mediciones, ensure_ascii=False, indent=1), encoding="utf-8")
    args.informe.write_text(redactar(resumir(mediciones), condiciones), encoding="utf-8", newline="\n")
    print("escrito", args.informe)
    return 0


if __name__ == "__main__":
    sys.exit(main())
