"""Re-corre las cinco preguntas del benchmark Evidence Engineering contra el endpoint público.

    uv run python scripts/benchmark_evidence.py [--url https://mcp.cuantocuestauruguay.com/mcp]

Verifica los **invariantes estructurales**, no los números congelados (que cambian cuando la fuente
publica datos nuevos): que el lector acepte los dos separadores decimales de OSE, que el CRA rechace
un período no anual, que el balance hídrico no devuelva un año a medias en silencio, etc. Es el
complemento vivo de `docs/evidence-engineering/`, que documenta los números de una corrida fechada.

Usa red, así que **no** entra en el `pytest` del CI (`verificar` corre sin red): se invoca a mano o
desde una tarea programada. Sale 0 si pasan todos los invariantes, 1 si alguno falla.
"""

from __future__ import annotations

import argparse
import sys
import time

import anyio
from mcp import Client

URL_POR_DEFECTO = "https://mcp.cuantocuestauruguay.com/mcp"


def _texto(resultado) -> str:
    """El texto de la respuesta (ahí vienen los avisos y los rechazos del lector)."""
    return " · ".join(b.text for b in resultado.content if getattr(b, "text", None))


def _sha256(datos) -> str:
    """Primeros 8 caracteres de cada sha256 de la procedencia, separados por coma."""
    bloques = (datos or {}).get("procedencia", [])
    huellas = [b.get("sha256", "")[:8] for b in bloques if b.get("sha256")]
    return ",".join(h for h in huellas) or "sin-archivo"


async def _llamar(cliente, nombre: str, args: dict, plazo: float = 60.0):
    with anyio.fail_after(plazo):
        return await cliente.call_tool(nombre, args)


async def _cheques_ose(cliente):
    """El separador decimal cambia por localidad; ninguno de los dos puede perderse."""
    r = await _llamar(cliente, "calidad_agua", {})
    if r.is_error:
        yield False, f"calidad_agua() error: {_texto(r)}"
        return
    localidades = len(r.structured_content["localidades"])
    yield localidades >= 40, f"{localidades} localidades (esperado ≥ 40)"
    for nombre, separador in (("Montevideo", "punto"), ("Salto", "coma")):
        r2 = await _llamar(cliente, "calidad_agua", {"localidad": nombre, "parametro": "ph"})
        if r2.is_error:
            yield False, f"{nombre} (predomina {separador}) rechaza: {_texto(r2)}"
            continue
        datos = r2.structured_content
        minimos: list[float] = []
        maximos: list[float] = []
        exactos = 0
        for t in datos.get("trimestres", []):
            for n in t.get("numericos", []):
                if n.get("parametro", "").upper() != "PH":
                    continue
                exactos += n.get("exactos", 0)
                if n.get("min_exacto") is not None:
                    minimos.append(n["min_exacto"])
                if n.get("max_exacto") is not None:
                    maximos.append(n["max_exacto"])
        ok = exactos > 0 and minimos and maximos and all(0 <= v <= 14 for v in minimos + maximos)
        rango = f"{min(minimos)}..{max(maximos)}" if minimos else "sin-dato"
        yield ok, f"{nombre} (predomina {separador}) pH: {exactos} exactos en {rango}"


async def _cheques_hacienda(cliente):
    """El precio es USD corriente: no pesos ni descuenta inflación."""
    r = await _llamar(cliente, "precio_hacienda", {"categoria": "novillo"})
    if r.is_error:
        yield False, f"precio_hacienda error: {_texto(r)}"
        return
    datos = r.structured_content
    yield datos["unidad"].startswith("USD"), f"unidad declara {datos['unidad']!r}"
    yield len(datos["meses"]) >= 11, f"{len(datos['meses'])} meses (esperado ≥ 11)"
    yield "descuentan inflación" in datos["nota"], "la nota avisa que no deflacta"
    yield _sha256(datos) != "sin-archivo", f"procedencia con sha256 {_sha256(datos)}"


async def _cheques_rio(cliente):
    """La altura cruda no significa nada: hace falta la comparación estacional."""
    r = await _llamar(cliente, "nivel_rio_comparado", {"estacion": "Salto", "dias": 7})
    if r.is_error:
        yield False, f"nivel_rio_comparado error: {_texto(r)}"
        return
    datos = r.structured_content
    pos = datos["posicion"]
    yield (
        isinstance(pos, dict) and 1 <= pos["lugar"] <= pos["de"],
        (f"posicion {pos['lugar']} de {pos['de']} ({pos['orden']})"),
    )
    media = datos["actual"]["media"]
    yield media > 0, f"media de la ventana {media} m > 0"
    yield len(datos["anios_anteriores"]) >= 8, f"{len(datos['anios_anteriores'])} años anteriores"
    r2 = await _llamar(cliente, "nivel_rio", {"estacion": "Salto"})
    if r2.is_error:
        yield False, f"nivel_rio error: {_texto(r2)}"
        return
    cob = r2.structured_content["cobertura"]
    yield cob["con_H"] > 0, f"cobertura con_H {cob['con_H']}/{cob['esperadas']}"


async def _cheques_alquiler(cliente):
    """El CRA es un coeficiente anual: un período no anual se rechaza, no se estima."""
    mal = await _llamar(
        cliente, "ajuste_alquiler", {"monto": 30000, "desde": "2025-01", "hasta": "ultimo", "indice": "cra"}
    )
    yield mal.is_error, f"período no anual rechazado: {_texto(mal)[:80]}"
    bien = await _llamar(
        cliente, "ajuste_alquiler", {"monto": 30000, "desde": "2025-11", "hasta": "ultimo", "indice": "cra"}
    )
    if bien.is_error:
        yield False, f"CRA anual error: {_texto(bien)}"
    else:
        datos = bien.structured_content
        yield datos["factor"] > 0, f"factor {datos['factor']} · decreto {datos['valor_final']['decretos']}"


async def _cheques_agro(cliente):
    """El IBH es un modelo por celda; un año incompleto no se devuelve a medias en silencio."""
    r = await _llamar(cliente, "balance_hidrico", {"lat": -34.3, "lon": -56.5, "variable": "ibh", "anio": 2025})
    if r.is_error:
        yield False, f"ibh 2025 error: {_texto(r)}"
    else:
        yield len(r.structured_content["meses"]) == 12, f"ibh 2025 devuelve {len(r.structured_content['meses'])} meses"
    actual = time.localtime().tm_year
    r2 = await _llamar(cliente, "balance_hidrico", {"lat": -34.3, "lon": -56.5, "variable": "ibh", "anio": actual})
    if r2.is_error:
        yield "se esperaban" in _texto(r2), f"ibh {actual} incompleto rechazado con motivo"
    else:
        yield True, f"ibh {actual} ya cerrado: {len(r2.structured_content['meses'])} meses"
    r3 = await _llamar(cliente, "remision_leche", {})
    if r3.is_error:
        yield False, f"remision_leche error: {_texto(r3)}"
    else:
        litros = [m["litros"] for m in r3.structured_content["meses"]]
        yield all(v > 0 for v in litros), f"remisión {len(litros)} meses, todos > 0"


PREGUNTAS = [
    ("01", "OSE: separador decimal por localidad", _cheques_ose),
    ("02", "Hacienda: USD corriente, no pesos reales", _cheques_hacienda),
    ("03", "Río: comparación estacional, no altura cruda", _cheques_rio),
    ("04", "Alquiler: CRA anual, rechaza lo que no es anual", _cheques_alquiler),
    ("05", "Agro: IBH de celda, año incompleto se rechaza", _cheques_agro),
]


async def correr(url: str) -> int:
    fallos = 0
    total = 0
    async with Client(url) as cliente:
        for pid, titulo, cheques in PREGUNTAS:
            print(f"\n[{pid}] {titulo}", flush=True)
            async for ok, detalle in cheques(cliente):
                total += 1
                if not ok:
                    fallos += 1
                print(f"  {'✓' if ok else '✗'} {detalle}", flush=True)
    print(f"\n{total - fallos}/{total} invariantes pasan", flush=True)
    return 1 if fallos else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--url", default=URL_POR_DEFECTO, help="URL Streamable HTTP del servidor")
    return anyio.run(correr, ap.parse_args(argv).url)


if __name__ == "__main__":
    sys.exit(main())
