"""El Estado: resultados electorales, compras públicas y el Parlamento."""

from __future__ import annotations

import hashlib
import re
import statistics
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path
from typing import Iterable, Optional

# En Python < 3.12, pydantic no arma el esquema de un `typing.TypedDict`: el SDK se queda sin
# esquema de salida y la respuesta sin `structuredContent`. Medido en el CI de 3.10 y 3.11.
from typing_extensions import NotRequired, TypedDict
from uydatos import bcu, compras, elecciones, impo_normas, parlamento

from mcp_uruguay import cache
from mcp_uruguay.herramientas.comun import _cantidad, _fecha, _nombre_propio, _orden, _sin_tildes

FUENTE_COMPRAS = "ARCE, compras del Estado en OCDS (dataset arce-datos-historicos-de-compras)"

#: La nota de `compras_estado`. Vive acá y no dentro del `return` para poder probarla: la fecha con
#: la que se convierte no es evidente, y las dos fechas del archivo no son lo mismo.
NOTA_COMPRAS = (
    "El año es el del archivo de publicación: trae adjudicaciones fechadas antes y no las publicadas después. "
    "Adjudicaciones activas del año (los llamados, las anulaciones y las adjudicaciones canceladas, "
    "fallidas o pendientes no son gasto). Importe = cantidad × precio unitario; cada moneda (dólar y real "
    "billete) se lleva a pesos con la cotización del BCU del día de la adjudicación cuando el archivo "
    "trae esa fecha (`awards[].date`); si no la trae o es anterior a 2002 (hay filas con "
    "01/01/1970), con la del registro publicado, que puede ser "
    "posterior (medido: 21/01/2025 adjudicada, 27/02/2025 publicada; 3,1 % de diferencia en el "
    "importe). sin_moneda son "
    "ítems sin moneda declarada, que no se suman. `aviso` salta cuando, entre al menos 20 ítems, uno solo "
    "pasa del 20% del total; es un aviso, no un descuento: una obra grande también pesa. `total_depurado` "
    "es el total sin los registros imposibles (`total_pesos` los incluye): un ítem en pesos que vale más de "
    "diez veces todo lo demás que su comprador adjudicó en pesos ese año, si tiene más de 20 ítems en pesos; "
    "la marca mira el año entero del comprador, no la consulta, y no se aplica a ítems en otras monedas. "
    "También saca las copias que la ARCE "
    "publicó con otro ocid: misma huella de comprador, proveedor, fecha de adjudicación e ítems "
    "(catálogo, cantidad, precio y moneda). Se conserva la de ocid menor y las demás van en "
    "`posibles_duplicados` con el ocid del que son copia; no se borran, porque dos compras legítimas "
    "idénticas del mismo día dan la misma huella. En `mayores_items`, `veces_la_mediana` "
    "compara el precio con la mediana del mismo catálogo, unidad y moneda del año, si el grupo tiene al menos "
    "cinco precios; un precio atípico se marca y no sale del total depurado. La modalidad "
    "(compra directa, licitación…) sale del llamado; unas dos de "
    "cada tres adjudicaciones no lo tienen en el archivo y van en sin_modalidad, nunca como compra "
    "directa. Con `buscar`, precios_unitarios agrupa por catálogo, unidad y moneda (nunca mezcla una caja con "
    "una unidad), excluye con motivo los precios 0, sin moneda o sin unidad, y señala con su ocid los "
    "precios a más de diez veces de la mediana, sin borrarlos. No se devuelven nombres de proveedores: "
    "pueden ser personas físicas. `senales` reparte el importe entre proveedores sin nombrarlos —por eso "
    "da el importe con proveedor y la cobertura, y el porcentaje es sobre el importe de esa base— y cuenta "
    "los procesos sin modalidad contando ocid, que no es lo mismo que contar adjudicaciones; ni la "
    "concentración ni la modalidad cambian con el filtro `modalidad`. `senales.por_organismo` repite las dos "
    "señales en cada organismo, del que más importe al que menos, y corta con `cantidad` "
    "(`por_organismo_total` cuenta todos): es el ranking para "
    "priorizar una revisión. `avisos` repite cada aviso con un "
    "código estable, su alcance, el motivo y el ocid para comprobarlo. El archivo no incluye a todos los "
    "compradores del Estado: medido el 2026-12-17 con el archivo de 2025, faltan las intendencias de Durazno, "
    "Lavalleja, Maldonado, Rocha y Soriano, que no publican sus adjudicaciones acá; que un organismo no "
    "aparezca en el ranking no es que no haya comprado."
)


FUENTE_PARLAMENTO = "Parlamento del Uruguay, datos abiertos en catalogodatos.gub.uy"


FUENTE_ELECCIONES = "Corte Electoral, resultados por mesa publicados en catalogodatos.gub.uy"

#: Las columnas de la Corte que no son un partido ni una fórmula. Medido el 14/12/2026 en el catálogo:
#: `TotalSoloSi` son los sobres que tenían únicamente hojas por Sí; `SiArt11` y `SiArt67` son los dos
#: plebiscitos de 2024 (allanamientos nocturnos y seguridad social, actas 10740 y 10741).
NOMBRES_DE_OPCION = {
    "TotalEnBlancoParcial": "En blanco (parcial)",
    "TotalSoloSi": "Solo Sí (hojas solo de plebiscitos)",
    "SiArt11": "Sí al art. 11 (allanamientos nocturnos)",
    "SiArt67": "Sí al art. 67 (seguridad social)",
    "TotalOrsiCosse": "Orsi – Cosse (Frente Amplio)",
    "TotalDelgadoRipoll": "Delgado – Ripoll (Partido Nacional)",
}


def _opcion(columna: str, votos: int, pct: Optional[float]) -> VotosOpcion:
    """Una columna de la Corte con su nombre legible, sin perder la original para citarla."""
    return {
        "opcion": NOMBRES_DE_OPCION.get(columna, columna),
        "columna": columna,
        "votos": votos,
        "pct_sobre_emitidos": pct,
    }


class MesasElectorales(TypedDict):
    comunes: int
    de_observados: int


class VotosPartido(TypedDict):
    lema: str
    votos: int
    pct_sobre_emitidos: Optional[float]


class VotosOpcion(TypedDict):
    #: El nombre legible: la fórmula o el plebiscito, no la columna cruda de la Corte.
    opcion: str
    #: La columna original de la Corte, para volver a la fuente.
    columna: str
    votos: int
    pct_sobre_emitidos: Optional[float]


class DepartamentoElectoral(TypedDict):
    """Los totales de un departamento, en la misma forma que el país: para armar la tabla de los 19."""

    departamento: str
    habilitados: int
    emitidos: int
    participacion_pct: Optional[float]
    partidos: list[VotosPartido]
    opciones: list[VotosOpcion]


class ResultadoElectoral(cache.Procedencia, TypedDict):
    """La respuesta de `resultados_electorales()`."""

    eleccion: str
    departamento: Optional[str]
    mesas: MesasElectorales
    habilitados: int
    emitidos: int
    participacion_pct: Optional[float]
    anulados: int
    en_blanco: int
    observados_escrutados: int
    partidos: list[VotosPartido]
    opciones: list[VotosOpcion]
    por_departamento: NotRequired[list[DepartamentoElectoral]]
    nota: str
    fuente: str
    bajado: str
    copia_vencida: NotRequired[bool]
    aviso: NotRequired[str]


_elecciones: dict[tuple[str, float], list[dict]] = {}


def _compactar_desglose(filas: list[dict]) -> list[dict]:
    """El desglose sumado por departamento, nivel, clase y lema.

    `resultados_electorales` solo usa `elecciones.votos_por_lema` sin `excluir`, que filtra por nivel
    y departamento y suma por lema y clase: con esta clave da lo mismo, y 354.176 filas (~120 MB,
    medido el 2026-11-27 con las nacionales 2024) quedan en unos pocos miles. Se pierden el circuito,
    la hoja y el municipio: quien los necesite tiene que leer el archivo, no este memo.
    """
    suma: dict[tuple[str, str, str, str, str], int] = defaultdict(int)
    for f in filas:
        suma[(f["codigo_departamento"], f["departamento"], f["nivel"], f["clase"], f["lema"])] += f["votos"]
    return [
        {
            "codigo_departamento": codigo,
            "departamento": departamento,
            "crv": None,
            "nivel": nivel,
            "clase": clase,
            "lema": lema,
            "hoja": None,
            "municipio": None,
            "votos": votos,
        }
        for (codigo, departamento, nivel, clase, lema), votos in suma.items()
    ]


def _archivo_electoral(eleccion: str, archivo: str) -> tuple[list[dict], str]:
    """Totales o desglose de una elección cerrada: se baja una vez (un año en caché) y se lee una vez.
    El desglose se guarda compactado (`_compactar_desglose`)."""
    ruta = cache.directorio() / "elecciones" / f"{eleccion}_{archivo}.csv"
    leer = elecciones.leer_totales if archivo == "totales" else elecciones.leer_desglose
    if cache.vencido(ruta, 365 * cache.DIA):
        cache.archivo(ruta, lambda p: elecciones.descargar(eleccion, archivo, p), leer, 365 * cache.DIA)
    clave = (str(ruta), ruta.stat().st_mtime)
    if clave not in _elecciones:
        if len(_elecciones) > 6:
            _elecciones.clear()
        filas = leer(ruta)
        _elecciones[clave] = filas if archivo == "totales" else _compactar_desglose(filas)
    cache.anotar_lectura(ruta)  # también cuando sale del memo: sigue siendo el respaldo
    return _elecciones[clave], cache.sello(ruta)


def _por_departamento(mesas: list[dict], desglose: list[dict], nivel: str) -> list[DepartamentoElectoral]:
    """Los 19 totales en una sola llamada: cada uno en la misma forma que el país.

    Medido el 2026-12-10 con el informe de uso 0.24: armar la tabla del balotaje costaba una llamada por
    departamento. Las mesas de observados entran al departamento que declaran, igual que en el total del
    país: la suma de los departamentos cierra con el país.
    """
    codigos = sorted({m["codigo_departamento"] for m in mesas} & set(elecciones.DEPARTAMENTOS))
    salida: list[DepartamentoElectoral] = []
    for codigo in codigos:
        uno = elecciones.resumen(mesas, codigo)
        emitidos = uno["emitidos"]
        salida.append(
            {
                "departamento": _nombre_propio(elecciones.DEPARTAMENTOS[codigo]),
                "habilitados": uno["habilitados"],
                "emitidos": emitidos,
                "participacion_pct": uno["participacion_pct"],
                "partidos": [
                    {
                        "lema": p["lema"],
                        "votos": p["votos"],
                        "pct_sobre_emitidos": round(100 * p["votos"] / emitidos, 2) if emitidos else None,
                    }
                    for p in elecciones.votos_por_lema(desglose, nivel, codigo)
                ],
                "opciones": [
                    _opcion(k, v, round(100 * v / emitidos, 2) if emitidos else None)
                    for k, v in sorted(uno["opciones"].items(), key=lambda kv: -kv[1])
                ],
            }
        )
    salida.sort(key=lambda d: d["departamento"])
    return salida


def resultados_electorales(eleccion: str, departamento: str = "", por_departamento: bool = False) -> ResultadoElectoral:
    if eleccion not in elecciones.ELECCIONES:
        raise ValueError(f"elección {eleccion!r}: las disponibles son {', '.join(elecciones.ELECCIONES)}")
    if por_departamento and departamento:
        raise ValueError(
            "por_departamento es para todo el país: pedido con departamento, el desglose ya es el de uno solo. "
            "Sacar uno de los dos."
        )
    mesas, bajado = _archivo_electoral(eleccion, "totales")
    try:
        r = elecciones.resumen(mesas, departamento)
    except elecciones.EleccionesInvalido as e:
        raise ValueError(str(e)) from None
    emitidos = r["emitidos"]

    def pct(v: int) -> Optional[float]:
        return round(100 * v / emitidos, 2) if emitidos else None

    partidos: list[VotosPartido] = []
    desglose: list[dict] = []
    nivel = "departamental" if eleccion.startswith("departamentales") else "nacional"
    if "desglose" in elecciones.ELECCIONES[eleccion]["archivos"]:
        desglose, _ = _archivo_electoral(eleccion, "desglose")
        partidos = [
            {"lema": p["lema"], "votos": p["votos"], "pct_sobre_emitidos": pct(p["votos"])}
            for p in elecciones.votos_por_lema(desglose, nivel, departamento)
        ]
    opciones: list[VotosOpcion] = [
        _opcion(k, v, pct(v)) for k, v in sorted(r["opciones"].items(), key=lambda kv: -kv[1])
    ]
    respuesta: ResultadoElectoral = {
        "eleccion": eleccion,
        "departamento": _nombre_propio(elecciones._sin_tildes(departamento)) if departamento else None,
        "mesas": {"comunes": r["mesas_comunes"], "de_observados": r["mesas_de_observados"]},
        "habilitados": r["habilitados"],
        "emitidos": emitidos,
        "participacion_pct": r["participacion_pct"],
        "anulados": r["anulados"],
        "en_blanco": r["en_blanco"],
        "observados_escrutados": r["escrutados_en_mesas_de_observados"],
        "partidos": partidos,
        "opciones": opciones,
        "nota": (
            "Suma de todas las mesas publicadas por la Corte, incluidas las mesas de observados (votos de quienes "
            "votaron fuera de su circuito, escrutados aparte): es el escrutinio definitivo de los datos abiertos. "
            "Los observados no tienen localidad, así que no se pueden repartir por barrio o localidad. Partidos: "
            "votos por hoja más votos al lema. Los porcentajes son sobre los votos emitidos, observados incluidos. "
            "La cifra difundida la noche de la elección es el escrutinio primario, sin observados, y por eso "
            "difiere en unas décimas: al citar un porcentaje, decir que es del escrutinio definitivo con "
            "observados. En las nacionales, opciones son los plebiscitos. `opciones` son columnas de la Corte: "
            "`opcion` es el nombre legible y `columna` la original, y cambian según la elección; `partidos` vacío es "
            "que no publica desglose, no que no hubo votos."
            + (
                " `por_departamento` reparte esas mismas mesas por el departamento que declaran: la suma de los "
                "19 cierra con el país, y cada porcentaje es sobre los emitidos de ese departamento."
                if por_departamento
                else ""
            )
        ),
        "fuente": FUENTE_ELECCIONES,
        "bajado": bajado,
    }
    if por_departamento:
        respuesta["por_departamento"] = _por_departamento(mesas, desglose, nivel)
    return respuesta


class OrganismoComprador(TypedDict):
    nombre: str
    adjudicaciones: int
    pesos: float
    sin_modalidad: int


class PrecioAtipico(TypedDict):
    ocid: str
    comprador: str
    precio_unitario: float
    cantidad: float
    veces_la_mediana: float


class GrupoDePrecios(TypedDict):
    """Precios unitarios de un producto en una misma unidad y moneda (`compras.precios_de_referencia`)."""

    catalogo: str
    descripcion: str
    unidad: str
    moneda: str
    n: int
    organismos: int
    minimo: float
    p25: float
    mediana: float
    p75: float
    maximo: float
    desde: str
    hasta: str
    n_atipicos: int
    atipicos: list[PrecioAtipico]


class ItemMayor(TypedDict):
    ocid: str
    organismo: str
    descripcion: str
    catalogo: str
    cantidad: float
    precio_unitario: float
    moneda: str
    importe_pesos: float
    pct_del_total: float
    #: Mediana del precio unitario en el mismo catálogo, unidad y moneda, si el grupo tiene al menos
    #: `compras.MINIMO_PARA_ATIPICOS` precios; si no, no hay referencia y queda null.
    mediana_del_grupo: Optional[float]
    n_del_grupo: int
    veces_la_mediana: Optional[float]
    precio_atipico: bool
    #: Proveedores entre los que se repartió el ítem: la ARCE publica una fila por proveedor.
    proveedores: int


# --- Señales de concentración y de modalidad -----------------------------------------------
# Por qué no llevan nombre ni documento del proveedor: el archivo trae `suppliers[].name` y `[].id`, y una
# persona física que le vende al Estado es un dato personal (evals/fuentes/uy-datos-abiertos-compras.md,
# «Datos personales»). La respuesta da el porcentaje y los `ocid` para abrir el expediente en la ARCE.
# Medido el 2026-12-14 con el ZIP de 2025: las 140.144 adjudicaciones declaran exactamente un proveedor
# cada una (ninguna con varios ni con ninguno), así que atribuir el importe al proveedor de la adjudicación
# no pierde información en este archivo.
# Procesos contra filas: en 2025, 81.152 de 105.902 procesos y 92.246 de 140.128 adjudicaciones no traen
# modalidad (76,6 % y 65,8 %). Las dos cifras se informan porque no son la misma.
# El filtro `modalidad` no entra en las señales: si entrara, pedir «Compra Directa» volvería cero la falta
# de modalidad y cambiaría la base sobre la que se midió el umbral de concentración.


class ProveedorDominante(TypedDict):
    """Un proveedor por su lugar en el gasto, sin nombre ni documento."""

    puesto: int
    importe_pesos: float
    pct_del_importe: float
    procesos: int
    #: `ocid` de adjudicaciones suyas en esta consulta, para abrir el expediente donde está el nombre.
    ocids: list[str]


class SenalConcentracion(TypedDict):
    """Cómo se reparte el importe entre proveedores. No aplica el filtro `modalidad`."""

    proveedores: int
    #: Denominador de los porcentajes: el importe convertible a pesos de esta base.
    importe_pesos: float
    #: Adjudicaciones sin proveedor en el archivo, que quedan en el denominador sin poder atribuirse.
    importe_sin_proveedor_pesos: float
    #: Qué parte del importe tiene proveedor identificado, de 0 a 1.
    cobertura: Optional[float]
    pct_top_1: Optional[float]
    pct_top_5: Optional[float]
    pct_top_10: Optional[float]
    dominantes: list[ProveedorDominante]


class SenalModalidad(TypedDict):
    """Procesos con y sin modalidad: `procesos` cuenta `ocid`, `adjudicaciones` cuenta filas."""

    procesos: int
    con_modalidad: int
    sin_modalidad: int
    adjudicaciones: int
    pct_sin_modalidad_procesos: Optional[float]
    pct_sin_modalidad_adjudicaciones: Optional[float]
    por_modalidad: dict[str, int]


class OrganismoSenal(TypedDict):
    """Las señales de un organismo, en la misma base que el resto de `senales`."""

    nombre: str
    importe_pesos: float
    cobertura: Optional[float]
    proveedores: int
    pct_top_1: Optional[float]
    pct_top_5: Optional[float]
    pct_top_10: Optional[float]
    procesos: int
    sin_modalidad: int
    pct_sin_modalidad_procesos: Optional[float]


class UmbralesSenales(TypedDict):
    """Con qué se decide un aviso de señales, para que la cifra no dependa de un documento aparte."""

    concentracion_pct: float
    sin_modalidad_pct: float
    minimo_procesos: int


class Senales(TypedDict):
    """Concentración de proveedores y peso de la falta de modalidad."""

    concentracion: SenalConcentracion
    modalidad: SenalModalidad
    #: Las mismas dos señales organismo por organismo, del que más importe al que menos.
    por_organismo: list[OrganismoSenal]
    #: Cuántos organismos entraron en el ranking: `por_organismo` viene recortado con `cantidad`.
    por_organismo_total: int
    umbrales: UmbralesSenales


class PosibleDuplicado(TypedDict):
    """Copia de `igual_a`: fuera de `total_depurado`."""

    ocid: str
    #: El ocid que se conserva en `total_depurado`.
    igual_a: str
    organismo: str
    #: Lo que esta copia suma en esta consulta (con `buscar`, solo los ítems que calzan).
    importe_pesos: float


class AvisoEstructurado(TypedDict):
    """Un aviso legible por un programa: `codigo` fijo, `motivo` citable y `evidencia` con el ocid."""

    codigo: str
    alcance: str
    motivo: str
    evidencia: dict[str, str | float | int]


class ComprasEstado(cache.Procedencia, TypedDict):
    """La respuesta de `compras_estado()`."""

    anio: int
    organismo: Optional[str]
    buscar: Optional[str]
    modalidad: Optional[str]
    rubro: Optional[str]
    adjudicaciones: int
    items: int
    total_pesos: float
    total_depurado: float
    items_depurados: int
    #: Las copias con mayor importe, recortadas con `cantidad`; el conteo está en `posibles_duplicados_total`.
    posibles_duplicados: list[PosibleDuplicado]
    posibles_duplicados_total: int
    importe_duplicado_pesos: float
    importes_por_moneda: dict[str, float]
    sin_moneda: float
    sin_convertir: dict[str, float]
    excluidas_por_estado: dict[str, int]
    por_modalidad: dict[str, int]
    sin_modalidad: int
    organismos: list[OrganismoComprador]
    #: Cuántos organismos compraron en esta base: `organismos` viene recortado con `cantidad`.
    organismos_total: int
    mayores_items: list[ItemMayor]
    precios_unitarios: list[GrupoDePrecios]
    precios_excluidos: dict[str, int]
    senales: Senales
    avisos: list[AvisoEstructurado]
    aviso: str
    nota: str
    fuente: str
    bajado: str
    copia_vencida: NotRequired[bool]


PRIMER_ANIO_COMPRAS = 2002


UMBRAL_AVISO_PCT = 20.0


MINIMO_ITEMS_AVISO = 20  # con pocos ítems, que uno sea mucho del total es lo esperable


#: Un registro imposible vale más que esto por el resto del año de su comprador, en la misma moneda.
#: Medido el 2026-12-22 en los archivos de la ARCE: marca 1210976 (UTE, 16,7 veces) y 1251613 (DNT, 130,5)
#: en 2025, y 1154329 (UTE, 17,9) en 2024. Con 5 entraba un ultracongelador de Facultad de Ciencias (5,8),
#: que es una compra posible; la obra del acceso a Belén es 0,16 veces el resto de Salto.
VECES_EL_RESTO = 10.0
#: Con pocos ítems el resto del año no sirve de referencia: una sola obra puede ser todo lo que se compró.
MINIMO_ITEMS_COMPRADOR = 20


#: Con menos procesos que esto, un porcentaje de concentración o de sin_modalidad es una anécdota: se
#: devuelve igual, porque la cifra existe, pero no dispara aviso.
MINIMO_PROCESOS_SENALES = 20


#: El porcentaje del importe que se llevan los cinco mayores proveedores y que se señala. Medido el
#: 2026-12-14 con el ZIP de 2025, solo importes en pesos y sobre los 231 organismos con veinte procesos o
#: más: mediana 56,3 %, p75 71,3 %, p90 81,5 %, máximo 99,7 %. El umbral deja arriba a uno de cada diez.
UMBRAL_CONCENTRACION_PCT = 80.0


#: El porcentaje de procesos sin modalidad que se señala. Misma medición de 2025: mediana 80,2 %,
#: p75 91,9 %, p90 98,3 %.
UMBRAL_SIN_MODALIDAD_PCT = 90.0


GRUPOS_DE_PRECIOS = 5  # los de más precios; el resto suele ser el mismo producto con otro catálogo


#: Con más de esta fracción de atípicos, la unidad declarada en ese grupo no es confiable.
FRACCION_ATIPICOS_AVISO = 0.2


_PALABRAS_COMUNES = {
    "INTENDENCIA",
    "MINISTERIO",
    "DEPARTAMENTAL",
    "NACIONAL",
    "ADMINISTRACION",
    "CENTRO",
    "JEFATURA",
    "POLICIA",
    "DIRECCION",
    "GENERAL",
    "INSTITUTO",
}


_compras_memo: dict[tuple[str, int, int], list[dict]] = {}


def _es_zip(ruta) -> bool:
    import zipfile

    if not zipfile.is_zipfile(ruta):
        raise ValueError(f"{ruta}: lo bajado no es un ZIP")
    return True


_PROVEEDOR_OMITIDO: dict = {"id": "", "nombre": ""}


def _clave_de_proveedor(proveedor: Optional[dict], claves: dict[str, str]) -> Optional[str]:
    """Una marca estable del proveedor para agrupar, sin guardar su nombre ni su RUT.

    La concentración solo necesita saber cuántos proveedores distintos hay y cuánto se lleva cada uno. Un
    hash de ocho bytes de la identificación alcanza para eso y deja el documento fuera de la memoria del
    servidor, que igual nunca lo devuelve. Medido el 2026-12-14 con el ZIP de 2025: las 140.128
    adjudicaciones activas traen identificación del proveedor, así que no se pierde ninguna por falta de id.
    """
    if not proveedor:
        return None
    ident = str(proveedor.get("id") or "").strip()
    if not ident:
        return None
    if ident not in claves:
        claves[ident] = hashlib.blake2b(ident.encode("utf-8"), digest_size=8).hexdigest()
    return claves[ident]


def _compactar_adjudicaciones(adjudicaciones: Iterable[dict]) -> list[dict]:
    """Las adjudicaciones con lo que usan `compras.resumen` y `compras_estado`, y nada más.

    Medido el 2026-11-27 con el ZIP de 2025 (140.144 adjudicaciones): 343 MB asignados en memoria
    leídas tal cual, 142 MB compactadas. Los textos repetidos (organismo, descripción, moneda,
    estado) y las fechas se comparten. Del ítem se quitan el catálogo y el esquema, y de la
    adjudicación los importes por moneda, que nadie lee. El proveedor queda solo como «hay» o
    `None` —`resumen` solo cuenta los que faltan— y, desde `senales`, como `proveedor_clave`: un hash
    de su identificación, para agrupar sin retener el nombre ni el RUT. Recibe el iterador de `uydatos`
    (0.19): el año original nunca está entero en memoria (pico de 473 → 176 MB al leer, medido el mismo
    día). Además así el nombre de una persona física no queda en la memoria de un servidor que nunca lo
    devuelve.

    `proveedor_clave` agrega una clave por adjudicación y unas diez mil cadenas (una por proveedor): el
    año entero se sigue leyendo y el total no cambia. Medido el 2026-12-14 con la caché caliente y tres
    corridas por rama, la consulta del año sin filtros da la misma mediana con señales y sin ellas (6,3 s
    sobre una lectura de 15 s): el trabajo agregado no se distingue del ruido entre corridas.
    """
    textos: dict[str, str] = {}
    compradores: dict[tuple[str, str], dict] = {}
    fechas: dict[date, date] = {}
    claves: dict[str, str] = {}

    def texto(x):
        return textos.setdefault(x, x) if isinstance(x, str) else x

    out = []
    for a in adjudicaciones:
        comp = a["comprador"]
        if comp is not None:
            clave = (comp["id"], comp["nombre"])
            comp = compradores.setdefault(clave, {"id": texto(clave[0]), "nombre": texto(clave[1])})
        out.append(
            {
                "ocid": a["ocid"],
                "fecha": fechas.setdefault(a["fecha"], a["fecha"]),
                # La del award, si el lector la trae (uydatos >= 0.21.4): convertir con ella es lo
                # correcto, porque es el día del precio. Con lectores anteriores queda en None y se
                # usa `fecha`, que es la del registro publicado.
                "fecha_adjudicacion": fechas.setdefault(a["fecha_adjudicacion"], a["fecha_adjudicacion"])
                if a.get("fecha_adjudicacion")
                else None,
                "comprador": comp,
                "proveedor": None if a["proveedor"] is None else _PROVEEDOR_OMITIDO,
                "proveedor_clave": _clave_de_proveedor(a["proveedor"], claves),
                "estado": texto(a["estado"]),
                "modalidad": texto(a.get("modalidad")),
                "items": [
                    {
                        "descripcion": texto(i["descripcion"]),
                        "catalogo": texto(i.get("catalogo", "")),
                        "unidad": texto(i.get("unidad", "")),
                        "cantidad": i["cantidad"],
                        "precio_unitario": i["precio_unitario"],
                        "moneda": texto(i["moneda"]),
                        "importe": i["importe"],
                    }
                    for i in a["items"]
                ],
            }
        )
    return out


_sobrantes_memo: dict[str, object] = {}


def _copias_sobrantes(adjudicaciones: list[dict]) -> dict[int, str]:
    """Las adjudicaciones activas que repiten a otra de ocid menor: `id(adjudicación)` → ocid conservado.

    La huella es la de `dups.py` del plan del 21/12/2026: comprador, proveedor, fecha de adjudicación e
    ítems (catálogo, cantidad, precio unitario y moneda). Medido el 2026-12-22 sobre estos mismos registros:
    1.463 huellas con más de un ocid en 2025 (1.918 ocid sobrantes, $436,5 millones) y 3.421 en 2024
    (5.850, $704,8 millones). Por ocid sobrante se marca una sola adjudicación, como cuenta el plan.
    La huella no ve el número de resolución, que el archivo no trae: es una marca, no una prueba.

    Se recuerda para la lista del año en memoria: recorrerla cuesta lo mismo en cada consulta.
    """
    if _sobrantes_memo.get("de") is adjudicaciones:
        return _sobrantes_memo["sobrantes"]  # type: ignore[return-value]
    grupos: dict[tuple, list[dict]] = defaultdict(list)
    for a in adjudicaciones:
        if a["estado"] != "active":
            continue
        items = tuple(
            sorted(
                ((str(i.get("catalogo") or ""), i["cantidad"], i["precio_unitario"], i["moneda"]) for i in a["items"]),
                key=repr,
            )
        )
        comprador = a["comprador"]["nombre"] if a["comprador"] else ""
        grupos[(comprador, a.get("proveedor_clave"), a.get("fecha_adjudicacion"), items)].append(a)
    sobrantes: dict[int, str] = {}
    for copias in grupos.values():
        conservado = min(a["ocid"] for a in copias)
        vistos = {conservado}
        for a in copias:
            if a["ocid"] not in vistos:
                vistos.add(a["ocid"])
                sobrantes[id(a)] = conservado
    _sobrantes_memo.update({"de": adjudicaciones, "sobrantes": sobrantes})
    return sobrantes


_imposibles_memo: dict[str, object] = {}


def _registros_imposibles(adjudicaciones: list[dict]) -> dict[int, float]:
    """Los ítems activos que valen más de `VECES_EL_RESTO` veces el resto del año de su comprador.

    `id(ítem)` → cuántas veces el resto. El resto es lo que el mismo comprador adjudicó en pesos el año
    entero, sin ese ítem, y solo cuenta si tiene más de `MINIMO_ITEMS_COMPRADOR` ítems en pesos. Los ítems
    en otra moneda no se marcan: comparados con el resto en su moneda dan falsos positivos (medido el
    2026-12-22: un edificio de US$ 120.000 de Minería y Geología contra US$ 11.326 en dólares, con
    $9,6 millones en pesos ese año), y convertir el año entero pediría al BCU decenas de meses.
    No usa la mediana del catálogo: los dos registros de UTE del plan del 21/12/2026 no tienen ningún
    otro precio en su catálogo y unidad. Se recuerda para la lista del año en memoria, como las copias.

    Las copias de `_copias_sobrantes` no suman al resto ni cuentan para el mínimo: un registro imposible
    publicado dos veces valdría una vez el resto y se taparía solo. Igual se miden, con el resto sin
    copias, para que una copia cuyo original queda afuera de la consulta también se marque.
    """
    if _imposibles_memo.get("de") is adjudicaciones:
        return _imposibles_memo["imposibles"]  # type: ignore[return-value]
    copias = _copias_sobrantes(adjudicaciones)
    suma: dict[tuple[str, str], float] = defaultdict(float)
    cuantos: Counter = Counter()
    activos = []
    for a in adjudicaciones:
        if a["estado"] != "active":
            continue
        comprador = a["comprador"]["nombre"] if a["comprador"] else ""
        for i in a["items"]:
            if i["moneda"] == "UYU":
                clave = (comprador, "UYU")
                if id(a) not in copias:
                    suma[clave] += i["importe"]
                    cuantos[clave] += 1
                activos.append((clave, i, id(a) in copias))
    imposibles: dict[int, float] = {}
    for clave, i, es_copia in activos:
        resto = suma[clave] - (0.0 if es_copia else i["importe"])
        if cuantos[clave] > MINIMO_ITEMS_COMPRADOR and resto > 0 and i["importe"] > VECES_EL_RESTO * resto:
            imposibles[id(i)] = i["importe"] / resto
    _imposibles_memo.update({"de": adjudicaciones, "imposibles": imposibles})
    return imposibles


def _fecha_cotizacion(a: dict) -> date:
    """La fecha con la que se convierte un importe: la de adjudicación si el archivo la trae.

    `fecha` es la del registro publicado y `fecha_adjudicacion` la del award, que es el día del
    precio. No siempre coinciden: medido el 09/12/2026, cinco ambulancias del Ejército se adjudicaron
    el 21/01/2025 y su registro se publicó el 27/02/2025; con una fecha u otra el importe cambia
    3,1 %. Con lectores de `uydatos` que no exponen `fecha_adjudicacion`, queda `fecha`.

    También queda `fecha` si la de adjudicación es anterior al primer archivo: la ARCE trae filas con
    01/01/1970 (medido el 10/12/2026 en 2023, 2024 y 2025) y el BCU no cotiza ese día.
    """
    adjudicada = a.get("fecha_adjudicacion")
    if adjudicada and adjudicada.year >= PRIMER_ANIO_COMPRAS:
        return adjudicada
    return a["fecha"]


def _compras(anio: int) -> tuple[list[dict], str]:
    """Las adjudicaciones de un año: el ZIP en caché (el año en curso vence a la semana, los cerrados
    al año) y leído una sola vez por proceso. Solo se guarda un año en memoria, y compactado: pesa."""
    ruta = cache.directorio() / "compras" / f"{anio}.zip"
    ttl = 7 * cache.DIA if anio >= cache.hoy().year else 365 * cache.DIA
    if cache.vencido(ruta, ttl):
        cache.archivo(ruta, lambda p: compras.descargar(anio, p), _es_zip, ttl)
    estado_zip = ruta.stat()
    clave = (str(ruta), estado_zip.st_mtime_ns, estado_zip.st_size)
    if clave not in _compras_memo:
        _compras_memo.clear()
        _sobrantes_memo.clear()  # las marcas guardan la lista del año: sin esto quedarían dos años en memoria
        _imposibles_memo.clear()
        _compras_memo[clave] = _compactar_adjudicaciones(compras.iterar_adjudicaciones(ruta))
    cache.anotar_lectura(ruta)  # también cuando sale del memo: sigue siendo el respaldo
    return _compras_memo[clave], cache.sello(ruta)


def _exigir_comprador(adjs: list[dict], organismo: str, org: str, anio: int) -> None:
    """Un organismo que no figura como comprador se rechaza en vez de devolver 0: en 2025 las intendencias
    de Durazno, Lavalleja, Maldonado, Rocha y Soriano no figuran, y «0 adjudicaciones» se leería como «no
    compró nada». Sugiere compradores con alguna palabra distintiva del nombre pedido."""
    nombres: dict[str, int] = {}
    for a in adjs:
        c = a["comprador"]
        if c is None:
            continue
        if org in (_sin_tildes(c["nombre"]), _sin_tildes(c["id"])):
            return
        nombres[c["nombre"]] = nombres.get(c["nombre"], 0) + 1
    todas = set(org.replace(",", " ").split())
    distintivas = {p for p in todas if len(p) > 3 and p not in _PALABRAS_COMUNES}
    candidatos = [n for n in nombres if distintivas & set(_sin_tildes(n).split())]
    parecidos = sorted(candidatos, key=lambda n: (-len(todas & set(_sin_tildes(n).split())), -nombres[n]))[:5]
    raise ValueError(
        f"«{organismo}» no figura como comprador en el archivo de la ARCE de {anio}. Eso no prueba que no haya "
        "comprado: hay organismos que no publican sus adjudicaciones en este archivo."
        + (f" Compradores parecidos: {', '.join(parecidos)}." if parecidos else "")
    )


def _calza_rubro(item: dict, rubro: str) -> bool:
    """El catálogo de la ARCE empieza con el código: `757` es la familia y `7570` un hijo.

    Un ítem con `catalogo` vacío o `0` no declara clasificación: no se puede afirmar que sea del rubro.
    """
    catalogo = str(item.get("catalogo") or "").strip()
    return bool(catalogo) and catalogo not in ("0",) and catalogo.startswith(rubro)


def _senal_modalidad(adjs: list[dict], org: str, txt: str) -> tuple[SenalModalidad, dict[str, tuple[int, int]]]:
    """Cuántos procesos de la base pedida (organismo y texto) traen modalidad, contando `ocid` distintos.

    No mira el filtro `modalidad` ni la conversión: la modalidad está en el archivo, no en el BCU, y pedir
    una modalidad no puede volver cero la falta de modalidad. Las dos cifras van juntas porque no son la
    misma: un proceso con varios proveedores adjudicados es una fila por proveedor.

    Devuelve además, por organismo, `(procesos, sin modalidad)`. El `ocid` guarda su comprador en el mismo
    diccionario, así que el desglose sale de un recorrido y no de un segundo índice de procesos.
    """
    procesos: dict[str, tuple[Optional[str], str]] = {}
    adjudicaciones = 0
    filas_sin_modalidad = 0
    for a in adjs:
        if a["estado"] != "active":
            continue
        comp = a["comprador"] or {"id": "", "nombre": "(sin comprador en el archivo)"}
        if org and org not in (_sin_tildes(comp["nombre"]), _sin_tildes(comp["id"])):
            continue
        if txt and not any(txt in _sin_tildes(i["descripcion"]) for i in a["items"]):
            continue
        adjudicaciones += 1
        m = a.get("modalidad")
        filas_sin_modalidad += m is None
        procesos.setdefault(a["ocid"], (m, comp["id"]))
    con = sum(1 for m, _ in procesos.values() if m is not None)
    sin = len(procesos) - con
    por_organismo: dict[str, tuple[int, int]] = {}
    for m, comprador in procesos.values():
        cuantos, con_modalidad = por_organismo.get(comprador, (0, 0))
        por_organismo[comprador] = (cuantos + 1, con_modalidad + (m is not None))
    senal: SenalModalidad = {
        "procesos": len(procesos),
        "con_modalidad": con,
        "sin_modalidad": sin,
        "adjudicaciones": adjudicaciones,
        "pct_sin_modalidad_procesos": round(100 * sin / len(procesos), 2) if procesos else None,
        "pct_sin_modalidad_adjudicaciones": (
            round(100 * filas_sin_modalidad / adjudicaciones, 2) if adjudicaciones else None
        ),
        "por_modalidad": dict(Counter(m for m, _ in procesos.values() if m).most_common()),
    }
    return senal, {cid: (n, n - con_m) for cid, (n, con_m) in por_organismo.items()}


def _adjudicaciones_del_anio(anio: int, hoy: Optional[date]) -> tuple[list[dict], str]:
    """Las adjudicaciones de un año cerrado, o el rechazo con motivo que corresponde.

    Las dos herramientas de compras comparten estas guardas para que el año en curso se rechace con la misma
    explicación: la ARCE publica el histórico por año cerrado y el año en curso, por la API OCDS.
    """
    hoy_ = hoy or cache.hoy()
    if anio > hoy_.year:
        raise ValueError(
            f"año {anio}: es futuro. La ARCE publica un archivo por año desde {PRIMER_ANIO_COMPRAS}, y el del año "
            "en curso aparece recién cuando se publica. Para lo ya publicado en el año en curso están "
            "`adjudicaciones_recientes` (por organismo y rango) y `adjudicacion` (una compra por id)."
        )
    if anio < PRIMER_ANIO_COMPRAS:
        raise ValueError(f"año {anio}: la ARCE publica desde {PRIMER_ANIO_COMPRAS}")
    try:
        return _compras(anio)
    except compras.ComprasInvalido as e:
        if "no hay «Compras" not in str(e):
            raise
        raise ValueError(
            f"año {anio}: la ARCE publica el histórico por año cerrado y el de {anio} todavía no está. Para lo "
            "publicado en el año en curso están `adjudicaciones_recientes` y `adjudicacion`, que leen la API OCDS "
            "de la ARCE; acá se sirven los años cerrados."
        ) from None


def compras_estado(
    anio: int,
    organismo: str = "",
    buscar: str = "",
    cantidad: int = 10,
    hoy: Optional[date] = None,
    modalidad: str = "",
    rubro: str = "",
) -> ComprasEstado:
    _cantidad(cantidad, 50)
    hoy_ = hoy or cache.hoy()
    adjs, bajado = _adjudicaciones_del_anio(anio, hoy_)
    todos = adjs  # el año entero, para la mediana del grupo: los filtros de abajo no la cambian
    sobrante_de = _copias_sobrantes(todos)  # la huella mira el año entero y los ítems completos
    veces_el_resto = _registros_imposibles(todos)  # también: la marca no depende de los filtros
    mod = _sin_tildes(modalidad)
    if mod:
        conocidas = sorted({a["modalidad"] for a in adjs if a.get("modalidad")})
        if mod not in {_sin_tildes(m) for m in conocidas}:
            raise ValueError(
                f"modalidad «{modalidad}»: no figura en las compras de {anio}. Las que trae el archivo: "
                + ", ".join(conocidas)
            )
    org, txt = _sin_tildes(organismo), _sin_tildes(buscar)
    if org:
        _exigir_comprador(adjs, organismo, org, anio)
    sin_catalogo = 0
    if rubro:
        rubro = rubro.strip()
        if not rubro.isdigit():
            raise ValueError(
                f"rubro {rubro!r}: va el código del catálogo de la ARCE, que son dígitos (por ejemplo 7570 para "
                "neumáticos). Con `buscar` a secas se busca en el nombre del ítem, y ese nombre trae maquinaria "
                "«con neumáticos»."
            )
        del_rubro = [a for a in adjs if any(_calza_rubro(i, rubro) for i in a["items"])]
        if not del_rubro:
            codigos = Counter(
                i["catalogo"]
                for a in adjs
                for i in a["items"]
                if str(i.get("catalogo") or "").strip() not in ("", "0")
                and (not txt or txt in _sin_tildes(i["descripcion"]))
            )
            hay = ", ".join(f"{c} ({n})" for c, n in codigos.most_common(5))
            raise ValueError(
                f"rubro {rubro!r}: ningún ítem de {anio} con «{buscar or 'todo'}» tiene un catálogo que empiece así. "
                + (f"Los códigos que hay: {hay}" if hay else "La ARCE no trae catálogo para esa búsqueda.")
            )
        sin_catalogo = sum(
            1
            for a in del_rubro
            for i in a["items"]
            if not _calza_rubro(i, rubro)
            and str(i.get("catalogo") or "").strip() in ("", "0")
            and (not txt or txt in _sin_tildes(i["descripcion"]))
        )
        adjs = []
        sobrante_de = dict(sobrante_de)  # el memo no se toca: las copias filtradas son objetos nuevos
        for a in del_rubro:
            filtrada = {**a, "items": [i for i in a["items"] if _calza_rubro(i, rubro)]}
            if id(a) in sobrante_de:
                sobrante_de[id(filtrada)] = sobrante_de[id(a)]
            adjs.append(filtrada)
    base = compras.resumen(adjs, organismo, buscar, modalidad)

    elegidos = []  # (adjudicacion, item) activos que pasan organismo y texto; la modalidad se aplica al sumar
    for a in adjs:
        if a["estado"] != "active":
            continue
        comp = a["comprador"] or {"id": "", "nombre": "(sin comprador en el archivo)"}
        if org and org not in (_sin_tildes(comp["nombre"]), _sin_tildes(comp["id"])):
            continue
        for i in a["items"]:
            if i["moneda"] and (not txt or txt in _sin_tildes(i["descripcion"])):
                elegidos.append((a, comp, i))

    # Solo los meses que usa algún ítem en otra moneda: el archivo trae adjudicaciones de muchos años
    # antes, y un mes que el lector del BCU rechaza dentro del intervalo tumbaba la consulta entera.
    necesarios: set[tuple[int, date]] = set()
    for a, _, i in elegidos:
        codigo = compras.BCU_POR_MONEDA.get(i["moneda"])
        if i["moneda"] != "UYU" and codigo:
            necesarios.add((codigo, min(_fecha_cotizacion(a), hoy_)))
    series: dict[int, dict] = {}
    pedidos: set[tuple[int, date]] = set()
    rechazados: set[tuple[int, date]] = set()  # meses que el BCU contestó con error (issue #41)

    def pedir(codigo: int, dia: date) -> None:
        mes = dia.replace(day=1)
        if (codigo, mes) not in pedidos:
            pedidos.add((codigo, mes))
            fin_de_mes = (mes + timedelta(days=32)).replace(day=1) - timedelta(days=1)
            try:
                dias, _ = cache.bcu_serie(codigo, mes, fin_de_mes, hoy=hoy_)
            except bcu.BcuInvalido:
                # El BCU contestó, pero sin cotización usable para ese mes («No existe cotización para la
                # fecha indicada»): sus ítems quedan en `sin_convertir` y el aviso lo dice. Un fallo de red
                # no entra acá: sin conexión no hay año que contar y el error sube.
                dias = {}
                rechazados.add((codigo, mes))
            series.setdefault(codigo, {}).update(dias)

    for codigo, dia in sorted(necesarios):
        pedir(codigo, dia)
        if bcu.cotizacion_del_dia(series[codigo], dia, hacia_atras=True) is None:
            pedir(codigo, dia - timedelta(days=bcu.MAX_DIAS_ATRAS))  # `hacia_atras` cruza de mes

    def cotizar(codigo: int, fecha: date) -> Optional[float]:
        serie = series.get(codigo)
        return bcu.cotizacion_del_dia(serie, fecha, hacia_atras=True) if serie else None

    total, sin_convertir = 0.0, {}
    por_org: dict[str, dict] = {}
    copias: dict[str, PosibleDuplicado] = {}
    contados: set[str] = set()  # los ocid que suman al total de esta consulta
    con_pesos = []
    # Las señales usan la misma base (organismo y texto) sin el filtro de modalidad, y solo cuentan lo que
    # se pudo convertir a pesos. El denominador de la concentración es ese importe, no el total pedido:
    # así la cifra y su base viajan juntas y no dependen de lo que el BCU haya cotizado.
    por_proveedor: dict[str, float] = defaultdict(float)
    procesos_por_proveedor: dict[str, int] = defaultdict(int)
    ocids_por_proveedor: dict[str, list[str]] = {}
    por_org_senal: dict[str, dict] = {}
    importe_con_proveedor, importe_sin_proveedor = 0.0, 0.0
    ultimo_proceso = ("", "")
    for a, comp, i in elegidos:
        c = compras.convertir({i["moneda"]: i["importe"]}, _fecha_cotizacion(a), cotizar)
        pedida = not mod or _sin_tildes(a.get("modalidad") or "") == mod
        if pedida:
            for m, v in c["sin_convertir"].items():
                sin_convertir[m] = round(sin_convertir.get(m, 0.0) + v, 2)
        if c["sin_convertir"]:
            continue
        clave = a.get("proveedor_clave")
        o_senal = por_org_senal.get(comp["id"])
        if o_senal is None:
            o_senal = por_org_senal[comp["id"]] = {
                "nombre": comp["nombre"],
                "por_proveedor": defaultdict(float),
                "sin_proveedor": 0.0,
            }
        if clave:
            importe_con_proveedor += c["pesos"]
            por_proveedor[clave] += c["pesos"]
            o_senal["por_proveedor"][clave] += c["pesos"]
            if (a["ocid"], clave) != ultimo_proceso:  # una vez por proceso y proveedor, no por ítem
                procesos_por_proveedor[clave] += 1
                ultimo_proceso = (a["ocid"], clave)
            ejemplos = ocids_por_proveedor.setdefault(clave, [])
            if len(ejemplos) < 3 and a["ocid"] not in ejemplos:
                ejemplos.append(a["ocid"])
        else:
            importe_sin_proveedor += c["pesos"]
            o_senal["sin_proveedor"] += c["pesos"]
        if not pedida:
            continue
        total += c["pesos"]
        contados.add(a["ocid"])
        if id(a) in sobrante_de:
            copia = copias.setdefault(
                a["ocid"],
                {"ocid": a["ocid"], "igual_a": sobrante_de[id(a)], "organismo": comp["nombre"], "importe_pesos": 0.0},
            )
            copia["importe_pesos"] += c["pesos"]
        o = por_org.setdefault(
            comp["id"], {"nombre": comp["nombre"], "ocids": set(), "sin_modalidad": set(), "pesos": 0.0}
        )
        o["ocids"].add(a["ocid"])
        if a.get("modalidad") is None:
            o["sin_modalidad"].add(a["ocid"])
        o["pesos"] += c["pesos"]
        con_pesos.append((c["pesos"], a, comp, i))
    con_pesos.sort(key=lambda x: -x[0])

    # Un ítem repartido entre proveedores llega como una fila por proveedor, cada una con su parte de la
    # cantidad: la obra del acceso a Belén (1209547) son dos filas de 0,5 al 13,5 % de Salto 2025, y entera
    # es el 27 %. Los mayores ítems y el aviso del 20 % miran el ítem entero: mismo ocid, catálogo,
    # descripción, unidad, precio y moneda, de proveedores distintos. Dos filas iguales del mismo proveedor
    # no son un reparto y quedan aparte: OSE i410825 (2024) trae dos veces «Rubros Globales 2025» de un
    # proveedor, $763 millones cada una, y juntas inventaban un ítem del doble. Una fila sin proveedor
    # tampoco se junta. El total no cambia: es la misma plata sumada de otra forma.
    grupos: dict[tuple, list[list]] = defaultdict(list)
    filas_del_grupo: dict[int, list[tuple[float, dict]]] = {}  # id(grupo) → (pesos, adjudicación) de cada fila
    for p, a, comp, i in con_pesos:
        k = (a["ocid"], i.get("catalogo"), i["descripcion"], i.get("unidad"), i["precio_unitario"], i["moneda"])
        prov = a.get("proveedor_clave")
        g = next((g for g in grupos[k] if prov and g[4] and prov not in g[4]), None) if prov else None
        if g is None:
            g = [p, a, comp, dict(i), {prov} - {None}]
            grupos[k].append(g)
            filas_del_grupo[id(g)] = [(p, a)]
        else:
            filas_del_grupo[id(g)].append((p, a))
            g[0] += p
            g[3]["cantidad"] += i["cantidad"]
            g[4].add(prov)
    por_item = sorted((g for lista in grupos.values() for g in lista), key=lambda g: -g[0])

    # Señales. La concentración se mide sobre el importe de esta base, y se dice cuánto de ese importe
    # quedó sin proveedor en el archivo: un porcentaje sobre una base a medias no significa lo mismo.
    # El desempate por la clave ordena igual en cada consulta, aunque la clave no signifique nada.
    orden_proveedores = sorted(por_proveedor.items(), key=lambda kv: (-kv[1], kv[0]))
    importe_senales = importe_con_proveedor + importe_sin_proveedor

    def pct_de_los_primeros(n: int) -> Optional[float]:
        if not importe_senales:
            return None
        return round(100 * sum(v for _, v in orden_proveedores[:n]) / importe_senales, 2)

    concentracion: SenalConcentracion = {
        "proveedores": len(por_proveedor),
        "importe_pesos": round(importe_senales, 2),
        "importe_sin_proveedor_pesos": round(importe_sin_proveedor, 2),
        "cobertura": round(importe_con_proveedor / importe_senales, 4) if importe_senales else None,
        "pct_top_1": pct_de_los_primeros(1),
        "pct_top_5": pct_de_los_primeros(5),
        "pct_top_10": pct_de_los_primeros(10),
        "dominantes": [
            {
                "puesto": puesto,
                "importe_pesos": round(importe, 2),
                "pct_del_importe": round(100 * importe / importe_senales, 2) if importe_senales else 0.0,
                "procesos": procesos_por_proveedor[clave],
                "ocids": ocids_por_proveedor.get(clave, []),
            }
            for puesto, (clave, importe) in enumerate(orden_proveedores[:5], start=1)
        ],
    }
    modalidad_senal, procesos_por_organismo = _senal_modalidad(adjs, org, txt)
    por_organismo: list[OrganismoSenal] = []
    for cid, o in por_org_senal.items():
        propios = sorted(o["por_proveedor"].values(), reverse=True)
        suyo = sum(propios) + o["sin_proveedor"]
        procesos, sin_modalidad = procesos_por_organismo.get(cid, (0, 0))
        por_organismo.append(
            {
                "nombre": o["nombre"],
                "importe_pesos": round(suyo, 2),
                "cobertura": round(sum(propios) / suyo, 4) if suyo else None,
                "proveedores": len(propios),
                "pct_top_1": round(100 * sum(propios[:1]) / suyo, 2) if suyo else None,
                "pct_top_5": round(100 * sum(propios[:5]) / suyo, 2) if suyo else None,
                "pct_top_10": round(100 * sum(propios[:10]) / suyo, 2) if suyo else None,
                "procesos": procesos,
                "sin_modalidad": sin_modalidad,
                "pct_sin_modalidad_procesos": round(100 * sin_modalidad / procesos, 2) if procesos else None,
            }
        )
    por_organismo.sort(key=lambda o: -o["importe_pesos"])
    senales: Senales = {
        "concentracion": concentracion,
        "modalidad": modalidad_senal,
        "por_organismo": por_organismo[:cantidad],
        "por_organismo_total": len(por_organismo),
        "umbrales": {
            "concentracion_pct": UMBRAL_CONCENTRACION_PCT,
            "sin_modalidad_pct": UMBRAL_SIN_MODALIDAD_PCT,
            "minimo_procesos": MINIMO_PROCESOS_SENALES,
        },
    }

    # Precio de referencia de los mayores ítems: la mediana del mismo catálogo, unidad y moneda en el
    # año entero, sin los filtros pedidos. Nunca compara una caja con una unidad. Solo se calcula para
    # los grupos de los mayores: recorrer el año una vez más por cinco claves es barato.
    claves = {(str(i.get("catalogo") or ""), i.get("unidad") or "", i["moneda"]) for _, _, _, i, _ in por_item[:5]}
    precios_del_grupo: dict[tuple[str, str, str], list[float]] = defaultdict(list)
    if claves:
        for a in todos:
            if a["estado"] != "active":
                continue
            for i in a["items"]:
                k = (str(i.get("catalogo") or ""), i.get("unidad") or "", i["moneda"])
                if k in claves and i["precio_unitario"] > 0:
                    precios_del_grupo[k].append(i["precio_unitario"])

    def referencia(i: dict) -> dict:
        k = (str(i.get("catalogo") or ""), i.get("unidad") or "", i["moneda"])
        valores = precios_del_grupo.get(k, [])
        if len(valores) < compras.MINIMO_PARA_ATIPICOS:
            return {
                "mediana_del_grupo": None,
                "n_del_grupo": len(valores),
                "veces_la_mediana": None,
                "precio_atipico": False,
            }
        mediana = statistics.median(valores)
        veces = i["precio_unitario"] / mediana if mediana else None
        return {
            "mediana_del_grupo": round(mediana, 4),
            "n_del_grupo": len(valores),
            "veces_la_mediana": round(veces, 4) if veces is not None else None,
            "precio_atipico": bool(veces and veces > compras.VECES_ATIPICO),
        }

    mayores: list[ItemMayor] = [
        {
            "ocid": a["ocid"],
            "organismo": comp["nombre"],
            "descripcion": i["descripcion"],
            "catalogo": i["catalogo"],
            "cantidad": i["cantidad"],
            "precio_unitario": i["precio_unitario"],
            "moneda": i["moneda"],
            "importe_pesos": round(p, 2),
            "pct_del_total": round(100 * p / total, 2) if total else 0.0,
            **referencia(i),
            "proveedores": len(proveedores),
        }
        for p, a, comp, i, proveedores in por_item[:5]
    ]
    # El 20 % avisa y no descuenta: una obra grande de una intendencia también pesa. El total depurado
    # saca los registros imposibles y las copias; una copia sobrante ya sale por duplicada y no se
    # resta otra vez.
    # Una copia solo se descuenta si su original también suma en esta consulta. La modalidad sale del
    # llamado de cada ocid y la copia puede tener otra (198 de las 1.918 copias de 2025, medido el
    # 2026-12-22): sin su original, descontarla dejaría la compra contada cero veces.
    copias = {ocid: d for ocid, d in copias.items() if d["igual_a"] in contados}

    def es_copia(a: dict) -> bool:
        return id(a) in sobrante_de and a["ocid"] in copias

    imposibles = [x for x in con_pesos if id(x[3]) in veces_el_resto and not es_copia(x[1])]
    # Un ítem repartido puede tener filas que son copias y filas que no: el 20 % pesa solo las que no.
    sin_copias = []
    for g in por_item:
        propias = [(p, a) for p, a in filas_del_grupo[id(g)] if not es_copia(a)]
        if propias:
            sin_copias.append([sum(p for p, _ in propias), propias[0][1], *g[2:]])
    dominantes = (
        [x for x in sin_copias if total and 100 * x[0] / total > UMBRAL_AVISO_PCT]
        if len(con_pesos) >= MINIMO_ITEMS_AVISO
        else []
    )
    duplicados = sorted(copias.values(), key=lambda d: (-d["importe_pesos"], d["ocid"]))
    for d in duplicados:
        d["importe_pesos"] = round(d["importe_pesos"], 2)
    importe_duplicado = sum(d["importe_pesos"] for d in duplicados)
    total_depurado = total - sum(p for p, _, _, _ in imposibles) - importe_duplicado
    avisos: list[AvisoEstructurado] = []
    for p, a, comp, i in imposibles:
        veces = round(veces_el_resto[id(i)], 1)
        avisos.append(
            {
                "codigo": "registro_imposible",
                "alcance": "total",
                "motivo": (
                    f"{i['descripcion'][:60]} ({a['ocid']}) vale {veces} veces todo lo demás que "
                    f"{comp['nombre']} adjudicó en el año: queda en `total_pesos` y fuera de `total_depurado`."
                ),
                "evidencia": {
                    "ocid": a["ocid"],
                    "organismo": comp["nombre"],
                    "descripcion": i["descripcion"],
                    "importe_pesos": round(p, 2),
                    "veces_el_resto": veces,
                },
            }
        )
    for p, a, _, i, proveedores in dominantes:
        pct = round(100 * p / total, 2)
        avisos.append(
            {
                "codigo": "item_dominante",
                "alcance": "total",
                "motivo": (
                    f"Un solo ítem es el {pct}% del total en pesos: en estos archivos hay registros con "
                    "cantidad × precio imposibles."
                ),
                "evidencia": {
                    "ocid": a["ocid"],
                    "descripcion": i["descripcion"],
                    "importe_pesos": round(p, 2),
                    "pct_del_total": pct,
                    "proveedores": len(proveedores),
                },
            }
        )
    aviso = ""
    if dominantes:
        cuantos = (
            "un solo ítem pasa del 20 % del total"
            if len(dominantes) == 1
            else f"{len(dominantes)} ítems pasan solos del 20 % del total"
        )
        aviso = (
            f"Atención: {cuantos}, y el mayor es el {mayores[0]['pct_del_total']}% "
            f"({mayores[0]['descripcion'][:60]}, {mayores[0]['cantidad']} × {mayores[0]['precio_unitario']}). "
            "En estos archivos hay registros con cantidad × precio imposibles; revisar los mayores ítems antes "
            "de citar el total. `total_depurado` no lo descuenta por pesar mucho: solo saca los registros "
            "imposibles y las copias."
        )
    if imposibles:
        texto_imp = (
            f"{len(imposibles)} ítem(s) valen más de {VECES_EL_RESTO:g} veces el resto del año de su comprador "
            f"(el mayor, {imposibles[0][1]['ocid']}): `total_depurado` no los cuenta."
        )
        aviso = f"{aviso} Además: {texto_imp}" if aviso else texto_imp
    if duplicados:
        mayor = duplicados[0]
        texto_dup = (
            f"{len(duplicados)} adjudicaciones repiten a otra publicada con otro ocid (mismo comprador, proveedor, "
            f"fecha e ítems): ${f'{importe_duplicado:,.0f}'.replace(',', '.')} que `total_depurado` no cuenta. "
            f"La mayor es {mayor['ocid']}, igual a {mayor['igual_a']}. Pueden ser compras legítimas idénticas: "
            "confirmar con la resolución de la ficha de la ARCE."
        )
        aviso = f"{aviso} Además: {texto_dup}" if aviso else texto_dup
        avisos.append(
            {
                "codigo": "posibles_duplicados",
                "alcance": "total",
                "motivo": texto_dup,
                "evidencia": {
                    "copias": len(duplicados),
                    "importe_pesos": round(importe_duplicado, 2),
                    "ocid": mayor["ocid"],
                    "igual_a": mayor["igual_a"],
                },
            }
        )
    if rechazados:
        iso = {c: m for m, c in compras.BCU_POR_MONEDA.items()}
        meses = ", ".join(f"{iso.get(c, c)} {m:%Y-%m}" for c, m in sorted(rechazados))
        sin_bcu = (
            f"El BCU no dio cotización para {meses}: los ítems que se convertían con esos meses quedan en "
            "`sin_convertir` y no se suman al total en pesos."
        )
        aviso = f"{aviso} Además: {sin_bcu}" if aviso else sin_bcu
        avisos.append(
            {
                "codigo": "sin_cotizacion",
                "alcance": "conversion",
                "motivo": (
                    f"El BCU no dio cotización para {meses}: esos ítems quedan en `sin_convertir` y no están "
                    "en el total en pesos."
                ),
                "evidencia": {"meses": meses},
            }
        )
    if mod and base["sin_modalidad"]:
        todas = compras.resumen(adjs, organismo, buscar)["adjudicaciones"]  # sin filtrar por modalidad
        piso = (
            f"La cifra de «{modalidad}» es un piso: {base['sin_modalidad']} de {todas} adjudicaciones "
            f"({round(100 * base['sin_modalidad'] / todas, 1)}%) no traen modalidad en el archivo de la "
            "ARCE (no tienen llamado publicado) y pudieron ser de esta modalidad o de otra."
        )
        aviso = f"{piso} Además: {aviso}" if aviso else piso
        avisos.append(
            {
                "codigo": "modalidad_filtrada_es_piso",
                "alcance": "modalidad",
                "motivo": (
                    f"{base['sin_modalidad']} de {todas} adjudicaciones no traen modalidad y pudieron ser de "
                    f"«{modalidad}»: la cifra es un piso."
                ),
                "evidencia": {
                    "sin_modalidad": base["sin_modalidad"],
                    "adjudicaciones": todas,
                    "pct_sin_modalidad": round(100 * base["sin_modalidad"] / todas, 2),
                    "modalidad": modalidad,
                },
            }
        )
    organismos: list[OrganismoComprador] = [
        {
            "nombre": o["nombre"],
            "adjudicaciones": len(o["ocids"]),
            "pesos": round(o["pesos"], 2),
            "sin_modalidad": len(o["sin_modalidad"]),  # sobre los mismos ocids que `adjudicaciones`
        }
        for o in sorted(por_org.values(), key=lambda o: -o["pesos"])[:cantidad]
    ]
    precios: dict = {"grupos": [], "excluidos": {}}
    if txt:
        precios = compras.precios_de_referencia(adjs, buscar, organismo, modalidad, atipicos=3)
        dudosos = [
            g for g in precios["grupos"][:GRUPOS_DE_PRECIOS] if g["n_atipicos"] > FRACCION_ATIPICOS_AVISO * g["n"]
        ]
        if dudosos:
            detalle = "; ".join(
                f"«{g['descripcion'][:50]}» por {g['unidad']}, {g['n_atipicos']} de {g['n']}" for g in dudosos
            )
            cuantos = "1 grupo" if len(dudosos) == 1 else f"{len(dudosos)} grupos"
            nota_precios = (
                f"La unidad declarada no es confiable en {cuantos}, con precios a más de diez veces "
                f"de la mediana: {detalle}. Puede haber precios de una unidad cargados como caja, y al revés. "
                "Revisar los atípicos antes de usar esos precios."
            )
            aviso = f"{aviso} Además: {nota_precios}" if aviso else nota_precios
            avisos.append(
                {
                    "codigo": "unidad_poco_confiable",
                    "alcance": "precios",
                    "motivo": (
                        f"La unidad declarada no es confiable en {cuantos}, con precios a más de diez veces de "
                        "la mediana: puede haber precios de una unidad cargados como caja, y al revés."
                    ),
                    "evidencia": {
                        "grupos": len(dudosos),
                        "atipicos": sum(g["n_atipicos"] for g in dudosos),
                        "observaciones": sum(g["n"] for g in dudosos),
                    },
                }
            )

    # Avisos de las señales. El umbral se mide sobre el importe de la base y solo se señala con procesos
    # suficientes: con diez procesos, cinco proveedores concentrando el 80 % es lo esperable.
    procesos_senal = modalidad_senal["procesos"]
    pct_top_5 = concentracion["pct_top_5"]
    pct_sin_modalidad = modalidad_senal["pct_sin_modalidad_procesos"]
    if procesos_senal and procesos_senal < MINIMO_PROCESOS_SENALES:
        avisos.append(
            {
                "codigo": "base_chica_para_senales",
                "alcance": "senales",
                "motivo": (
                    f"La base son {procesos_senal} procesos: los porcentajes de `senales` no alcanzan para "
                    f"señalar concentración ni falta de modalidad, que se avisan desde {MINIMO_PROCESOS_SENALES}."
                ),
                "evidencia": {"procesos": procesos_senal},
            }
        )
    if pct_top_5 is not None and pct_top_5 >= UMBRAL_CONCENTRACION_PCT and procesos_senal >= MINIMO_PROCESOS_SENALES:
        detalle = (
            f"Los cinco mayores proveedores se llevan el {pct_top_5}% del importe de esta consulta "
            f"({concentracion['proveedores']} proveedores en {procesos_senal} procesos)."
        )
        aviso = f"{aviso} Además: {detalle}" if aviso else detalle
        avisos.append(
            {
                "codigo": "concentracion_alta",
                "alcance": "concentracion",
                "motivo": (
                    f"Los cinco mayores proveedores concentran el {pct_top_5}% del importe, por encima del "
                    f"umbral de {UMBRAL_CONCENTRACION_PCT}% fijado sobre el p90 de 2025. No prueba "
                    "irregularidad: prioriza revisar."
                ),
                "evidencia": {
                    "pct_top_5": pct_top_5,
                    "pct_top_1": concentracion["pct_top_1"] or 0.0,
                    "proveedores": concentracion["proveedores"],
                    "procesos": procesos_senal,
                    "umbral": UMBRAL_CONCENTRACION_PCT,
                },
            }
        )
    if (
        pct_sin_modalidad is not None
        and pct_sin_modalidad >= UMBRAL_SIN_MODALIDAD_PCT
        and procesos_senal >= MINIMO_PROCESOS_SENALES
    ):
        detalle = (
            f"El {pct_sin_modalidad}% de los procesos de esta consulta no trae modalidad en el archivo de la "
            "ARCE: no se puede decir que sean compra directa, solo que no se sabe."
        )
        aviso = f"{aviso} Además: {detalle}" if aviso else detalle
        avisos.append(
            {
                "codigo": "sin_modalidad_alta",
                "alcance": "modalidad",
                "motivo": detalle,
                "evidencia": {
                    "pct_sin_modalidad_procesos": pct_sin_modalidad,
                    "procesos": procesos_senal,
                    "sin_modalidad": modalidad_senal["sin_modalidad"],
                    "umbral": UMBRAL_SIN_MODALIDAD_PCT,
                },
            }
        )
    if importe_sin_proveedor > 0:
        cobertura = concentracion["cobertura"] or 0.0
        avisos.append(
            {
                "codigo": "importe_sin_proveedor",
                "alcance": "concentracion",
                "motivo": (
                    f"{round(100 * (1 - cobertura), 2)}% del importe de esta consulta viene de adjudicaciones "
                    "sin proveedor en el archivo: queda en el denominador de `pct_top_*` sin poder atribuirse."
                ),
                "evidencia": {
                    "importe_sin_proveedor_pesos": round(importe_sin_proveedor, 2),
                    "cobertura": cobertura,
                },
            }
        )
    return {
        "anio": anio,
        "organismo": organismo or None,
        "buscar": buscar or None,
        "modalidad": modalidad or None,
        "rubro": rubro or None,
        "adjudicaciones": base["adjudicaciones"],
        "items": base["items"],
        "total_pesos": round(total, 2),
        "total_depurado": round(total_depurado, 2),
        "items_depurados": len(imposibles),
        "posibles_duplicados": duplicados[:cantidad],
        "posibles_duplicados_total": len(duplicados),
        "importe_duplicado_pesos": round(importe_duplicado, 2),
        "importes_por_moneda": base["importes"],
        "sin_moneda": base["sin_moneda"],
        "sin_convertir": sin_convertir,
        "excluidas_por_estado": base["excluidas_por_estado"],
        "por_modalidad": base["por_modalidad"],
        "sin_modalidad": base["sin_modalidad"],
        "organismos": organismos,
        "organismos_total": len(por_org),
        "mayores_items": mayores,
        "precios_unitarios": precios["grupos"][:GRUPOS_DE_PRECIOS],
        "precios_excluidos": precios["excluidos"],
        "senales": senales,
        "avisos": avisos,
        "aviso": aviso,
        "nota": NOTA_COMPRAS
        + (
            f" `rubro` filtra por el código del catálogo de la ARCE (por prefijo), no por el nombre del ítem: "
            f"{sin_catalogo} de los ítems de esta búsqueda no traen catálogo y quedaron afuera."
            if rubro
            else ""
        ),
        "fuente": FUENTE_COMPRAS,
        "bajado": bajado,
    }


#: Las formas de `suppliers[].id` en el archivo de la ARCE. Medido el 2026-12-15 con el ZIP de 2025 sobre
#: las 140.128 adjudicaciones activas: 139.120 son `R/` + doce dígitos (99,3 %), 108 `C/` + ocho (cédula),
#: 298 `T/` + cinco y el resto identificaciones del exterior (`X/USA75-2001539`). Catorce traen un espacio
#: después de la barra («R/ 210000000019»), así que se prueban las dos formas.
FORMAS_DE_DOCUMENTO = (
    "R/210000000019 (RUT, 99,3 % de las adjudicaciones), C/12345672, T/29068 y X/USA75-2001539 (del exterior)"
)


def _candidatos_de_documento(documento: str) -> list[str]:
    """Las formas en que ese documento puede figurar en el archivo, sin adivinar de más.

    Acepta el prefijo tal como viene («R/210000000019»), doce dígitos sueltos y ocho dígitos sueltos, que en
    este archivo son cédula. Cualquier otra cosa se rechaza: preferible un motivo a una identificación
    inventada que devolvería cero.
    """
    limpio = " ".join(documento.split()).upper()
    if "/" in limpio:
        prefijo, resto = limpio.split("/", 1)
        resto = resto.replace(" ", "")
        # Catorce registros de 2025 traen un espacio después de la barra: se prueban las dos formas.
        return [f"{prefijo.strip()}/{resto}", f"{prefijo.strip()}/ {resto}"]
    digitos = re.sub(r"[.\-\s]", "", limpio)
    if digitos.isdigit():
        if len(digitos) == 12:
            return [f"R/{digitos}"]
        if len(digitos) == 8:
            return [f"C/{digitos}"]
    return []


class OrganismoDelProveedor(TypedDict):
    """Dónde se le adjudicó a un proveedor, sin decir qué vendió ni a qué precio."""

    nombre: str
    importe_pesos: float
    procesos: int
    ocids: list[str]
    #: Qué parte del importe del organismo es suya. Solo con `organismo`, porque hay que convertir el
    #: organismo entero para saberlo.
    pct_del_organismo: Optional[float]


class ComprasDeProveedor(cache.Procedencia, TypedDict):
    """La respuesta de `compras_proveedor()`."""

    anio: int
    #: La identificación con la que se buscó, en la forma del archivo. Null cuando se buscó por `ocid`.
    documento: Optional[str]
    #: El `ocid` con el que se buscó, cuando se entró por una adjudicación. Null cuando se buscó por documento.
    ocid: Optional[str]
    importe_pesos: float
    procesos: int
    adjudicaciones: int
    #: Los `cantidad` organismos donde más se le adjudicó, de mayor a menor.
    organismos: list[OrganismoDelProveedor]
    #: Cuántos organismos son en total: la lista de arriba va recortada.
    organismos_total: int
    sin_convertir: dict[str, float]
    sin_moneda: float
    aviso: str
    nota: str
    fuente: str
    bajado: str
    copia_vencida: NotRequired[bool]


def _pesos_de(adjudicacion: dict, item: dict, cotizar) -> Optional[float]:
    """El importe del ítem en pesos con la misma función que `compras_estado`, o None si no hay cotización."""
    convertido = compras.convertir({item["moneda"]: item["importe"]}, _fecha_cotizacion(adjudicacion), cotizar)
    if convertido["sin_convertir"]:
        return None
    return convertido["pesos"]


def _cotizador(hoy_: date):
    """Un `cotizar(codigo, fecha)` que pide al BCU el mes que haga falta y lo recuerda en el disco."""
    series: dict[int, dict] = {}
    pedidos: set[tuple[int, date]] = set()

    def cotizar(codigo: int, fecha: date) -> Optional[float]:
        for intento in (fecha, fecha - timedelta(days=bcu.MAX_DIAS_ATRAS)):
            mes = intento.replace(day=1)
            if (codigo, mes) not in pedidos:
                pedidos.add((codigo, mes))
                fin_de_mes = (mes + timedelta(days=32)).replace(day=1) - timedelta(days=1)
                try:
                    dias, _ = cache.bcu_serie(codigo, mes, fin_de_mes, hoy=hoy_)
                except bcu.BcuInvalido:
                    dias = {}
                series.setdefault(codigo, {}).update(dias)
            cotizacion = bcu.cotizacion_del_dia(series[codigo], fecha, hacia_atras=True)
            if cotizacion is not None:
                return cotizacion
        return None

    return cotizar


def compras_proveedor(
    anio: int,
    documento: str = "",
    organismo: str = "",
    cantidad: int = 10,
    hoy: Optional[date] = None,
    ocid: str = "",
) -> ComprasDeProveedor:
    _cantidad(cantidad, 50)
    hoy_ = hoy or cache.hoy()
    if bool(documento) == bool(ocid):
        raise ValueError(
            "pasá `documento` (un RUT o una cédula) o `ocid` (el identificador de una adjudicación), uno de los "
            "dos: con el documento se busca a ese proveedor en todo el año; con el `ocid` se busca al proveedor de "
            "esa adjudicación, sin decir quién es."
        )
    if ocid:
        candidatos, claves = [], set()
    else:
        candidatos = _candidatos_de_documento(documento)
        if not candidatos:
            raise ValueError(
                f"«{documento}» no es una identificación de proveedor que este archivo use. Las formas que hay: "
                f"{FORMAS_DE_DOCUMENTO}. Con el RUT de doce dígitos alcanza: se busca como R/."
            )
        claves = {_clave_de_proveedor({"id": c}, {}) for c in candidatos}
    adjs, bajado = _adjudicaciones_del_anio(anio, hoy_)
    if ocid:
        de_esa = [a for a in adjs if a["ocid"] == ocid.strip()]
        if not de_esa:
            raise ValueError(
                f"«{ocid}» no está en el archivo de {anio}. Un `ocid` es de un año: si la adjudicación se publicó "
                "en otro, hay que pedir ese año."
            )
        claves = {a["proveedor_clave"] for a in de_esa if a.get("proveedor_clave")}
        if not claves:
            raise ValueError(
                f"«{ocid}» no trae proveedor en el archivo, así que no hay a quién seguir. En 2025 hay 4.151 "
                "adjudicaciones así."
            )
    org = _sin_tildes(organismo)
    if org:
        _exigir_comprador(adjs, organismo, org, anio)
    suyas = []
    for a in adjs:
        if a["estado"] != "active" or a.get("proveedor_clave") not in claves:
            continue
        comp = a["comprador"] or {"id": "", "nombre": "(sin comprador en el archivo)"}
        if org and org not in (_sin_tildes(comp["nombre"]), _sin_tildes(comp["id"])):
            continue
        suyas.append((a, comp))
    if not suyas:
        donde = f" en «{organismo}»" if organismo else ""
        raise ValueError(
            f"«{documento or ocid}» no figura en las adjudicaciones activas de {anio}{donde}. Eso no prueba que no "
            f"haya vendido: hay adjudicaciones sin proveedor en el archivo (4.151 en 2025) y otras que se publican "
            f"en otro año. Las formas que usa el archivo: {FORMAS_DE_DOCUMENTO}."
        )

    cotizar = _cotizador(hoy_)
    importe, sin_convertir, sin_moneda = 0.0, {}, 0.0
    por_organismo: dict[str, dict] = {}
    ocids: set[str] = set()
    for a, comp in suyas:
        o = por_organismo.setdefault(comp["id"], {"nombre": comp["nombre"], "importe": 0.0, "ocids": [], "procesos": 0})
        if a["ocid"] not in ocids:
            ocids.add(a["ocid"])
            o["procesos"] += 1
            if len(o["ocids"]) < 5:
                o["ocids"].append(a["ocid"])
        for i in a["items"]:
            if not i["moneda"]:
                sin_moneda += i["importe"]
                continue
            pesos = _pesos_de(a, i, cotizar)
            if pesos is None:
                sin_convertir[i["moneda"]] = round(sin_convertir.get(i["moneda"], 0.0) + i["importe"], 2)
                continue
            importe += pesos
            o["importe"] += pesos

    # La proporción dentro del organismo pide convertir el organismo entero: solo se hace si se pidió.
    total_org: Optional[float] = None
    if org:
        total_org = 0.0
        for a in adjs:
            if a["estado"] != "active":
                continue
            comp = a["comprador"] or {"id": "", "nombre": ""}
            if org not in (_sin_tildes(comp["nombre"]), _sin_tildes(comp["id"])):
                continue
            for i in a["items"]:
                if i["moneda"]:
                    pesos = _pesos_de(a, i, cotizar)
                    if pesos is not None:
                        total_org += pesos

    organismos: list[OrganismoDelProveedor] = [
        {
            "nombre": o["nombre"],
            "importe_pesos": round(o["importe"], 2),
            "procesos": o["procesos"],
            "ocids": o["ocids"],
            "pct_del_organismo": (round(100 * o["importe"] / total_org, 2) if (organismo and total_org) else None),
        }
        for o in sorted(por_organismo.values(), key=lambda o: -o["importe"])[:cantidad]
    ]
    aviso = ""
    if sin_convertir:
        meses = ", ".join(sorted(sin_convertir))
        aviso = (
            f"El BCU no dio cotización para {meses}: esos ítems no están en `importe_pesos` y quedan en "
            "`sin_convertir`."
        )
    figura = (
        next(
            (
                c
                for c in candidatos
                if _clave_de_proveedor({"id": c}, {}) in {a.get("proveedor_clave") for a, _ in suyas}
            ),
            candidatos[0],
        )
        if candidatos
        else None
    )
    return {
        "anio": anio,
        "documento": figura,
        "ocid": ocid.strip() or None,
        "importe_pesos": round(importe, 2),
        "procesos": len(ocids),
        "adjudicaciones": len(suyas),
        "organismos": organismos,
        "organismos_total": len(por_organismo),
        "sin_convertir": sin_convertir,
        "sin_moneda": round(sin_moneda, 2),
        "aviso": aviso,
        "nota": (
            "Las adjudicaciones son las activas del archivo de publicación: no incluye prórrogas ni compras "
            "centralizadas que la ARCE no publica acá. El importe es cantidad × precio unitario, cada moneda "
            "llevada a pesos con la cotización del día de la adjudicación. `procesos` cuenta ocid distintos: una "
            "misma compra puede tener varias adjudicaciones a este proveedor. `organismos` trae los `cantidad` "
            "mayores por importe y `organismos_total` cuenta todos. Con `ocid` se llega al proveedor de esa "
            "adjudicación sin saber quién es: sirve para ver si el mismo proveedor aparece en otros organismos. "
            "La respuesta NO trae el nombre del proveedor ni su documento: para el nombre está el ocid en el "
            "portal de la ARCE. Si el proveedor es una persona física, lo que le vendió al Estado es un dato "
            "personal: no lo publiques sin decidir antes qué corresponde."
        ),
        "fuente": FUENTE_COMPRAS,
        "bajado": bajado,
    }


LEGISLATURA_ACTUAL = 50


LEGISLATURAS_ASISTENCIA = range(46, LEGISLATURA_ACTUAL + 1)


LEGISLATURAS_PROYECTOS = range(42, LEGISLATURA_ACTUAL + 1)


class FilaAsistencia(TypedDict):
    nombre: Optional[str]
    citaciones: int
    asistencias: int
    faltas_con_aviso: int
    faltas_sin_aviso: int
    licencias: int
    pasajes_a_presidente: int
    pct_asistencia: Optional[float]


class TasaPedidos(TypedDict):
    """Cuántos pedidos hay en cada estado y qué porcentaje de los que ya cumplieron el plazo se contestó."""

    pedidos: int
    contestado: int
    vencido: int
    sin_contestar: int
    no_entregado: int
    con_plazo_cumplido: int
    pct_contestado_con_plazo_cumplido: Optional[float]


class OrganismoPedidos(TasaPedidos):
    organismo: str


class SemestrePedidos(TasaPedidos):
    semestre: str


class PedidoInforme(TypedDict):
    fecha: str
    organismo: str
    autores: list[str]
    tema: str
    estado: str
    url_oficio: str
    url_contestacion: Optional[str]


class PedidosDeInformes(cache.Procedencia, TypedDict):
    """La respuesta de `pedidos_de_informes()`."""

    desde: str
    hasta: str
    plazo_dias: int
    total: TasaPedidos
    por_organismo: list[OrganismoPedidos]
    por_semestre: list[SemestrePedidos]
    pedidos_por_partido: dict[str, int]
    autores_sin_identificar: dict[str, int]
    contestados_sin_enlace: int
    con_varios_autores: int
    repetidos: int
    pedidos: list[PedidoInforme]
    nota: str
    fuente: str
    bajado: str
    copia_vencida: NotRequired[bool]
    aviso: NotRequired[str]


class AsistenciaParlamentaria(cache.Procedencia, TypedDict):
    """La respuesta de `asistencia_parlamentaria()`."""

    camara: str
    legislatura: int
    personas: int
    filas_sin_nombre: int
    nombres_repetidos: list[str]
    minimo_citaciones: int
    con_el_minimo: int
    fuera_por_pocas_citaciones: int
    menor_asistencia: list[FilaAsistencia]
    mayor_asistencia: list[FilaAsistencia]
    encontrados: list[FilaAsistencia]
    nota: str
    fuente: str
    bajado: str
    copia_vencida: NotRequired[bool]
    aviso: NotRequired[str]


class Ley(TypedDict):
    numero: int
    fecha: str
    titulo: str
    texto_impo: str
    texto_parlamento: str
    cantidad_que_cita: Optional[int]
    cantidad_que_la_citan: Optional[int]


class Leyes(cache.Procedencia, TypedDict):
    """La respuesta de `leyes()`."""

    total: int
    leyes: list[Ley]
    duplicadas_descartadas: int
    sin_numero_descartadas: int
    en_conflicto: list[int]
    nota: str
    fuente: str
    bajado: str
    copia_vencida: NotRequired[bool]
    aviso: NotRequired[str]


class Proyecto(TypedDict):
    asunto: int
    fecha: str
    titulo: str
    tipo: Optional[str]
    legislaturas: list[int]


class ProyectosParlamento(cache.Procedencia, TypedDict):
    """La respuesta de `proyectos_parlamento()`."""

    total: int
    proyectos: list[Proyecto]
    nota: str
    fuente: str
    bajado: str
    copia_vencida: NotRequired[bool]
    aviso: NotRequired[str]


def _archivo_parlamento(clave: str, legislatura: Optional[int] = None) -> Path:
    """Un archivo del Parlamento en caché: la legislatura en curso y las leyes vencen al día, las
    legislaturas cerradas al año."""
    unico = legislatura is None
    nombre = f"{clave}.csv" if unico else f"{clave}-{legislatura}.csv"
    ruta = cache.directorio() / "parlamento" / nombre
    ttl = cache.DIA if unico or legislatura == LEGISLATURA_ACTUAL else 365 * cache.DIA
    if cache.vencido(ruta, ttl):
        cache.archivo(ruta, lambda p: parlamento.descargar(clave, p, legislatura), lambda p: p, ttl)
    cache.anotar_lectura(ruta)  # la copia vigente también es el respaldo de la respuesta
    return ruta


def asistencia_parlamentaria(
    camara: str,
    legislatura: int = LEGISLATURA_ACTUAL,
    nombre: str = "",
    minimo_citaciones: int = 10,
    cantidad: int = 10,
) -> AsistenciaParlamentaria:
    if camara not in ("senado", "diputados"):
        raise ValueError("camara: senado o diputados")
    _cantidad(cantidad, 50)
    _cantidad(minimo_citaciones, 10_000, "minimo_citaciones", minimo=0)
    if legislatura not in LEGISLATURAS_ASISTENCIA:
        primera = LEGISLATURAS_ASISTENCIA.start
        raise ValueError(f"legislatura {legislatura}: hay asistencias de la {primera} a la {LEGISLATURA_ACTUAL}")
    ruta = _archivo_parlamento(f"asistencias-{camara}", legislatura)
    try:
        filas = parlamento.leer_asistencias(ruta)
        r = parlamento.resumen_asistencias(filas, minimo_citaciones, nombre, cantidad)
    except parlamento.ParlamentoInvalido as e:
        raise ValueError(str(e)) from None
    # `resumen_asistencias` ordena por menos citaciones y después invierte la lista: entre igual
    # porcentaje deja primero al de menos citaciones y el corte descarta al de más. El ranking se
    # rearma acá, con más citaciones como desempate y el nombre para que el orden sea estable.
    elegibles = [
        f for f in filas if f["nombre"] and f["citaciones"] >= minimo_citaciones and f["pct_asistencia"] is not None
    ]
    orden = sorted(elegibles, key=lambda f: (f["pct_asistencia"], f["citaciones"], f["nombre"]))
    r["menor_asistencia"] = orden[:cantidad]
    r["mayor_asistencia"] = list(reversed(orden))[:cantidad]
    campos = ("menor_asistencia", "mayor_asistencia", "encontrados")
    return {
        "camara": camara,
        "legislatura": legislatura,
        **{k: v for k, v in r.items() if k not in ("citaciones_totales",)},
        **{k: r[k] for k in campos},
        "nota": (
            "Hay muchas más personas que bancas: los suplentes, a veces con una o dos citaciones. El ranking solo "
            f"incluye a quienes tuvieron al menos {minimo_citaciones} citaciones. Citaciones = asistencias + faltas "
            "con y sin aviso; las licencias no son citaciones. El archivo no trae un identificador de persona: dos "
            "filas con el mismo nombre (nombres_repetidos) pueden ser dos períodos de una persona o dos homónimos, "
            "y no se unen. El porcentaje es un dato de asistencia a sesiones, no una evaluación del trabajo."
        ),
        "fuente": FUENTE_PARLAMENTO,
        "bajado": cache.sello(ruta),
    }


_NOTA_PEDIDOS = (
    "Pedidos de informes de Diputados (artículo 118 de la Constitución) de la legislatura actual. La Ley 17.673 "
    "da 45 días para contestar: el porcentaje se calcula sólo sobre los pedidos con ese plazo cumplido. Las "
    "respuestas siguen llegando después del plazo, así que los pedidos más nuevos tienen menos contestados "
    "(ver por_semestre): para comparar organismos, usar presentados_hasta y comparar una misma cohorte. Los "
    "estados son los que publica la Cámara: SIN CONTESTAR incluye pedidos con más de 45 días que no figuran "
    "como VENCIDO. No hay fecha de respuesta: se sabe si contestó, no cuánto tardó. El organismo es por donde "
    "se canaliza el pedido (un pedido sobre UTE va al Ministerio de Industria). Un pedido con autores de dos "
    "partidos cuenta en los dos. Medir cuánto contesta un organismo no evalúa su gestión."
)


def pedidos_de_informes(
    organismo: str = "", presentados_hasta: str = "", tema: str = "", cantidad: int = 20
) -> PedidosDeInformes:
    _cantidad(cantidad, 100, minimo=0)
    ruta = _archivo_parlamento("pedidos-informes")
    ruta_nomina = _archivo_parlamento("nomina")
    try:
        pedidos = parlamento.leer_pedidos(ruta)
        nomina = parlamento.leer_nomina(ruta_nomina)
        if tema:
            clave = _sin_tildes(tema)
            pedidos = [p for p in pedidos if clave in _sin_tildes(p["tema"])]
            if not pedidos:
                raise ValueError(f"ningún pedido con {tema!r} en el tema")
        hasta = _fecha(presentados_hasta, "presentados_hasta") if presentados_hasta else None
        r = parlamento.resumen_pedidos(pedidos, cache.hoy(), nomina, organismo, hasta)
    except parlamento.ParlamentoInvalido as e:
        raise ValueError(str(e)) from None
    elegidos = pedidos
    if organismo:
        clave = _sin_tildes(organismo)
        elegidos = [p for p in elegidos if clave in _sin_tildes(p["organismo"])]
    if hasta:
        elegidos = [p for p in elegidos if p["fecha"] <= hasta]
    muestra = sorted(elegidos, key=lambda p: p["fecha"], reverse=True)[:cantidad]
    return {
        **r,
        "pedidos": [{**p, "fecha": p["fecha"].isoformat()} for p in muestra] if (organismo or tema) else [],
        "nota": _NOTA_PEDIDOS,
        "fuente": "Cámara de Representantes, dataset crr-pedidos-de-informes y nómina, catalogodatos.gub.uy",
        "bajado": cache.sello(ruta),
    }


def leyes(
    buscar: str = "", desde: str = "", hasta: str = "", numero: Optional[int] = None, cantidad: int = 20
) -> Leyes:
    _cantidad(cantidad, 100)
    if desde and hasta:
        _orden(_fecha(desde, "desde"), _fecha(hasta, "hasta"))
    ruta = _archivo_parlamento("leyes")
    try:
        datos = parlamento.leer_leyes(ruta)
    except parlamento.ParlamentoInvalido as e:
        raise ValueError(str(e)) from None
    txt = _sin_tildes(buscar)
    ini = _fecha(desde, "desde") if desde else None
    fin = _fecha(hasta, "hasta") if hasta else None
    por_numero = [x for x in datos["leyes"] if x["numero"] == numero] if numero is not None else []
    # `uydatos` anterior a 0.22.20 no trae la clave: rechazaba el archivo entero.
    conflictos = datos.get("en_conflicto", [])
    versiones = [x for x in conflictos if x["numero"] == numero]
    if versiones:
        fechas = " y ".join(x["fecha"].isoformat() for x in versiones)
        raise ValueError(
            f"ley {numero}: el archivo del Parlamento la publica con contenido distinto ({fechas}) y no se sabe cuál "
            f"es el bueno. Verificarla en {versiones[0]['texto_parlamento']}"
        )
    if numero is not None and not por_numero:
        numeros = [x["numero"] for x in datos["leyes"]]
        raise ValueError(
            f"ley {numero}: no está entre las publicadas. La más nueva es la {max(numeros)} y la más vieja, la "
            f"{min(numeros)}."
        )
    elegidas = [
        x
        for x in datos["leyes"]
        if (numero is None or x["numero"] == numero)
        and (not txt or txt in _sin_tildes(x["titulo"]))
        and (ini is None or x["fecha"] >= ini)
        and (fin is None or x["fecha"] <= fin)
    ]
    elegidas.sort(key=lambda x: (x["fecha"], x["numero"]), reverse=True)
    if numero is not None and not elegidas:
        filtros = []
        if txt:
            filtros.append(f"el texto «{buscar}»")
        if ini or fin:
            filtros.append("el rango de fechas")
        raise ValueError(
            f"ley {numero}: existe ({por_numero[0]['fecha'].isoformat()}) pero no coincide con "
            + " ni ".join(filtros)
            + "."
        )
    return {
        "total": len(elegidas),
        "leyes": [
            {
                "numero": x["numero"],
                "fecha": x["fecha"].isoformat(),
                "titulo": x["titulo"],
                "texto_impo": x["texto_impo"],
                "texto_parlamento": x["texto_parlamento"],
                "cantidad_que_cita": x["cantidad_que_cita"],
                "cantidad_que_la_citan": x["cantidad_que_la_citan"],
            }
            for x in elegidas[:cantidad]
        ],
        "duplicadas_descartadas": datos["duplicadas"],
        "sin_numero_descartadas": len(datos["sin_numero"]),
        "en_conflicto": sorted({x["numero"] for x in conflictos}),
        "nota": (
            "Leyes promulgadas desde 1985, de la más nueva a la más vieja. texto_impo es el texto actualizado en "
            "IMPO. cantidad_que_cita y cantidad_que_la_citan son cantidades de leyes relacionadas, no listas. "
            "en_conflicto son números que la fuente publica con contenido distinto: no están en `leyes`."
        ),
        "fuente": FUENTE_PARLAMENTO,
        "bajado": cache.sello(ruta),
    }


# --- normas de IMPO en texto oficial -------------------------------------------------------------------

FUENTE_IMPO_NORMAS = "IMPO, Banco de Datos Jurídico Normativo (datos abiertos), impo.com.uy/bases"

#: La concordancia de una norma se revisa: una semana alcanza para ver un «Documento Actualizado».
TTL_IMPO = 7 * cache.DIA

_NOTA_NORMA = (
    "El texto es el que IMPO publica en esa ficha; la concordancia puede actualizarse y `leyenda` dice si "
    "es un documento actualizado. No resuelve vigencia ni reformas. Buscar por texto o por fecha sigue en "
    "`leyes`, que enlaza a IMPO: esta herramienta trae el articulado oficial de una norma concreta."
)


class ArticuloImpo(TypedDict):
    numero: str
    titulo: str
    texto: str
    notas: str
    url: Optional[str]


class NormaImpo(cache.Procedencia, TypedDict):
    """La respuesta de `norma_impo()`."""

    tipo: str
    numero: str
    anio: int
    nombre: str
    leyenda: str
    promulgacion: Optional[str]
    publicacion: Optional[str]
    firmantes: Optional[str]
    diario_oficial: Optional[str]
    articulos: list[ArticuloImpo]
    nota: str
    fuente: str
    bajado: str
    copia_vencida: NotRequired[bool]
    aviso: NotRequired[str]


#: La página con que IMPO contesta por una norma que **no publica**, medida el 13/12/2026: 4.450
#: bytes, la misma para dos números inexistentes distintos. Se reconoce por sus bytes exactos y no
#: por el título: si IMPO cambia la página, la ausencia deja de reconocerse y la respuesta vuelve a
#: rechazarse como «llegó HTML» —nunca al revés, una página parecida no se informa como ausencia.
_PAGINA_SIN_NORMA = "3fb221a81095ee915808d29c31fb2b07a7e7426646fa546c7dca773de6bf3f27"


def _impo_no_publica(ruta: Path) -> Optional[str]:
    """El motivo si el archivo es la página con que IMPO contesta por una norma que no publica.

    Medido el 13/12/2026: `/bases/leyes/19999-2020?json=true` y su vecino `19999-2980` devolvieron
    **200 con la misma página de ingreso del sitio** (4.450 bytes, sha256 `3fb221a8…`), no un JSON:
    la fuente no tiene esa norma. Solo esos bytes cuentan como prueba: un corte, un mantenimiento o
    una página parecida se rechazan como siempre. El 404 de `decretos` no entra acá: `red.bajar` lo
    convierte en un error sin cuerpo que citar.
    """
    try:
        crudo = ruta.read_bytes()
    except OSError:
        return None
    if hashlib.sha256(crudo).hexdigest() != _PAGINA_SIN_NORMA:
        return None
    return "el sitio contestó su página de ingreso en lugar de la norma (200 sin JSON)"


def norma_impo(anio: int, numero: str, tipo: str = "leyes") -> NormaImpo:
    if not isinstance(anio, int) or not 1830 <= anio <= 2100:
        raise ValueError(f"anio {anio!r}: se espera un entero entre 1830 y 2100")
    numero = str(numero).strip()
    if not numero.isdigit():
        raise ValueError(f"numero {numero!r}: se espera solo dígitos, sin puntos ni guiones")
    try:
        datos, ruta = cache.archivo(
            cache.directorio() / "impo_normas" / f"{tipo}-{numero}-{anio}.json",
            lambda destino: impo_normas.descargar(destino, tipo, anio, numero),
            impo_normas.leer,
            TTL_IMPO,
            url=f"{impo_normas.URL}/{tipo}/{numero}-{anio}?json=true",
            ausencia=_impo_no_publica,
        )
    except cache.SinDatos as e:
        # La fuente contestó que no la publica: es una ausencia, no una caída. Dentro del `ttl` no
        # se vuelve a pedir y se cita la copia que la prueba.
        fecha = f" (copia del {e.bajado})" if e.bajado else ""
        raise ValueError(f"IMPO no publica {tipo} {numero}/{anio}: {e.motivo}{fecha}") from None
    return {**datos, "nota": _NOTA_NORMA, "fuente": FUENTE_IMPO_NORMAS, "bajado": cache.sello(ruta)}


def proyectos_parlamento(
    buscar: str = "", legislatura: Optional[int] = None, tipo: str = "", cantidad: int = 20
) -> ProyectosParlamento:
    _cantidad(cantidad, 100)
    if legislatura is not None and legislatura not in LEGISLATURAS_PROYECTOS:
        raise ValueError(
            f"legislatura {legislatura}: hay proyectos de la {LEGISLATURAS_PROYECTOS.start} a la {LEGISLATURA_ACTUAL}"
        )
    legs = [legislatura] if legislatura is not None else list(LEGISLATURAS_PROYECTOS)
    txt, tip = _sin_tildes(buscar), _sin_tildes(tipo)
    por_asunto: dict[int, Proyecto] = {}
    sello_de_leg: dict[int, str] = {}
    for leg in legs:
        ruta = _archivo_parlamento("proyectos", leg)
        sello_de_leg[leg] = cache.sello(ruta)
        try:
            filas = parlamento.leer_proyectos(ruta)
        except parlamento.ParlamentoInvalido as e:
            raise ValueError(str(e)) from None
        for x in filas:
            if txt and txt not in _sin_tildes(x["titulo"]):
                continue
            if tip and tip not in _sin_tildes(x["tipo"] or ""):
                continue
            if x["asunto"] in por_asunto:
                por_asunto[x["asunto"]]["legislaturas"].append(leg)
                continue
            por_asunto[x["asunto"]] = {
                "asunto": x["asunto"],
                "fecha": x["fecha"].isoformat(),
                "titulo": x["titulo"],
                "tipo": x["tipo"],
                "legislaturas": [leg],
            }
    proyectos = sorted(por_asunto.values(), key=lambda p: p["fecha"], reverse=True)
    # La copia que trae el proyecto más nuevo de la respuesta; sin proyectos, la leída más nueva.
    if proyectos:
        bajado = sello_de_leg[max(proyectos[0]["legislaturas"])]
    else:
        bajado = max(sello_de_leg.values()) if sello_de_leg else ""
    return {
        "total": len(proyectos),
        "proyectos": proyectos[:cantidad],
        "nota": (
            "Proyectos entrados al Parlamento desde 1985 (legislatura 42). Un mismo asunto puede aparecer en dos "
            "legislaturas (311 casos medidos): se cuenta una vez y legislaturas dice en cuáles está. Que un proyecto "
            "haya entrado no dice si se aprobó: para eso, leyes."
        ),
        "fuente": FUENTE_PARLAMENTO,
        "bajado": bajado,
    }
