"""Calidad del agua potable de OSE."""

from __future__ import annotations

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
        try:
            del_archivo = ose.leer(r, localidades=[nombre])
        except ose.OseInvalido as e:
            if "ninguna fila" not in str(e):  # una localidad puede estar en un solo archivo
                raise
            continue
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
