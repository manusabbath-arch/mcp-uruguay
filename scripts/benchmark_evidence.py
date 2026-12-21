"""Re-corre las diez preguntas del benchmark Evidence Engineering contra el endpoint público.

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
import datetime as dt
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


def _ultimo_sabado() -> str:
    """La fecha del sábado más reciente, para probar que el BCU no publica ese día."""
    hoy = dt.date.today()
    return (hoy - dt.timedelta(days=(hoy.weekday() - 5) % 7)).isoformat()


async def _cheques_feriados(cliente):
    """Solo cinco feriados son de pago; el resto es laborable."""
    r = await _llamar(cliente, "feriados", {"anio": 2026})
    if r.is_error:
        yield False, f"feriados error: {_texto(r)}"
        return
    datos = r.structured_content
    pagos = [f for f in datos["feriados"] if f["tipo"] == "pago"]
    laborables = [f for f in datos["feriados"] if f["tipo"] == "laborable"]
    yield len(pagos) == 5, f"{len(pagos)} feriados 'pago' (la Ley 12.590 fija 5)"
    yield len(laborables) >= 10, f"{len(laborables)} feriados 'laborable'"
    yield (
        all("trasladado" in f and "fecha_original" in f for f in datos["feriados"]),
        ("cada feriado declara `trasladado` y `fecha_original`"),
    )


async def _cheques_leche(cliente):
    """La grasa y la proteína son fracciones (0..1), no porcentajes."""
    r = await _llamar(cliente, "remision_leche", {})
    if r.is_error:
        yield False, f"remision_leche error: {_texto(r)}"
        return
    datos = r.structured_content
    mes = datos["meses"][-1]
    yield (
        0 < mes["grasa"] < 1 and 0 < mes["proteina"] < 1,
        (f"grasa {mes['grasa']:.4f} y proteína {mes['proteina']:.4f} son fracciones (0..1)"),
    )
    yield "fracciones" in datos["nota"], "la nota aclara que son fracciones, no porcentajes"
    yield "no una medición aparte" in datos["nota"], "sólidos declarados como cuenta, no medición"


async def _cheques_cotizacion(cliente):
    """El sábado no hay publicación: valor null, y con hacia_atras declara qué día usó."""
    sabado = _ultimo_sabado()
    r = await _llamar(cliente, "cotizacion", {"moneda": "USD", "fecha": sabado})
    if r.is_error:
        yield False, f"cotizacion error: {_texto(r)}"
        return
    datos = r.structured_content
    yield (
        datos["valor_en_pesos"] is None and datos["fecha_cotizacion"] is None,
        (f"{sabado} (sábado): valor y fecha_cotizacion null, no inventa"),
    )
    r2 = await _llamar(cliente, "cotizacion", {"moneda": "USD", "fecha": sabado, "hacia_atras": True})
    if r2.is_error:
        yield False, f"cotizacion hacia_atras error: {_texto(r2)}"
        return
    d2 = r2.structured_content
    yield (
        d2["valor_en_pesos"] > 0 and d2["fecha_cotizacion"] < sabado,
        (f"hacia_atras usa {d2['fecha_cotizacion']} = {d2['valor_en_pesos']}"),
    )


async def _cheques_clima(cliente):
    """La lluvia se suma y la temperatura se promedia; un día faltante deja la lluvia en null."""
    r = await _llamar(cliente, "clima", {"agregacion": "mes", "desde": "2026-07", "hasta": "2026-07"})
    if r.is_error:
        yield False, f"clima error: {_texto(r)}"
        return
    datos = r.structured_content
    periodo = datos["periodos"][0]
    yield (
        periodo["lluvia_mm"] is not None and periodo["lluvia_mm"] > 0,
        (f"lluvia de julio suma {periodo['lluvia_mm']} mm"),
    )
    yield (
        "suma" in datos["nota"] and "promedia" in datos["nota"],
        ("la nota dice que la lluvia suma y la temperatura promedia"),
    )


async def _cheques_documento(cliente):
    """Un DV válido es solo aritmética: no prueba existencia ni inscripción."""
    r = await _llamar(cliente, "validar_documento", {"numero": "1.234.567-2", "tipo": "ci"})
    if r.is_error:
        yield False, f"validar_documento error: {_texto(r)}"
        return
    d = r.structured_content
    yield (
        d["valido"] is True and d["normalizado"] == "12345672",
        (f"CI 1.234.567-2 válida (normalizada {d['normalizado']})"),
    )
    r2 = await _llamar(cliente, "validar_documento", {"numero": "1.234.567-3", "tipo": "ci"})
    if r2.is_error:
        yield False, f"validar_documento error: {_texto(r2)}"
        return
    d2 = r2.structured_content
    yield d2["valido"] is False and d2["estado"] == "dv_no_valida", (f"CI 1.234.567-3 rechazada ({d2['estado']})")
    yield "no inscripción ante DGI" in d["nota"], "la nota aclara que no verifica DGI"


PREGUNTAS = [
    ("01", "OSE: separador decimal por localidad", _cheques_ose),
    ("02", "Hacienda: USD corriente, no pesos reales", _cheques_hacienda),
    ("03", "Río: comparación estacional, no altura cruda", _cheques_rio),
    ("04", "Alquiler: CRA anual, rechaza lo que no es anual", _cheques_alquiler),
    ("05", "Agro: IBH de celda, año incompleto se rechaza", _cheques_agro),
    ("06", "Feriados: pago vs laborable", _cheques_feriados),
    ("07", "Leche: fracciones, no porcentajes", _cheques_leche),
    ("08", "BCU: el sábado no hay cotización", _cheques_cotizacion),
    ("09", "Clima: la lluvia suma, la temperatura promedia", _cheques_clima),
    ("10", "Documento: DV válido ≠ persona real", _cheques_documento),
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
