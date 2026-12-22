"""El anclaje de cada caso a su fuente: el documento guardado, su hash y la cita literal.

La evaluación confirmaba cada cifra contra la página viva. Eso no se puede repetir: la
página cambia, se cae o bloquea, y el resultado de la comprobación depende del día. Un
anclaje es el documento tal como se lo bajó, guardado en `evals/fuentes/`, con su sha256
en el caso. La cita deja de ser una paráfrasis y pasa a ser un texto literal del
documento: el verificador la busca dentro del archivo guardado y falla si no está.

Cada fuente anclada dice en qué estado está:

- `anclada`: el documento está guardado y su cita literal se comprueba contra él.
- `pendiente`: la fuente existe pero no se pudo bajar (la red, el WAF). Se dice por qué.
- `sin_documento`: lo que se espera no sale de un documento sino de una regla o de un
  cálculo de la biblioteca, así que no hay documento que anclar. Se dice por qué.

Sin red y sin API keys: `python evals/anclajes.py` informa; el test corre lo mismo.
"""

from __future__ import annotations

import argparse
import hashlib
import html
import io
import json
import re
import sys
import unicodedata
from pathlib import Path
from typing import Optional

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent
FUENTES = AQUI / "fuentes"
PREGUNTAS = AQUI / "preguntas.json"
OBSERVATORIO = AQUI / "observatorio.json"

#: Los estados de un anclaje. `anclada` es el único que se puede verificar.
ESTADOS = ("anclada", "pendiente", "sin_documento")

#: Una cita literal más corta que esto no dice nada: es una palabra suelta, no una cita.
#: Las más cortas que quedan son filas de tabla («Total 3499451»).
LARGO_MINIMO = 10

#: Lo que no aporta texto: se borra antes de sacar las etiquetas.
SIN_TEXTO = re.compile(r"(?is)<(script|style|noscript)\b.*?</\1>")
#: Cada etiqueta se cambia por un espacio: si no, dos palabras de lados distintos quedan
#: pegadas y una cita que las separa por un espacio deja de estar en el texto.
ETIQUETA = re.compile(r"(?is)<[^>]+>")
#: Los escapes de cadena del JSON: `\u00e1` es una `á`, `\n` es un salto de línea.
ESCAPE_JSON = re.compile(r"\\u([0-9a-fA-F]{4})|\\(.)")


def sha256_de(cuerpo: bytes) -> str:
    """El hash del documento, que es lo que ata la cita al archivo."""
    return hashlib.sha256(cuerpo).hexdigest()


def decodificar(cuerpo: bytes) -> str:
    """El texto del archivo, con la codificación con que lo sirvió el sitio.

    Los sitios del Estado sirven algunos HTML en latin-1 aunque anuncien UTF-8: si el
    UTF-8 estricto no cierra, es latin-1. Un byte suelto no puede romper la cita.
    """
    try:
        return cuerpo.decode("utf-8")
    except UnicodeDecodeError:
        return cuerpo.decode("cp1252")


def texto_html(cuerpo: bytes) -> str:
    crudo = decodificar(cuerpo)
    crudo = SIN_TEXTO.sub(" ", crudo)
    return html.unescape(ETIQUETA.sub(" ", crudo))


def texto_pdf(cuerpo: bytes) -> str:
    from pypdf import PdfReader

    lector = PdfReader(io.BytesIO(cuerpo))
    return "\n".join(pagina.extract_text() or "" for pagina in lector.pages)


def texto_xlsx(cuerpo: bytes) -> str:
    import openpyxl

    libro = openpyxl.load_workbook(io.BytesIO(cuerpo), read_only=True, data_only=True)
    filas = []
    for hoja in libro.worksheets:
        # `max_col`: la planilla de ECH0013 declara 16.384 columnas y recorrerlas todas pide 1,8 GB
        # (medido el 2026-12-13). Las anclas de este repo usan las primeras columnas.
        for fila in hoja.iter_rows(max_col=64, values_only=True):
            filas.append(" ".join("" if celda is None else str(celda) for celda in fila))
    return "\n".join(filas)


def texto_json(cuerpo: bytes) -> str:
    """El JSON del documento, con sus escapes de cadena des-escapados.

    Un JSON crudo guarda las tildes como `\\u00e1`: el texto que se lee no es el que
    está en el archivo. Se des-escapan los escapes de cadena y nada más, así el texto
    conserva el formato del archivo y una cita se puede buscar en él tal cual.
    """
    crudo = decodificar(cuerpo)
    return ESCAPE_JSON.sub(
        lambda m: (
            chr(int(m.group(1), 16)) if m.group(1) else {"n": "\n", "r": "\r", "t": "\t"}.get(m.group(2), m.group(0))
        ),
        crudo,
    )


def texto_de(cuerpo: bytes, nombre: str) -> str:
    """El texto legible del documento, según el tipo de archivo."""
    if cuerpo[:5] == b"%PDF-":
        return texto_pdf(cuerpo)
    if nombre.endswith(".xlsx"):
        return texto_xlsx(cuerpo)
    if nombre.endswith(".json"):
        return texto_json(cuerpo)
    if nombre.endswith((".md", ".txt")):
        return decodificar(cuerpo)
    return texto_html(cuerpo)


def texto_de_archivo(ruta: Path) -> str:
    return texto_de(ruta.read_bytes(), ruta.name)


def normalizar(texto: str) -> str:
    """El texto con que se coteja una cita: sin mayúsculas, sin tildes y sin espacios de más.

    Las tildes y las mayúsculas no cambian lo que se afirma; los espacios sí (en un PDF
    la misma frase puede cortar en varias líneas), pero se colapsan a uno.
    """
    texto = texto.replace("\xa0", " ").replace("​", "").replace("﻿", "")
    texto = unicodedata.normalize("NFKD", texto)
    texto = "".join(caracter for caracter in texto if not unicodedata.combining(caracter))
    return re.sub(r"\s+", " ", texto).casefold().strip()


def casos_de(archivo: Path) -> list[dict]:
    """Los casos de un banco de preguntas."""
    return json.loads(archivo.read_text(encoding="utf-8"))["preguntas"]


def anclajes_de(caso: dict) -> list[tuple[str, dict]]:
    """Las anclas de un caso, con el nombre del sitio al que pertenecen.

    La ancla de `fuente` es la de su `cita`; la de cada insumo, la de la cita del insumo.
    """
    fuente = caso.get("fuente", {})
    anclas = []
    if "anclaje" in fuente:
        anclas.append(("fuente", fuente["anclaje"]))
    for i, insumo in enumerate(fuente.get("insumos", []) or []):
        if "anclaje" in insumo:
            anclas.append((f"insumo {i}", insumo["anclaje"]))
    if "anclaje" in fuente.get("fuente_primaria", {}):
        anclas.append(("fuente primaria", fuente["fuente_primaria"]["anclaje"]))
    return anclas


def verificar_anclaje(anclaje: dict, donde: str) -> dict:
    """El estado de un anclaje: si está bien, y por qué si no.

    Falla (devuelve `detalle` con el motivo) cuando el estado no es conocido, cuando
    falta el motivo de los que no se anclan, cuando el documento no está, cuando su
    sha256 no es el anotado, o cuando la cita literal no está en su texto.
    """
    estado = anclaje.get("estado")
    resultado = {"donde": donde, "estado": estado, "detalle": ""}
    if estado not in ESTADOS:
        resultado["detalle"] = f"anclaje sin estado conocido: {estado!r}"
        return resultado
    if estado != "anclada":
        if not anclaje.get("motivo"):
            resultado["detalle"] = f"anclaje {estado} sin motivo"
            return resultado
        resultado["detalle"] = "ok"
        return resultado
    nombre = anclaje.get("archivo")
    if not nombre:
        resultado["detalle"] = "anclaje anclada sin archivo"
        return resultado
    ruta = RAIZ / nombre
    if not ruta.is_file():
        resultado["detalle"] = f"no está el archivo {nombre}"
        return resultado
    cuerpo = ruta.read_bytes()
    if sha256_de(cuerpo) != anclaje.get("sha256"):
        resultado["detalle"] = "el sha256 del archivo no es el anotado"
        return resultado
    literal = anclaje.get("literal")
    if not literal:
        resultado["detalle"] = "la cita literal está vacía"
        return resultado
    if len(normalizar(literal)) < LARGO_MINIMO:
        resultado["detalle"] = f"la cita literal es más corta que {LARGO_MINIMO} caracteres"
        return resultado
    if normalizar(literal) not in normalizar(texto_de(cuerpo, ruta.name)):
        resultado["detalle"] = "la cita literal no está en el texto del archivo"
        return resultado
    resultado["detalle"] = "ok"
    return resultado


def verificar_caso(caso: dict) -> list[dict]:
    """Los resultados de las anclas de un caso."""
    return [verificar_anclaje(anclaje, f"{caso.get('id', '?')} ({donde})") for donde, anclaje in anclajes_de(caso)]


def verificar(archivos: Optional[list[Path]] = None) -> list[dict]:
    """El estado del anclaje de cada caso de los bancos dados."""
    archivos = archivos or [PREGUNTAS, OBSERVATORIO]
    estados = []
    for archivo in archivos:
        for caso in casos_de(archivo):
            estados.extend(verificar_caso(caso))
    return estados


def fallan(estados: list[dict]) -> list[dict]:
    """Los anclajes que no están bien."""
    return [e for e in estados if e["detalle"] != "ok"]


def main(argv: Optional[list[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--archivo", action="append", type=Path, help="banco a verificar (por defecto, los dos)")
    args = ap.parse_args(argv)
    estados = verificar(args.archivo)
    for estado in estados:
        print(f"{estado['estado']:<14} {estado['donde']:<58} {estado['detalle']}")
    cuentas: dict[str, int] = {}
    for estado in estados:
        cuentas[estado["estado"]] = cuentas.get(estado["estado"], 0) + 1
    print("\n" + ", ".join(f"{k}: {v}" for k, v in sorted(cuentas.items())))
    malos = fallan(estados)
    if malos:
        print(f"\n{len(malos)} anclajes rotos", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
