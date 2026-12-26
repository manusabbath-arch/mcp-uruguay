"""Caso resuelto de Salto: arrendamiento de tierra, lluvia y agua en el suelo, con cuatro fuentes.

Llama a las herramientas del servidor en proceso y escribe `docs/demo-salto.md` y
`docs/demo-salto.en.md`:

    uv run python scripts/demo_salto.py

El texto fijo vive acá; las cifras salen de las respuestas. `armar` y `redactar` no tocan la red:
reciben las respuestas ya recogidas, y así se prueban con respuestas guardadas.

Un período sin dato queda como `None` y se escribe "sin dato": nunca se convierte en cero.
"""

from __future__ import annotations

import calendar
import json
from pathlib import Path

ANIOS = (2023, 2024, 2025)
DEPARTAMENTO = "Salto"
#: Ciudad de Salto. `balance_hidrico` responde con la celda del modelo más cercana a este punto.
PUNTO = (-31.38, -57.96)

RAIZ = Path(__file__).resolve().parent.parent


def llamadas(anios: tuple[int, ...] = ANIOS) -> list[tuple[str, str, dict]]:
    """Las consultas del caso: `(clave, herramienta, argumentos)`.

    `balance_hidrico` responde un año por llamada y `observaciones_inumet` acepta hasta 400 días:
    las dos van una vez por año.
    """
    lat, lon = PUNTO
    lista: list[tuple[str, str, dict]] = [
        (
            "tierra",
            "precio_tierra",
            {"tipo": "arrendamientos", "departamento": DEPARTAMENTO, "desde": anios[0], "hasta": anios[-1]},
        ),
        ("clima", "clima", {"desde": str(anios[0]), "hasta": str(anios[-1]), "agregacion": "anio"}),
    ]
    for anio in anios:
        lista.append(("pad_" + str(anio), "balance_hidrico", {"lat": lat, "lon": lon, "variable": "pad", "anio": anio}))
    for anio in anios:
        lista.append(
            (
                "inumet_" + str(anio),
                "observaciones_inumet",
                {
                    "variable": "precipitacion",
                    "estacion": DEPARTAMENTO,
                    "desde": f"{anio}-01-01",
                    "hasta": f"{anio}-12-31",
                    "agregacion": "suma",
                },
            )
        )
    return lista


def _datos(respuestas: dict[str, dict], clave: str, herramienta: str, campo: str):
    """El campo de datos de una respuesta, o un rechazo que nombra la herramienta."""
    respuesta = respuestas.get(clave)
    if not isinstance(respuesta, dict) or campo not in respuesta:
        motivo = respuesta.get("mensaje") if isinstance(respuesta, dict) else None
        raise ValueError(f"{herramienta} ({clave}) no devolvió `{campo}`" + (f": {motivo}" if motivo else ""))
    return respuesta[campo]


def _dias_del_anio(anio: int) -> int:
    return 366 if calendar.isleap(anio) else 365


def _tierra(respuestas: dict[str, dict], anios: tuple[int, ...]) -> list[dict]:
    por_anio = {fila["anio"]: fila for fila in _datos(respuestas, "tierra", "precio_tierra", "anios")}
    return [
        {
            "anio": anio,
            "precio_usd_ha": por_anio.get(anio, {}).get("precio_usd_ha"),
            "contratos": por_anio.get(anio, {}).get("contratos"),
            "hectareas": por_anio.get(anio, {}).get("hectareas"),
        }
        for anio in anios
    ]


def _lluvia_inia(respuestas: dict[str, dict], anios: tuple[int, ...]) -> list[dict]:
    por_anio = {fila["periodo"]: fila for fila in _datos(respuestas, "clima", "clima", "periodos")}
    return [
        {
            "anio": anio,
            "lluvia_mm": por_anio.get(str(anio), {}).get("lluvia_mm"),
            "dias_con_dato": por_anio.get(str(anio), {}).get("dias_con_dato"),
            "dias_del_periodo": por_anio.get(str(anio), {}).get("dias_del_periodo"),
        }
        for anio in anios
    ]


def _lluvia_inumet(respuestas: dict[str, dict], anios: tuple[int, ...]) -> list[dict]:
    filas = []
    for anio in anios:
        series = _datos(respuestas, f"inumet_{anio}", "observaciones_inumet", "series")
        valores = [dia["valor"] for dia in series[0]["dias"] if dia["fecha"].startswith(str(anio))]
        con_dato = [valor for valor in valores if valor is not None]
        del_periodo = _dias_del_anio(anio)
        piso = round(sum(con_dato), 1) if con_dato else None
        filas.append(
            {
                "anio": anio,
                # La suma de lo que hay es un piso, no el total: con un día faltante no hay total.
                "total_mm": piso if len(con_dato) == del_periodo else None,
                "piso_mm": piso,
                "dias_con_dato": len(con_dato),
                "dias_del_periodo": del_periodo,
            }
        )
    return filas


def _pad(respuestas: dict[str, dict], anios: tuple[int, ...]) -> list[dict]:
    filas = []
    for anio in anios:
        por_mes = {m["mes"]: m["promedio"] for m in _datos(respuestas, f"pad_{anio}", "balance_hidrico", "meses")}
        meses = [por_mes.get(f"{anio}-{mes:02d}") for mes in range(1, 13)]
        presentes = [(valor, f"{anio}-{i + 1:02d}") for i, valor in enumerate(meses) if valor is not None]
        minimo = min(presentes) if presentes else None
        filas.append(
            {
                "anio": anio,
                "meses": meses,
                "minimo": {"mes": minimo[1], "valor": minimo[0]} if minimo else None,
            }
        )
    return filas


def armar(respuestas: dict[str, dict], anios: tuple[int, ...] = ANIOS) -> dict:
    """El caso, a partir de las respuestas de `llamadas`. No toca la red ni inventa un valor que falta."""
    caso = {
        "anios": list(anios),
        "tierra": _tierra(respuestas, anios),
        "lluvia_inia": _lluvia_inia(respuestas, anios),
        "lluvia_inumet": _lluvia_inumet(respuestas, anios),
        "pad": _pad(respuestas, anios),
    }
    caso["estaciones"] = {
        "inia": respuestas["clima"].get("estacion"),
        "inumet": respuestas[f"inumet_{anios[-1]}"].get("estacion"),
    }
    caso["celda"] = respuestas[f"pad_{anios[-1]}"].get("celda")
    caso["fuentes"] = [
        {
            "clave": clave,
            "herramienta": herramienta,
            "fuente": respuestas[clave].get("fuente"),
            "bajado": respuestas[clave].get("bajado"),
            "cita": respuestas[clave].get("cita"),
        }
        for clave, herramienta, _ in llamadas(anios)
    ]
    return caso


async def recoger(anios: tuple[int, ...] = ANIOS) -> dict[str, dict]:
    """Llama a las herramientas del servidor en proceso. Es la única parte que toca las fuentes."""
    from mcp import Client

    from mcp_uruguay.servidor import servidor

    respuestas: dict[str, dict] = {}
    async with Client(servidor) as cliente:
        for clave, herramienta, argumentos in llamadas(anios):
            resultado = await cliente.call_tool(herramienta, argumentos)
            respuestas[clave] = json.loads("".join(getattr(bloque, "text", "") for bloque in resultado.content))
    return respuestas
