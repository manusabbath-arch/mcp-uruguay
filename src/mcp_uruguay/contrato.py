"""El contrato de procedencia: de dónde sale cada dato de cada herramienta, en una sola forma.

Cada respuesta exitosa lleva `procedencia`, una lista de bloques con la misma forma:

    fuente      quién publica el dato (la institución)
    url         una URL que permite repetir la consulta, o `None`
    periodo     el período que cubre el dato devuelto, o `None`
    publicado   cuándo lo publicó la fuente, o `None`
    descargado  cuándo se bajó la copia que se usó (hora de Uruguay), o `None`
    licencia    la licencia que declara la fuente, o `None`
    faltantes   {campo: motivo} de cada campo que quedó en `None`

La regla es rechazar o declarar, no arreglar: un campo que no se conoce es `None` y su motivo está en
`faltantes`. Nunca una cadena vacía, nunca una URL armada a ojo, nunca una licencia supuesta. Una URL
solo sale de un constructor de `uydatos` o de las constantes que `uydatos` ya declara; una licencia,
de las que se leyeron en la fuente (`LICENCIAS_VERIFICADAS`).

Cuando la herramienta leyó copias del disco (`cache.anotar_lectura`), cada copia sigue siendo un bloque
con sus campos de siempre (`archivo`, `sha256`, `bytes`, `bajado`) más los del contrato: así nada de lo
que ya recibían los clientes cambia de forma. Una fuente sin copias (una consulta en vivo, un cálculo
local) trae un solo bloque, sin esos campos.

Cada herramienta tiene su especificación en `ESPECIFICACIONES`: una función que mira la respuesta y los
argumentos y dice qué fuentes intervinieron y qué período cubrió cada una. Si la función no puede saberlo,
devuelve `None` y el contrato lo declara.
"""

from __future__ import annotations

import os
import urllib.parse
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any, Callable, Iterable, Optional

from uydatos import (
    ancap,
    ancap_ventas,
    arce_adjudicaciones,
    arce_llamados,
    bps_valores,
    camara_raciones,
    capas,
    censo,
    compras,
    dgi_tasas,
    dgi_vencimientos,
    diea_anuario_existencias,
    diea_tierra,
    dinagua,
    elecciones,
    ibge,
    ideuy,
    impo_normas,
    impo_valores,
    ina,
    inac_hacienda,
    indec,
    ine_ech,
    ine_icc,
    ine_ims,
    ine_ipc,
    inia,
    inumet,
    inumet_avisos,
    limites,
    ose,
    parlamento,
    parlamento_comisiones,
    red,
    rupe,
    sanciones,
    senaclaft_pep,
    ursea,
    ute,
)

from mcp_uruguay import cache

#: Licencias leídas en la fuente, no supuestas. Medido el 2026-12-09 con `package_show` (campos
#: `license_id` y `license_title`) contra catalogodatos.gub.uy (todos los datasets fijos de este servidor)
#: y contra datos.ose.com.uy. Una fuente que no está acá no declara licencia en lo que este servidor lee.
LICENCIAS_VERIFICADAS = {
    "odc-uy": "Licencia de DAG de Uruguay (odc-uy)",
    "dag-uy": "Licencia de Datos Abiertos - Uruguay (dag-uy)",
}

FUENTE_NO_RECONOCIDA = "Fuente no reconocida por el contrato de procedencia"

_CATALOGO = "https://catalogodatos.gub.uy/api/3/action/package_show?id="
_OSE = "https://datos.ose.com.uy/api/3/action/package_show?id="

_MOTIVO_PUBLICADO = "la fuente no informa su fecha de publicación en lo que este servidor lee"
_MOTIVO_PUBLICADO_CKAN = (
    "el catálogo declara la fecha de modificación del dataset (`metadata_modified`), pero este servidor no la "
    "consulta al responder y no es una fecha de publicación"
)
_MOTIVO_LICENCIA = "la fuente no declara una licencia en lo que este servidor lee; no se supone ninguna"
_MOTIVO_LOCAL = "cálculo local: no hay una fuente en línea que repita esta consulta"


@dataclass(frozen=True)
class Fuente:
    """Lo fijo de una fuente: quién es, qué licencia declara y por qué falta lo que falta."""

    fuente: str
    licencia: Optional[str] = None  # una clave de `LICENCIAS_VERIFICADAS`
    motivo_url: str = "esta fuente no expone una URL que repita la consulta"
    motivo_licencia: str = _MOTIVO_LICENCIA
    motivo_publicado: str = _MOTIVO_PUBLICADO
    en_vivo: bool = False  # la respuesta sale de una consulta hecha ahora, sin copia en el disco
    local: bool = False  # un cálculo: no se descarga nada
    restringida: bool = False  # sus términos prohíben reusar: en modo compacto no es un `sin_licencia` más


FUENTES: dict[str, Fuente] = {
    "bcu": Fuente(
        "Banco Central del Uruguay (BCU), cotizaciones",
        motivo_url=(
            "el BCU se consulta por un web service SOAP (POST) en cotizaciones.bcu.gub.uy; "
            "no hay URL GET que repita la consulta"
        ),
        motivo_licencia=(
            "no es una licencia abierta: las condiciones de uso del sitio del BCU prohíben redistribuirlo o "
            "comercializarlo sin autorización expresa, salvo la información regulatoria, y no aclaran si las "
            "cotizaciones entran en esa excepción (https://www.bcu.gub.uy/Paginas/Condiciones-de-uso.aspx)"
        ),
        restringida=True,
    ),
    "indec": Fuente("INDEC (Argentina), serie de tiempo del IPC nacional, vía datos.gob.ar"),
    "ibge": Fuente("IBGE (Brasil), API SIDRA, tabla 1737 (IPCA)"),
    "ancap": Fuente(
        "ANCAP, precios de combustibles, catálogo de datos abiertos",
        licencia="odc-uy",
        motivo_publicado=_MOTIVO_PUBLICADO_CKAN,
    ),
    "ancap_ventas": Fuente(
        "ANCAP, ventas de combustibles, catálogo de datos abiertos",
        licencia="odc-uy",
        motivo_publicado=_MOTIVO_PUBLICADO_CKAN,
    ),
    "ancap_ex_planta": Fuente(
        "ANCAP, precio ex planta, catálogo de datos abiertos",
        licencia="odc-uy",
        motivo_publicado=_MOTIVO_PUBLICADO_CKAN,
    ),
    "ursea": Fuente(
        "URSEA, precio de paridad de importación (PPI), catálogo de datos abiertos",
        licencia="odc-uy",
        motivo_publicado=_MOTIVO_PUBLICADO_CKAN,
    ),
    "inia": Fuente(
        "INIA, Unidad GRAS, estación Salto Grande", licencia="odc-uy", motivo_publicado=_MOTIVO_PUBLICADO_CKAN
    ),
    "inia_grilla": Fuente(
        "INIA-GRAS, balance hídrico por grilla (IBH, ANR, PAD), catálogo de datos abiertos",
        # Verificado en package_show de inia-{ibh,anr,pad}-por-grilla (2026-12-14).
        licencia="odc-uy",
        motivo_url=(
            "cada año tiene su CSV en el catálogo y `uydatos` lo elige por nombre al bajar: la respuesta "
            "no repite una URL que el catálogo puede cambiar (recursos_catalogo la lista)"
        ),
        motivo_publicado=_MOTIVO_PUBLICADO_CKAN,
    ),
    "inumet": Fuente(
        "INUMET, observaciones meteorológicas, catálogo de datos abiertos",
        licencia="odc-uy",
        motivo_publicado=_MOTIVO_PUBLICADO_CKAN,
    ),
    "ctm": Fuente(
        "Comisión Técnica Mixta de Salto Grande, web service",
        motivo_url=(
            "la Comisión se consulta por un web service SOAP (POST) en saltogrande.org; "
            "no hay URL GET que repita la consulta"
        ),
    ),
    "ina": Fuente("INA (Argentina), sistema de alerta, escalas de Prefectura Naval"),
    "diea_tierra": Fuente(
        "MGAP-DIEA, serie Precio de la tierra, catálogo de datos abiertos",
        licencia="odc-uy",
        motivo_publicado=_MOTIVO_PUBLICADO_CKAN,
    ),
    "diea_existencias": Fuente(
        "MGAP-DIEA, Anuario Estadístico Agropecuario 2026, existencias por departamento",
    ),
    "inac_hacienda": Fuente(
        "INAC, serie mensual de precios de hacienda, planilla del sitio de INAC",
        motivo_licencia=(
            "no es una licencia abierta: los términos del portal de INAC prohíben distribuir, publicar o explotar "
            "comercialmente sus datos sin permiso previo por escrito (https://www.inac.uy/innovaportal/v/14571/37/"
            "innova.bs/terminos-y-condiciones-de-uso-del-portal-del-instituto-nacional-de-carnes-inac)"
        ),
        restringida=True,
    ),
    "camara_raciones": Fuente(
        "Cámara Mercantil de Productos del País, alimentos balanceados, planilla del sitio",
        motivo_licencia="la Cámara no declara licencia ni términos de reuso en su sitio",
        motivo_url=(
            "la URL del .xlsx lleva la fecha (AAAA.MM.DD.xlsx) y cambia con cada publicación; `uydatos` la "
            "resuelve al bajar. Un HTTP 200 puede ser HTML de WAF, no el XLSX"
        ),
    ),
    "inale_leche": Fuente(
        "INALE, remisión de leche a plantas y composición, planilla del sitio de INALE",
        motivo_url=(
            "la URL del .xls lleva el año y el mes de la subida y cambia cada mes: una dirección fija se "
            "rompería en silencio, y `uydatos` la resuelve al bajar"
        ),
    ),
    "inale_poder_compra": Fuente(
        "INALE, índice de poder de compra de la leche, planilla del sitio de INALE",
        motivo_url=(
            "la URL del .xlsx lleva el año y el mes de la subida y cambia cuando INALE republica; `uydatos` la "
            "resuelve al bajar"
        ),
    ),
    "inale_industria": Fuente(
        "INALE, precio de venta de la industria por litro de leche equivalente, planilla del sitio de INALE",
        motivo_url=(
            "la URL del .xlsx lleva el año y el mes de la subida y cambia cuando INALE republica; `uydatos` la "
            "resuelve al bajar"
        ),
    ),
    "arce_llamados": Fuente("ARCE, RSS de llamados de compras estatales"),
    "opp_fdi": Fuente("OPP, tablero de ejecución del Fondo de Desarrollo del Interior"),
    "arce_adjudicaciones": Fuente("ARCE, publicaciones de adjudicación: RSS por inciso y página de detalle"),
    "senaclaft_pep": Fuente(
        "SENACLAFT, lista de Personas Expuestas Políticamente, catálogo de datos abiertos", en_vivo=True
    ),
    "rupe": Fuente("ARCE, Registro Único de Proveedores del Estado, catálogo de datos abiertos", en_vivo=True),
    "sanciones": Fuente("Defensa del Consumidor, sanciones a empresas, catálogo de datos abiertos"),
    "parlamento_comisiones": Fuente("Parlamento del Uruguay, comisiones (parlamento.gub.uy)"),
    "bps_valores": Fuente("BPS, valores históricos, página oficial"),
    "bps_observatorio": Fuente(
        "BPS, Observatorio «BPS en Cifras», observatorio.bps.gub.uy",
        motivo_url=(
            "el tablero se consulta por POST JSON en observatorio.bps.gub.uy; no hay URL GET que repita la consulta"
        ),
        motivo_publicado="el tablero no declara la fecha de publicación: trae la de subida del archivo fuente",
    ),
    "dgi_vencimientos": Fuente("DGI, calendario general de vencimientos, página oficial"),
    "dgi_tasas": Fuente("DGI, tasas de interés mensuales (recargos, facilidades y reducida), página oficial"),
    "impo_valores": Fuente(
        "IMPO, valores de la UR, la URA y el CRA fijados por decreto",
        motivo_licencia=(
            "la página de valores no declara condiciones propias; las del Banco de Datos de IMPO prohíben copiar y "
            "ceder, y no está claro si alcanzan esta página (https://www.impo.com.uy/politica-de-privacidad-y-seguridad/)"
        ),
    ),
    "impo_normas": Fuente(
        "IMPO, Banco de Datos Jurídico Normativo, datos abiertos JSON",
        motivo_licencia=(
            "no es una licencia abierta: las condiciones del Banco de Datos de IMPO declaran la información de uso "
            "personal e intransferible y prohíben copiarla, reproducirla, cederla a terceros y comercializarla "
            "(https://www.impo.com.uy/politica-de-privacidad-y-seguridad/)"
        ),
        restringida=True,
    ),
    "ine_ipc": Fuente("INE, IPC del total del país, planilla del sitio del INE"),
    "ine_ech": Fuente("INE, tasa de desempleo por área geográfica (ECH0013), planilla del sitio del INE"),
    "ine_icc": Fuente("INE, Índice del Costo de la Construcción de Vivienda (ICCV), planilla del sitio del INE"),
    "ine_ims": Fuente("INE, Índice Medio de Salarios (IMS) general, planilla del sitio del INE"),
    "dinagua": Fuente("DINAGUA (Ministerio de Ambiente), Observatorio Hidrológico, API del visor"),
    "inumet_avisos": Fuente("INUMET, avisos meteorológicos vigentes, sitio web"),
    "ose": Fuente(
        "OSE, calidad de agua, datos abiertos de OSE", licencia="dag-uy", motivo_publicado=_MOTIVO_PUBLICADO_CKAN
    ),
    "capas_dinagua": Fuente("DINAGUA, cuencas hidrográficas, WFS de ambiente.gub.uy"),
    "capas_ambiente": Fuente("Ministerio de Ambiente, áreas protegidas y playas, WFS de ambiente.gub.uy"),
    "capas_mtop": Fuente("MTOP, planos de balnearios, aguas navegables y lagunas, WFS"),
    "capas_pmb": Fuente("PMB, asentamientos irregulares (2014), WFS del MIDES"),
    "limites_departamentos": Fuente("INE, límites departamentales, vía la IDE"),
    "limites_localidades": Fuente("INE, localidades con población 2023, vía el MIDES"),
    "censo": Fuente("INE, Censo 2023, tabulados de población"),
    "ide": Fuente("IDE.uy, API pública de direcciones", en_vivo=True),
    "im_espacios_culturales": Fuente(
        "Intendencia de Montevideo, espacios culturales, catálogo de datos abiertos",
        motivo_url="la URL del CSV cambia cada vez que la Intendencia vuelve a subirlo: se le pregunta al catálogo",
        motivo_publicado=_MOTIVO_PUBLICADO_CKAN,
    ),
    "elecciones": Fuente(
        "Corte Electoral, resultados por mesa, catálogo de datos abiertos",
        licencia="odc-uy",
        motivo_publicado=_MOTIVO_PUBLICADO_CKAN,
    ),
    "compras": Fuente(
        "ARCE, compras del Estado en OCDS, catálogo de datos abiertos",
        licencia="odc-uy",
        motivo_publicado=_MOTIVO_PUBLICADO_CKAN,
    ),
    "parlamento": Fuente(
        "Parlamento del Uruguay, datos abiertos", licencia="odc-uy", motivo_publicado=_MOTIVO_PUBLICADO_CKAN
    ),
    "observatorio": Fuente("MIDES, Observatorio Social, ficha de un indicador"),
    "observatorio_indice": Fuente("MIDES, Observatorio Social, índice de indicadores (sitemap)"),
    "catalogo": Fuente(
        "Catálogo de Datos Abiertos de Uruguay (catalogodatos.gub.uy)",
        en_vivo=True,
        motivo_licencia=(
            "el catálogo no tiene una licencia propia: cada dataset declara la suya, "
            "en el campo `licencia` de la respuesta"
        ),
    ),
    "feriados": Fuente(
        "Decreto-Ley 14.977, Ley 12.590, Ley 16.805 y Ley 17.414 (texto vigente en IMPO)",
        motivo_url="los feriados se calculan localmente a partir de las normas citadas",
        motivo_licencia="el texto de una ley no declara licencia de datos",
        local=True,
    ),
    "ute": Fuente(
        "UTE, Pliego Tarifario vigente desde el 01/01/2026 y lista «Feriados 2026»",
        motivo_url=(
            "el pliego y la lista de feriados se leyeron el 2026-12-31 y viven en uydatos, que no los vuelve a bajar"
        ),
        motivo_publicado="el pliego dice desde cuándo rige (01/01/2026), no la fecha en que se publicó",
        motivo_licencia="UTE no declara una licencia de datos abiertos para el pliego ni para la lista de feriados",
        local=True,
    ),
    "calculo_documento": Fuente(
        "Algoritmo del dígito verificador de RUT y cédula de identidad uruguayos (cálculo local)",
        motivo_url=_MOTIVO_LOCAL,
        motivo_licencia="no hay datos de una fuente: es un cálculo aritmético",
        local=True,
    ),
    "calculo_semana": Fuente(
        "ISO 8601, semana del año (cálculo local)",
        motivo_url=_MOTIVO_LOCAL,
        motivo_licencia="no hay datos de una fuente: es un cálculo de calendario",
        local=True,
    ),
    "guia_perfiles": Fuente(
        "mcp-uruguay, tabla de perfiles",
        motivo_url="es una tabla fija de este servidor, no una consulta a una fuente",
        motivo_licencia="no hay datos de una fuente: es una guía de este servidor",
        local=True,
    ),
    "cache_local": Fuente(
        "Caché de este servidor mcp-uruguay (estado local)",
        motivo_url="el estado de la caché es local a esta instalación",
        motivo_licencia="no hay datos de una fuente: es el estado de los archivos de este servidor",
        local=True,
    ),
}


@dataclass
class Cita:
    """Una fuente que intervino en la respuesta, con lo que la herramienta sabe de ella."""

    clave: str
    periodo: Optional[str] = None
    url: Optional[str] = None
    publicado: Optional[str] = None
    motivo_periodo: str = "la respuesta no trae el período que cubre el dato"
    motivo_url: Optional[str] = None
    extra: dict[str, Any] = field(default_factory=dict)
    bajado: Optional[str] = None


# --- ayudantes de las especificaciones -----------------------------------------------------------------


def _rango(valores: Iterable[Any]) -> Optional[str]:
    """`a/b` con el menor y el mayor de los valores (texto ISO: ordenan como fechas); `a` si es uno solo."""
    textos = sorted({v for v in valores if isinstance(v, str) and v.strip()})
    if not textos:
        return None
    return textos[0] if textos[0] == textos[-1] else f"{textos[0]}/{textos[-1]}"


def _de(lista: Any, clave: str) -> list[Any]:
    """Los `clave` de una lista de diccionarios; una lista rara o ausente da una lista vacía."""
    if not isinstance(lista, list):
        return []
    return [x.get(clave) for x in lista if isinstance(x, dict)]


def _ckan(dataset: Optional[str]) -> Optional[str]:
    return f"{_CATALOGO}{dataset}" if dataset else None


def _url_dataset(nombre: Any) -> Optional[str]:
    """La URL de `package_show` del dataset pedido; el nombre se codifica, uno vacío no tiene URL."""
    if not isinstance(nombre, str) or not nombre.strip():
        return None
    return _CATALOGO + urllib.parse.quote(nombre.strip(), safe="")


def _iso(valor: Any) -> Optional[str]:
    """El valor si es una fecha ISO 8601; si no, `None` (nada de arreglar un formato raro)."""
    if not isinstance(valor, str):
        return None
    try:
        datetime.fromisoformat(valor)
    except ValueError:
        return None
    return valor


Especificacion = Callable[[dict[str, Any], dict[str, Any]], list[Cita]]


def _simple(
    clave: str,
    periodo: Callable[[dict, dict], Optional[str]],
    url: Callable[[dict, dict], Optional[str]] = lambda r, a: None,
    motivo_periodo: Optional[str] = None,
) -> Especificacion:
    def especificacion(resultado: dict, argumentos: dict) -> list[Cita]:
        c = Cita(clave, periodo=periodo(resultado, argumentos), url=url(resultado, argumentos))
        if motivo_periodo:
            c.motivo_periodo = motivo_periodo
        return [c]

    return especificacion


def _dato_ina(resultado: dict, _: dict) -> Optional[str]:
    """La URL del pedido al INA, armada con el constructor de `uydatos` y el rango que se devolvió."""
    puntos = _de(resultado.get("puntos"), "periodo")
    serie = resultado.get("serie_id")
    try:
        desde = date.fromisoformat(min(p for p in puntos if p)[:10])
        hasta = date.fromisoformat(max(p for p in puntos if p)[:10])
        return ina.url_observaciones(int(serie), desde, hasta)
    except (TypeError, ValueError):
        return None


def _url_inversa(resultado: dict, argumentos: dict) -> Optional[str]:
    try:
        parametros = red.codificar(
            {"latitud": str(argumentos["lat"]), "longitud": str(argumentos["lon"]), "limit": "1"}
        )
    except KeyError:
        return None
    return f"{ideuy.URL_INVERSA}?{parametros}"


def _url_geocodificar(_: dict, argumentos: dict) -> Optional[str]:
    try:
        return ideuy.url_v0(
            argumentos["direccion"], argumentos.get("localidad", ""), argumentos.get("departamento", "")
        )
    except KeyError:
        return None


def _url_inumet(_: dict, argumentos: dict) -> Optional[str]:
    datos = inumet.DATASETS.get(argumentos.get("variable", ""))
    return _ckan(datos[0]) if datos else None


def _url_eleccion(_: dict, argumentos: dict) -> Optional[str]:
    e = elecciones.ELECCIONES.get(argumentos.get("eleccion", ""))
    return _ckan(e["dataset"]) if e else None


def _url_parlamento(clave: Callable[[dict], str]) -> Callable[[dict, dict], Optional[str]]:
    def url(_: dict, argumentos: dict) -> Optional[str]:
        try:
            return _ckan(parlamento.DATASETS.get(clave(argumentos)))
        except KeyError:
            return None

    return url


def _periodo_variacion(_: dict, argumentos: dict) -> Optional[str]:
    return _rango([argumentos.get("mes_inicial"), argumentos.get("mes_final")])


def _indice_de_variacion(resultado: dict, argumentos: dict) -> list[Cita]:
    """`variacion_real` usa dos fuentes: el deflactor elegido y, en pesos, el BCU no interviene."""
    clave = {"UI": "bcu", "IPC": "ine_ipc", "IPC_AR": "indec", "IPCA_BR": "ibge"}.get(
        argumentos.get("indice", "UI"), "bcu"
    )
    url = {
        "ine_ipc": ine_ipc.URL,
        "indec": f"{indec.URL}?ids={indec.ID_NACIONAL_VIVA}&format=json&limit=1000",
        "ibge": ibge.URL,
    }.get(clave)
    return [Cita(clave, periodo=_periodo_variacion(resultado, argumentos), url=url)]


def _pesos_constantes(resultado: dict, argumentos: dict) -> list[Cita]:
    """El deflactor elegido, con el rango de meses que se convirtió."""
    periodo = _rango([*(resultado.get("montos_en_pesos_de_la_base") or {}), resultado.get("base")])
    if argumentos.get("indice", "UI") == "IPC":
        return [Cita("ine_ipc", periodo=periodo, url=ine_ipc.URL)]
    return [Cita("bcu", periodo=periodo)]


def _compras(resultado: dict, argumentos: dict) -> list[Cita]:
    anio = argumentos.get("anio")
    return [
        Cita("compras", periodo=str(anio) if isinstance(anio, int) else None, url=_ckan(compras.DATASET)),
        Cita("bcu"),  # las conversiones a pesos usan cotizaciones del BCU
    ]


def _paridad(resultado: dict, _: dict) -> list[Cita]:
    periodo = _rango(_de(resultado.get("serie"), "mes"))
    return [
        Cita("ursea", periodo=periodo, url=_ckan(ursea.ARCHIVOS["ppi"][0])),
        Cita("ancap_ex_planta", periodo=periodo, url=_ckan(ursea.ARCHIVOS["ex_planta"][0])),
    ]


def _diligencia(resultado: dict, _: dict) -> list[Cita]:
    """Una cita por fuente que contestó. Las URL son las de los datasets: nunca llevan el documento."""
    citas = []
    for campo, clave, dataset in (
        ("pep", "senaclaft_pep", senaclaft_pep.DATASET),
        ("proveedor_estado", "rupe", None),
        ("sanciones_consumidor", "sanciones", sanciones.DATASET),
    ):
        consulta = resultado.get(campo) or {}
        if consulta.get("consultado"):
            mes = consulta.get("copia_del") or ""
            url = _ckan(dataset or rupe.DATASET.format(anio=mes[:4]))
            citas.append(Cita(clave, periodo=mes if clave == "rupe" else None, url=url))
    return citas


def _ubicar(resultado: dict, argumentos: dict) -> list[Cita]:
    citas = [
        Cita("limites_departamentos", url=limites.CAPAS["departamentos"]["url"]),
        Cita("limites_localidades", url=limites.CAPAS["localidades"]["url"]),
        Cita("censo", periodo="2023", url=censo.URLS["localidades"]),
    ]
    if resultado.get("direccion_mas_cercana"):
        citas.append(Cita("ide", url=_url_inversa(resultado, argumentos)))
    if resultado.get("cuenca"):
        citas.append(Cita("capas_dinagua", url=capas.CAPAS["cuencas_1"]["url"], motivo_periodo=_SIN_SERIE))
    return citas


_SIN_SERIE = "es una capa geográfica, no una serie con período; la fecha es la de la copia"


def _fuente_de_capa(capa: str) -> str:
    if capa.startswith("cuencas_"):
        return "capas_dinagua"
    if capa == "asentamientos":
        return "capas_pmb"
    return "capas_ambiente" if capa in ("areas_protegidas", "playas") else "capas_mtop"


def _capa_geografica(resultado: dict, argumentos: dict) -> list[Cita]:
    capa = argumentos["capa"]
    periodo = "2014" if capa == "asentamientos" else None
    return [Cita(_fuente_de_capa(capa), periodo=periodo, url=capas.CAPAS[capa]["url"], motivo_periodo=_SIN_SERIE)]


def _localidad(resultado: dict, _: dict) -> list[Cita]:
    return [
        Cita("limites_localidades", url=limites.CAPAS["localidades"]["url"]),
        Cita("censo", periodo="2023", url=censo.URLS["localidades"]),
    ]


def _serie_inumet(resultado: dict, _: dict) -> Optional[str]:
    fechas = [f for s in (resultado.get("series") or []) if isinstance(s, dict) for f in _de(s.get("dias"), "fecha")]
    return _rango(fechas)


def _clima(resultado: dict, _: dict) -> Optional[str]:
    return _rango(_de(resultado.get("dias"), "fecha"))


def _nivel_rio(resultado: dict, _: dict) -> Optional[str]:
    return _rango(_de(resultado.get("dias"), "dia"))


def _comparado(resultado: dict, _: dict) -> Optional[str]:
    actual = resultado.get("actual")
    return _rango([actual.get("desde"), actual.get("hasta")]) if isinstance(actual, dict) else None


def _indicador(resultado: dict, _: dict) -> list[Cita]:
    url = resultado.get("url")
    return [
        Cita(
            "observatorio",
            periodo=_rango(resultado.get("periodos") or []),
            url=url if isinstance(url, str) and url else None,
        )
    ]


def _pedidos(resultado: dict, _: dict) -> Optional[str]:
    return _rango([resultado.get("desde"), resultado.get("hasta")])


def _periodo_feriados(resultado: dict, _: dict) -> Optional[str]:
    rango = _rango([resultado.get("desde"), resultado.get("hasta")])
    if rango is not None:
        return rango
    anio = resultado.get("anio")
    return str(anio) if isinstance(anio, int) else None


def _catalogo_citas(_: dict, argumentos: dict) -> list[Cita]:
    tipo = argumentos.get("tipo") or "estaciones_ctm"
    motivos = {
        "estaciones_ctm": ("ctm", "es un catálogo de estaciones, no una serie con período", None),
        "localidades_ose": ("ose", "es un catálogo de localidades, no una serie con período", None),
        "escalas_ina": ("ina", "es un catálogo de escalas, no una serie con período", None),
        "categorias_hacienda": ("inac_hacienda", "es un catálogo de categorías, no una serie con período", None),
        "datasets": ("cache_local", "es la lista de fuentes declaradas, no un dato con período", None),
    }
    clave, motivo, url = motivos.get(tipo, motivos["estaciones_ctm"])
    return [Cita(clave, motivo_periodo=motivo, url=url)]


def _serie_generica(resultado: dict, argumentos: dict) -> list[Cita]:
    indicador = argumentos.get("indicador") or "USD"
    clave = {
        "USD": "bcu",
        "USD_cable": "bcu",
        "UI": "bcu",
        "UR": "bcu",
        "ARS": "bcu",
        "BRL": "bcu",
        "IPC": "ine_ipc",
        "IPC_AR": "indec",
        "IPCA_BR": "ibge",
    }.get(indicador, "bcu")
    puntos = resultado.get("puntos") or []
    periodos = [p.get("periodo") for p in puntos if isinstance(p, dict) and p.get("periodo")]
    return [Cita(clave, periodo=_rango([periodos[0], periodos[-1]]) if periodos else None)]


ESPECIFICACIONES: dict[str, Especificacion] = {
    "cotizacion": _simple(
        "bcu", lambda r, a: r.get("fecha_cotizacion") if isinstance(r.get("fecha_cotizacion"), str) else None
    ),
    "cotizacion_mensual": _simple("bcu", lambda r, a: _rango(_de(r.get("meses"), "mes"))),
    "pesos_constantes": _pesos_constantes,
    "ipc_argentina": _simple(
        "indec",
        lambda r, a: _rango(_de(r.get("puntos"), "periodo")),
        lambda r, a: f"{indec.URL}?ids={indec.ID_NACIONAL_VIVA}&format=json&limit=1000",
    ),
    "ipca_brasil": _simple("ibge", lambda r, a: _rango(_de(r.get("puntos"), "periodo")), lambda r, a: ibge.URL),
    "ipc_uruguay": _simple(
        "ine_ipc",
        lambda r, a: _rango(_de(r.get("puntos"), "periodo")),
        lambda r, a: ine_ipc.URL,
    ),
    "desempleo_ine": _simple(
        "ine_ech",
        lambda r, a: _rango(_de(r.get("puntos"), "periodo")),
        lambda r, a: ine_ech.URL,
    ),
    "costo_construccion": _simple(
        "ine_icc",
        lambda r, a: _rango(_de(r.get("meses"), "mes")),
        lambda r, a: ine_icc.URL,
    ),
    "indice_salarios": _simple(
        "ine_ims",
        lambda r, a: _rango(_de(r.get("meses"), "mes")),
        lambda r, a: ine_ims.URL,
    ),
    "combustible_ancap": _simple(
        "ancap",
        lambda r, a: _rango(_de(r.get("precios"), "mes")),
        lambda r, a: _ckan(ancap.DATASET),
        "sin `producto` la herramienta solo lista los productos y no devuelve una serie",
    ),
    "ventas_combustible": _simple(
        "ancap_ventas",
        lambda r, a: _rango(_de(r.get("ventas"), "mes")),
        lambda r, a: _ckan(ancap_ventas.DATASET),
        "sin `linea` la herramienta solo lista los productos y no devuelve una serie",
    ),
    "paridad_combustibles": _paridad,
    "clima": _simple(
        "inia",
        _clima,
        lambda r, a: _ckan(inia.DATASET),
        "sin fechas la herramienta devuelve una tendencia anual, no días",
    ),
    "observaciones_inumet": _simple(
        "inumet",
        _serie_inumet,
        _url_inumet,
        "sin fechas la herramienta devuelve la cobertura de cada estación, no días",
    ),
    "estaciones_cercanas": _simple(
        "ctm", lambda r, a: None, motivo_periodo="es un catálogo de estaciones, no una serie con período"
    ),
    "nivel_rio": _simple("ctm", _nivel_rio),
    "nivel_rio_comparado": _simple("ctm", _comparado),
    "nivel_rio_ina": lambda r, a: [
        Cita(
            "ina",
            periodo=_rango(_de(r.get("puntos"), "periodo")),
            url=_dato_ina(r, a),
            publicado=_iso(r.get("ultima_carga")),
        )
    ],
    "precio_hacienda": _simple(
        "inac_hacienda",
        lambda r, a: _rango(_de(r.get("meses"), "mes")),
        lambda r, a: inac_hacienda.PAGINA,
    ),
    "precio_racion": _simple(
        "camara_raciones",
        lambda r, a: r.get("fecha"),
        lambda r, a: camara_raciones.PAGINA,
    ),
    "balance_hidrico": _simple("inia_grilla", lambda r, a: _rango(_de(r.get("meses"), "mes"))),
    "remision_leche": _simple("inale_leche", lambda r, a: _rango(_de(r.get("meses"), "mes"))),
    "poder_compra_leche": _simple("inale_poder_compra", lambda r, a: _rango(_de(r.get("meses"), "mes"))),
    "precio_industria_lactea": _simple("inale_industria", lambda r, a: _rango(_de(r.get("meses"), "mes"))),
    "llamados_abiertos": _simple(
        "arce_llamados",
        lambda r, a: _rango([x["cierra"][:10] for x in r.get("llamados") or []]),
        lambda r, a: arce_llamados.url(a.get("inciso") or None),
    ),
    "adjudicaciones_recientes": _simple(
        "arce_adjudicaciones",
        lambda r, a: _rango([r["publicado_desde"], r["publicado_hasta"]]) if r.get("publicado_desde") else None,
        lambda r, a: arce_adjudicaciones.url(r["inciso"]) if r.get("inciso") else None,
    ),
    "adjudicacion": _simple(
        "arce_adjudicaciones",
        lambda r, a: r.get("fecha") or r.get("publicado"),
        lambda r, a: r.get("url"),
    ),
    "proyectos_fdi": _simple(
        "opp_fdi",
        lambda r, a: str(r["anio"]) if r.get("anio") else None,
        lambda r, a: None,
    ),
    "debida_diligencia": _diligencia,
    "precio_tierra": lambda r, a: [
        Cita(
            "diea_tierra",
            periodo=_rango([str(x["anio"]) for x in r.get("anios") or []]),
            url=diea_tierra.URL_COMPRAVENTAS if r.get("tipo") == "compraventas" else diea_tierra.URL_ARRENDAMIENTOS,
        )
    ],
    "stock_ganadero": _simple(
        "diea_existencias",
        lambda r, a: _rango([str(x["anio"]) for x in r.get("anios") or []]),
        lambda r, a: diea_anuario_existencias.URL,
    ),
    "valor_bps": lambda r, a: [
        Cita(
            "bps_valores",
            periodo=_rango([(r.get("vigente") or {}).get("vigencia"), r.get("mes")]),
            url=bps_valores.URL,
        )
    ],
    "bps_menu": _simple(
        "bps_observatorio", lambda r, a: None, motivo_periodo="es el menú del tablero, no una serie con período"
    ),
    "bps_paneles": _simple(
        "bps_observatorio", lambda r, a: None, motivo_periodo="son los paneles del tablero, no una serie con período"
    ),
    "bps_indicador": _simple(
        "bps_observatorio",
        lambda r, a: None,
        motivo_periodo="el indicador trae la fecha de subida del archivo fuente, no un período",
    ),
    "vencimientos_dgi": lambda r, a: [
        Cita(
            "dgi_vencimientos",
            periodo=(r.get("vencimiento") or {}).get("mes") or (str(r["anio"]) if r.get("anio") else None),
            url=dgi_vencimientos.URL,
        )
    ],
    "tasas_dgi": lambda r, a: [
        Cita(
            "dgi_tasas",
            periodo=_rango([r.get("desde"), r.get("hasta")]),
            url=dgi_tasas.SERIES.get(a.get("serie") or "mora"),
        )
    ],
    "ajuste_alquiler": lambda r, a: [
        Cita(
            "ine_ipc" if r.get("indice") == "ipc" else "impo_valores",
            periodo=_rango([r.get("desde"), r.get("hasta")]),
            url=ine_ipc.URL if r.get("indice") == "ipc" else impo_valores.URL,
        )
    ],
    "avisos_inumet": _simple(
        "inumet_avisos",
        lambda r, a: _rango(_de(r.get("avisos"), "emitido")),
        lambda r, a: inumet_avisos.URL,
        "no hay avisos publicados: la lista vacía no trae período",
    ),
    "rios_del_pais": lambda r, a: [
        Cita(
            "dinagua",
            periodo=_rango([(r.get("ventana") or {}).get("desde"), (r.get("ventana") or {}).get("hasta")]),
            url=dinagua.URL_RESERVAS if r.get("variable") == "reservas" else dinagua.URL_DATOS,
        )
    ],
    "calidad_agua": _simple(
        "ose",
        lambda r, a: _rango(_de(r.get("trimestres"), "trimestre")),
        lambda r, a: f"{_OSE}{ose.DATASET}",
        "sin `localidad` la herramienta solo lista las localidades",
    ),
    "variacion_real": _indice_de_variacion,
    "cercania": _simple(
        "im_espacios_culturales",
        lambda r, a: None,
        motivo_periodo="es un catálogo de lugares, no una serie con período; la fecha es la de la copia",
    ),
    "ubicar_punto": _ubicar,
    "capa_geografica": _capa_geografica,
    "localidad": _localidad,
    "resultados_electorales": _simple(
        "elecciones",
        lambda r, a: (
            (a.get("eleccion") or "").rsplit("-", 1)[-1]
            if str(a.get("eleccion", "")).rsplit("-", 1)[-1].isdigit()
            else None
        ),
        _url_eleccion,
    ),
    "compras_estado": _compras,
    "compras_proveedor": _compras,  # el mismo dataset y el BCU para las conversiones
    "asistencia_parlamentaria": _simple(
        "parlamento",
        lambda r, a: f"legislatura {r['legislatura']}" if r.get("legislatura") is not None else None,
        _url_parlamento(lambda a: f"asistencias-{a['camara']}"),
    ),
    "leyes": _simple(
        "parlamento", lambda r, a: _rango(_de(r.get("leyes"), "fecha")), _url_parlamento(lambda a: "leyes")
    ),
    "norma_impo": _simple(
        "impo_normas",
        lambda r, a: None,
        lambda r, a: (
            f"{impo_normas.URL}/{a.get('tipo') or 'leyes'}/{str(a.get('numero')).strip()}-{a.get('anio')}?json=true"
        ),
        motivo_periodo="es una norma, no una serie con período",
    ),
    "pedidos_de_informes": _simple("parlamento", _pedidos, _url_parlamento(lambda a: "pedidos-informes")),
    "agenda_comisiones": _simple(
        "parlamento_comisiones",
        lambda r, a: f"{r.get('desde')}/{r.get('hasta')}" if r.get("desde") else None,
        lambda r, a: parlamento_comisiones.BASE + "/actividad-parlamentaria/calendario-de-actividades",
    ),
    "comision_parlamentaria": _simple(
        "parlamento_comisiones",
        lambda r, a: _rango(_de(r.get("actas"), "fecha")),
        lambda r, a: r.get("url"),
        "sin actas en la respuesta no hay un período que declarar",
    ),
    "proyectos_parlamento": _simple(
        "parlamento", lambda r, a: _rango(_de(r.get("proyectos"), "fecha")), _url_parlamento(lambda a: "proyectos")
    ),
    "validar_documento": _simple(
        "calculo_documento",
        lambda r, a: None,
        motivo_periodo="es un cálculo sobre el número recibido, no un dato de un período",
    ),
    "que_puedo_consultar": _simple(
        "guia_perfiles", lambda r, a: None, motivo_periodo="es una guía de uso, no un dato de un período"
    ),
    "semana": _simple("calculo_semana", lambda r, a: _rango([r.get("desde"), r.get("hasta")])),
    "feriados": _simple(
        "feriados",
        _periodo_feriados,
    ),
    "costo_ute": _simple(
        "ute",
        lambda r, a: _rango([x[:10] for x in (r.get("desde"), r.get("hasta")) if isinstance(x, str)]),
        lambda r, a: ute.URL_PLIEGO,
    ),
    "geocodificar_direccion": _simple(
        "ide",
        lambda r, a: None,
        _url_geocodificar,
        "IDE.uy devuelve la dirección vigente al consultar y no declara a qué fecha corresponde",
    ),
    "buscar_indicador_social": _simple(
        "observatorio_indice",
        lambda r, a: None,
        motivo_periodo="es una búsqueda en un índice, no una serie con período",
    ),
    "indicador_social": _indicador,
    "buscar_datasets_catalogo": _simple(
        "catalogo", lambda r, a: None, motivo_periodo="es una búsqueda en el catálogo vigente, no una serie con período"
    ),
    "buscar_recursos": _simple(
        "catalogo",
        lambda r, a: None,
        lambda r, a: (
            "https://catalogodatos.gub.uy/api/3/action/resource_search?q="
            f"{urllib.parse.quote_plus(str(a.get('consulta') or ''))}"
        ),
        "es una búsqueda de archivos en el catálogo vigente, no una serie con período",
    ),
    "vista_previa": _simple(
        "catalogo",
        lambda r, a: None,
        lambda r, a: _url_dataset(a.get("dataset")),
        "es una vista previa del datastore, no una serie con período",
    ),
    "recursos_catalogo": _simple(
        "catalogo",
        lambda r, a: None,
        lambda r, a: _url_dataset(a.get("dataset")),
        "lista los archivos de un dataset: cada uno trae su propia fecha, no hay un período único",
    ),
    "filas_catalogo": _simple(
        "catalogo",
        lambda r, a: None,
        lambda r, a: f"https://catalogodatos.gub.uy/api/3/action/datastore_search?resource_id={a.get('recurso')}",
        "consulta las filas vigentes del datastore, no una serie con período",
    ),
    "diagnostico": _simple(
        "cache_local", lambda r, a: None, motivo_periodo="es el estado de la caché, no un dato con período"
    ),
    "estado_fuentes": _simple(
        "cache_local", lambda r, a: None, motivo_periodo="es el estado de la caché, no un dato con período"
    ),
    "catalogo": _catalogo_citas,
    "serie": _serie_generica,
}

# --- clasificar las copias del disco por la fuente de la que vienen ----------------------------------


def _clasificar(archivo: str) -> Optional[str]:
    """La fuente de una copia del disco, por su camino relativo a la caché. `None` si no se reconoce."""
    nombre = archivo.replace("\\", "/")
    primera, _, resto = nombre.partition("/")
    simples = {
        "ancap.csv": "ancap",
        "ancap_ventas.csv": "ancap_ventas",
        "indec_ipc.json": "indec",
        "ibge_ipca.json": "ibge",
        "salto_grande.xml": "ctm",
    }
    if nombre in simples:
        return simples[nombre]
    if primera == "ine":
        for prefijo, clave in (("ech", "ine_ech"), ("icc", "ine_icc"), ("ims", "ine_ims")):
            if resto.startswith(prefijo):
                return clave
        return "ine_ipc"
    carpetas = {
        "bcu": "bcu",
        "salto_grande": "ctm",
        "inia": "inia",
        "inia_grilla": "inia_grilla",
        "inumet": "inumet",
        "ina": "ina",
        "inac": "inac_hacienda",
        "inale": "inale_leche",
        "inale_poder_compra": "inale_poder_compra",
        "inale_industria": "inale_industria",
        "ose": "ose",
        "comisiones": "parlamento_comisiones",
        "llamados": "arce_llamados",
        "adjudicaciones": "arce_adjudicaciones",
        "fdi": "opp_fdi",
        "sanciones": "sanciones",
        "elecciones": "elecciones",
        "compras": "compras",
        "parlamento": "parlamento",
        "montevideo": "im_espacios_culturales",
        "dgi_tasas": "dgi_tasas",
        "dgi": "dgi_vencimientos",
        "impo": "impo_valores",
        "impo_normas": "impo_normas",
        "inumet_avisos": "inumet_avisos",
        "diea": "diea_tierra",
        "diea_anuario": "diea_existencias",
        "camara": "camara_raciones",
        "dinagua": "dinagua",
        "bps": "bps_valores",
        "bps_observatorio": "bps_observatorio",
    }
    if resto and primera in carpetas:
        return carpetas[primera]
    if primera == "limites" and resto:
        return "limites_localidades" if resto.startswith("localidades") else "limites_departamentos"
    if primera == "capas" and resto:
        return _fuente_de_capa(resto.partition(".")[0])
    if primera == "censo" and resto:
        return "censo"
    if primera == "observatorio" and resto:
        return "observatorio_indice" if resto == "indice.json" else "observatorio"
    if primera == "ursea" and resto:
        return "ancap_ex_planta" if "ex-planta" in resto or "ex_planta" in resto else "ursea"
    return None


# --- el bloque ------------------------------------------------------------------------------------------


def es_artefacto_interno(archivo: str) -> bool:
    """True si el archivo de caché es un metadato interno (p. ej. `ina/meta_79.json`) y no una fuente."""
    nombre = archivo.replace("\\", "/")
    if nombre.startswith("_") or "/_" in nombre:
        return True
    return nombre.startswith("ina/meta_")


_FALTANTES_CORTOS = {
    "url": "sin_url",
    "periodo": "sin_periodo",
    "publicado": "sin_publicado",
    "descargado": "sin_descargado",
    "licencia": "sin_licencia",
}
_LICENCIA_RESTRINGIDA = "licencia_restringida"


def _codigo_corto(campo: str, motivo: str) -> str:
    """El motivo como código. `licencia_restringida` ya lo es y no vuelve a `sin_licencia`."""
    return motivo if motivo == _LICENCIA_RESTRINGIDA else _FALTANTES_CORTOS.get(campo, motivo)


def _bloque(
    cita: Cita,
    copia: Optional[cache.CopiaUsada],
    resultado: dict[str, Any],
    unica: bool,
    detalle: str = "completo",
) -> dict[str, Any]:
    info = FUENTES[cita.clave]
    faltantes: dict[str, str] = {}

    url = (copia or {}).get("url") or cita.url
    if not url:
        url = None
        faltantes["url"] = cita.motivo_url or info.motivo_url
    periodo = cita.periodo
    if not periodo:
        periodo = None
        faltantes["periodo"] = cita.motivo_periodo
    publicado = cita.publicado
    if not publicado:
        publicado = None
        faltantes["publicado"] = info.motivo_publicado

    # Un sello general no identifica una copia entre varias ni una consulta en vivo.
    bajado = _iso(copia.get("bajado") if copia is not None else cita.bajado)
    if copia is None and cita.bajado is None and unica and not (info.en_vivo or info.local):
        bajado = _iso(resultado.get("bajado"))
    descargado = bajado
    if copia is None and descargado is None and info.en_vivo:
        descargado = cache.ahora().isoformat(timespec="minutes")
    if descargado is None:
        faltantes["descargado"] = (
            "no se descargó nada para esta respuesta: es un cálculo local o el estado de este servidor"
            if info.local
            else "la respuesta no trae la fecha de descarga de esta fuente"
        )
    if detalle == "completo" and bajado is None:
        faltantes["bajado"] = "no hay sello de descarga válido de una copia de esta fuente"
    licencia = LICENCIAS_VERIFICADAS[info.licencia] if info.licencia else None
    if licencia is None:
        faltantes["licencia"] = info.motivo_licencia

    if detalle == "minimo":
        if info.restringida:
            faltantes["licencia"] = _LICENCIA_RESTRINGIDA
        faltantes = {clave: _codigo_corto(clave, motivo) for clave, motivo in faltantes.items()}
    bloque: dict[str, Any] = {
        "fuente": info.fuente,
        "url": url,
        "periodo": periodo,
        "publicado": publicado,
        "descargado": descargado,
        "licencia": licencia,
        "faltantes": faltantes,
    }
    if copia is not None:
        bloque.update({k: v for k, v in copia.items() if k not in ("url", "bajado")})
    if detalle == "completo" or copia is not None:
        bloque["bajado"] = bajado
    return bloque


def _manifiesto(bloques: list[dict[str, Any]], detalle: str) -> dict[str, Any]:
    """Un solo bloque para varias copias de la misma fuente, con sus archivos adentro.

    La forma repetida (un bloque por archivo) dominaba el payload de `clima` (56 archivos) y de
    `nivel_rio_comparado` (una docena de meses). Acá la fuente, la licencia y el período van una
    vez; cada archivo conserva su sha256, tamaño y fecha de bajada. Con `detalle="minimo"` los
    archivos se listan solo por nombre y los motivos de `faltantes` pasan a códigos, para poder
    leer la respuesta sin decenas de KB de metadatos.
    """
    primero = bloques[0]
    descargado = max((b.get("descargado") or "" for b in bloques), default="") or None
    faltantes = dict(primero.get("faltantes") or {})
    urls = {b.get("url") for b in bloques}
    url = primero.get("url") if len(urls) == 1 else None
    if len(urls) > 1:
        faltantes["url"] = "los archivos de esta fuente se bajaron de URLs distintas"
    bloque: dict[str, Any] = {
        "fuente": primero["fuente"],
        "url": url,
        "periodo": primero.get("periodo"),
        "publicado": primero.get("publicado"),
        "descargado": descargado,
        "licencia": primero.get("licencia"),
        "faltantes": faltantes,
    }
    if detalle == "minimo":
        nombres = [str(b.get("archivo") or "").rsplit("/", 1)[-1] for b in bloques]
        if len(nombres) > 10:
            # Un manifiesto de 56 nombres igual ocupa ~1,5 KB: cuando son muchos y se diferencian solo
            # por un número (un archivo por año), se declara el patrón, el primero y el último.
            prefijo = os.path.commonprefix(nombres)
            inversos = [n[::-1] for n in nombres]
            sufijo = os.path.commonprefix(inversos)[::-1]
            medios = [n[len(prefijo) : len(n) - len(sufijo) or None] for n in nombres]
            bloque["archivos"] = {
                "cantidad": len(nombres),
                "prefijo": prefijo,
                "sufijo": sufijo,
                "primero": medios[0],
                "ultimo": medios[-1],
            }
        else:
            bloque["archivos"] = nombres
        bloque["faltantes"] = {k: _codigo_corto(k, v) for k, v in faltantes.items() if v}
        # Modo compacto: sin claves en null ni motivos largos. La cita se arma con la fuente y el sha
        # del manifiesto completo; acá lo que se busca es el nombre del archivo y su procedencia.
        bloque = {k: v for k, v in bloque.items() if v is not None}
        if not bloque.get("faltantes"):
            bloque.pop("faltantes", None)
    else:
        bloque["bajado"] = None
        faltantes["bajado"] = "cada archivo tiene su propio sello de descarga en archivos"
        bloque["archivos"] = [
            {
                "archivo": b.get("archivo"),
                "sha256": b.get("sha256"),
                "bytes": b.get("bytes"),
                "bajado": b.get("bajado"),
            }
            for b in bloques
        ]
    return bloque


def _bloque_sin_reconocer(copia: cache.CopiaUsada) -> dict[str, Any]:
    """Una copia que ningún bloque conocido explica: se conserva y se declara, sin atribuirla a una fuente."""
    motivo = "la caché guardó este archivo y el contrato de procedencia no sabe de qué fuente es"
    return {
        "fuente": FUENTE_NO_RECONOCIDA,
        "url": copia.get("url") or None,
        "periodo": None,
        "publicado": None,
        "descargado": copia["bajado"],
        "licencia": None,
        "faltantes": {
            **({} if copia.get("url") else {"url": motivo}),
            "periodo": motivo,
            "publicado": motivo,
            "licencia": motivo,
        },
        **{k: v for k, v in copia.items() if k != "url"},
    }


def completar(
    herramienta: str,
    resultado: dict[str, Any],
    argumentos: dict[str, Any],
    copias: list[cache.CopiaUsada],
    detalle: str = "completo",
) -> list[dict[str, Any]]:
    """Los bloques de `procedencia` de una respuesta: uno por fuente (o copia suelta).

    Varias copias de la misma fuente se agrupan en un manifiesto con `archivos`, para no repetir
    fuente, licencia y período una vez por archivo. Con `detalle="minimo"` el manifiesto lista solo
    nombres y los motivos de `faltantes` son códigos. Rechaza (`KeyError`) una herramienta sin
    especificación: el contrato no tiene excepciones tácitas. Nunca lanza por un dato que falte:
    lo declara en `faltantes`.
    """
    if detalle not in ("completo", "minimo"):
        raise ValueError(f"detalle {detalle!r}: se espera completo o minimo")
    citas = ESPECIFICACIONES[herramienta](resultado, argumentos)
    conocidas = {c.clave for c in citas}
    por_fuente: dict[str, list[cache.CopiaUsada]] = {}
    sin_reconocer: list[cache.CopiaUsada] = []
    for copia in copias:
        if es_artefacto_interno(copia["archivo"]):
            continue
        clave = _clasificar(copia["archivo"])
        if clave is None:
            sin_reconocer.append(copia)
            continue
        por_fuente.setdefault(clave, []).append(copia)
        if clave not in conocidas:  # una fuente auxiliar que la especificación no nombró
            citas.append(Cita(clave, motivo_periodo="la herramienta no declara el período de esta fuente auxiliar"))
            conocidas.add(clave)
    unica = len(citas) == 1
    bloques: list[dict[str, Any]] = []
    for cita in citas:
        propias = por_fuente.get(cita.clave) or [None]
        if len(propias) == 1:
            bloques.append(_bloque(cita, propias[0], resultado, unica, detalle))
        else:
            bloques.append(
                _manifiesto(
                    [_bloque(cita, copia, resultado, unica, detalle) for copia in propias],
                    detalle,
                )
            )
    bloques.extend(_bloque_sin_reconocer(c) for c in sin_reconocer)
    return bloques
