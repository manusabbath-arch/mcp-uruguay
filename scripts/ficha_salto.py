"""Ficha web de Salto: una página estática y citable con el caso de `demo_salto.py`.

    uv run python scripts/ficha_salto.py --version 2026-12-29

consulta las fuentes y escribe `docs/fichas/salto/2023-2025/<versión>/` con `index.html` y `datos.json`.
Una versión escrita no se pisa. Para mirar la página sin red, con respuestas ya guardadas:

    uv run python scripts/ficha_salto.py --version 2026-12-29 \
        --respuestas tests/fixtures/demo_salto_respuestas.json --destino <carpeta>

Las cifras son las de `demo_salto.armar`: acá no se calcula ninguna serie.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
import tempfile
from datetime import date
from html import escape
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import demo_salto  # noqa: E402

from mcp_uruguay import comercial  # noqa: E402

#: Donde quedan las versiones hechas con una consulta nueva.
DESTINO = demo_salto.RAIZ / "docs" / "fichas" / "salto" / f"{demo_salto.ANIOS[0]}-{demo_salto.ANIOS[-1]}"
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


def _archivos(procedencia: dict) -> list[dict]:
    """Nombre y huella de los archivos que sostienen la ficha, sin la ruta de la copia local.

    `clima` declara todos los años que leyó, desde 1970: acá van solo los de la ficha.
    """
    varios = procedencia.get("archivos")
    if varios:
        anios = tuple(f"_{anio}.csv" for anio in demo_salto.ANIOS)
        elegidos = [a for a in varios if a["archivo"].endswith(anios)]
    else:
        elegidos = [procedencia] if procedencia.get("sha256") else []
    return [{"nombre": a["archivo"].rsplit("/", 1)[-1], "sha256": a["sha256"]} for a in elegidos]


def _fuente(clave: str, herramienta: str, respuesta: dict) -> dict:
    """Atribución de una consulta. Lo que la respuesta no trae queda en `None`, y la ruta local no sale."""
    nota = comercial.NOTAS[herramienta]
    procedencia = (respuesta.get("procedencia") or [{}])[0]
    url, periodo, cita = procedencia.get("url"), procedencia.get("periodo"), respuesta.get("cita")
    if procedencia.get("archivos"):
        # La cita del servidor lleva la huella del primer archivo (1970), que no respalda estos años.
        cita = re.sub(r", sha256 \S+$", "", cita or "") or None
        periodo = periodo or f"{demo_salto.ANIOS[0]}/{demo_salto.ANIOS[-1]}"
    return {
        "clave": clave,
        "herramienta": herramienta,
        "proveedor": nota["proveedor"],
        "conjunto_url": DATASET + CONJUNTOS[herramienta],
        "archivo_url": url if url and "/download/" in url else None,
        "licencia": dict(nota["licencia"]),
        "cambios": nota["cambios"],
        "periodo": periodo,
        "descargado": respuesta.get("bajado"),
        "archivos": _archivos(procedencia),
        "cita": cita,
    }


def _avisos(clave: str, herramienta: str, respuesta: dict) -> list[str]:
    avisos = []
    if respuesta.get("desactualizado") or respuesta.get("copia_vencida"):
        avisos.append(
            f"{herramienta} ({clave}): la copia de la fuente está vencida; se bajó {respuesta.get('bajado')}."
        )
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


_ESTILO = """
:root{color-scheme:light dark;--bg:#fbfaf7;--surface:#fff;--ink:#14202b;--muted:#56636f;--line:#e3e1db;
--accent:#1f6fb2;--warn:#a4521b;--warn-soft:#fbeee3}
@media (prefers-color-scheme:dark){:root{--bg:#0f1418;--surface:#161d23;--ink:#e8ecef;--muted:#9aa7b2;
--line:#27313a;--accent:#6fb3ea;--warn:#e39a62;--warn-soft:#2b2018}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);
font:16px/1.6 system-ui,-apple-system,"Segoe UI",Roboto,"Helvetica Neue",Arial,sans-serif}
main,footer{max-width:820px;margin:0 auto;padding:0 20px}
main{padding-top:40px}
h1{font-size:clamp(28px,5vw,40px);line-height:1.15;margin:0 0 12px;letter-spacing:-.02em;text-wrap:balance}
h2{font-size:23px;line-height:1.25;margin:0 0 8px}
h3{font-size:17px;margin:0 0 6px}
p{margin:0 0 14px}
a{color:var(--accent)}
a:focus-visible,.tabla:focus-visible,summary:focus-visible{outline:2px solid var(--accent);outline-offset:3px}
section{padding:32px 0;border-top:1px solid var(--line)}
.meta,.nota,caption{color:var(--muted);font-size:15px}
nav ul{display:flex;flex-wrap:wrap;gap:4px 18px;list-style:none;margin:0 0 28px;padding:0}
nav a{display:inline-block;padding:8px 0}
.aviso{background:var(--warn-soft);border:1px solid var(--warn);border-radius:8px;padding:12px 16px;margin:0 0 20px}
.aviso p{margin:0}
.tabla{overflow-x:auto;margin:0 0 14px}
table{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums}
caption{text-align:left;padding:0 0 8px}
th,td{padding:8px 10px;border-bottom:1px solid var(--line);text-align:right;white-space:nowrap}
thead th{white-space:normal;vertical-align:bottom;font-size:14px}
th:first-child{text-align:left}
figure{margin:0 0 20px}
svg{display:block;width:100%;max-width:420px;height:auto}
svg text{fill:var(--ink);font:14px system-ui,-apple-system,"Segoe UI",Roboto,Arial,sans-serif}
svg .falta{fill:var(--muted)}
.barra{fill:var(--accent)}
.eje{stroke:var(--muted)}
.fuente{border-bottom:1px solid var(--line);padding:14px 0}
dl{display:grid;grid-template-columns:auto 1fr;gap:4px 14px;margin:8px 0 0;font-size:15px}
dt{color:var(--muted)}
dd{margin:0;overflow-wrap:anywhere}
@media (max-width:520px){dl{grid-template-columns:1fr}dd{margin-bottom:6px}}
summary{cursor:pointer;padding:8px 0}
footer{padding-top:24px;padding-bottom:48px;border-top:1px solid var(--line);color:var(--muted);font-size:15px}
""".strip()

_TEXTOS = demo_salto._TEXTOS["es"]
_MESES = (
    "enero",
    "febrero",
    "marzo",
    "abril",
    "mayo",
    "junio",
    "julio",
    "agosto",
    "setiembre",
    "octubre",
    "noviembre",
    "diciembre",
)
_SECCIONES = (
    ("arrendamiento", "Arrendamiento"),
    ("lluvia-inia", "Lluvia INIA"),
    ("lluvia-inumet", "Lluvia INUMET"),
    ("agua-suelo", "Agua en el suelo"),
    ("limites", "Límites"),
    ("fuentes", "Fuentes"),
    ("citar", "Citar"),
)


def _n(valor: float | int | None, decimales: int) -> str:
    return demo_salto._numero(valor, decimales, "es")


def _mes(periodo: str) -> str:
    """`2023-01` como «enero de 2023»."""
    anio, mes = periodo.split("-")
    return f"{_MESES[int(mes) - 1]} de {anio}"


def _dias(fila: dict) -> str:
    return demo_salto._dias(fila["dias_con_dato"], fila["dias_del_periodo"], "es")


def _grafico(filas: list[dict], campo: str, decimales: int, titulo: str) -> str:
    """Barras de una sola serie, con eje desde cero. Un año sin valor lleva texto y ninguna barra."""
    maximo = max((fila[campo] for fila in filas if fila[campo] is not None), default=None)
    ancho, base, alto = 340 / len(filas), 200, 160
    partes = []
    for i, fila in enumerate(filas):
        centro, valor = 10 + ancho * (i + 0.5), fila[campo]
        if valor is None:
            partes.append(f'<text class="falta" x="{centro:.0f}" y="{base - 10}" text-anchor="middle">sin dato</text>')
        else:
            h = alto * valor / maximo if maximo else 0
            partes.append(
                f'<rect class="barra" x="{centro - 36:.0f}" y="{base - h:.1f}" width="72" height="{h:.1f}"/>'
                f'<text x="{centro:.0f}" y="{base - h - 8:.1f}" text-anchor="middle">{_n(valor, decimales)}</text>'
            )
        partes.append(f'<text x="{centro:.0f}" y="{base + 22}" text-anchor="middle">{fila["anio"]}</text>')
    descripcion = "; ".join(f"{fila['anio']}: {_n(fila[campo], decimales)}" for fila in filas)
    return (
        f'<figure><figcaption class="nota">{escape(titulo)}</figcaption>'
        f'<svg viewBox="0 0 360 230" role="img" aria-label="{escape(titulo)}. {escape(descripcion)}.">'
        + "".join(partes)
        + f'<line class="eje" x1="10" y1="{base}" x2="350" y2="{base}"/></svg></figure>'
    )


def _tabla(titulo: str, columnas: list[str], filas: list[list]) -> str:
    cabeza = "".join(f'<th scope="col">{escape(c)}</th>' for c in columnas)
    cuerpo = "".join(
        f'<tr><th scope="row">{escape(str(fila[0]))}</th>'
        + "".join(f"<td>{escape(str(celda))}</td>" for celda in fila[1:])
        + "</tr>"
        for fila in filas
    )
    return (
        f'<div class="tabla" tabindex="0" role="region" aria-label="{escape(titulo)}"><table>'
        f"<caption>{escape(titulo)}</caption><thead><tr>{cabeza}</tr></thead><tbody>{cuerpo}</tbody></table></div>"
    )


def _seccion(ancla: str, titulo: str, *partes: str) -> str:
    return f'<section id="{ancla}">\n<h2>{escape(titulo)}</h2>\n' + "\n".join(partes) + "\n</section>"


def _p(texto: str, clase: str = "") -> str:
    return f'<p class="{clase}">{escape(texto)}</p>' if clase else f"<p>{escape(texto)}</p>"


def _enlace(url: str, texto: str) -> str:
    return f'<a href="{escape(url)}">{escape(texto)}</a>'


def _linea_fuente(d: dict, herramienta: str) -> str:
    """Quién publica la serie y cuándo se bajó, a la vista junto a la tabla."""
    fuentes = [f for f in d["fuentes"] if f["herramienta"] == herramienta]
    bajadas = ", ".join(sorted({f["descargado"][:10] for f in fuentes if f["descargado"]})) or "sin dato"
    enlace = _enlace(fuentes[0]["conjunto_url"], fuentes[0]["proveedor"])
    return f'<p class="nota">Fuente: {enlace}. Descarga: {escape(bajadas)}.</p>'


def _bloque_fuente(fuente: dict) -> str:
    falta = "no disponible en esta copia"
    archivos = "<br>".join(f"{escape(a['nombre'])}: {escape(a['sha256'] or falta)}" for a in fuente["archivos"])
    if fuente["archivo_url"]:
        descarga = _enlace(fuente["archivo_url"], "descargar de la fuente")
        archivos = f"{archivos}<br>{descarga}" if archivos else descarga
    campos = (
        ("Período", escape(fuente["periodo"] or falta)),
        ("Descarga", escape(fuente["descargado"] or falta)),
        ("Conjunto", _enlace(fuente["conjunto_url"], fuente["conjunto_url"].rsplit("/", 1)[1])),
        ("Archivo y SHA-256", archivos or falta),
        ("Licencia", _enlace(fuente["licencia"]["url"], fuente["licencia"]["nombre"])),
        ("Cambios", escape(fuente["cambios"])),
        ("Cita", escape(fuente["cita"] or falta)),
    )
    return (
        f'<div class="fuente"><h3>{escape(fuente["proveedor"])}</h3>'
        f'<p class="nota">Consulta {escape(fuente["herramienta"])} ({escape(fuente["clave"])})</p><dl>'
        + "".join(f"<dt>{nombre}</dt><dd>{valor}</dd>" for nombre, valor in campos)
        + "</dl></div>"
    )


def pagina(d: dict, prueba: bool = False) -> str:
    """La ficha como documento HTML completo, sin recursos externos ni scripts."""
    caso, t = d["caso"], _TEXTOS
    inia, inumet = str(caso["estaciones"]["inia"]), str(caso["estaciones"]["inumet"])
    celda = caso["celda"] or {}
    tierra, lluvia, pad = caso["tierra"], caso["lluvia_inia"], caso["pad"]
    completos = sum(1 for fila in caso["lluvia_inumet"] if fila["total_mm"] is not None)
    cita = (
        f"mcp-uruguay. {d['titulo']}. Ficha, versión {d['version']}. "
        "Datos de MGAP-DIEA, INIA-GRAS e INUMET, Catálogo de Datos Abiertos de Uruguay."
    )
    minimos = ", ".join(
        f"{_mes(fila['minimo']['mes'])} ({_n(fila['minimo']['valor'], 1)}\N{NO-BREAK SPACE}%)"
        if fila["minimo"]
        else f"{fila['anio']} (sin dato)"
        for fila in pad
    )
    avisos = [_p("Vista de prueba: no citar. Usa respuestas guardadas, no una consulta nueva.")] if prueba else []
    avisos += [_p(aviso) for aviso in d["avisos"]]
    resumen = (
        f"<li><strong>Arrendamiento</strong>, departamento de Salto, en USD corrientes por hectárea y por año: "
        f"{demo_salto._serie(tierra, 'precio_usd_ha', 2, 'es')}.</li>"
        f"<li><strong>Lluvia</strong> en {escape(inia)}, en milímetros por año: "
        f"{demo_salto._serie(lluvia, 'lluvia_mm', 1, 'es')}.</li>"
        f"<li><strong>Lluvia</strong> en {escape(inumet)}, de INUMET: {completos} de {len(caso['lluvia_inumet'])} años "
        "tienen todos sus días. Al resto le falta algún día y solo se conoce un piso.</li>"
        f"<li><strong>Agua disponible en el suelo</strong>, según un modelo: el mes más bajo de cada año fue "
        f"{escape(minimos)}.</li>"
    )
    secciones = [
        _seccion(
            "arrendamiento",
            "Arrendamiento de la tierra",
            _grafico(tierra, "precio_usd_ha", 2, "Precio, en USD corrientes por hectárea y por año"),
            _tabla(
                "Arrendamientos inscriptos en el departamento de Salto",
                ["Año", "USD corrientes por hectárea y por año", "Contratos", "Hectáreas"],
                [[f["anio"], _n(f["precio_usd_ha"], 2), _n(f["contratos"], 0), _n(f["hectareas"], 0)] for f in tierra],
            ),
            _linea_fuente(d, "precio_tierra"),
            _p(t["p_tierra"], "nota"),
        ),
        _seccion(
            "lluvia-inia",
            "Lluvia en la estación de INIA",
            _grafico(lluvia, "lluvia_mm", 1, "Lluvia anual, en milímetros"),
            _tabla(
                f"Lluvia medida en {inia}",
                ["Año", "Lluvia (mm)", "Días con dato"],
                [[f["anio"], _n(f["lluvia_mm"], 1), _dias(f)] for f in lluvia],
            ),
            _linea_fuente(d, "clima"),
            _p(t["p_inia"].format(estacion=inia), "nota"),
        ),
        _seccion(
            "lluvia-inumet",
            "Lluvia en la estación de INUMET",
            _tabla(
                f"Lluvia medida en {inumet}",
                ["Año", "Total del año (mm)", "Piso: suma de los días con dato (mm)", "Días con dato"],
                [[f["anio"], _n(f["total_mm"], 1), _n(f["piso_mm"], 1), _dias(f)] for f in caso["lluvia_inumet"]],
            ),
            _linea_fuente(d, "observaciones_inumet"),
            _p(t["p_inumet"].format(estacion=inumet), "nota"),
        ),
        _seccion(
            "agua-suelo",
            "Agua disponible en el suelo",
            _tabla(
                f"Promedio mensual de un modelo, en % del agua potencialmente disponible, celda {celda.get('id')}",
                ["Mes", *(str(f["anio"]) for f in pad)],
                [[mes, *(_n(f["meses"][i], 1) for f in pad)] for i, mes in enumerate(_MESES)],
            ),
            _linea_fuente(d, "balance_hidrico"),
            _p(
                t["p_pad"].format(
                    celda=celda.get("id"),
                    distancia=_n(celda.get("distancia_km"), 2),
                    lat=_n(demo_salto.PUNTO[0], 2),
                    lon=_n(demo_salto.PUNTO[1], 2),
                ),
                "nota",
            ),
        ),
        _seccion(
            "limites",
            "Qué no dice esta ficha",
            "<ul>"
            + "".join(f"<li>{escape(x.format(desde=d['periodo']['desde']))}</li>" for x in t["limites"])
            + "</ul>",
        ),
        _seccion(
            "fuentes",
            "Fuentes",
            _p("Una entrada por consulta. La descarga es cuándo se bajó la copia, no cuándo publicó el organismo."),
            "<details><summary>Ver las " + str(len(d["fuentes"])) + " consultas con su licencia y su huella</summary>",
            *(_bloque_fuente(fuente) for fuente in d["fuentes"]),
            "</details>",
        ),
        _seccion(
            "citar",
            "Cómo citar",
            _p(cita),
            '<p>Los mismos valores están en <a href="datos.json">datos.json</a>. Esta versión no se modifica: '
            "una actualización sale con otra fecha.</p>",
        ),
    ]
    navegacion = "".join(f'<li><a href="#{ancla}">{nombre}</a></li>' for ancla, nombre in _SECCIONES)
    return (
        '<!DOCTYPE html>\n<html lang="es">\n<head>\n<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        f"<title>{escape(d['titulo'])}</title>\n<style>\n{_ESTILO}\n</style>\n</head>\n<body>\n<main>\n"
        f"<h1>{escape(d['titulo'])}</h1>\n"
        f'<p class="meta">Datos de {d["periodo"]["desde"]} a {d["periodo"]["hasta"]}. '
        f"Versión de la ficha: {d['version']}.</p>\n"
        + (f'<div class="aviso" role="note">{"".join(avisos)}</div>\n' if avisos else "")
        + f"<ul>{resumen}</ul>\n{_p(t['r_cierre'])}\n"
        + f'<nav aria-label="Secciones"><ul>{navegacion}</ul></nav>\n'
        + "\n".join(secciones)
        + "\n</main>\n<footer>Este sitio no es oficial: ante una diferencia vale la cifra del organismo.</footer>\n"
        "</body>\n</html>\n"
    )


def escribir(respuestas: dict[str, dict], destino: Path, version: str, publicable: bool) -> Path:
    """Escribe `<destino>/<version>/` entera o nada. Una versión que ya existe se rechaza."""
    d = datos(respuestas, version)
    if publicable:
        # `clima` lee un archivo por año de la ficha; las demás consultas, uno.
        esperados = {"clima": len(demo_salto.ANIOS)}
        sin_huella = [
            f["clave"]
            for f in d["fuentes"]
            if len(f["archivos"]) != esperados.get(f["clave"], 1) or not all(a["sha256"] for a in f["archivos"])
        ]
        if sin_huella:
            raise ValueError(f"sin sha256 en {', '.join(sin_huella)}: la versión no se podría auditar")
    final = destino / d["version"]
    if final.exists():
        raise FileExistsError(f"la versión {d['version']} ya existe y no se pisa: usar otra fecha")
    destino.mkdir(parents=True, exist_ok=True)
    provisoria = Path(tempfile.mkdtemp(prefix=".ficha-", dir=destino))
    try:
        provisoria.chmod(0o755)
        contenido = {
            "index.html": pagina(d, prueba=not publicable),
            "datos.json": json.dumps(d, ensure_ascii=False, indent=1) + "\n",
        }
        for nombre, texto in contenido.items():
            (provisoria / nombre).write_text(texto, encoding="utf-8", newline="\n")
        os.rename(provisoria, final)
    except BaseException:
        shutil.rmtree(provisoria, ignore_errors=True)
        raise
    return final


def main(argumentos: list[str] | None = None) -> None:
    analizador = argparse.ArgumentParser(description="Escribe una versión de la ficha web de Salto.")
    analizador.add_argument("--version", required=True, help="fecha de la versión, AAAA-MM-DD")
    analizador.add_argument("--respuestas", type=Path, help="respuestas guardadas: genera una vista de prueba")
    analizador.add_argument("--destino", type=Path, help="carpeta donde se crea la versión")
    opciones = analizador.parse_args(argumentos)
    if opciones.respuestas:
        if not opciones.destino:
            analizador.error("--respuestas exige --destino: una vista de prueba no va con las versiones citables")
        respuestas = json.loads(opciones.respuestas.read_text(encoding="utf-8"))
    else:
        import anyio

        _version(opciones.version)  # antes de consultar las fuentes
        respuestas = anyio.run(demo_salto.recoger)
    print(f"escrito {escribir(respuestas, opciones.destino or DESTINO, opciones.version, not opciones.respuestas)}")


if __name__ == "__main__":
    main()
