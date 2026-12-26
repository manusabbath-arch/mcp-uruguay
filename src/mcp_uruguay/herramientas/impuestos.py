"""Impuestos y valores de referencia: el calendario de la DGI y el salario mínimo, la BPC y la UR del BPS."""

from __future__ import annotations

from datetime import date
from typing import Literal, Optional

# En Python < 3.12, pydantic no arma el esquema de un `typing.TypedDict`: el SDK se queda sin
# esquema de salida y la respuesta sin `structuredContent`. Medido en el CI de 3.10 y 3.11.
from typing_extensions import NotRequired, TypedDict
from uydatos import bps_valores, dgi_tasas, dgi_vencimientos, diea_tierra

from mcp_uruguay import cache
from mcp_uruguay.herramientas.comun import _mes, _orden, _sin_tildes

FUENTE_DGI = "DGI, calendario general de vencimientos, gub.uy/direccion-general-impositiva"
FUENTE_DIEA = "MGAP-DIEA, serie Precio de la tierra (DGR), catalogodatos.gub.uy"
FUENTE_BPS = "BPS, valores históricos, bps.gub.uy/5479/valores-historicos.html"

#: La DGI prorroga fechas por resolución a lo largo del año: unas horas bastan para verlas el día que salen.
TTL_DGI = 6 * 60 * 60

#: Cambian una o dos veces por año (la UR, cada mes): unas horas bastan para ver un decreto nuevo.
TTL_BPS = 6 * 60 * 60
#: indicador -> id en la página del BPS
INDICADORES_BPS = {"salario_minimo": 21, "bpc": 20, "bfc": 29, "ur": 9}
IndicadorBps = Literal["salario_minimo", "bpc", "bfc", "ur"]

#: DIEA publica una vez por semestre o por año: un día alcanza.
TTL_DIEA = cache.DIA
MAX_ANIOS_TIERRA = 30
TipoTierra = Literal["arrendamientos", "compraventas"]
_URL_TIERRA = {"arrendamientos": diea_tierra.URL_ARRENDAMIENTOS, "compraventas": diea_tierra.URL_COMPRAVENTAS}

#: grupo -> ordinal del calendario general en que están sus fechas mensuales
GRUPOS = {"entes": 1, "cede": 2, "no_cede": 3}
Grupo = Literal["entes", "cede", "no_cede"]


class Vencimiento(TypedDict):
    grupo: str
    mes: str
    fecha: str
    texto: str
    resolucion: Optional[str]
    dias_para_vencer: int
    vencido: bool


class CeldaDgi(TypedDict):
    columna: Optional[str]
    texto: str
    fecha: Optional[str]
    resolucion: Optional[str]


class FilaDgi(TypedDict):
    etiqueta: Optional[str]
    celdas: list[CeldaDgi]


class TablaDgi(TypedDict):
    caption: str
    filas: list[FilaDgi]


class OrdinalDgi(TypedDict):
    ordinal: int
    titulo: str
    tablas: list[TablaDgi]
    notas: list[str]


class VencimientosDgi(cache.Procedencia, TypedDict):
    """La respuesta de `vencimientos_dgi()`: un vencimiento (`grupo` y `mes`) o un ordinal entero (`ordinal`)."""

    anio: int
    hoy: str
    vencimiento: Optional[Vencimiento]
    seccion: Optional[OrdinalDgi]
    ordinales: list[str]
    nota: str
    fuente: str
    bajado: str
    copia_vencida: NotRequired[bool]
    aviso: NotRequired[str]


_NOTA = (
    "El calendario es el general de la DGI: el mes es el del vencimiento y la página no dice a qué períodos "
    "corresponde cada columna (lo fija la norma de cada impuesto). Una fecha con `resolucion` está prorrogada por esa "
    "resolución y la página no dice cuál era la original. Vale desde `bajado`: la DGI prorroga por resolución durante "
    "el año. Los rangos y cuotas salen como texto, sin fecha. Esto no reemplaza la consulta a la DGI."
)


def _seccion(datos: dict, ordinal: int) -> dict:
    s = next((s for s in datos["secciones"] if s["ordinal"] == ordinal), None)
    if s is None:
        todos = ", ".join(f"{x['ordinal']}. {x['titulo'][:40]}" for x in datos["secciones"])
        raise ValueError(f"ordinal {ordinal}: el calendario trae estos: {todos}")
    return s


def _recortada(s: dict) -> OrdinalDgi:
    return {
        "ordinal": s["ordinal"],
        "titulo": s["titulo"],
        "tablas": [
            {
                "caption": t["caption"],
                "filas": [
                    {
                        "etiqueta": f["etiqueta"],
                        "celdas": [{k: c[k] for k in ("columna", "texto", "fecha", "resolucion")} for c in f["celdas"]],
                    }
                    for f in t["filas"]
                ],
            }
            for t in s["tablas"]
        ],
        "notas": s["notas"],
    }


def vencimientos_dgi(
    mes: str = "", grupo: Grupo = "no_cede", ordinal: int = 0, hoy: Optional[date] = None
) -> VencimientosDgi:
    hoy_ = hoy or cache.hoy()
    if grupo not in GRUPOS:
        raise ValueError(f"grupo {grupo!r}: se espera cede, no_cede o entes")
    if ordinal < 0:
        raise ValueError(f"ordinal {ordinal}: se espera un número del calendario (1 en adelante)")
    if ordinal and mes:
        raise ValueError("ordinal trae el ordinal entero: no se combina con `mes`")
    datos, ruta = cache.archivo(
        cache.directorio() / "dgi" / "vencimientos.html",
        dgi_vencimientos.descargar,
        dgi_vencimientos.leer,
        TTL_DGI,
        url=dgi_vencimientos.URL,
    )
    base = {
        "anio": datos["anio"],
        "hoy": hoy_.isoformat(),
        "ordinales": [f"{s['ordinal']}. {s['titulo']}" for s in datos["secciones"]],
        "nota": _NOTA,
        "fuente": FUENTE_DGI,
        "bajado": cache.sello(ruta),
    }
    if ordinal:
        return {**base, "vencimiento": None, "seccion": _recortada(_seccion(datos, ordinal))}  # type: ignore[typeddict-item]
    m = _mes(mes, "mes") if mes else date(hoy_.year, hoy_.month, 1)
    if m.year != datos["anio"]:
        raise ValueError(f"mes {m:%Y-%m}: el calendario publicado es el de {datos['anio']}")
    fila = _seccion(datos, GRUPOS[grupo])["tablas"][0]["filas"][0]
    celda = next(c for c in fila["celdas"] if c["mes"] == m.month)
    fecha = date.fromisoformat(celda["fecha"])
    return {
        **base,  # type: ignore[typeddict-item]
        "vencimiento": {
            "grupo": grupo,
            "mes": f"{m:%Y-%m}",
            "fecha": celda["fecha"],
            "texto": celda["texto"],
            "resolucion": celda["resolucion"],
            "dias_para_vencer": (fecha - hoy_).days,
            "vencido": fecha < hoy_,
        },
        "seccion": None,
    }


# --- tasas de interés de la DGI ------------------------------------------------------------------------


FUENTE_DGI_TASAS = "DGI, tasas de interés mensuales (recargo por mora, facilidades y reducida), página oficial"

#: Las tasas se fijan por resolución y la tabla publica el año completo: un día alcanza para ver un cambio.
TTL_DGI_TASAS = cache.DIA

TASAS = ("mora", "facilidades", "reducida")
TasaDgi = Literal["mora", "facilidades", "reducida"]

_NOTA_TASAS = (
    "Tasas de interés de la DGI del año en curso, tal como las publica su tabla: son PORCENTAJE mensual "
    "(0,80 es 0,80 %, no una fracción) y la de reducida es capitalizable cuatrimestralmente. El año entero "
    "va publicado por adelantado: un mes futuro no es un dato faltante. La historia (1987-2025 para mora) "
    "está en los .ods de la DGI y no se sirve acá."
)


class PuntoTasa(TypedDict):
    periodo: str
    tasa: float


class TasasDgi(cache.Procedencia, TypedDict):
    """La respuesta de `tasas_dgi()`."""

    serie: str
    unidad: str
    desde: str
    hasta: str
    puntos: list[PuntoTasa]
    nota: str
    fuente: str
    bajado: str
    copia_vencida: NotRequired[bool]
    aviso: NotRequired[str]


def tasas_dgi(serie: TasaDgi = "mora", desde: str = "", hasta: str = "") -> TasasDgi:
    if serie not in TASAS:
        raise ValueError(f"serie {serie!r}: se espera mora, facilidades o reducida")
    datos, ruta = cache.archivo(
        cache.directorio() / "dgi_tasas" / f"{serie}.html",
        lambda destino: dgi_tasas.descargar(destino, serie),
        lambda destino: dgi_tasas.leer(destino, serie),
        TTL_DGI_TASAS,
        url=dgi_tasas.SERIES[serie],
    )
    ini = _mes(desde, "desde") if desde else None
    fin = _mes(hasta, "hasta") if hasta else None
    if ini and fin:
        _orden(ini, fin)
    puntos = [
        p
        for p in datos
        if (ini is None or p["periodo"] >= f"{ini:%Y-%m}") and (fin is None or p["periodo"] <= f"{fin:%Y-%m}")
    ]
    if not puntos:
        raise ValueError(
            f"serie {serie!r}: no hay meses entre {desde} y {hasta}; la tabla trae "
            f"{datos[0]['periodo']} a {datos[-1]['periodo']}"
        )
    return {
        "serie": serie,
        "unidad": "% mensual capitalizable cuatrimestralmente" if serie == "reducida" else "% mensual",
        "desde": puntos[0]["periodo"],
        "hasta": puntos[-1]["periodo"],
        "puntos": puntos,
        "nota": _NOTA_TASAS,
        "fuente": FUENTE_DGI_TASAS,
        "bajado": cache.sello(ruta),
    }


# --- valores del BPS -----------------------------------------------------------------------------------


class VigenciaBps(TypedDict):
    vigencia: str
    valor: float
    moneda: str


class ValorBps(cache.Procedencia, TypedDict):
    """La respuesta de `valor_bps()`."""

    indicador: str
    nombre: str
    mes: str
    vigente: VigenciaBps
    serie: list[VigenciaBps]
    nota: str
    fuente: str
    bajado: str
    copia_vencida: NotRequired[bool]
    aviso: NotRequired[str]


def valor_bps(
    indicador: IndicadorBps = "salario_minimo", mes: str = "", desde: str = "", hoy: Optional[date] = None
) -> ValorBps:
    if indicador not in INDICADORES_BPS:
        raise ValueError(f"indicador {indicador!r}: se espera salario_minimo, bpc, bfc o ur")
    hoy_ = hoy or cache.hoy()
    m = _mes(mes, "mes") if mes else date(hoy_.year, hoy_.month, 1)
    if m > date(hoy_.year, hoy_.month, 1):
        raise ValueError(
            f"mes {m:%Y-%m}: es posterior al mes actual ({hoy_:%Y-%m}); el valor de un mes futuro no se estima"
        )
    d = _mes(desde, "desde") if desde else None
    if d is not None and d > m:
        raise ValueError(f"desde {d:%Y-%m} es posterior a mes {m:%Y-%m}")
    ident = INDICADORES_BPS[indicador]
    datos, ruta = cache.archivo(
        cache.directorio() / "bps" / f"valores_{ident}.html",
        lambda destino: bps_valores.descargar(ident, destino),
        lambda destino: bps_valores.leer(destino, ident),
        TTL_BPS,
        url=bps_valores.URL,
    )
    filas = datos["filas"]
    clave = f"{m:%Y-%m}"
    hasta_el_mes = [f for f in filas if f["vigencia"] <= clave]
    if not hasta_el_mes:
        raise ValueError(f"mes {clave}: el BPS publica {indicador} desde {filas[0]['vigencia']}")
    vigente = hasta_el_mes[-1]
    if d is None:
        serie = [vigente]
    else:
        clave_d = f"{d:%Y-%m}"
        en_vigor_al_inicio = [f for f in hasta_el_mes if f["vigencia"] <= clave_d]
        if not en_vigor_al_inicio:
            raise ValueError(f"desde {clave_d}: el BPS publica {indicador} desde {filas[0]['vigencia']}")
        serie = [f for f in hasta_el_mes if f["vigencia"] >= en_vigor_al_inicio[-1]["vigencia"]]
    monedas = {f["moneda"] for f in serie}
    return {
        "indicador": indicador,
        "nombre": datos["nombre"],
        "mes": clave,
        "vigente": vigente,
        "serie": serie,
        "nota": (
            "`vigente` es la última vigencia que el BPS publica hasta ese mes: el valor rige desde ese mes hasta la "
            "vigencia siguiente (lo decide quien consulta). "
            + (
                "La serie mezcla `N$` (nuevos pesos, antes de 1993) y `$`: la fuente no declara la equivalencia "
                "y no se convierte. "
                if len(monedas) > 1
                else ""
            )
            + "La UR del BPS y la de IMPO difieren en 8 meses desde 1993 y la fuente no dice cuál vale."
        ),
        "fuente": FUENTE_BPS,
        "bajado": cache.sello(ruta),
    }


# --- precio de la tierra (DIEA) ------------------------------------------------------------------------


class AnioTierra(TypedDict):
    anio: int
    contratos: int
    hectareas: float
    monto_usd: float
    precio_usd_ha: Optional[float]
    con_semestre: bool
    sin_semestre: bool


class PrecioTierra(cache.Procedencia, TypedDict):
    """La respuesta de `precio_tierra()`."""

    tipo: str
    departamento: Optional[str]
    anios: list[AnioTierra]
    unidad_del_precio: str
    nota: str
    fuente: str
    bajado: str
    copia_vencida: NotRequired[bool]
    aviso: NotRequired[str]


def _departamento(texto: str) -> Optional[int]:
    if not texto.strip():
        return None
    pedido = _sin_tildes(texto.strip())
    for codigo, nombre in diea_tierra.DEPARTAMENTOS.items():
        if _sin_tildes(nombre) == pedido:
            return codigo
    raise ValueError(f"departamento {texto!r}: los de la fuente son {', '.join(diea_tierra.DEPARTAMENTOS.values())}")


def precio_tierra(
    tipo: TipoTierra = "arrendamientos", departamento: str = "", desde: int = 0, hasta: int = 0
) -> PrecioTierra:
    if tipo not in ("arrendamientos", "compraventas"):
        raise ValueError(f"tipo {tipo!r}: se espera arrendamientos o compraventas")
    codigo = _departamento(departamento)
    if desde and hasta and desde > hasta:
        raise ValueError(f"desde {desde} es posterior a hasta {hasta}")
    filas, ruta = cache.archivo(
        cache.directorio() / "diea" / f"{tipo}.xlsx",
        lambda destino: diea_tierra.descargar(tipo, destino),
        lambda destino: diea_tierra.leer(destino, tipo),
        TTL_DIEA,
        url=_URL_TIERRA[tipo],
    )
    if codigo is not None and not any(f["depto"] == codigo for f in filas):
        raise ValueError(
            f"{diea_tierra.DEPARTAMENTOS[codigo]}: la fuente no publica {tipo} de ese departamento"
            + (" (Montevideo no tiene arrendamientos)" if codigo == 10 else "")
        )
    anios = diea_tierra.por_anio(filas, codigo)
    ultimo = anios[-1]["anio"]
    fin = hasta or ultimo
    # Los diez años por defecto terminan en `fin`: contados desde el último dato, un `hasta` viejo
    # dejaba el rango invertido y el rechazo culpaba a la fuente de no tener años que sí tiene.
    ini = desde or fin - 9
    elegidos = [a for a in anios if ini <= a["anio"] <= fin]
    if not elegidos:
        raise ValueError(f"entre {ini} y {fin} la fuente no tiene años: va de {anios[0]['anio']} a {ultimo}")
    if len(elegidos) > MAX_ANIOS_TIERRA:
        raise ValueError(f"{len(elegidos)} años: hasta {MAX_ANIOS_TIERRA} por consulta")
    por_filas = {a["anio"]: a for a in elegidos}
    salida: list[AnioTierra] = []
    for a in elegidos:
        semestres = por_filas[a["anio"]]["semestres"]
        salida.append(
            {
                "anio": a["anio"],
                "contratos": a["contratos"],
                "hectareas": a["hectareas"],
                "monto_usd": a["monto_usd"],
                "precio_usd_ha": a["precio_usd_ha"],
                "con_semestre": any(s is not None for s in semestres),
                "sin_semestre": None in semestres,
            }
        )
    return {
        "tipo": tipo,
        "departamento": diea_tierra.DEPARTAMENTOS[codigo] if codigo else None,
        "anios": salida,
        "unidad_del_precio": "USD corrientes por hectárea y por año"
        if tipo == "arrendamientos"
        else "USD corrientes por hectárea",
        "nota": (
            "Solo operaciones de 10 o más hectáreas inscriptas en la DGR; el precio es el monto total sobre la "
            "superficie total del año, no el promedio de los precios de cada contrato. `sin_semestre` marca los "
            "contratos que la fuente no ubica en un semestre (se suman al año). Un año o un departamento que falta "
            "no es un cero. Los montos son dólares corrientes, no constantes."
        ),
        "fuente": FUENTE_DIEA,
        "bajado": cache.sello(ruta),
    }
