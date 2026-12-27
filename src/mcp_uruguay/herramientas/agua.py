"""Calidad del agua potable de OSE."""

from __future__ import annotations

import contextlib
import json
from pathlib import Path
from typing import Optional

# En Python < 3.12, pydantic no arma el esquema de un `typing.TypedDict`: el SDK se queda sin
# esquema de salida y la respuesta sin `structuredContent`. Medido en el CI de 3.10 y 3.11.
from typing_extensions import NotRequired, TypedDict
from uydatos import ose, red

from mcp_uruguay import cache
from mcp_uruguay.herramientas.comun import _sin_tildes


class ParametroNumerico(TypedDict):
    """Un parámetro numérico en un trimestre. Los censurados (`<5`) no se promedian ni se mezclan."""

    parametro: str
    unidad: str
    analisis: int
    exactos: int
    menor_que: int
    mayor_que: int
    min_exacto: Optional[float]
    max_exacto: Optional[float]
    limites_de_deteccion: list[float]


class ParametroCategorico(TypedDict):
    parametro: str
    analisis: int
    categorias: dict[str, int]


class ValorFueraDeEscala(TypedDict):
    """Un valor físicamente imposible, tal como lo publicó OSE."""

    parametro: str
    valor: float
    muestra: str


class TrimestreAgua(TypedDict):
    trimestre: str
    muestras: int
    numericos: list[ParametroNumerico]
    categoricos: list[ParametroCategorico]
    fuera_de_escala: NotRequired[list[ValorFueraDeEscala]]


class LocalidadOse(TypedDict):
    localidad: str
    departamento: str


class CalidadAgua(cache.Procedencia, TypedDict, total=False):
    """La respuesta de `calidad_agua()`. Sin `localidad`, solo `localidades`."""

    localidades: list[LocalidadOse]
    localidad: str
    departamento: str
    ultimo_trimestre: NotRequired[Optional[str]]
    trimestres: list[TrimestreAgua]
    nota: str
    fuente: str
    bajado: str
    copia_vencida: NotRequired[bool]
    aviso: NotRequired[str]


FUENTE_OSE = "OSE, dataset calidad-de-agua de su propio CKAN (datos.ose.com.uy), bacteriología y fisicoquímico"


NOTA_FUERA_DE_ESCALA = (
    " `fuera_de_escala` lista los pH fuera de la escala de 0 a 14: son imposibles (casi seguro error de carga) y no "
    "se deben citar como mediciones. No se corrigen ni se descartan: siguen contados en `exactos` y en "
    "`min_exacto`/`max_exacto`."
)


TTL_OSE = 30 * cache.DIA  # el dataset declara frecuencia anual; 122 MB no se bajan por consulta


def _anotar_ose(ruta: Path) -> None:
    ficha = ruta.with_suffix(".origen.json")
    try:
        origen = json.loads(ficha.read_text(encoding="utf-8"))
        url = origen["url"] if origen["sha256"] == cache._sha256(ruta) else None
    except (OSError, ValueError, TypeError, KeyError):
        url = None
    cache.anotar_lectura(ruta, url)


def _archivo_ose(area: str) -> Path:
    """El CSV de un área en la caché, validado entero la vez que se baja.

    Vencida la copia, pregunta a CKAN el tamaño declarado antes de bajar 122 MB: si coincide, la
    copia sigue siendo la publicada y solo se renueva su fecha (`ose.hace_falta_bajar`). Una bajada
    nueva se lee completa con `ose.leer` antes de reemplazar la anterior: lo que no se puede leer no
    entra a la caché."""
    import os

    ruta = cache.directorio() / "ose" / f"{area}.csv"
    if not cache.vencido(ruta, TTL_OSE):
        _anotar_ose(ruta)
        return ruta
    ruta.parent.mkdir(parents=True, exist_ok=True)
    try:
        vigente = ose.recursos_vigentes()[area]
    except OSError:
        if ruta.exists():  # sin red, la copia vieja sirve y la respuesta lo avisa con `copia_vencida`
            cache._servida_vencida(ruta)
            _anotar_ose(ruta)
            return ruta
        raise
    falta, _ = ose.hace_falta_bajar(area, ruta, vigente)
    if not falta:
        os.utime(ruta)
        _anotar_ose(ruta)
        return ruta
    nueva = cache._temporal(ruta)
    try:
        red.bajar(vigente["url"], nueva)
        ose.leer(nueva)
    except Exception:
        nueva.unlink(missing_ok=True)
        if ruta.exists():
            cache._servida_vencida(ruta)
            _anotar_ose(ruta)
            return ruta
        raise
    ficha = ruta.with_suffix(".origen.json")
    temporal_ficha = cache._temporal(ficha)
    try:
        origen = {"sha256": cache._sha256(nueva), "url": vigente["url"]}
        temporal_ficha.write_text(json.dumps(origen), encoding="utf-8")
        cache._poner_en_su_lugar(nueva, ruta)
        cache._poner_en_su_lugar(temporal_ficha, ficha)
    finally:
        nueva.unlink(missing_ok=True)
        temporal_ficha.unlink(missing_ok=True)
    _anotar_ose(ruta)
    return ruta


#: Filas que se juntan en memoria antes de volcarlas a los archivos del índice.
_LOTE_INDICE_OSE = 50_000
#: Tras un armado fallido, cuánto se lee la copia completa antes de reintentar (disco lleno, permisos).
_ESPERA_INDICE_OSE = cache.HORA
#: Un armado tarda segundos: una carpeta de obra más vieja que esto quedó de un proceso que murió.
_OBRA_ABANDONADA = cache.HORA
#: Carpeta de índice que no se pudo armar -> `time.monotonic` del fallo. Solo en este proceso.
_INDICES_FALLIDOS: dict[Path, float] = {}


def _indice_ose(ruta: Path) -> dict[str, Path]:
    """{localidad: CSV con solo sus filas} de una copia de OSE, armado una vez por copia.

    Leer 96 MB para quedarse con las filas de una localidad costaba varios segundos por consulta
    (línea base del 2026-12-26). El índice parte la copia, que ya pasó `ose.leer` entera al entrar a
    la caché, en un CSV por localidad con el mismo encabezado; la consulta los lee con el mismo
    lector, así que las filas son las mismas. Vive en una carpeta que lleva la fecha y el tamaño de
    la copia: una copia nueva arma la suya y borra las anteriores. Se publica con un renombrado de
    carpeta, de modo que nadie lee un índice a medias.
    """
    import csv
    import shutil
    import tempfile
    import time

    estado = ruta.stat()
    carpeta = ruta.with_name(f"{ruta.stem}.por-localidad.{estado.st_mtime_ns}-{estado.st_size}")
    manifiesto = carpeta / "indice.json"
    try:
        return {n: carpeta / a for n, a in json.loads(manifiesto.read_text(encoding="utf-8")).items()}
    except (OSError, ValueError):
        pass
    fallo = _INDICES_FALLIDOS.get(carpeta)
    if fallo is not None and time.monotonic() - fallo < _ESPERA_INDICE_OSE:
        raise OSError(f"{ruta.name}: el índice por localidad falló hace poco")
    # Lo que dejó un armado interrumpido se borra antes de armar: también libera disco.
    for resto in ruta.parent.glob(f".{ruta.stem}.armando-*"):
        with contextlib.suppress(OSError):  # otro proceso lo publicó o borró mientras tanto
            if time.time() - resto.stat().st_mtime > _OBRA_ABANDONADA:
                shutil.rmtree(resto, ignore_errors=True)
    obra = None
    try:
        obra = Path(tempfile.mkdtemp(prefix=f".{ruta.stem}.armando-", dir=ruta.parent))
        archivos: dict[str, str] = {}
        pendientes: dict[str, list[list[str]]] = {}
        en_espera = 0

        def volcar() -> None:
            for localidad, filas in pendientes.items():
                with (obra / archivos[localidad]).open("a", encoding="utf-8", newline="") as f:
                    csv.writer(f, delimiter=ose.DELIMITADOR).writerows(filas)
            pendientes.clear()

        with ruta.open(encoding=ose.CODIFICACION, newline="") as f:
            lector = csv.reader(f, delimiter=ose.DELIMITADOR)
            encabezado = [c.replace("\ufeff", "").strip() for c in next(lector)]
            i_loc = encabezado.index("LOCALIDAD")
            for campos in lector:
                if not any(c.strip() for c in campos):
                    continue
                if len(campos) != len(encabezado):
                    raise ValueError(f"{ruta.name}: una fila no tiene las columnas del encabezado")
                localidad = campos[i_loc].strip()
                if localidad not in archivos:
                    archivos[localidad] = f"{len(archivos):04d}.csv"
                    pendientes[localidad] = [encabezado]
                pendientes.setdefault(localidad, []).append(campos)
                en_espera += 1
                if en_espera >= _LOTE_INDICE_OSE:
                    volcar()
                    en_espera = 0
        volcar()
        (obra / "indice.json").write_text(json.dumps(archivos, ensure_ascii=False), encoding="utf-8")
        try:
            obra.replace(carpeta)
        except OSError:
            if not manifiesto.exists():  # no es que otro proceso lo publicó antes: es un fallo de disco
                raise
    except (OSError, ValueError, csv.Error):
        _INDICES_FALLIDOS[carpeta] = time.monotonic()
        raise
    finally:
        if obra is not None:
            shutil.rmtree(obra, ignore_errors=True)
    for vieja in ruta.parent.glob(f"{ruta.stem}.por-localidad.*"):
        if vieja != carpeta:
            shutil.rmtree(vieja, ignore_errors=True)
    return {n: carpeta / a for n, a in archivos.items()}


def _filas_ose(ruta: Path, localidad: str) -> list[dict]:
    """Los análisis de una localidad en una copia de OSE; lista vacía si ese archivo no la trae.

    Sale del índice por localidad. Si el índice no se puede armar o leer (disco lleno, carpeta
    borrada a mano), se lee la copia completa como antes: más lento, mismo resultado.
    """
    import csv

    try:
        chico = _indice_ose(ruta).get(localidad)
        if chico is None:
            return []
        return ose.leer(chico, localidades=[localidad])
    except (OSError, ValueError, csv.Error):
        pass
    try:
        return ose.leer(ruta, localidades=[localidad])
    except ose.OseInvalido as e:
        if "ninguna fila" not in str(e):  # una localidad puede estar en un solo archivo
            raise
        return []


def _localidades_ose(rutas: list[Path]) -> dict[str, str]:
    """{localidad: departamento} de los dos CSV, leyendo solo esas dos columnas.

    No es un lector: los CSV ya pasaron `ose.leer` completos al entrar a la caché. Esto solo arma la
    lista para elegir, y se guarda junto a la caché con la fecha de los archivos. El índice se
    reemplaza atómicamente con un temporal propio: dos clientes concurrentes nunca leen una
    escritura a medias (R1). Publica con `cache._poner_en_su_lugar`: `os.replace` explícito (no
    `Path.replace`, que el accessor interno de Python 3.10 no deja interceptar igual) y con los
    reintentos que Windows necesita cuando otro hilo o proceso reemplaza el mismo archivo.
    """
    import csv
    import json

    indice = cache.directorio() / "ose" / "localidades.json"
    sellos = [r.stat().st_mtime for r in rutas]
    if indice.exists():
        guardado = json.loads(indice.read_text(encoding="utf-8"))
        if guardado.get("sellos") == sellos:
            return guardado["localidades"]
    localidades: dict[str, str] = {}
    for r in rutas:
        with r.open(encoding=ose.CODIFICACION, newline="") as f:
            lector = csv.reader(f, delimiter=ose.DELIMITADOR)
            columnas = [c.replace("﻿", "").strip() for c in next(lector)]
            i_loc, i_dep = columnas.index("LOCALIDAD"), columnas.index("DEPARTAMENTO")
            for campos in lector:
                if len(campos) > max(i_loc, i_dep):
                    localidades.setdefault(campos[i_loc].strip(), campos[i_dep].strip())
    localidades.pop("", None)
    texto = json.dumps({"sellos": sellos, "localidades": localidades}, ensure_ascii=False)
    nueva = cache._temporal(indice)
    try:
        nueva.write_text(texto, encoding="utf-8")
        cache._poner_en_su_lugar(nueva, indice)
    finally:
        nueva.unlink(missing_ok=True)
    return localidades


def _trimestre(texto: str, campo: str) -> tuple[int, int]:
    """'2024' o '2024-T3' -> (2024, 3). Un año solo es su primer trimestre en `desde` y el último en `hasta`."""
    t = texto.strip().upper()
    try:
        if "-T" in t:
            anio, tri = t.split("-T")
            a, q = int(anio), int(tri)
        else:
            a, q = int(t), (1 if campo == "desde" else 4)
    except ValueError:
        raise ValueError(f"{campo}: {texto!r} no es un año AAAA ni un trimestre AAAA-Tn") from None
    if not 1 <= q <= 4:
        raise ValueError(f"{campo}: {texto!r}: el trimestre va de T1 a T4")
    return a, q


def _resumen_trimestre(filas: list[dict]) -> TrimestreAgua:
    numericos: list[ParametroNumerico] = []
    categoricos: list[ParametroCategorico] = []
    for p in sorted({f["parametro"] for f in filas}):
        del_p = [f for f in filas if f["parametro"] == p]
        if p in ose.NUMERICOS:
            exactos = [f["valor"] for f in del_p if f["condicion"] == "exacto"]
            numericos.append(
                {
                    "parametro": p,
                    "unidad": ose.UNIDADES[p],
                    "analisis": len(del_p),
                    "exactos": len(exactos),
                    "menor_que": sum(1 for f in del_p if f["condicion"] == "menor_que"),
                    "mayor_que": sum(1 for f in del_p if f["condicion"] == "mayor_que"),
                    "min_exacto": min(exactos) if exactos else None,
                    "max_exacto": max(exactos) if exactos else None,
                    "limites_de_deteccion": sorted({f["valor"] for f in del_p if f["condicion"] != "exacto"}),
                }
            )
        else:
            conteo: dict[str, int] = {}
            for f in del_p:
                conteo[f["categoria"]] = conteo.get(f["categoria"], 0) + 1
            categoricos.append({"parametro": p, "analisis": len(del_p), "categorias": dict(sorted(conteo.items()))})
    f0 = filas[0]
    resumen: TrimestreAgua = {
        "trimestre": f"{f0['anio']}-T{f0['trimestre']}",
        "muestras": len({f["muestra"] for f in filas}),
        "numericos": numericos,
        "categoricos": categoricos,
    }
    imposibles = ose.ph_fuera_de_escala(filas)
    if imposibles:
        resumen["fuera_de_escala"] = [
            {"parametro": f["parametro"], "valor": f["valor"], "muestra": f["muestra"]} for f in imposibles
        ]
    return resumen


def calidad_agua(localidad: str = "", parametro: str = "", desde: str = "", hasta: str = "") -> CalidadAgua:
    rutas = [_archivo_ose(area) for area in ose.ARCHIVOS]
    bajado = max(cache.sello(r) for r in rutas)  # la copia que aportó el dato más nuevo; ver abajo
    localidades = _localidades_ose(rutas)
    if not localidad:
        return {
            "localidades": [
                {"localidad": n, "departamento": d}
                for n, d in sorted(localidades.items(), key=lambda x: (_sin_tildes(x[1]), _sin_tildes(x[0])))
            ],
            "nota": "Pasar el nombre de `localidad` tal cual (sin importar tildes) para ver sus análisis.",
            "fuente": FUENTE_OSE,
            "bajado": bajado,
        }

    def _canonica(n: str) -> str:
        # OSE nombra algunos sistemas «Sistema Carmelo» y otros solo «Salto»: sin el prefijo se compara igual.
        return _sin_tildes(n).removeprefix("SISTEMA ").strip()

    buscado = _sin_tildes(localidad)
    nombre = next((n for n in localidades if _sin_tildes(n) == buscado or _canonica(n) == buscado), None)
    if nombre is None:
        parecidas = sorted(n for n in localidades if any(p in _sin_tildes(n) for p in buscado.split()))
        if not parecidas:
            from difflib import get_close_matches

            por_canon = {_canonica(n): n for n in localidades}
            parecidas = [
                por_canon[m] for m in get_close_matches(buscado, list(por_canon), n=3, cutoff=0.25) if m in por_canon
            ]
        raise ValueError(
            f"localidad {localidad!r}: OSE no publica análisis con ese nombre. "
            f"Parecidas: {parecidas[:10] or 'ninguna'}. Sin `localidad`, la lista completa."
        )
    if parametro:
        p = _sin_tildes(parametro).upper()
        exacto = next((x for x in ose.PARAMETROS if _sin_tildes(x).upper() == p), None)
        if exacto:
            parametro = exacto
        else:
            candidatos = [x for x in ose.PARAMETROS if p in _sin_tildes(x).upper()]
            if len(candidatos) == 1:
                parametro = candidatos[0]
            else:
                raise ValueError(
                    f"parametro {parametro!r}: los que publica OSE son {sorted(ose.PARAMETROS)}"
                    + (f". Coinciden {candidatos}" if candidatos else "")
                )
    ini = _trimestre(desde, "desde") if desde else (0, 0)
    fin = _trimestre(hasta, "hasta") if hasta else (9999, 4)
    if ini > fin:
        raise ValueError(f"desde {desde} es posterior a hasta {hasta}")

    filas = []
    ultimo_de_cada: list[tuple[tuple[int, int], str]] = []  # (trimestre más nuevo del archivo, su sello)
    for r in rutas:
        del_archivo = _filas_ose(r, nombre)
        if del_archivo:
            filas += del_archivo
            ultimo_de_cada.append((max((f["anio"], f["trimestre"]) for f in del_archivo), cache.sello(r)))
    if ultimo_de_cada:  # el archivo que trae el análisis más nuevo de esta localidad, no el más viejo del trío
        bajado = max(ultimo_de_cada)[1]
    ultimo_trimestre = max(((f["anio"], f["trimestre"]) for f in filas), default=None)
    filas = [
        f for f in filas if ini <= (f["anio"], f["trimestre"]) <= fin and (not parametro or f["parametro"] == parametro)
    ]
    if not filas:
        raise ValueError(f"{nombre}: no hay análisis de {parametro or 'ningún parámetro'} en ese período")
    por_trimestre: dict[tuple[int, int], list[dict]] = {}
    for f in filas:
        por_trimestre.setdefault((f["anio"], f["trimestre"]), []).append(f)
    ordenados = sorted(por_trimestre)
    if not desde and not hasta:
        ordenados = ordenados[-4:]  # por defecto, el último año (4 trimestres); el resto va con desde/hasta
    trimestres = [_resumen_trimestre(por_trimestre[k]) for k in ordenados]
    return {
        "localidad": nombre,
        "departamento": localidades[nombre],
        "ultimo_trimestre": f"{ultimo_trimestre[0]}-T{ultimo_trimestre[1]}" if ultimo_trimestre else None,
        "trimestres": trimestres,
        "nota": (
            "Un valor `<5` es un límite de detección, no una medición: va en `menor_que` y nunca en "
            "`min_exacto`/`max_exacto`; no promediar censurados como si fueran el número. `mayor_que` son "
            "filas con el signo al revés (casi seguro error de carga): se cuentan, no se corrigen. Una muestra "
            "puede analizarse en más de un laboratorio: `muestras` cuenta muestras, `analisis` cuenta filas. "
            "La resolución es el trimestre, sin fecha de muestra. Sin `desde`/`hasta` se devuelven los últimos "
            "4 trimestres (el último año); `ultimo_trimestre` dice el más reciente disponible. Esta herramienta "
            "no dice si el agua cumple la norma: informa lo que OSE publicó. El dataset se actualiza una vez por año."
            + (NOTA_FUERA_DE_ESCALA if any("fuera_de_escala" in t for t in trimestres) else "")
        ),
        "fuente": FUENTE_OSE,
        "bajado": bajado,
    }
