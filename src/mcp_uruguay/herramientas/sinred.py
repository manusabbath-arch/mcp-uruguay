"""Herramientas que no salen a la red (validar documentos, semanas, catálogos) y el diagnóstico."""

from __future__ import annotations

import csv
import hashlib
import json
import re
import tempfile
import time
import unicodedata
from datetime import timedelta
from pathlib import Path
from typing import Literal, Optional, Union

# En Python < 3.12, pydantic no arma el esquema de un `typing.TypedDict`: el SDK se queda sin
# esquema de salida y la respuesta sin `structuredContent`. Medido en el CI de 3.10 y 3.11.
from typing_extensions import NotRequired, TypedDict
from uydatos import catalogo, ideuy, ina, inac_hacienda, observatorio, red, rut, salto_grande, semanas, ursea
from uydatos import feriados as _feriados
from uydatos import ute as _ute

from mcp_uruguay import SCHEMA_VERSION, __version__, cache, frescura
from mcp_uruguay.herramientas.comun import _cantidad, _fecha, _fecha_relativa, _mes, _sin_tildes
from mcp_uruguay.herramientas.territorio import FUENTE_IDE

FUENTE_OBSERVATORIO = "MIDES, Observatorio Social: página de cada indicador en www.gub.uy/ministerio-desarrollo-social"


FUENTE_URSEA = "URSEA (PPI y componentes) y ANCAP (precio ex planta), catálogo de datos abiertos"


class DocumentoValidado(TypedDict):
    numero: str
    normalizado: Optional[str]
    estado: str
    valido: bool


#: Validar es cálculo local: el tope es para que la respuesta no sea enorme, no por costo de red.
MAX_DOCUMENTOS = 1000


class Validacion(cache.Procedencia, TypedDict):
    """La respuesta de `validar_documento()`."""

    tipo: str
    normalizado: Optional[str]
    estado: str
    valido: bool
    nota: str
    lista: NotRequired[list[DocumentoValidado]]
    validos: NotRequired[int]
    invalidos: NotRequired[int]


# Antes de `SemanaTyped`: en Python 3.10 pydantic no resuelve una referencia hacia adelante y la
# herramienta se queda sin esquema de salida (medido en el CI de 0.16.0).
class FeriadoTyped(TypedDict):
    fecha: str
    nombre: str
    tipo: str
    fecha_original: str
    trasladado: bool


class SemanaTyped(cache.Procedencia, TypedDict):
    """La respuesta de `semana()`. Se llama asi para no chocar con el modulo `uydatos.semanas`."""

    etiqueta: str
    etiqueta_con_anio: str
    desde: str
    hasta: str
    de_total: str
    feriados: list[FeriadoTyped]
    nota: str


class Geocodificacion(cache.Procedencia, TypedDict):
    """La respuesta de `geocodificar_direccion()`. Sin coordenada, `lat`/`lon` van en None."""

    direccion: str
    localidad: str
    departamento: str
    calidad: str
    lat: Optional[float]
    lon: Optional[float]
    dentro_de_uruguay: Optional[bool]
    puerta_pedida: Optional[int]
    puerta_devuelta: Optional[int]
    direccion_devuelta: str
    metodo: str
    aviso_de_la_api: str
    nota: str
    fuente: str


class Recurso(TypedDict):
    """Un archivo vigente de un dataset del catalogo de datos abiertos."""

    nombre: str
    url: str
    formato: str
    modificado: str


class RecursosCatalogo(cache.Procedencia, TypedDict):
    """La respuesta de `recursos_catalogo()`."""

    dataset: str
    recursos: list[Recurso]
    fuente: str


class FilasCatalogo(cache.Procedencia, TypedDict):
    """La respuesta de `filas_catalogo()`."""

    recurso: str
    total: int
    campos: list[str]
    filas: list[dict[str, str]]
    nota: str
    fuente: str


class IndicadoresEncontrados(cache.Procedencia, TypedDict):
    """La respuesta de `buscar_indicador_social()`: nombres para pasar a `indicador_social`."""

    indicadores: list[str]
    encontrados: int
    total: int
    descartados_ilegibles: int
    nota: str
    fuente: str
    bajado: str
    copia_vencida: NotRequired[bool]
    aviso: NotRequired[str]


class FilaIndicador(TypedDict):
    """Una combinación de dimensiones (por ejemplo Sexo=Mujeres) con su valor en cada período."""

    dimensiones: dict[str, str]
    valores: dict[str, Optional[float]]


class IndicadorSocial(cache.Procedencia, TypedDict):
    """La respuesta de `indicador_social()`: la ficha del MIDES y la tabla, con sus avisos."""

    titulo: str
    descripcion: str
    unidad: str
    calculo: str
    fuente_del_dato: str
    frecuencia: str
    periodo_ficha: dict[str, Optional[int]]
    dimensiones: list[str]
    periodos: list[str]
    filas: list[FilaIndicador]
    filas_totales: int
    parcial: bool
    periodos_disponibles: list[str]
    avisos: list[str]
    url: str
    fuente: str
    bajado: str
    copia_vencida: NotRequired[bool]
    aviso: NotRequired[str]


class MesParidad(TypedDict):
    """Un mes: precio ex planta de ANCAP contra el PPI, los dos sin impuestos, en $/litro."""

    mes: str
    ancap_ex_planta: float
    ppi: float
    diferencia: float
    diferencia_pct: float


class ResumenParidad(TypedDict):
    producto: str
    ultimo: MesParidad
    promedio_pct_12_meses: float
    meses: int


class ParidadCombustibles(cache.Procedencia, TypedDict, total=False):
    """La respuesta de `paridad_combustibles()`, en sus dos caminos.

    Sin `producto` trae `resumen` (los cuatro comparables); con `producto`, `producto`, `serie`,
    `promedio_pct` y `desglose_ultimo`. `metodo`, `avisos`, `fuente` y `bajado` van siempre.
    """

    resumen: list[ResumenParidad]
    producto: str
    serie: list[MesParidad]
    promedio_pct: float
    desglose_ultimo: dict[str, Union[str, float]]
    metodo: str
    avisos: list[str]
    fuente: str
    bajado: str
    copia_vencida: NotRequired[bool]
    aviso: NotRequired[str]


class ArchivoCache(TypedDict):
    """Un archivo cacheado en disco: de cuando es la copia que se usa y cuanto pesa."""

    archivo: str
    bajado: str
    copia_vencida: NotRequired[bool]
    aviso: NotRequired[str]
    bytes: int


class FuenteCache(TypedDict):
    """El estado de la caché de una fuente, agrupado.

    `ultimo_dato` solo se llena cuando el disco lo dice sin salir a la red y sin adivinar: hoy,
    el mes del BCU, que va en el nombre del archivo. En el resto va `null` con el motivo, porque la
    fecha de la copia no es la fecha del dato: el archivo de precios de ANCAP puede ser de hoy y
    terminar dos meses antes.
    """

    fuente: str
    archivos: int
    ultima_copia: str
    dias_desde_la_copia: int
    bytes: int
    ultimo_dato: Optional[str]
    nota: str


class EstadoFuente(TypedDict):
    """El estado de una fuente: última descarga, último fallo, frescura y tamaño."""

    fuente: str
    ultima_descarga: Optional[str]
    dias_de_atraso: Optional[int]
    ultimo_intento_fallido: Optional[str]
    error_del_intento: Optional[str]
    url_fallida: Optional[str]
    cache_disponible: bool
    archivos: int
    bytes: int
    umbral_frescura_horas: float
    desactualizado: Optional[bool]
    ultimo_dato: Optional[str]


class EstadoFuentes(cache.Procedencia, TypedDict):
    """La respuesta de `estado_fuentes()`."""

    generado: str
    fuentes: list[EstadoFuente]
    ultimos_fallos: list[dict[str, Union[str, int, None]]]
    nota: str


class Diagnostico(cache.Procedencia, TypedDict):
    """La respuesta de `diagnostico()`."""

    version: str
    schema_version: NotRequired[str]
    directorio: str
    copias: int
    fuentes: list[FuenteCache]
    archivos: NotRequired[list[ArchivoCache]]
    version_publicada: NotRequired[Optional[str]]
    actualizada: NotRequired[bool]
    nota: str


def validar_documento(
    numero: str = "", tipo: Literal["rut", "ci"] = "rut", numeros: Optional[list[str]] = None
) -> Validacion:
    if numeros is not None:
        if numero.strip():
            raise ValueError("numero o numeros, no los dos: numeros es la lista")
        if not 1 <= len(numeros) <= MAX_DOCUMENTOS:
            raise ValueError(f"numeros: de 1 a {MAX_DOCUMENTOS} por llamada ({len(numeros)} pedidos)")
        lista: list[DocumentoValidado] = []
        for n in numeros:
            r = _validar_uno(str(n), tipo)
            lista.append(
                {"numero": str(n), "normalizado": r["normalizado"], "estado": r["estado"], "valido": r["valido"]}
            )
        validos = sum(x["valido"] for x in lista)
        return {
            "tipo": tipo,
            "normalizado": None,
            "estado": "lista",
            "valido": validos == len(lista),
            "nota": "Una fila por número, en el orden pedido; `valido` arriba es «todos válidos». "
            "Validez aritmética del dígito verificador, no inscripción ante DGI ni existencia de la persona.",
            "lista": lista,
            "validos": validos,
            "invalidos": len(lista) - validos,
        }
    return _validar_uno(numero, tipo)


def _validar_uno(numero: str, tipo: str) -> Validacion:
    # Los dígitos de ancho completo (U+FF10 a U+FF19) son `isdigit()` para Python, así que el
    # verificador los aceptaba y `normalizado` devolvía una cadena que no se puede copiar: ocho
    # ceros de ancho completo salían válidos (informe de fallas, 08/12/2026). NFKC los lleva a ASCII.
    numero = unicodedata.normalize("NFKC", numero)
    if tipo == "rut":
        estado, digitos = rut.validar_rut(numero)
    elif tipo == "ci":
        estado, digitos = rut.validar_ci(numero)
    else:
        raise ValueError("tipo: 'rut' o 'ci'")
    if digitos is not None and set(digitos) == {"0"}:
        # El lector rechaza los ceros de un número más corto que el ancho ('00', '0.0'), no el
        # ancho exacto: ocho ceros son aritméticamente válidos y no son la cédula de nadie.
        estado, digitos = "vacio_o_cero", None
    nota = "Validez aritmética del dígito verificador, no inscripción ante DGI ni existencia de la persona."
    if digitos is None:
        formato = (
            "un RUT son 12 dígitos (ej. 21 123456 001 9)"
            if tipo == "rut"
            else "una cédula son 7 u 8 dígitos con el verificador al final (ej. 1.234.567-2)"
        )
        nota = f"No se pudo leer un número ({estado}): {formato}; se aceptan puntos, guiones y espacios. " + nota
    return {
        "tipo": tipo,
        "normalizado": digitos,
        "estado": estado,
        "valido": estado in ("valido", "dv_ok_estructura_rara"),
        "nota": nota,
    }


# Con una fecha en los últimos días del año 9999, sumar un día desborda `date`.
_FIN_DEL_CALENDARIO = "fecha fuera de rango: queda en el fin del calendario (año 9999)"


def semana(fecha: str) -> SemanaTyped:
    s = semanas.semana_de(_fecha(fecha, "fecha"))
    try:
        hasta = s.hasta
    except OverflowError as e:
        raise ValueError(f"semana: {_FIN_DEL_CALENDARIO}") from e
    feriados_semana: list[FeriadoTyped] = []
    nota_feriados = f" Feriados: se calculan desde {_feriados.ANIO_MINIMO}."
    anios = [a for a in sorted({s.desde.year, hasta.year}) if a >= _feriados.ANIO_MINIMO]
    for anio in anios:
        feriados_semana += [_feriado(f) for f in _feriados.del_anio(anio) if s.desde <= f.fecha <= hasta]
    if anios:
        calculados = " `feriados`: los nacionales que se observan esa semana (los trasladados, en su lunes)."
        # Una semana a caballo del primer año calculable trae solo los días desde ese año.
        nota_feriados = calculados + (nota_feriados if s.desde.year < _feriados.ANIO_MINIMO else "")
    return {
        "etiqueta": s.corta,
        "etiqueta_con_anio": str(s),
        "desde": s.desde.isoformat(),
        "hasta": hasta.isoformat(),
        "de_total": s.de_total,
        "feriados": feriados_semana,
        "nota": "Semana ISO 8601, de lunes a domingo. El año de la semana puede no ser el del día." + nota_feriados,
    }


class DiasHabilesTyped(TypedDict):
    dias: int
    lunes_a_viernes: int
    sin_ningun_feriado: int
    sin_feriados_pagos: int


class Feriados(cache.Procedencia, TypedDict):
    """La respuesta de `feriados()`: la lista de un año, o los días hábiles de un rango."""

    anio: Optional[int]
    desde: Optional[str]
    hasta: Optional[str]
    feriados: list[FeriadoTyped]
    dias_habiles: Optional[DiasHabilesTyped]
    nota: str
    fuente: str


class BandasUte(TypedDict):
    """kWh por banda horaria de UTE."""

    punta: float
    llano: float
    valle: float


class ResultadoTarifa(TypedDict):
    """El costo de energía de una tarifa residencial de UTE (el cargo fijo y la potencia van aparte)."""

    nombre: str
    precios_sin_iva: dict[str, float]
    costo_energia_sin_iva: float
    iva: float
    costo_energia_con_iva: float
    cargo_fijo_sin_iva: float
    cargo_potencia_sin_iva: float


class CostoUte(cache.Procedencia, TypedDict):
    """La respuesta de `costo_ute()`: bandas horarias y costo de energía del CSV del portal de UTE."""

    fuente: str
    punta_inicio: int
    horas: int
    huecos: int
    completo: bool
    desde: str
    hasta: str
    bandas_kwh: BandasUte
    trs: Optional[ResultadoTarifa]
    trs_motivo: Optional[str]
    trd: ResultadoTarifa
    trt: ResultadoTarifa
    feriados_2026: list[str]
    supuestos: list[str]
    nota: str


def _feriado(f: _feriados.Feriado) -> FeriadoTyped:
    return {
        "fecha": f.fecha.isoformat(),
        "nombre": f.nombre,
        "tipo": f.tipo,
        "fecha_original": f.fecha_original.isoformat(),
        "trasladado": f.trasladado,
    }


def feriados(anio: Optional[int] = None, desde: str = "", hasta: str = "", fecha: str = "") -> Feriados:
    """Con `anio`, los feriados nacionales del año. Con `desde` y `hasta`, los días hábiles del rango
    (ambos incluidos) y todos los feriados del rango, también los de fin de semana. `fecha` es atajo
    para un solo día (`desde`=`hasta`=fecha). No sale a la red."""
    if fecha.strip():
        if anio is not None or desde.strip() or hasta.strip():
            raise ValueError("feriados: `fecha` va sola (no con `anio`, `desde` ni `hasta`)")
        desde = hasta = _fecha_relativa(fecha, "fecha").isoformat()
    if (anio is None) == (not desde and not hasta):
        raise ValueError("feriados: o `anio`, o `desde` y `hasta`, o `fecha`; no los dos ni ninguno")
    base = {
        "nota": (
            "tipo: pago (los cinco de la Ley 12.590: 1/1, 1/5, 18/7, 25/8 y 25/12), laborable (la actividad "
            "puede seguir) o no_laborable (1 de marzo de transmisión de mando). El 19/4, el 18/5 y el 12/10 se "
            "observan el lunes más cercano: `fecha` es el día observado y `fecha_original` la del calendario. "
            "Hábil tiene dos definiciones y van las dos: sin_ningun_feriado y sin_feriados_pagos. No incluye el "
            "día del Censo, los feriados departamentales ni los de convenios colectivos."
        ),
        "fuente": _feriados.FUENTE,
    }
    # `uydatos.feriados` rechaza con `ValueError` y motivo (año anterior a 2002, rango al revés).
    if anio is not None:
        lista = [_feriado(f) for f in _feriados.del_anio(anio)]
        return {"anio": anio, "desde": None, "hasta": None, "feriados": lista, "dias_habiles": None, **base}
    if not (desde and hasta):
        raise ValueError("feriados: con `desde` va también `hasta`, y al revés")
    ini, fin = _fecha_relativa(desde, "desde"), _fecha_relativa(hasta, "hasta")
    try:
        r = _feriados.dias_habiles(ini, fin)
    except OverflowError as e:
        raise ValueError(f"feriados: {_FIN_DEL_CALENDARIO}") from e
    vistos: list[FeriadoTyped] = []
    for anio_ in range(ini.year, fin.year + 1):
        vistos += [_feriado(f) for f in _feriados.del_anio(anio_) if ini <= f.fecha <= fin]
    return {
        "anio": None,
        "desde": ini.isoformat(),
        "hasta": fin.isoformat(),
        "feriados": vistos,
        "dias_habiles": {
            "dias": r.dias,
            "lunes_a_viernes": r.lunes_a_viernes,
            "sin_ningun_feriado": r.sin_ningun_feriado,
            "sin_feriados_pagos": r.sin_feriados_pagos,
        },
        **base,
    }


_MAX_CSV_UTE = 2_000_000


def _tarifa_ute(r: dict) -> ResultadoTarifa:
    return {
        "nombre": r["nombre"],
        "precios_sin_iva": r["precios_sin_iva"],
        "costo_energia_sin_iva": r["costo_energia_sin_iva"],
        "iva": r["iva"],
        "costo_energia_con_iva": r["costo_energia_con_iva"],
        "cargo_fijo_sin_iva": r["cargo_fijo_sin_iva"],
        "cargo_potencia_sin_iva": r["cargo_potencia_sin_iva"],
    }


def costo_ute(consumo_csv: str, punta_inicio: int = 18) -> CostoUte:
    """Bandas horarias y costo de energía de UTE para el CSV horario del portal.

    `consumo_csv` es el texto del CSV que exporta el portal (Curva de Consumo, período 1 hora). El
    lector `uydatos.ute` rechaza filas fuera de contrato, horas repetidas y fechas fuera de 2026. La
    TRS se devuelve en `null` con `trs_motivo` si el archivo no cubre meses calendario completos.
    """
    if not isinstance(consumo_csv, str) or not consumo_csv.strip():
        raise ValueError("costo_ute: consumo_csv vacío; pasá el CSV del portal de UTE (Curva de Consumo, 1 hora)")
    if len(consumo_csv) > _MAX_CSV_UTE:
        raise ValueError(f"costo_ute: consumo_csv de {len(consumo_csv)} caracteres; el tope es {_MAX_CSV_UTE}")
    with tempfile.TemporaryDirectory(prefix="mcp-ute-") as carpeta:
        ruta = Path(carpeta) / "consumo.csv"
        ruta.write_text(consumo_csv, encoding="utf-8")
        try:
            horas = _ute.leer_horas(ruta)
        except _ute.UteInvalido as e:
            raise ValueError(str(e).replace(str(ruta), "consumo_csv")) from None
    trt = _ute.costo(horas, "TRT", punta_inicio)
    trd = _ute.costo(horas, "TRD", punta_inicio)
    try:
        trs = _ute.costo(horas, "TRS", punta_inicio)
        trs_motivo = None
    except _ute.UteInvalido as e:
        trs, trs_motivo = None, str(e)
    return {
        "fuente": _ute.FUENTE,
        "punta_inicio": trt["punta_inicio"],
        "horas": trt["horas"],
        "huecos": trt["huecos"],
        "completo": trt["completo"],
        "desde": trt["desde"].isoformat(),
        "hasta": trt["hasta"].isoformat(),
        "bandas_kwh": trt["bandas_kwh"],
        "trs": _tarifa_ute(trs) if trs else None,
        "trs_motivo": trs_motivo,
        "trd": _tarifa_ute(trd),
        "trt": _tarifa_ute(trt),
        "feriados_2026": sorted(d.isoformat() for d in _ute.FERIADOS),
        "supuestos": trs["supuestos"] if trs else [],
        "nota": _ute.NOTA,
    }


def geocodificar_direccion(direccion: str, localidad: str = "", departamento: str = "") -> Geocodificacion:
    if not direccion.strip():
        raise ValueError("direccion vacía")
    r = ideuy.geocodificar(direccion, localidad, departamento)
    # Una esquina sin localidad puede resolverse al centro de una calle homónima en otra ciudad: la API
    # avisa que eligió una entre varias. Ahí no hay coordenada que servir.
    if (
        ideuy.es_esquina(direccion)
        and r["calidad"] == "calle_sin_numero"
        and "localidades y se eligió una" in r["aviso_de_la_api"]
    ):
        r.update(
            calidad="esquina_ambigua",
            lat=None,
            lon=None,
            dentro_de_uruguay=None,
            aviso_de_la_api=r["aviso_de_la_api"] + " | se pidió una esquina: no se devuelve coordenada",
        )
    return {
        **r,
        "nota": (
            "calidad, de mejor a peor: puerta_exacta, puerta_aproximada (la API ajustó a una puerta vecina), "
            "esquina, calle_sin_numero (centro de la calle). calle_distinta, localidad_descartada, "
            "esquina_ambigua y no_encontrado no traen coordenada: la API devolvió otra calle, el centro de la "
            "localidad o una esquina que aparece en varias localidades."
        ),
        "fuente": FUENTE_IDE,
    }


class DatasetCatalogo(TypedDict):
    nombre: str
    titulo: str
    organizacion: str
    modificado: str
    formatos: list[str]
    licencia: Optional[str]
    url: str


class BusquedaCatalogo(cache.Procedencia, TypedDict):
    datasets: list[DatasetCatalogo]
    total: int
    pagina: int
    fuente: str


def buscar_datasets_catalogo(consulta: str, limite: int = 10, pagina: int = 1) -> BusquedaCatalogo:
    consulta = consulta.strip()
    if not consulta or not 1 <= limite <= 20 or pagina < 1:
        raise ValueError("Indica una consulta, limite entre 1 y 20 y pagina desde 1.")
    resultado = catalogo.accion("package_search", q=consulta, rows=limite, start=(pagina - 1) * limite)
    busqueda = catalogo.parsear_busqueda(resultado)
    datasets = [
        {
            **ficha,
            "licencia": crudo.get("license_title") or crudo.get("license_id"),
            "url": f"https://catalogodatos.gub.uy/dataset/{ficha['nombre']}",
        }
        for ficha, crudo in zip(busqueda["datasets"], resultado["results"])
    ]
    return {"datasets": datasets, "total": busqueda["total"], "pagina": pagina, "fuente": "catalogodatos.gub.uy"}


def recursos_catalogo(dataset: str, formato: str = "") -> RecursosCatalogo:
    todos = catalogo.recursos(dataset)
    if formato:
        buscado = formato.strip().upper()
        todos = [r for r in todos if (r.get("formato") or "").upper() == buscado]
        if not todos:
            hay = sorted({(r.get("formato") or "") for r in catalogo.recursos(dataset)})
            raise ValueError(f"formato {formato!r}: ese dataset no tiene recursos en ese formato. Hay: {hay}")
    return {
        "dataset": dataset,
        "recursos": todos,
        "fuente": f"catalogodatos.gub.uy, package_show?id={dataset}",
    }


def filas_catalogo(
    recurso: str, limite: int = 100, desde: int = 0, filtros: Optional[dict[str, str]] = None
) -> FilasCatalogo:
    recurso = recurso.strip()
    if not recurso:
        raise ValueError("Indica el id del recurso (sale de recursos_catalogo).")
    if not 1 <= limite <= 500:
        raise ValueError("Indica un limite entre 1 y 500.")
    if desde < 0:
        raise ValueError("Indica desde 0 o más.")
    resultado = catalogo.datastore_search(recurso, limite=limite, desde=desde, filtros=filtros)
    return {
        "recurso": recurso,
        "total": resultado["total"],
        "campos": resultado["campos"],
        "filas": resultado["filas"],
        "nota": (
            "Filas del datastore del catálogo, no del archivo original: CKAN las cargó de un archivo y "
            "puede no estar al día. Todos los valores vuelven como texto; `total` cuenta la fila de "
            "encabezado, así que quedan las filas de dato menos una. `filtros` compara valores exactos "
            "como texto. No todos los recursos del catálogo están cargados en el datastore."
        ),
        "fuente": f"catalogodatos.gub.uy, datastore_search?resource_id={recurso}",
    }


class RecursoBuscado(TypedDict):
    """Un recurso (archivo) del catálogo, a nivel de distribución."""

    recurso: str
    dataset: str
    nombre: str
    formato: str
    anio: Optional[str]
    url: str
    modificado: Optional[str]


class BuscarRecursos(cache.Procedencia, TypedDict):
    """La respuesta de `buscar_recursos()`."""

    consulta: str
    recursos: list[RecursoBuscado]
    total: int
    pagina: int
    nota: str
    fuente: str


def _anio_de_recurso(dato: dict) -> Optional[str]:
    for clave in ("last_modified", "created", "metadata_modified"):
        valor = str(dato.get(clave) or "")
        if len(valor) >= 4 and valor[:4].isdigit():
            return valor[:4]
    m = re.search(r"(?:19|20)\d{2}", str(dato.get("url") or ""))
    return m.group(0) if m else None


def buscar_recursos(consulta: str, formato: str = "", limite: int = 10, pagina: int = 1) -> BuscarRecursos:
    """Busca archivos (recursos) del catálogo nacional por nombre o tema, no solo datasets."""
    consulta = consulta.strip()
    if not consulta or not 1 <= limite <= 20 or pagina < 1:
        raise ValueError("Indica una consulta, limite entre 1 y 20 y pagina desde 1.")
    bruto = catalogo.accion("resource_search", q=consulta, limit=limite, offset=(pagina - 1) * limite)
    cuerpo = bruto if isinstance(bruto, dict) else {"count": len(bruto or []), "results": bruto or []}
    total = int(cuerpo.get("count") or 0)
    filas = cuerpo.get("results") or []
    pedido = formato.strip().upper()
    recursos: list[RecursoBuscado] = []
    for r in filas:
        fmt = (r.get("format") or "").upper()
        if pedido and fmt != pedido:
            continue
        recursos.append(
            {
                "recurso": str(r.get("id") or ""),
                "dataset": str(r.get("package_id") or ""),
                "nombre": str(r.get("name") or ""),
                "formato": fmt,
                "anio": _anio_de_recurso(r),
                "url": str(r.get("url") or ""),
                "modificado": r.get("last_modified") or r.get("created"),
            }
        )
    nota = (
        "Búsqueda a nivel de archivo en el catálogo CKAN; `total` es la cantidad de recursos que devolvió CKAN "
        "para la consulta (sin el filtro de formato, que se aplica sobre la página pedida). `anio` sale de la "
        "fecha de modificación/creación del recurso o del nombre de la URL; null si no la declara. Para ver el "
        "esquema y unas filas sin bajar el archivo: `vista_previa(dataset)`."
    )
    if pedido:
        nota += f" Se filtró por formato {pedido}."
    return {
        "consulta": consulta,
        "recursos": recursos,
        "total": total,
        "pagina": pagina,
        "nota": nota,
        "fuente": "catalogodatos.gub.uy, resource_search",
    }


class VistaPrevia(cache.Procedencia, TypedDict, total=False):
    """La respuesta de `vista_previa()`: esquema y primeras filas del datastore de CKAN."""

    dataset: str
    recurso: dict[str, Optional[str]]
    campos: list[str]
    filas: list[dict[str, str]]
    total: int
    nota: str
    fuente: str


def vista_previa(dataset: str, filas: int = 5, formato: str = "") -> VistaPrevia:
    """Esquema y primeras filas de un dataset cargado en el datastore de CKAN, sin bajar el archivo."""
    dataset = dataset.strip()
    if not dataset:
        raise ValueError("Indica el id del dataset (sale de buscar_datasets_catalogo o buscar_recursos).")
    if not 1 <= filas <= 50:
        raise ValueError("Indica filas entre 1 y 50.")
    crudo = catalogo.accion("package_show", id=dataset)
    recursos = (crudo or {}).get("resources") or []
    if not recursos:
        raise ValueError(f"el dataset {dataset!r} no tiene recursos")
    if formato.strip():
        buscado = formato.strip().upper()
        recursos = [r for r in recursos if (r.get("format") or "").upper() == buscado]
        if not recursos:
            hay = sorted({(r.get("format") or "").upper() for r in (crudo or {}).get("resources") or []})
            raise ValueError(f"formato {formato!r}: ese dataset no tiene recursos en ese formato. Hay: {hay}")
    con_datastore = [r for r in recursos if r.get("datastore_active")]
    if not con_datastore:
        hay = sorted({(r.get("format") or "").upper() for r in recursos})
        raise ValueError(
            f"el dataset {dataset!r} no tiene ningún recurso cargado en el datastore de CKAN (formatos: {hay}). "
            "`recursos_catalogo` lista los archivos para bajar; `filas_catalogo` necesita un recurso del datastore."
        )
    elegido = con_datastore[0]
    datos = catalogo.datastore_search(str(elegido.get("id") or ""), limite=filas)
    return {
        "dataset": dataset,
        "recurso": {
            "id": str(elegido.get("id") or ""),
            "nombre": elegido.get("name") or "",
            "formato": (elegido.get("format") or "").upper(),
            "url": elegido.get("url") or "",
        },
        "campos": datos["campos"],
        "filas": datos["filas"],
        "total": datos["total"],
        "nota": (
            "Vista previa del datastore de CKAN, no del archivo original: puede no estar al día y todos los "
            "valores vuelven como texto. `total` incluye la fila de encabezado. Si el recurso no está en el "
            "datastore, esta herramienta no puede mostrarlo sin bajar el archivo."
        ),
        "fuente": f"catalogodatos.gub.uy, package_show?id={dataset} y datastore_search",
    }


_NOTA_OBSERVATORIO = (
    "Indicadores del Observatorio Social del MIDES, leídos de su página viva (la copia del catálogo de "
    "datos abiertos quedó en 2019). Los valores van en la `unidad` de la ficha; `None` es «sin dato», "
    "nunca cero. Las filas «Total» van mezcladas con las demás: no sumar la columna."
)


_MAX_FILAS_INDICADOR = 80


def _indice_observatorio() -> tuple[list[str], Path]:
    import json

    def bajar(ruta: Path) -> None:
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_text(json.dumps(observatorio.indice()), encoding="utf-8")

    return cache.archivo(
        cache.directorio() / "observatorio" / "indice.json",
        bajar,
        lambda ruta: json.loads(ruta.read_text(encoding="utf-8")),
        7 * cache.DIA,
    )


_DIAS_ILEGIBLE = 30


def _ruta_ilegibles() -> Path:
    return cache.directorio() / "observatorio" / "ilegibles.json"


def _leer_marcas() -> dict[str, str]:
    # Leer también el registro anterior; las marcas nuevas son independientes por indicador.
    ruta = _ruta_ilegibles()
    marcas = {}
    for archivo in (ruta, *sorted(ruta.with_suffix("").glob("*.json"))):
        try:
            contenido = json.loads(archivo.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(contenido, dict):
            marcas.update(contenido)
    return marcas


def _ilegibles() -> set[str]:
    """Indicadores cuya página se intentó leer en los últimos 30 días y tenía un formato que no se lee.

    La búsqueda no los ofrece: sugerir un nombre que la lectura va a rechazar lleva al agente a un
    callejón (medido en la eval del 2026-11-21: cuatro llamadas perdidas)."""
    limite = (cache.hoy() - timedelta(days=_DIAS_ILEGIBLE)).isoformat()
    return {slug for slug, dia in _leer_marcas().items() if str(dia) >= limite}


def _guardar_marca(slug: str, dia: str) -> None:
    """Una fecha marca el rechazo; una cadena vacía lo retira, incluso del registro anterior."""
    carpeta = _ruta_ilegibles().with_suffix("")
    carpeta.mkdir(parents=True, exist_ok=True)
    # Un archivo por indicador evita perder marcas entre procesos; el hash no admite rutas.
    ruta = carpeta / f"{hashlib.sha256(slug.encode('utf-8')).hexdigest()}.json"
    nueva = cache._temporal(ruta)
    try:
        nueva.write_text(json.dumps({slug: dia}), encoding="utf-8")
        cache._poner_en_su_lugar(nueva, ruta)
    finally:
        nueva.unlink(missing_ok=True)


def _marcar_ilegible(slug: str) -> None:
    _guardar_marca(slug, cache.hoy().isoformat())


#: Palabras que no discriminan en el título de un indicador. El buscador del observatorio exige que
#: aparezcan todas, así que cada «de los» que se cuela deja la frase entera en cero.
_VACIAS_SOCIAL = frozenset(
    {
        "de",
        "del",
        "la",
        "las",
        "el",
        "los",
        "en",
        "por",
        "para",
        "con",
        "que",
        "un",
        "una",
        "al",
        "y",
        "o",
        "sin",
        "su",
        "sus",
        "lo",
        "se",
        "es",
        "son",
        "mi",
        "me",
    }
)

#: La palabra que usa quien pregunta y la que usa el título del MIDES. Chica a propósito: cada par es
#: una decisión sobre qué mide el indicador, y una equivalencia de más devuelve el dato de otra cosa.
_SINONIMOS = {
    "gente": "personas",
    "escolar": "educativ",
    "escuela": "educativ",
    "colegio": "educativ",
    "desocupado": "desempleo",
    "desocupados": "desempleo",
    "desempleado": "desempleo",
}


def _palabras_social(texto: str) -> list[str]:
    """Las palabras que discriminan en el nombre de un indicador, con el nombre que la gente le da.

    El buscador del observatorio exige que aparezcan **todas**: un «de los» de más deja la frase entera
    en cero (medido el 2026-12-10: «ingresos de los hogares» no encontraba nada y sí existía).
    """
    palabras = [_SINONIMOS.get(p, p) for p in (_sin_tildes(x).lower() for x in re.findall(r"\w+", texto))]
    return [p for p in palabras if len(p) > 2 and p not in _VACIAS_SOCIAL]


def buscar_indicador_social(texto: str, cantidad: int = 20) -> IndicadoresEncontrados:
    _cantidad(cantidad, 100)
    slugs, ruta = _indice_observatorio()
    ilegibles = _ilegibles()
    palabras = _palabras_social(texto)
    if not palabras:
        raise ValueError(
            f"{texto!r}: hace falta al menos una palabra de tres letras o más que no sea de relleno "
            "(de, la, los, para...)"
        )
    todos = observatorio.buscar(slugs, " ".join(palabras), cantidad=len(slugs))
    suelta = False
    if not todos and len(palabras) > 1:
        # Ningún indicador tiene todas las palabras: se busca por separado y se ordena por cuántas
        # tiene cada uno. Devuelve nombres, no números: equivocarse de candidato se ve y se corrige.
        claves = [p[:4] for p in palabras]
        todos = [s for s in slugs if any(c in s for c in claves)]
        todos.sort(key=lambda s: (-sum(c in s for c in claves), len(s), s))
        suelta = bool(todos)
    encontrados = [s for s in todos if s not in ilegibles]
    descartados = len(todos) - len(encontrados)
    return {
        "indicadores": encontrados[:cantidad],
        "encontrados": len(encontrados),
        "total": len(slugs),
        "descartados_ilegibles": descartados,
        "nota": (
            "Pasar uno de estos nombres, tal cual, a indicador_social. Los nombres salen del título, sin "
            "tildes: 'segun-departamento' abre por departamento, 'segun-sexo' por sexo, y 'total-pais' "
            "es del país entero. Los más cortos primero."
            + (
                " Ningún indicador tiene todas las palabras: se buscó por separado, de la que más coincide "
                "a la que menos."
                if suelta
                else ""
            )
            + ("" if encontrados else " Sin resultados: probar con menos palabras o con su raíz.")
            + (
                f" Se omitieron {descartados} indicadores cuya última lectura fue rechazada. "
                "La marca vence a los 30 días y se retira si una lectura posterior tiene éxito."
                if descartados
                else ""
            )
        ),
        "fuente": FUENTE_OBSERVATORIO + " (sitemap)",
        "bajado": cache.sello(ruta),
    }


_RANGO_DE_EDAD = re.compile(r"^(\d{1,3})\s*(?:a|-)\s*(\d{1,3})$")
_DESDE_EDAD = re.compile(r"^(\d{1,3})\s*y\s+mas")


def _tramos_de_edad(filas: list[dict]) -> dict[str, tuple[int, float]]:
    """Los tramos de edad de la tabla, como (desde, hasta). «65 y más» no tiene techo."""
    tramos: dict[str, tuple[int, float]] = {}
    for fila in filas:
        for dimension, valor in fila["dimensiones"].items():
            if not _sin_tildes(dimension).lower().startswith("edad"):
                continue
            texto = _sin_tildes(valor).lower().strip()
            rango = _RANGO_DE_EDAD.match(texto)
            if rango:
                tramos[valor] = (int(rango.group(1)), int(rango.group(2)))
                continue
            desde = _DESDE_EDAD.match(texto)
            if desde:
                tramos[valor] = (int(desde.group(1)), float("inf"))
    return tramos


def _aviso_de_tramos(tramos: dict[str, tuple[int, float]]) -> str:
    """La fuente publica tramos que se pisan («0 a 14» y «14 a 24»): un valor puede estar en dos filas."""
    nombres = list(tramos)
    pares = []
    for i, nombre in enumerate(nombres):
        desde, hasta = tramos[nombre]
        for otro in nombres[i + 1 :]:
            desde_otro, hasta_otro = tramos[otro]
            if desde <= hasta_otro and desde_otro <= hasta:
                pares.append((nombre, otro))
    if not pares:
        return ""
    detalle = ", ".join(f"«{a}» y «{b}»" for a, b in pares[:3])
    return f"Los tramos de edad se superponen ({detalle}): un valor puede estar en dos filas; no sumarlos."


_EXPORTACION = re.compile(r"export-table/\d+/csv")


def _tabla_exportada(texto: str, dimension: str) -> tuple[list[str], list[dict]]:
    """La tabla completa que el servicio exporta en CSV: una fila por valor de la dimensión."""
    lector = csv.reader(texto.lstrip("\ufeff").splitlines(), delimiter=";")
    encabezado = next(lector)
    periodos = [c.strip().strip('"') for c in encabezado[1:] if c.strip()]
    filas = []
    for linea in lector:
        nombre = linea[0].strip().strip('"') if linea else ""
        if not nombre:
            continue
        valores = {}
        for periodo, celda in zip(periodos, linea[1:]):
            valor = celda.strip().strip('"')
            if "," in valor:  # 1.234,5: el punto es de miles y la coma es el decimal
                valor = valor.replace(".", "").replace(",", ".")
            try:
                valores[periodo] = float(valor)
            except ValueError:
                valores[periodo] = None
        filas.append({"dimensiones": {dimension: nombre}, "valores": valores})
    return periodos, filas


def _completar_serie(indicador: dict, pagina: str, nombre: str) -> tuple[dict, Optional[str]]:
    """La página de los indicadores con mapa muestra un solo corte; el servicio exporta la serie entera.

    Solo se completa con una dimensión: la exportación es una tabla de doble entrada y con más
    dimensiones se perderían filas. Si la descarga falla, queda el corte de la página con el aviso.
    Devuelve también el sello de la copia que sustentó la serie, para que `bajado` no cite la página.
    """
    if not indicador["parcial"] or len(indicador["dimensiones"]) != 1:
        return indicador, None
    enlace = _EXPORTACION.search(pagina)
    if enlace is None:
        return (
            {
                **indicador,
                "avisos": [
                    *indicador["avisos"],
                    "la página trae un solo corte y no ofrece la tabla completa: el resto no está",
                ],
            },
            None,
        )
    try:
        tabla, ruta_csv = cache.archivo(
            cache.directorio() / "observatorio" / f"{nombre}.csv",
            lambda ruta: observatorio.red.bajar(f"{observatorio.BASE}/{enlace.group(0)}", ruta),
            lambda ruta: ruta.read_text(encoding="utf-8"),
            cache.DIA,
        )
    except OSError:
        return (
            {
                **indicador,
                "avisos": [
                    *indicador["avisos"],
                    "la página trae un solo corte y la tabla completa no se pudo bajar: el resto no está",
                ],
            },
            None,
        )
    periodos, filas = _tabla_exportada(tabla, indicador["dimensiones"][0])
    if len(periodos) <= len(indicador["periodos"]):
        return indicador, None
    avisos = [a for a in indicador["avisos"] if "esta lectura no trae" not in a]
    avisos.append(
        f"la página mostraba {len(indicador['periodos'])} de {len(periodos)} períodos; la serie completa viene "
        "de la tabla exportada del mismo indicador"
    )
    return (
        {
            **indicador,
            "periodos": periodos,
            "filas": filas,
            "parcial": False,
            "periodos_disponibles": [],
            "avisos": avisos,
        },
        cache.sello(ruta_csv),
    )


def indicador_social(indicador: str, filtro: str = "") -> IndicadorSocial:
    url = observatorio.url_de(indicador)
    nombre = url.rsplit("/", 1)[-1]
    slugs, _ = _indice_observatorio()
    if nombre not in slugs:
        palabras = " ".join(p for p in nombre.split("-") if len(p) > 4)[:60]
        try:
            parecidos = observatorio.buscar(slugs, palabras, cantidad=8) if palabras else []
        except observatorio.ObservatorioInvalido:
            parecidos = []
        sugerencia = parecidos or "buscarlo con buscar_indicador_social"
        raise ValueError(f"{indicador!r} no es un indicador del MIDES. Parecidos: {sugerencia}")
    try:
        r, ruta = cache.archivo(
            cache.directorio() / "observatorio" / f"{nombre}.html",
            lambda ruta: observatorio.red.bajar(url, ruta),
            lambda ruta: observatorio.leer_pagina(ruta.read_text(encoding="utf-8"), url),
            cache.DIA,
        )
    except observatorio.ObservatorioInvalido:
        _marcar_ilegible(nombre)
        raise
    # Una lectura válida recupera el indicador inmediatamente, aunque la marca no haya vencido.
    if nombre in _ilegibles():
        _guardar_marca(nombre, "")
    r, bajado_csv = _completar_serie(r, ruta.read_text(encoding="utf-8"), nombre)
    filas = r["filas"]
    if filtro:
        palabras = [_sin_tildes(p) for p in filtro.split(",") if p.strip()]
        filas = [
            f
            for f in filas
            if all(any(p.strip() == _sin_tildes(v) for v in f["dimensiones"].values()) for p in palabras)
        ]
        if not filas:
            valores = sorted({v for f in r["filas"] for v in f["dimensiones"].values()})
            raise ValueError(f"ninguna fila tiene {filtro!r}. Valores posibles: {valores[:60]}")
    avisos = list(r["avisos"])
    aviso_tramos = _aviso_de_tramos(_tramos_de_edad(r["filas"]))
    if aviso_tramos:
        avisos.append(aviso_tramos)
    if len(filas) > _MAX_FILAS_INDICADOR:
        avisos.append(f"se muestran {_MAX_FILAS_INDICADOR} de {len(filas)} filas: usar `filtro` para acotar")
    return {
        "titulo": r["titulo"],
        "descripcion": r["descripcion"],
        "unidad": r["unidad"],
        "calculo": r["calculo"],
        "fuente_del_dato": r["fuente"],
        "frecuencia": r["frecuencia"],
        "periodo_ficha": r["periodo_ficha"],
        "dimensiones": r["dimensiones"],
        "periodos": r["periodos"],
        "filas": filas[:_MAX_FILAS_INDICADOR],
        "filas_totales": len(filas),
        "parcial": r["parcial"],
        "periodos_disponibles": r["periodos_disponibles"],
        "avisos": avisos + [_NOTA_OBSERVATORIO],
        "url": url,
        "fuente": FUENTE_OBSERVATORIO,
        "bajado": bajado_csv or cache.sello(ruta),
    }


_METODO_PARIDAD = (
    "Precio ex planta de ANCAP (el de venta al público menos fletes, márgenes e impuestos) contra el "
    "precio de paridad de importación de URSEA sin impuestos y con la mezcla de agrocombustibles, en "
    "$/litro. El PPI de la ventana que cierra el 25 se compara con el mes siguiente, que es cuando rige. "
    "diferencia_pct positiva = ANCAP por encima de lo que costaría importar. La elección del nivel y del "
    "mes es de este servidor, no una cifra oficial: a confirmar contra los informes de URSEA."
)


# Los nombres de los componentes de URSEA para los productos que se comparan con ANCAP.
_COMPONENTES_DE = {
    "Gasolina Super 95": "Gasolina Super 95",
    "Gasolina Premium 97": "Gasolina Premium 97",
    "Gasoil 50-S": "Gas Oil 50S",
    "Gasoil 10-S": "Gas Oil 10S",
}


_DESGLOSE = (
    "precio_fob_ajustado",
    "fletes_internacionales",
    "subtotal_1_precio_cif",
    "subtotal_2_precio_ex_planta_distribucion",
    "subtotal_3_precio_ex_planta_con_biocombustible",
    "imesi",
    "impuesto_co2",
    "iva",
    "total_precio_ex_planta_1",
    "tipo_cambio_promedio",
    "total_precio_ex_planta_2",
)


def _archivo_ursea(clave: str, leer):
    dataset, nombre = ursea.ARCHIVOS[clave]

    def bajar(ruta: Path) -> Path:
        return ursea.red.bajar(ursea.url_de(catalogo.recursos(dataset), nombre), ruta)

    return cache.archivo(cache.directorio() / "ursea" / nombre, bajar, leer, cache.DIA)


def paridad_combustibles(producto: str = "", desde: str = "", hasta: str = "") -> ParidadCombustibles:
    ppi, ruta = _archivo_ursea("ppi", ursea.leer_ppi)
    ex, _ = _archivo_ursea("ex_planta", ursea.leer_ex_planta)
    avisos = [f"ventana del PPI descartada por imposible: {d['inicio']} a {d['fin']}" for d in ppi["descartadas"]]
    base = {"metodo": _METODO_PARIDAD, "fuente": FUENTE_URSEA, "bajado": cache.sello(ruta)}
    if not producto:
        resumen = []
        for p in ursea.COMPARABLES:
            serie = ursea.comparar(ppi, ex, p)
            ultimos = serie[-12:]
            resumen.append(
                {
                    "producto": p,
                    "ultimo": serie[-1],
                    "promedio_pct_12_meses": round(sum(s["diferencia_pct"] for s in ultimos) / len(ultimos), 1),
                    "meses": len(serie),
                }
            )
        return {"resumen": resumen, "avisos": avisos, **base}

    elegido = next((p for p in ursea.COMPARABLES if _sin_tildes(p) == _sin_tildes(producto)), None)
    if elegido is None:
        raise ValueError(f"producto {producto!r}: se comparan {list(ursea.COMPARABLES)} (el GLP no: $/l contra $/kg)")
    d = _mes(desde, "desde") if desde else None
    h_ = _mes(hasta, "hasta") if hasta else None
    comparada = ursea.comparar(ppi, ex, elegido)
    serie = [
        s
        for s in comparada
        if (d is None or s["mes"] >= f"{d.year}-{d.month:02d}")
        and (h_ is None or s["mes"] <= f"{h_.year}-{h_.month:02d}")
    ]
    if not serie:
        cierre = f". El último mes comparable es {comparada[-1]['mes']}" if comparada else ""
        raise ValueError(f"no hay meses comparables de {elegido} en ese período" + cierre)
    componentes, _ = _archivo_ursea("componentes", ursea.leer_componentes)
    buscado = _sin_tildes(_COMPONENTES_DE[elegido])
    propias = [c for c in componentes if _sin_tildes(c["producto"]) == buscado]
    desglose: dict = {}
    if propias:
        ultimo = max(propias, key=lambda c: c["fecha_cierre"])
        desglose = {"fecha_cierre": ultimo["fecha_cierre"], "vigencia": ultimo["vigencia"]}
        desglose |= {k: ultimo[k] for k in _DESGLOSE if k in ultimo}
        desglose["unidad"] = "USD/m3, salvo tipo_cambio_promedio ($/USD) y total_precio_ex_planta_2 ($/litro)"
        if ultimo["vigencia"] != ultimo["vigencia_publicada"]:
            avisos.append(
                f"URSEA publica la vigencia de este cierre como {ultimo['vigencia_publicada']}; "
                f"por la regla del resto de las filas rige en {ultimo['vigencia']}"
            )
    else:
        avisos.append(f"URSEA no publica componentes de {elegido}: desglose_ultimo queda vacío")
    return {
        "producto": elegido,
        "serie": serie,
        "promedio_pct": round(sum(s["diferencia_pct"] for s in serie) / len(serie), 1),
        "desglose_ultimo": desglose,
        "avisos": avisos,
        **base,
    }


#: Los archivos sueltos de la caché (los que no viven en una carpeta) y a qué fuente pertenecen.
FUENTE_DE_ARCHIVO_SUELTO = {
    "ancap.csv": "ancap",
    "ancap_ventas.csv": "ancap",
    "indec_ipc.json": "ipc_argentina",
    "ibge_ipca.json": "ipca_brasil",
    "salto_grande.xml": "salto_grande",
}

#: Un mes cerrado del BCU va en el nombre: `1001_2024-01.xml` (codigo de moneda, año-mes).
_MES_BCU = re.compile(r"^\d+_(\d{4}-\d{2})\.xml$")

#: La nota de cada fuente. `ultimo_dato` se llena solo donde el nombre del archivo lo dice; el
#: resto no se deduce: la fecha de la copia no es la fecha del dato.
_NOTA_CON_ULTIMO_DATO = (
    "`ultimo_dato` sale del nombre del archivo; el mes en curso puede estar incompleto. "
    "`ultima_copia` es cuando se bajó, que no es lo mismo."
)
_NOTA_SIN_ULTIMO_DATO = (
    "El disco no dice hasta qué fecha llega el dato: pedir la serie y mirar `dias_de_atraso`, "
    "`cobertura` o la fecha del último punto en la respuesta."
)


def _fuente_de(relativa: Path) -> str:
    """La fuente a la que pertenece un archivo de la caché: la carpeta, o el mapa de sueltos."""
    if len(relativa.parts) == 1:
        return FUENTE_DE_ARCHIVO_SUELTO.get(relativa.parts[0], "otros")
    return relativa.parts[0]


def _dias_desde(ruta: Path) -> int:
    """Días enteros desde que se bajó el archivo, con la hora del sistema (basta para avisar)."""
    return max(0, int((time.time() - ruta.stat().st_mtime) // 86400))


def _fuentes(d: Path, archivos: list[ArchivoCache]) -> list[FuenteCache]:
    """Agrupa los archivos por fuente y calcula lo que se pueda afirmar sin salir a la red."""
    por_fuente: dict[str, list[tuple[Path, ArchivoCache]]] = {}
    for dato in archivos:
        por_fuente.setdefault(_fuente_de(Path(dato["archivo"])), []).append((d / dato["archivo"], dato))
    fuentes: list[FuenteCache] = []
    for fuente, copias in sorted(por_fuente.items()):
        reciente, dato = max(copias, key=lambda par: par[0].stat().st_mtime)
        meses = [m.group(1) for ruta, _ in copias if fuente == "bcu" and (m := _MES_BCU.match(ruta.name))]
        ultimo = max(meses) if meses else None
        fuentes.append(
            {
                "fuente": fuente,
                "archivos": len(copias),
                "ultima_copia": dato["bajado"],
                "dias_desde_la_copia": _dias_desde(reciente),
                "bytes": sum(a["bytes"] for _, a in copias),
                "ultimo_dato": ultimo,
                "nota": _NOTA_CON_ULTIMO_DATO if ultimo else _NOTA_SIN_ULTIMO_DATO,
            }
        )
    return fuentes


#: Dónde se publica la versión nueva. Es la única consulta que `diagnostico` hace y solo si se pide.
URL_PYPI = "https://pypi.org/pypi/mcp-uruguay/json"


def _version_publicada() -> tuple[Optional[str], str]:
    """La última versión en PyPI y, si no se pudo, el motivo. **Sale a la red.**"""
    try:
        cuerpo = red.pedir(URL_PYPI, timeout=10)
        version = str(((json.loads(cuerpo.decode("utf-8")) or {}).get("info") or {}).get("version") or "")
    except Exception as e:  # noqa: BLE001 - una consulta de cortesía no puede tumbar el diagnóstico
        return None, f"PyPI no respondió ({e})"
    if not version:
        return None, "PyPI respondió sin `info.version`"
    return version, ""


def diagnostico(remoto: bool = False, archivos: bool = False, consultar_version: bool = False) -> Diagnostico:
    """Que copia de cada fuente esta en disco, de cuando es, y hasta que fecha llega el dato.

    Es la primera pregunta cuando un numero no cierra: no todos los archivos se refrescan igual (un
    mes cerrado del BCU no cambia nunca, el IPC se vuelve a pedir cada dia). `fuentes` agrupa por
    origen; `ultimo_dato` solo se llena cuando el disco lo dice sin adivinar. **No sale a la red**,
    salvo `consultar_version=True`, que le pregunta a PyPI cual es la ultima publicada: es la unica
    forma de saber si la copia que responde quedo vieja, y por eso va apagada.

    La lista de archivos va solo con `archivos=True`: cada fuente ya trae cuantos tiene, `copias` los
    cuenta todos, y la lista entera son decenas de miles de caracteres que no hacen falta para saber
    que esta al dia.

    `remoto=True` (servidor en modo HTTP, M8) oculta `directorio`: en stdio/local el llamador es el
    mismo usuario de la maquina y la ruta ayuda a depurar; en remoto expondria el username del
    servidor a cualquier cliente de internet sin ninguna ganancia a cambio.
    """
    d = cache.directorio()
    en_disco: list[ArchivoCache] = []
    for ruta in sorted(d.rglob("*")):
        relativa = ruta.relative_to(d)
        if not ruta.is_file() or cache.es_temporal(relativa) or relativa.name == "_fallos.json":
            continue
        en_disco.append(
            {
                "archivo": str(relativa).replace("\\", "/"),
                "bajado": cache.sello(ruta),
                "bytes": ruta.stat().st_size,
            }
        )
    respuesta: Diagnostico = {
        "version": __version__,
        "schema_version": SCHEMA_VERSION,
        "directorio": "(oculto en modo remoto: ver nota)" if remoto else str(d),
        "copias": len(en_disco),
        "fuentes": _fuentes(d, en_disco),
        "nota": (
            "`bajado` es cuando se obtuvo la copia que se esta usando, en hora local. "
            "Si una fuente no aparece, todavia no se pidio en esta maquina: no es un error. "
            f"`copias` cuenta los archivos en disco{'' if archivos else '; la lista va solo con `archivos=true`'}. "
            "Los archivos `.nuevo` y las carpetas `.nuevo-*` son descargas en curso y se omiten. "
            "`version` es la del servidor que responde."
            + (
                " `directorio` se oculta en modo remoto (M8): expondria el nombre de usuario del "
                "servidor sin ninguna ganancia para quien pregunta."
                if remoto
                else ""
            )
        ),
    }
    if archivos:
        respuesta["archivos"] = en_disco
    if consultar_version:
        publicada, motivo = _version_publicada()
        respuesta["version_publicada"] = publicada
        if publicada:
            respuesta["actualizada"] = publicada == __version__
            respuesta["nota"] += f" PyPI publica {publicada}: " + (
                "es la misma que responde."
                if publicada == __version__
                else "hay una version nueva; actualizar el paquete y reiniciar el cliente."
            )
        else:
            respuesta["nota"] += f" No se pudo consultar PyPI: {motivo}."
    return respuesta


#: Qué fuente respalda cada herramienta, para asociar el último fallo de red con su fuente.
HERRAMIENTA_FUENTE = {
    "buscar_datasets_catalogo": "catalogo",
    "recursos_catalogo": "catalogo",
    "filas_catalogo": "catalogo",
    "cotizacion": "bcu",
    "cotizacion_mensual": "bcu",
    "pesos_constantes": "bcu",
    "ajuste_alquiler": "impo_valores",
    "nivel_rio": "salto_grande",
    "nivel_rio_comparado": "salto_grande",
    "estaciones_cercanas": "salto_grande",
    "nivel_rio_ina": "ina",
    "calidad_agua": "ose",
    "clima": "inia",
    "observaciones_inumet": "inumet",
    "avisos_inumet": "inumet_avisos",
    "rios_del_pais": "dinagua",
    "balance_hidrico": "inia_grilla",
    "precio_tierra": "diea",
    "stock_ganadero": "diea_anuario",
    "precio_hacienda": "inac",
    "precio_racion": "camara",
    "remision_leche": "inale",
    "poder_compra_leche": "inale_poder_compra",
    "precio_industria_lactea": "inale_industria",
    "combustible_ancap": "ancap",
    "paridad_combustibles": "ursea",
    "ventas_combustible": "ancap_ventas",
    "ipc_argentina": "indec",
    "ipca_brasil": "ibge",
    "ipc_uruguay": "ine",
}


def estado_fuentes() -> EstadoFuentes:
    """Estado de cada fuente: última descarga, último intento fallido, atraso, caché y frescura.

    **No sale a la red.** `ultima_descarga` es la copia más reciente en disco y `dias_de_atraso`
    cuántos días tiene (no cuántos días le falta al dato: eso lo dice `ultimo_dato` cuando el
    archivo lo declara). `ultimo_intento_fallido` sale de los errores de red anotados al responder
    (`_fallos.json` en la caché) y se asocia a la fuente por la herramienta que falló.
    `umbral_frescura_horas` es el mismo umbral que usa la respuesta para marcar `desactualizado`.
    """
    d = cache.directorio()
    archivos: list[ArchivoCache] = []
    for ruta in sorted(d.rglob("*")):
        relativa = ruta.relative_to(d)
        if not ruta.is_file() or cache.es_temporal(relativa) or relativa.name == "_fallos.json":
            continue
        archivos.append(
            {
                "archivo": str(relativa).replace("\\", "/"),
                "bajado": cache.sello(ruta),
                "bytes": ruta.stat().st_size,
            }
        )
    fallos = cache.leer_fallos()
    ultimo_por_fuente: dict[str, dict] = {}
    for fallo in fallos:
        fuente = HERRAMIENTA_FUENTE.get(str(fallo.get("herramienta") or ""))
        if fuente:
            ultimo_por_fuente[fuente] = fallo
    fuentes: list[EstadoFuente] = []
    for fila in _fuentes(d, archivos):
        fuente = fila["fuente"]
        umbral = frescura.umbral_de_fuente(fuente)
        dias = int(fila["dias_desde_la_copia"])
        fallo = ultimo_por_fuente.get(fuente) or {}
        fuentes.append(
            {
                "fuente": fuente,
                "ultima_descarga": fila["ultima_copia"],
                "dias_de_atraso": dias,
                "ultimo_intento_fallido": fallo.get("momento"),
                "error_del_intento": fallo.get("mensaje"),
                "url_fallida": fallo.get("url"),
                "cache_disponible": True,
                "archivos": fila["archivos"],
                "bytes": fila["bytes"],
                "umbral_frescura_horas": umbral,
                "desactualizado": (dias * 24 > umbral) if fila["archivos"] else None,
                "ultimo_dato": fila["ultimo_dato"],
            }
        )
    return {
        "generado": cache.ahora().isoformat(timespec="seconds"),
        "fuentes": fuentes,
        "ultimos_fallos": fallos[-10:],
        "nota": (
            "Estado local de la caché: no consulta las fuentes. `dias_de_atraso` es la edad de la "
            "copia más reciente, no el atraso del dato; `umbral_frescura_horas` es el umbral que la "
            "respuesta usa para `desactualizado`; `cache_disponible` es true si hay copia en disco. "
            "Un fallo de red se anota al responder con error y se asocia por la herramienta. Si una "
            "fuente no aparece, todavía no se pidió en esta máquina."
        ),
    }


# --- catálogos ----------------------------------------------------------------------------------------

TIPOS_CATALOGO = ("estaciones_ctm", "localidades_ose", "escalas_ina", "categorias_hacienda", "datasets")


class ItemCatalogo(TypedDict, total=False):
    id: Optional[str]
    nombre: str
    datos: dict[str, Union[str, int, float, bool, None]]


class Catalogo(cache.Procedencia, TypedDict):
    """La respuesta de `catalogo()`: valores canónicos de un tipo para pasar a otras herramientas."""

    tipo: str
    valores: list[ItemCatalogo]
    total: int
    nota: str
    fuente: str
    bajado: Optional[str]
    copia_vencida: NotRequired[bool]
    aviso: NotRequired[str]


def catalogo_uy(tipo: str = "estaciones_ctm") -> Catalogo:
    """Valores canónicos de un catálogo: estaciones_ctm, localidades_ose, escalas_ina, categorias_hacienda, datasets."""
    if tipo not in TIPOS_CATALOGO:
        raise ValueError(f"tipo {tipo!r}: los catálogos son {', '.join(TIPOS_CATALOGO)}")
    if tipo == "estaciones_ctm":
        ruta = cache.directorio() / "salto_grande.xml"
        estaciones, ruta = cache.archivo(ruta, salto_grande.descargar_lista, salto_grande.leer_estaciones, cache.DIA)
        valores: list[ItemCatalogo] = [
            {
                "id": e["id"],
                "nombre": e["nombre"],
                "datos": {
                    "variables": ",".join(e["variables"]),
                    "lat": e["lat"],
                    "lon": e["lon"],
                    "ultimo_dato": e["fecha"],
                },
            }
            for e in sorted(estaciones, key=lambda x: x["nombre"])
        ]
        return {
            "tipo": tipo,
            "valores": valores,
            "total": len(valores),
            "nota": "Estaciones de la Comisión Técnica Mixta de Salto Grande; `id` o `nombre` se pasan a "
            "`nivel_rio` y `nivel_rio_comparado`.",
            "fuente": "Comisión Técnica Mixta de Salto Grande, web service www.saltogrande.org/ws.php",
            "bajado": cache.sello(ruta),
        }
    if tipo == "localidades_ose":
        from uydatos import ose

        from mcp_uruguay.herramientas import agua as agua_h

        rutas = [agua_h._archivo_ose(area) for area in ose.ARCHIVOS]  # noqa: SLF001
        localidades = agua_h._localidades_ose(rutas)  # noqa: SLF001
        valores = [
            {"id": n, "nombre": n, "datos": {"departamento": d}}
            for n, d in sorted(localidades.items(), key=lambda x: (_sin_tildes(x[1]), _sin_tildes(x[0])))
        ]
        return {
            "tipo": tipo,
            "valores": valores,
            "total": len(valores),
            "nota": "Localidades con análisis de OSE. `nombre` se pasa tal cual a `calidad_agua`; la primera "
            "consulta baja el dataset anual de OSE (decenas de MB).",
            "fuente": "OSE, dataset calidad-de-agua de su propio CKAN (datos.ose.com.uy)",
            "bajado": max((cache.sello(r) for r in rutas), default=None),
        }
    if tipo == "escalas_ina":
        valores = [
            {
                "id": str(sid),
                "nombre": s["nombre"],
                "datos": {"variable": s["var"], "estacion": s["estacion"]},
            }
            for sid, s in sorted(ina.SERIES.items())
        ]
        return {
            "tipo": tipo,
            "valores": valores,
            "total": len(valores),
            "nota": "Escalas del río Uruguay en el INA. `nombre` va a `nivel_rio_ina`; la variable (H o Q) "
            "se elige aparte con `variable`.",
            "fuente": "INA (Argentina), API de observaciones puntuales del río Uruguay",
            "bajado": None,
        }
    if tipo == "categorias_hacienda":
        grupos: dict[str, list[str]] = {}
        for clave_base, _, _ in inac_hacienda.COLUMNAS.values():
            categoria, _, resto = clave_base.partition("_")
            if categoria == "cordero" or categoria == "oveja":
                categoria = "ovinos"
                resto = clave_base
            grupos.setdefault(categoria, []).append(resto or clave_base)
        valores = [
            {"id": cat, "nombre": cat, "datos": {"columnas": ",".join(sorted(cols))}}
            for cat, cols in sorted(grupos.items())
        ]
        return {
            "tipo": tipo,
            "valores": valores,
            "total": len(valores),
            "nota": "Categorías de `precio_hacienda`; cada una trae las bases que publica INAC (en pie, 4ta "
            "balanza, en gancho), que no son comparables entre sí.",
            "fuente": "INAC, serie mensual de precios de hacienda, inac.uy",
            "bajado": None,
        }
    from mcp_uruguay import contrato

    valores = [
        {"id": clave, "nombre": fuente.fuente, "datos": {"licencia": fuente.licencia}}
        for clave, fuente in sorted(contrato.FUENTES.items())
    ]
    return {
        "tipo": tipo,
        "valores": valores,
        "total": len(valores),
        "nota": "Fuentes declaradas por el contrato de procedencia de este servidor. Para buscar datasets del "
        "catálogo nacional usar `buscar_datasets_catalogo` (sale a la red).",
        "fuente": "Contrato de procedencia de este servidor",
        "bajado": None,
    }
