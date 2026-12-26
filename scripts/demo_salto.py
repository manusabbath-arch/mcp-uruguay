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


_TEXTOS = {
    "es": {
        "sin_dato": "sin dato",
        "de": "de",
        "meses": ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"],
        "titulo": "# Tierra, lluvia y agua en el suelo en Salto, {desde} a {hasta}",
        "entrada": (
            "Caso resuelto con datos públicos de cuatro fuentes oficiales, leídos por las herramientas de "
            "este servidor. Lo escribe `scripts/demo_salto.py`: las cifras salen de las respuestas y el "
            "texto fijo, del script. Este servidor no es oficial: ante una diferencia vale la cifra del "
            "organismo."
        ),
        "h_pregunta": "## La pregunta",
        "pregunta": (
            "> ¿Cómo vienen el arrendamiento de la tierra, la lluvia y el agua en el suelo en Salto en "
            "los últimos tres años completos?"
        ),
        "h_respuesta": "## La respuesta corta",
        "r_tierra": "- **Arrendamiento** (departamento de Salto, USD corrientes por hectárea y por año): {valores}.",
        "r_inia": "- **Lluvia en {estacion}** (milímetros por año): {valores}.",
        "r_inumet": (
            "- **Lluvia en la estación {estacion} de INUMET**: {completos} de los {n} años tienen todos sus "
            "días. Donde falta un día no hay total anual, solo un piso."
        ),
        "r_pad": (
            "- **Agua disponible en el suelo** (modelo, celda {celda}): el mes más bajo de cada año fue {valores}."
        ),
        "r_cierre": (
            "Las tres series se muestran juntas y no se relacionan entre sí: tres años no alcanzan para "
            "afirmar que la lluvia explica el precio."
        ),
        "h_tierra": "## Arrendamiento de la tierra",
        "p_tierra": (
            "Alcance: el departamento de Salto entero. Fuente: MGAP-DIEA, sobre contratos inscriptos en el "
            "registro. Solo operaciones de 10 o más hectáreas. El precio es el monto total del año sobre la "
            "superficie total del año, no el promedio de los precios de cada contrato."
        ),
        "t_tierra": "| Año | USD por hectárea y por año | Contratos | Hectáreas |",
        "h_inia": "## Lluvia medida en la estación de INIA",
        "p_inia": (
            "Alcance: un punto, la estación {estacion}. El día de esta estación va de 9:00 a 9:00. Si al "
            "año le falta un día, el total queda sin dato."
        ),
        "t_inia": "| Año | Lluvia (mm) | Días con dato |",
        "h_inumet": "## Lluvia medida en la estación de INUMET",
        "p_inumet": (
            "Alcance: otro punto, la estación {estacion}, con el día en hora local. No está en el mismo "
            "lugar que la de INIA ni corta el día a la misma hora: las dos series no se promedian. La "
            "columna de suma es un piso (lo que llovió en los días con dato), no el total del año."
        ),
        "t_inumet": "| Año | Total del año (mm) | Suma de los días con dato (mm) | Días con dato |",
        "h_pad": "## Agua disponible en el suelo",
        "p_pad": (
            "Alcance: la celda {celda} del modelo de INIA-GRAS, de unos 30 km de lado, con su centro a "
            "{distancia} km del punto pedido ({lat}, {lon}). Es la salida de un modelo de balance hídrico "
            "para una pastura, no una medición en un campo. El valor es el porcentaje de agua disponible "
            "sobre la potencialmente disponible, de 0 a 100, como promedio mensual. La fuente no declara "
            "umbrales de sequía y acá no se clasifica ningún mes."
        ),
        "t_pad_anio": "Año",
        "t_pad_min": "Mes más bajo",
        "h_limites": "## Qué no dice este caso",
        "limites": [
            "No tasa un campo. Un precio departamental promedia suelos, tamaños y destinos distintos.",
            "No compara con otros departamentos ni con años anteriores a {desde}.",
            "No deflacta: los precios son dólares corrientes de cada año.",
            "No explica el precio por la lluvia ni la lluvia por el precio.",
            "No reemplaza un aviso oficial ni un informe agronómico.",
        ],
        "h_fuentes": "## De dónde sale cada cifra",
        "p_fuentes": (
            "Una línea por consulta, con la cita que devuelve la herramienta (fuente, descarga y huella del archivo)."
        ),
        "h_repetir": "## Cómo repetirlo",
        "repetir": (
            "Con el repositorio clonado, `uv run python scripts/demo_salto.py` vuelve a consultar las "
            "fuentes y reescribe este documento. Un agente conectado al servidor puede seguir la receta "
            "`campo_en_salto`."
        ),
    },
    "en": {
        "sin_dato": "no data",
        "de": "of",
        "meses": ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
        "titulo": "# Land, rainfall and soil water in Salto, {desde} to {hasta}",
        "entrada": (
            "A worked case built on public data from four official Uruguayan sources, read through this "
            "server's tools. It is written by `scripts/demo_salto.py`: the figures come from the tool "
            "responses and the fixed text from the script. This server is not official: if a figure "
            "differs, the publishing agency's figure prevails."
        ),
        "h_pregunta": "## The question",
        "pregunta": (
            "> How have farmland rents, rainfall and soil water behaved in Salto over the last three complete years?"
        ),
        "h_respuesta": "## The short answer",
        "r_tierra": "- **Rent** (department of Salto, current USD per hectare per year): {valores}.",
        "r_inia": "- **Rainfall at {estacion}** (millimetres per year): {valores}.",
        "r_inumet": (
            "- **Rainfall at INUMET's {estacion} station**: {completos} of the {n} years have every day. "
            "Where a day is missing there is no annual total, only a lower bound."
        ),
        "r_pad": "- **Available soil water** (model, cell {celda}): the lowest month of each year was {valores}.",
        "r_cierre": (
            "The three series are shown side by side and are not related to each other: three years are "
            "not enough to claim that rainfall explains the price."
        ),
        "h_tierra": "## Farmland rents",
        "p_tierra": (
            "Scope: the whole department of Salto. Source: MGAP-DIEA, from contracts filed with the "
            "registry. Only operations of 10 hectares or more. The price is the year's total amount over "
            "the year's total area, not the average of each contract's price."
        ),
        "t_tierra": "| Year | USD per hectare per year | Contracts | Hectares |",
        "h_inia": "## Rainfall measured at the INIA station",
        "p_inia": (
            "Scope: one point, the {estacion} station. This station's day runs from 9:00 to 9:00. If a "
            "year is missing a day, its total is left as no data."
        ),
        "t_inia": "| Year | Rainfall (mm) | Days with data |",
        "h_inumet": "## Rainfall measured at the INUMET station",
        "p_inumet": (
            "Scope: a different point, the {estacion} station, with days in local time. It is not in the "
            "same place as the INIA station and does not cut the day at the same hour: the two series are "
            "not averaged. The sum column is a lower bound (what fell on the days with data), not the "
            "year's total."
        ),
        "t_inumet": "| Year | Year total (mm) | Sum of days with data (mm) | Days with data |",
        "h_pad": "## Available soil water",
        "p_pad": (
            "Scope: cell {celda} of the INIA-GRAS model, about 30 km wide, centred {distancia} km from the "
            "requested point ({lat}, {lon}). It is the output of a water-balance model for a pasture, not "
            "a measurement in a field. The value is available water as a percentage of potentially "
            "available water, from 0 to 100, as a monthly average. The source declares no drought "
            "thresholds and no month is classified here."
        ),
        "t_pad_anio": "Year",
        "t_pad_min": "Lowest month",
        "h_limites": "## What this case does not say",
        "limites": [
            "It does not appraise a farm. A departmental price averages different soils, sizes and uses.",
            "It does not compare with other departments or with years before {desde}.",
            "It does not deflate: prices are current dollars of each year.",
            "It does not explain the price by the rainfall, or the rainfall by the price.",
            "It does not replace an official warning or an agronomic report.",
        ],
        "h_fuentes": "## Where each figure comes from",
        "p_fuentes": "One line per query, with the citation the tool returns (source, download time and file hash).",
        "h_repetir": "## How to reproduce it",
        "repetir": (
            "With the repository cloned, `uv run python scripts/demo_salto.py` queries the sources again "
            "and rewrites this document. An agent connected to the server can follow the `campo_en_salto` "
            "recipe."
        ),
    },
}


def _numero(valor: float | int | None, decimales: int, idioma: str) -> str:
    """Un número con los separadores del idioma, o "sin dato" si no hay valor."""
    if valor is None:
        return _TEXTOS[idioma]["sin_dato"]
    texto = f"{valor:,.{decimales}f}"
    if idioma == "es":
        texto = texto.replace(",", "\x00").replace(".", ",").replace("\x00", ".")
    return texto


def _dias(con_dato: int | None, del_periodo: int | None, idioma: str) -> str:
    if con_dato is None or del_periodo is None:
        return _TEXTOS[idioma]["sin_dato"]
    return f"{con_dato} {_TEXTOS[idioma]['de']} {del_periodo}"


def _serie(filas: list[dict], campo: str, decimales: int, idioma: str) -> str:
    return ", ".join(f"{_numero(fila[campo], decimales, idioma)} ({fila['anio']})" for fila in filas)


def redactar(caso: dict, idioma: str) -> str:
    """El caso como documento Markdown, en español (`es`) o en inglés (`en`)."""
    if idioma not in _TEXTOS:
        raise ValueError(f"idioma desconocido: {idioma!r} (se escribe en 'es' o en 'en')")
    t = _TEXTOS[idioma]
    desde, hasta = caso["anios"][0], caso["anios"][-1]
    celda = caso["celda"] or {}
    inia, inumet = caso["estaciones"]["inia"], caso["estaciones"]["inumet"]
    completos = sum(1 for fila in caso["lluvia_inumet"] if fila["total_mm"] is not None)
    minimos = ", ".join(
        f"{_numero(fila['minimo']['valor'], 1, idioma)} % ({fila['minimo']['mes']})"
        if fila["minimo"]
        else f"{t['sin_dato']} ({fila['anio']})"
        for fila in caso["pad"]
    )

    lineas = [
        t["titulo"].format(desde=desde, hasta=hasta),
        "",
        t["entrada"],
        "",
        t["h_pregunta"],
        "",
        t["pregunta"],
        "",
        t["h_respuesta"],
        "",
        t["r_tierra"].format(valores=_serie(caso["tierra"], "precio_usd_ha", 2, idioma)),
        t["r_inia"].format(estacion=inia, valores=_serie(caso["lluvia_inia"], "lluvia_mm", 1, idioma)),
        t["r_inumet"].format(estacion=inumet, completos=completos, n=len(caso["lluvia_inumet"])),
        t["r_pad"].format(celda=celda.get("id"), valores=minimos),
        "",
        t["r_cierre"],
        "",
        t["h_tierra"],
        "",
        t["p_tierra"],
        "",
        t["t_tierra"],
        "|---|---|---|---|",
    ]
    for fila in caso["tierra"]:
        lineas.append(
            f"| {fila['anio']} | {_numero(fila['precio_usd_ha'], 2, idioma)} | "
            f"{_numero(fila['contratos'], 0, idioma)} | {_numero(fila['hectareas'], 0, idioma)} |"
        )
    lineas += ["", t["h_inia"], "", t["p_inia"].format(estacion=inia), "", t["t_inia"], "|---|---|---|"]
    for fila in caso["lluvia_inia"]:
        lineas.append(
            f"| {fila['anio']} | {_numero(fila['lluvia_mm'], 1, idioma)} | "
            f"{_dias(fila['dias_con_dato'], fila['dias_del_periodo'], idioma)} |"
        )
    lineas += ["", t["h_inumet"], "", t["p_inumet"].format(estacion=inumet), "", t["t_inumet"], "|---|---|---|---|"]
    for fila in caso["lluvia_inumet"]:
        lineas.append(
            f"| {fila['anio']} | {_numero(fila['total_mm'], 1, idioma)} | {_numero(fila['piso_mm'], 1, idioma)} | "
            f"{_dias(fila['dias_con_dato'], fila['dias_del_periodo'], idioma)} |"
        )
    lineas += [
        "",
        t["h_pad"],
        "",
        t["p_pad"].format(
            celda=celda.get("id"),
            distancia=_numero(celda.get("distancia_km"), 2, idioma),
            lat=_numero(PUNTO[0], 2, idioma),
            lon=_numero(PUNTO[1], 2, idioma),
        ),
        "",
        f"| {t['t_pad_anio']} | " + " | ".join(t["meses"]) + f" | {t['t_pad_min']} |",
        "|" + "---|" * 14,
    ]
    for fila in caso["pad"]:
        minimo = (
            f"{fila['minimo']['mes']} ({_numero(fila['minimo']['valor'], 1, idioma)})"
            if fila["minimo"]
            else t["sin_dato"]
        )
        valores = " | ".join(_numero(valor, 1, idioma) for valor in fila["meses"])
        lineas.append(f"| {fila['anio']} | {valores} | {minimo} |")
    lineas += ["", t["h_limites"], ""]
    lineas += [f"- {limite.format(desde=desde)}" for limite in t["limites"]]
    lineas += ["", t["h_fuentes"], "", t["p_fuentes"], ""]
    lineas += [f"- `{fuente['herramienta']}` (`{fuente['clave']}`): {fuente['cita']}" for fuente in caso["fuentes"]]
    lineas += ["", t["h_repetir"], "", t["repetir"], ""]
    return "\n".join(lineas)


def main() -> None:
    import anyio

    caso = armar(anyio.run(recoger))
    for idioma, nombre in (("es", "demo-salto.md"), ("en", "demo-salto.en.md")):
        ruta = RAIZ / "docs" / nombre
        ruta.write_text(redactar(caso, idioma), encoding="utf-8", newline="\n")
        print(f"escrito {ruta.relative_to(RAIZ).as_posix()}")


if __name__ == "__main__":
    main()
