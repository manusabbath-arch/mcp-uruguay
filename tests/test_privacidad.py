"""El servidor es público: nada versionado cita internos de un proyecto privado.

La regla existe porque el incumplimiento pasó: la primera versión de un documento del repo hermano
(`uy-datos-abiertos`) citaba rutas, scripts y datos operativos del proyecto privado que motivó estos
lectores. Una revisión humana lo encontró y el documento se reescribió. Esto lo vuelve mecánico.

**La guarda no puede publicar lo que protege.** Por eso acá solo están las formas genéricas (rutas
absolutas de una máquina). Los nombres específicos de lo privado —carpetas, documentos, sistemas— van
en `.privacidad-local`, un archivo que git ignora: una línea por forma, `expresión<TAB>qué es`. Si el
archivo existe, se verifican también; en un clon sin él, solo las genéricas. Una versión anterior de
esta guarda listaba esos nombres en este mismo archivo, que se iba a publicar.

**Atrapa la forma, no el sentido.** Un dato del negocio contado con otras palabras no se detecta, y
los nombres de personas y empresas no se listan en ningún lado. La revisión humana no se reemplaza.

**La segunda guarda: datos personales.** Lo de arriba caza los *internos* de un proyecto. Esta
mide otra cosa: que lo versionado no traiga el correo o el documento de *alguien*. Un RUT o una CI
pueden identificar a una persona. La guarda busca dos formas, no una lista de valores:

- un **correo** (usuario, arroba y dominio), y
- un **número de documento** con **dígito verificador válido**: ocho dígitos para una CI (pesos
  2,9,8,7,6,3,4) o once o doce para un RUT (pesos 4,3,2,9,8,7,6,5,4,3,2, módulo 11).

El dígito verificador es lo que separa un documento de un número cualquiera: la mayoría de los
números de ocho o doce dígitos no cierra. Es la misma aritmética que `uydatos.rut` usa, así que
esta guarda y la herramienta `validar_documento` coinciden por construcción. El precio de esa
aritmética es que un número suelto de ocho dígitos tiene una de cada diez chances de pasar: por eso
el allowlist existe y por eso un hallazgo se revisa a mano.

**El allowlist es de ejemplos, no de excepciones.** Los permitidos son los **sintéticos** que el
repo ya publica a propósito (la CI y el RUT del README de `uydatos`, el RUT del fixture de
compras, el correo del repo de prueba de git). Cada uno dice de dónde sale. Lo que no está en la
lista se reporta, y el hallazgo dice **dónde** y **qué clase** es, nunca el valor: publicarlo en
la salida de un CI público sería publicar el dato que se acaba de encontrar.

**Los documentos de terceros se guardan tal como se bajaron.** `evals/fuentes/` conserva byte a byte las
páginas y catálogos que respaldan cada cifra de la evaluación: su sha256 ata la cita al archivo, y
editarlos rompería esa cadena. Esas páginas traen cosas que la guarda mira: contactos de las propias
fuentes (casillas institucionales del catálogo, correos de redacción y firmas de periodistas que el
sitio publica) y números de ocho cifras que cierran el verificador por azar (tamaños, ids, fechas,
teléfonos de organismos). Cada uno está revisado y entra en `TERCEROS`, contado por archivo y clase:
una página nueva, o una cuenta que sube, falla. No es un permiso para versionar datos personales: un
documento que se agregue ahí tiene que ser público en su origen y necesario como evidencia.

**Lo pendiente no es lo permitido.** Un documento que ya estaba versionado y que nadie confirmó como
sintético no entra al allowlist: queda en `PENDIENTES`, contado por archivo y clase. La cuenta es
exacta, así que uno nuevo en ese archivo falla, y quitar el viejo obliga a borrar la entrada.
"""

from __future__ import annotations

import re
import subprocess
from collections import Counter
from pathlib import Path, PurePath, PureWindowsPath

import pytest
from uydatos import rut

RAIZ = Path(__file__).resolve().parent.parent
ESTE = Path(__file__).resolve()
LOCAL = RAIZ / ".privacidad-local"

# Las únicas formas que se pueden escribir acá: no dicen nada de nadie.
GENERICAS = {
    r"[A-Za-z]:[\\/]Users[\\/]": "una ruta de Windows de una máquina",
    r"/c/Users/": "una ruta de MSYS de una máquina",
}

#: Un correo electrónico. El TLD tiene que ser de letras: `mcpb@2.1.2` y `accion@3d3c42e5` (un pin
#: de GitHub) no son correos.
CORREO = re.compile(
    r"(?<![A-Za-z0-9._%+\-])[A-Za-z0-9._%+\-]+@"
    r"[A-Za-z0-9\-]+(?:\.[A-Za-z0-9\-]+)*\.[A-Za-z]{2,}(?![A-Za-z0-9\-])"
)

#: Un documento con separadores de presentación: puntos cada tres cifras y guion antes del verificador.
DOCUMENTO_PRESENTADO = re.compile(r"(?<![\w.])\d{1,3}(?:\.\d{3}){1,3}-\d{1,2}(?!\w|\.\d)")

#: Un documento pelado: ocho dígitos (cédula) u once o doce (RUT; el de once es el que llega sin el
#: cero inicial cuando Excel se come un dígito).
DOCUMENTO_PELO = re.compile(r"(?<![\w.])\d{8}(?!\w|\.\d)|(?<![\w.])\d{11,12}(?!\w|\.\d)")

#: Los ejemplos sintéticos que el repo publica a propósito, con su origen. La clave es el valor
#: **normalizado** (los dígitos, sin separadores): la CI con puntos y la misma sin puntos son una.
#:
#: Lo que no está acá se reporta. El allowlist es corto a propósito: cada línea es un ejemplo que
#: alguien revisó, con el motivo por el que es sintético.
PERMITIDOS = {
    "12345672": "la CI 1.234.567-2 del README de uydatos (validar_ci)",
    "012345678919": "el RUT del README de uydatos (el que Excel deja sin el cero inicial)",
    "210000000019": "el RUT del fixture de compras: 'PERSONA FISICA DE PRUEBA'",
    "prueba@example.invalid": "el correo del repo de prueba de git (tests/test_sesiones.py)",
    "000000000000": "el cero normalizado de validar_documento (tests/test_validar_documento_stdio.py): no es de nadie",
    "11111111": "la CI 1.111.111-1 del harness de evidencia (scripts/benchmark_evidence.py): es de unos, no de nadie",
}

#: Hallazgos conocidos y **sin revisar**: `(archivo, clase) -> cuántos`. No son sintéticos
#: confirmados; una persona tiene que decidir si se reemplazan.
PENDIENTES = {
    ("tests/test_sinred.py", "rut"): 2,
}

#: Documentos de terceros guardados byte a byte (ver arriba): `(archivo, clase) -> cuántos`, con la
#: clase `correo`, `ci` o `rut`. Revisados: los correos son contactos que la fuente misma publica y los
#: números son tamaños, ids, fechas o teléfonos que no son de una persona.
TERCEROS: dict[tuple[str, str], int] = {
    ("evals/fuentes/bloomberglinea-ipc-argentina-2024.html", "ci"): 6,
    ("evals/fuentes/bloomberglinea-ipc-argentina-2024.html", "correo"): 12,
    ("evals/fuentes/catalogo-acce-compras-estatales.json", "correo"): 2,
    ("evals/fuentes/catalogo-ancap-precio-combustible-pe.json", "correo"): 2,
    ("evals/fuentes/catalogo-arce-datos-historicos-de-compras.json", "ci"): 1,
    ("evals/fuentes/catalogo-arce-datos-historicos-de-compras.json", "correo"): 2,
    ("evals/fuentes/catalogo-calidad-de-agua.json", "correo"): 2,
    ("evals/fuentes/catalogo-ide-cuencas-hidrograficas.json", "ci"): 1,
    ("evals/fuentes/catalogo-ide-cuencas-hidrograficas.json", "correo"): 2,
    ("evals/fuentes/catalogo-ide-hidrografia-nacional-y-urbana.json", "correo"): 2,
    ("evals/fuentes/catalogo-inia-precipitacion-temps-extremas-sg.json", "correo"): 2,
    ("evals/fuentes/catalogo-intendencia-de-san-jose-mapa-social-de-san-jose.json", "correo"): 2,
    (
        "evals/fuentes/catalogo-inumet-observaciones-meteorologicas-precipitacion-puntual-en-el-uruguay.json",
        "correo",
    ): 2,
    ("evals/fuentes/cronista-ipc-argentina-2023.html", "ci"): 31,
    ("evals/fuentes/cronista-ipc-argentina-2023.html", "correo"): 40,
    ("evals/fuentes/investnews-ipca-brasil-2023.html", "correo"): 3,
    ("evals/fuentes/ose-calidad-de-agua-package.json", "correo"): 2,
    ("evals/fuentes/subrayado-balotaje-2024.html", "ci"): 1,
}

#: Todo lo conocido, sin revisar o revisado: la guarda cuenta contra esta unión.
CONOCIDOS = {**PENDIENTES, **TERCEROS}


def _hay_git() -> bool:
    try:
        subprocess.run(["git", "rev-parse", "--git-dir"], cwd=RAIZ, capture_output=True, check=True)
    except (OSError, subprocess.CalledProcessError):
        return False
    return True


if not _hay_git():  # pragma: no cover - en un sdist no hay .git
    pytest.skip("sin git no se puede saber qué está versionado", allow_module_level=True)


def formas() -> dict[str, str]:
    """Las genéricas, más las de `.privacidad-local` si existe en esta máquina."""
    todas = dict(GENERICAS)
    if LOCAL.is_file():
        for linea in LOCAL.read_text(encoding="utf-8").splitlines():
            if linea.strip() and not linea.startswith("#"):
                expresion, _, que_es = linea.partition("\t")
                todas[expresion.strip()] = que_es.strip() or "una forma privada"
    return todas


def archivos_versionados() -> list[Path]:
    """Lo que git tiene versionado. Es la lista que importa: lo demás no se publica."""
    crudo = subprocess.run(["git", "ls-files", "-z"], cwd=RAIZ, capture_output=True, check=True).stdout
    return [RAIZ / nombre for nombre in crudo.decode().split("\0") if nombre]


def _relativo(ruta: PurePath, raiz: PurePath) -> str:
    """La ruta de un archivo respecto de la raíz, siempre con `/`: es la clave de los registros."""
    return ruta.relative_to(raiz).as_posix()


def _digitos(texto: str) -> str:
    return re.sub(r"\D", "", texto)


def correos_de(texto: str) -> list[str]:
    """Los correos del texto."""
    return [m.group(0) for m in CORREO.finditer(texto)]


def documentos_de(texto: str) -> list[tuple[str, str]]:
    """Los documentos con dígito verificador válido del texto: `(clase, valor normalizado)`.

    La clase es `ci` o `rut`; el valor son los dígitos normalizados (el RUT siempre con sus doce
    cifras, la cédula con sus ocho).
    """
    encontrados: list[tuple[str, str]] = []
    candidatos = [m.group(0) for m in DOCUMENTO_PRESENTADO.finditer(texto)]
    candidatos += [m.group(0) for m in DOCUMENTO_PELO.finditer(texto)]
    for candidato in candidatos:
        digitos = _digitos(candidato)
        if len(digitos) == 8:
            estado, _ = rut.validar_ci(digitos)
            if estado == "valido":
                encontrados.append(("ci", digitos))
        elif len(digitos) in (11, 12):
            estado, normalizado = rut.validar_rut(digitos)
            if estado in ("valido", "dv_ok_estructura_rara"):
                encontrados.append(("rut", normalizado or digitos))
    return encontrados


def test_el_archivo_local_no_se_versiona():
    """Si `.privacidad-local` se versionara, se publicaría todo lo que protege."""
    ignorado = subprocess.run(["git", "check-ignore", "-q", ".privacidad-local"], cwd=RAIZ)
    assert ignorado.returncode == 0, ".privacidad-local tiene que estar en .gitignore"
    assert LOCAL not in archivos_versionados()


def test_ningun_archivo_versionado_cita_internos() -> None:
    hallazgos = []
    compiladas = [(re.compile(f), que_es) for f, que_es in sorted(formas().items())]
    for ruta in archivos_versionados():
        if ruta == ESTE or not ruta.is_file():
            continue
        try:
            texto = ruta.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue  # binario, o algo que no es texto: acá no hay nada que citar
        for numero, linea in enumerate(texto.splitlines(), 1):
            for patron, que_es in compiladas:
                if patron.search(linea):
                    hallazgos.append(f"  {ruta.relative_to(RAIZ)}:{numero}: {que_es}")
    # El hallazgo dice el archivo, la línea y qué clase de interno es, pero no la línea: mostrarla en
    # la salida de un CI público sería publicar lo que se encontró.
    assert not hallazgos, "este paquete es público y hay internos en archivos versionados:\n" + "\n".join(hallazgos)


def test_el_canario_se_detecta() -> None:
    """Una guarda que no encuentra nada pasa siempre. El canario prueba que la guarda mira.

    Se arma en memoria y no se escribe en ningún archivo: un canario versionado sería un
    hallazgo más, y este repo no publica datos personales ni siquiera para probar su guarda.
    """
    correo = "canario" + "@" + "ejemplo.invalid"
    cuerpo = "21" + "0" * 9
    documento = cuerpo + str(rut.dv_rut(cuerpo))

    assert correos_de(correo) == [correo]
    assert ("rut", documento) in documentos_de(documento)

    cedula = "1" * 7
    cedula += str(rut.dv_ci(cedula))
    presentada = f"{cedula[0]}.{cedula[1:4]}.{cedula[4:7]}-{cedula[7]}"
    # Al final de una oración también: el punto que cierra no es parte del número.
    for forma in (cedula, presentada, f"{cedula}.", f"{presentada}."):
        assert documentos_de(forma) == [("ci", cedula)]


def test_ningun_dato_personal_versionado() -> None:
    """Ningún archivo versionado trae el correo o el documento de una persona.

    Un hallazgo dice archivo, línea y clase, nunca el valor: la salida de un CI público no puede
    ser el lugar donde se publica el dato que se encontró.
    """
    hallazgos = []
    pendientes: Counter[tuple[str, str]] = Counter()
    for ruta in archivos_versionados():
        if not ruta.is_file():
            continue
        try:
            texto = ruta.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue  # binario, o algo que no es texto: acá no hay nada que citar
        relativo = _relativo(ruta, RAIZ)
        for numero, linea in enumerate(texto.splitlines(), 1):
            for correo in correos_de(linea):
                if correo in PERMITIDOS:
                    continue
                if (relativo, "correo") in CONOCIDOS:
                    pendientes[relativo, "correo"] += 1
                    if pendientes[relativo, "correo"] <= CONOCIDOS[relativo, "correo"]:
                        continue
                hallazgos.append(f"  {relativo}:{numero}: un correo")
            for clase, valor in documentos_de(linea):
                if valor in PERMITIDOS:
                    continue
                if (relativo, clase) in CONOCIDOS:
                    pendientes[relativo, clase] += 1
                    if pendientes[relativo, clase] <= CONOCIDOS[relativo, clase]:
                        continue
                hallazgos.append(f"  {relativo}:{numero}: un número de documento ({clase})")
    assert not hallazgos, "este paquete es público y hay datos personales en archivos versionados:\n" + "\n".join(
        hallazgos
    )
    assert dict(pendientes) == CONOCIDOS, "PENDIENTES o TERCEROS no coinciden con lo versionado: actualizalos"


def test_la_ruta_de_un_hallazgo_usa_barras_aunque_el_sistema_use_contrabarras() -> None:
    """Los registros `PENDIENTES` y `TERCEROS` se escriben con `/`: en Windows la ruta relativa trae `\\`
    y, si no se normaliza, ninguna cuenta coincide y toda página registrada aparece como hallazgo nuevo."""
    raiz = PureWindowsPath("C:/repo")
    assert _relativo(raiz / "evals" / "fuentes" / "pagina.html", raiz) == "evals/fuentes/pagina.html"
    assert _relativo(raiz / "tests" / "test_sinred.py", raiz) == "tests/test_sinred.py"
