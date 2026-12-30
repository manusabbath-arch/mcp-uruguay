"""Clima y río: INIA, INUMET, Salto Grande y el sistema de alerta del INA."""

from __future__ import annotations

import calendar
import json
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Literal, Optional

# En Python < 3.12, pydantic no arma el esquema de un `typing.TypedDict`: el SDK se queda sin
# esquema de salida y la respuesta sin `structuredContent`. Medido en el CI de 3.10 y 3.11.
from typing_extensions import NotRequired, TypedDict
from uydatos import calidad, ina, inia, inumet, red, salto_grande

from mcp_uruguay import cache
from mcp_uruguay.herramientas.comun import (
    _cantidad,
    _coordenadas,
    _fecha,
    _fecha_relativa,
    _mes,
    _orden,
    _sin_tildes,
)

FUENTE_INIA = "INIA, Unidad GRAS, estación Salto Grande (dataset inia-precipitacion-temps-extremas-sg)"


FUENTE_INUMET = "INUMET, observaciones meteorologicas de siete estaciones, catalogodatos.gub.uy"


FUENTE_CTM = "Comisión Técnica Mixta de Salto Grande, web service www.saltogrande.org/ws.php"


class Marcada(TypedDict):
    """Una lectura (o un día) que no salió `ok`, con su marca. Lleva `instancia` o `fecha`, según la fuente."""

    instancia: NotRequired[str]
    fecha: NotRequired[str]
    valor: Optional[float]
    marca: str


class CalidadSerie(TypedDict):
    """Qué pruebas de calidad se hicieron sobre una serie y qué marcaron. Marca, no descarta."""

    pruebas: list[str]
    lecturas: int
    marcas: dict[str, int]
    marcadas: list[Marcada]
    marcadas_omitidas: NotRequired[int]


class DiaClima(TypedDict):
    """Un dia del clima de Salto Grande. Las claves `anomalia_*` en None = sin dato, nunca cero."""

    fecha: str
    tmax: Optional[float]
    tmin: Optional[float]
    lluvia_mm: Optional[float]
    anomalia_tmax: Optional[float]
    anomalia_tmin: Optional[float]


class TendenciaTemperatura(TypedDict):
    """La tendencia de una temperatura (tmax o tmin), en grados Celsius por decada."""

    por_decada: float
    error_estandar: float
    anios: int


class PeriodoClima(TypedDict):
    """Un mes o un año de la serie de INIA, armado con sus días.

    `lluvia_mm` es null si al período le falta un día o algún día no tiene lluvia: sumar lo que hay da un
    piso, no el total, y el total no se inventa. La temperatura se promedia, que no se infla con los días
    que faltan, pero `dias_con_dato` dice sobre cuántos se promedió.
    """

    periodo: str
    lluvia_mm: Optional[float]
    tmax_media: Optional[float]
    tmin_media: Optional[float]
    dias_con_dato: int
    dias_del_periodo: int


class Clima(cache.Procedencia, TypedDict, total=False):
    """La respuesta de `clima()`, en sus dos caminos.

    Con `desde`/`hasta` trae `dias` (una fila por dia) y `ultimo_dato`; sin fechas, `dias` es el
    conteo de dias y trae `periodo` y `tendencia_c_por_decada`. `nota`, `fuente` y `bajado` van
    siempre.
    """

    estacion: str
    dias: list[DiaClima] | int
    agregacion: str
    periodos: list[PeriodoClima]
    ultimo_dato: str
    periodo: str
    tendencia_c_por_decada: dict[str, TendenciaTemperatura]
    calidad: dict[str, CalidadSerie]
    nota: str
    fuente: str
    bajado: str
    copia_vencida: NotRequired[bool]
    aviso: NotRequired[str]


class EstacionInumet(TypedDict):
    """La cobertura de una estacion de INUMET para una variable. Un dia es completo si trae todas las
    observaciones que esa variable publica por dia."""

    estacion: str
    primera: str
    ultima: str
    filas: int
    dias: int
    dias_completos: int
    nulos: dict[str, int]
    extremos: dict[str, dict[str, Optional[float]]]


class DiaInumet(TypedDict):
    """Un dia local de una estacion. `valor` en None = el dia no esta completo (o tiene un nulo): una
    agregacion sobre horas sueltas es un piso, no el total del dia."""

    fecha: str
    valor: Optional[float]
    observaciones: int
    nulos: int


class SerieInumet(TypedDict):
    """La serie diaria de una columna de la variable pedida."""

    columna: str
    agregacion: str
    dias: list[DiaInumet]
    calidad: NotRequired[CalidadSerie]


class ObservacionesInumet(cache.Procedencia, TypedDict, total=False):
    """La respuesta de `observaciones_inumet()`, en sus dos caminos.

    Sin `estacion`: `estaciones` trae la cobertura de cada una. Con `estacion`, `desde`, `hasta` y
    `agregacion`: `series` trae un dia por fila. `nota`, `fuente` y `bajado` van siempre.
    """

    variable: str
    estaciones: list[EstacionInumet]
    estacion: str
    series: list[SerieInumet]
    lineas_sin_dato: int
    nota: str
    fuente: str
    bajado: str
    copia_vencida: NotRequired[bool]
    aviso: NotRequired[str]


class EstacionCercana(TypedDict):
    """Una estacion de la red de Salto Grande y su distancia en linea recta al punto pedido."""

    id: str
    nombre: str
    distancia_km: float
    variables: list[str]
    ultimo_dato: Optional[str]


class EstacionesCercanas(cache.Procedencia, TypedDict):
    """La respuesta de `estaciones_cercanas()`."""

    estaciones: list[EstacionCercana]
    lugar: NotRequired[dict]
    unidades: NotRequired[dict[str, str]]
    nota: str
    fuente: str
    bajado: str
    copia_vencida: NotRequired[bool]
    aviso: NotRequired[str]


MAX_DIAS = 400


_serie_inia: dict[tuple[tuple[Path, int, int], ...], list[dict]] = {}


def _clima() -> tuple[list[dict], str]:
    carpeta = cache.directorio() / "inia"
    carpeta.mkdir(parents=True, exist_ok=True)
    archivos = sorted(carpeta.glob("ppt_tmax_tmin_sg_[0-9][0-9][0-9][0-9].csv"))
    if not archivos or cache.vencido(max(archivos, key=lambda p: p.stat().st_mtime), 7 * cache.DIA):
        try:
            inia.descargar(carpeta)
        except Exception:
            if not archivos:
                raise
            # Se sirve la copia anterior porque el refresco falló: tiene que decirlo, no callarse.
            cache._servida_vencida(max(archivos, key=lambda p: p.stat().st_mtime))
        archivos = sorted(carpeta.glob("ppt_tmax_tmin_sg_[0-9][0-9][0-9][0-9].csv"))
    estados = [(ruta, ruta.stat()) for ruta in archivos]
    clave = tuple((ruta, estado.st_mtime_ns, estado.st_size) for ruta, estado in estados)
    if clave not in _serie_inia:
        _serie_inia.clear()
        _serie_inia[clave] = inia.leer_serie(carpeta)
    for ruta in archivos:
        cache.anotar_lectura(ruta)
    mas_reciente, _ = max(estados, key=lambda par: par[1].st_mtime_ns)
    return _serie_inia[clave], cache.sello(mas_reciente)


def clima_salto(desde: str, hasta: str) -> dict:
    ini, fin = _fecha(desde, "desde"), _fecha(hasta, "hasta")
    _orden(ini, fin)
    if (fin - ini).days >= MAX_DIAS:
        raise ValueError(f"rango demasiado largo: hasta {MAX_DIAS} días por consulta")
    serie, bajado = _clima()
    filas = [f for f in inia.clima_diario(serie) if ini <= f["fecha"] <= fin]
    r = lambda v: None if v is None else round(v, 1)  # noqa: E731
    rotulos = [{"fecha": f["fecha"].isoformat()} for f in filas]
    columnas = {"tmax": "temperaturaMaxima", "tmin": "temperaturaMinima", "lluvia_mm": "pluviometro"}
    calidad_ = {
        nombre: _calidad_serie([f[col] for f in filas], rotulos, *CALIDAD_CLIMA[nombre])
        for nombre, col in columnas.items()
    }
    return {
        "estacion": "INIA Salto Grande (-31,27 / -57,89)",
        "dias": [
            {
                "fecha": f["fecha"].isoformat(),
                "tmax": f["temperaturaMaxima"],
                "tmin": f["temperaturaMinima"],
                "lluvia_mm": f["pluviometro"],
                "anomalia_tmax": r(f["anom_tmax"]),
                "anomalia_tmin": r(f["anom_tmin"]),
            }
            for f in filas
        ],
        "ultimo_dato": serie[-1]["fecha"].isoformat(),
        "calidad": calidad_,
        "nota": (
            "El día de INIA va de 9:00 a 9:00. Anomalía = observado menos la normal 1971-2025 de ese día "
            "del año (ventana de ±7 días). null = sin dato, no cero. La fuente se actualiza cada quincena. "
            "`calidad` marca, sin descartar, los días fuera de rango o sin dato y, en las temperaturas, "
            "las rachas de 6 días iguales; la lluvia no lleva `plano` porque los días secos seguidos son normales."
        ),
        "fuente": FUENTE_INIA,
        "bajado": bajado,
    }


def clima_tendencia() -> dict:
    serie, bajado = _clima()
    c = inia.cobertura(serie)
    t = inia.tendencia_anual(serie)
    return {
        "periodo": f"{c['primera']} a {c['ultima']}",
        "dias": c["filas"],
        "tendencia_c_por_decada": {k: {kk: round(vv, 3) for kk, vv in v.items()} for k, v in t.items()},
        "nota": "Regresión lineal de las medias anuales de tmax y de tmin, solo años completos 1971-2025.",
        "fuente": FUENTE_INIA,
        "bajado": bajado,
    }


DISPONIBLES = {
    "dias": "lluvia y temperaturas de cada dia de un rango, con la anomalia respecto de la normal",
    "tendencia": "cuanto cambio la temperatura media anual, en grados por decada, desde 1970",
}

#: Meses o anos por consulta con `agregacion`: la respuesta ya no lleva un renglon por dia.
MAX_PERIODOS = 700


def _rango_agregado(desde: str, hasta: str, agregacion: str) -> tuple[date, date]:
    """El primero y el ultimo dia del rango, con el formato que pide cada agregacion."""
    if agregacion == "mes":
        ini, fin = _mes(desde, "desde"), _mes(hasta, "hasta")
        return ini, date(fin.year, fin.month, calendar.monthrange(fin.year, fin.month)[1])
    for valor, campo in ((desde, "desde"), (hasta, "hasta")):
        if not (valor.strip().isdigit() and len(valor.strip()) == 4):
            raise ValueError(f"{campo}: con `agregacion` anio van AAAA (se leyó {valor!r}); con mes, AAAA-MM")
    return date(int(desde), 1, 1), date(int(hasta), 12, 31)


def _periodos(ini: date, fin: date, agregacion: str) -> list[tuple[str, int]]:
    """Cada periodo del rango con los dias que deberia tener: 31 para un mes, 365 o 366 para un ano."""
    salida: list[tuple[str, int]] = []
    if agregacion == "mes":
        anio, mes = ini.year, ini.month
        while (anio, mes) <= (fin.year, fin.month):
            salida.append((f"{anio}-{mes:02d}", calendar.monthrange(anio, mes)[1]))
            anio, mes = (anio + 1, 1) if mes == 12 else (anio, mes + 1)
        return salida
    for anio in range(ini.year, fin.year + 1):
        salida.append((str(anio), 366 if calendar.isleap(anio) else 365))
    return salida


def clima_agregado(desde: str, hasta: str, agregacion: Literal["mes", "anio"]) -> dict:
    """La lluvia sumada y las temperaturas promediadas por mes o por ano. **Sale a la red.**"""
    ini, fin = _rango_agregado(desde, hasta, agregacion)
    _orden(ini, fin)
    periodos = _periodos(ini, fin, agregacion)
    if len(periodos) > MAX_PERIODOS:
        raise ValueError(f"rango demasiado largo: hasta {MAX_PERIODOS} {agregacion}es por consulta")
    serie, bajado = _clima()
    formato = "%Y-%m" if agregacion == "mes" else "%Y"
    por_periodo: dict[str, list[dict]] = {}
    for f in serie:
        if ini <= f["fecha"] <= fin:
            por_periodo.setdefault(f["fecha"].strftime(formato), []).append(f)
    filas: list[PeriodoClima] = []
    for clave, esperados in periodos:
        dias = por_periodo.get(clave, [])
        lluvias = [d["pluviometro"] for d in dias if d["pluviometro"] is not None]
        tmax = [d["temperaturaMaxima"] for d in dias if d["temperaturaMaxima"] is not None]
        tmin = [d["temperaturaMinima"] for d in dias if d["temperaturaMinima"] is not None]
        completo = len(dias) == esperados and len(lluvias) == len(dias)
        filas.append(
            {
                "periodo": clave,
                "lluvia_mm": round(sum(lluvias), 1) if completo else None,
                "tmax_media": round(sum(tmax) / len(tmax), 1) if tmax else None,
                "tmin_media": round(sum(tmin) / len(tmin), 1) if tmin else None,
                "dias_con_dato": len(dias),
                "dias_del_periodo": esperados,
            }
        )
    return {
        "estacion": "INIA Salto Grande (-31,27 / -57,89)",
        "agregacion": agregacion,
        "periodos": filas,
        "ultimo_dato": serie[-1]["fecha"].isoformat(),
        "nota": (
            f"Una fila por {agregacion}. La lluvia suma y la temperatura promedia: no se mezclan. "
            "`lluvia_mm` es null si al período le falta un día o alguno no tiene lluvia, porque la suma de "
            "lo que hay es un piso y no el total; `dias_con_dato` y `dias_del_periodo` dicen cuánto falta. "
            "El día de INIA va de 9:00 a 9:00, así que el mes no corta a medianoche."
        ),
        "fuente": FUENTE_INIA,
        "bajado": bajado,
    }


def clima(desde: str = "", hasta: str = "", agregacion: Literal["dia", "mes", "anio"] = "dia") -> Clima:
    """La puerta de entrada al clima de Salto Grande: dias, agregado por mes o ano, o tendencia. **Sale a la red.**

    Con `desde` y `hasta` (AAAA-MM-DD) devuelve los dias de ese rango; con `agregacion` `mes` o `anio`
    devuelve una fila por mes (AAAA-MM) o por ano (AAAA) con la lluvia sumada y la temperatura
    promediada; sin ninguna de las dos, la tendencia de la serie completa. Con una sola, el extremo
    que falta es el primer o el ultimo dato de la serie, y el tope de dias o de periodos vale igual.
    """
    if agregacion not in ("dia", "mes", "anio"):
        raise ValueError(f"agregacion {agregacion!r}: se espera dia, mes o anio")
    hay_desde, hay_hasta = bool(desde.strip()), bool(hasta.strip())
    if not hay_desde and not hay_hasta:
        if agregacion != "dia":
            raise ValueError(
                f"agregacion {agregacion!r} pide un rango: sin fechas, `clima` devuelve la tendencia de la serie"
            )
        return clima_tendencia()
    if agregacion in ("mes", "anio"):
        formato = "%Y-%m" if agregacion == "mes" else "%Y"

        def _periodo(texto: str, campo: str) -> str:
            if texto.strip().lower() in ("hoy", "ayer", "ultimo_habil", "último hábil"):
                return _fecha_relativa(texto, campo).strftime(formato)
            return texto

        d, h = _periodo(desde, "desde") if hay_desde else "", _periodo(hasta, "hasta") if hay_hasta else ""
        if d and h:
            return clima_agregado(d, h, agregacion)
        serie, _ = _clima()
        if not serie:
            raise ValueError("la serie de INIA llegó vacía: no hay fechas de inicio ni de fin para completar el rango")
        if not d:
            d = serie[0]["fecha"].strftime(formato)
        if not h:
            h = serie[-1]["fecha"].strftime(formato)
        return clima_agregado(d, h, agregacion)
    hoy_ = cache.hoy()
    palabras = ("hoy", "ayer", "ultimo_habil", "último hábil")
    if hay_desde and hay_hasta and desde.strip().lower() not in palabras and hasta.strip().lower() not in palabras:
        # Las dos fechas están: se valida el orden antes de tocar la fuente.
        ini = _fecha_relativa(desde, "desde", hoy=hoy_)
        fin = _fecha_relativa(hasta, "hasta", hoy=hoy_)
        _orden(ini, fin)
        return clima_salto(ini.isoformat(), fin.isoformat())
    serie, _ = _clima()
    if not serie:
        raise ValueError("la serie de INIA llegó vacía: no hay fechas de inicio ni de fin para completar el rango")
    ini = _fecha_relativa(desde, "desde", hoy=hoy_, ultimo=serie[-1]["fecha"]) if hay_desde else serie[0]["fecha"]
    fin = _fecha_relativa(hasta, "hasta", hoy=hoy_, ultimo=serie[-1]["fecha"]) if hay_hasta else serie[-1]["fecha"]
    _orden(ini, fin)
    if (fin - ini).days >= MAX_DIAS and hay_desde != hay_hasta:
        # El extremo que falta lo puso la serie: «rango demasiado largo» a secas no dice cuál ni por qué.
        dias = (fin - ini).days + 1
        if hay_desde:
            raise ValueError(
                f"con solo `desde` el rango llega hasta el último dato ({fin}) y son {dias} días: "
                f"hasta {MAX_DIAS} por consulta. Agregar `hasta`."
            )
        raise ValueError(
            f"con solo `hasta` el rango empieza en el primer dato ({ini}) y son {dias} días: "
            f"hasta {MAX_DIAS} por consulta. Agregar `desde`."
        )
    return clima_salto(ini.isoformat(), fin.isoformat())


# Una sola variable en memoria: una real son ~400.000 filas y ~290 MB (medido el 2026-11-27).
# variable -> ((ruta, mtime_ns, tamaño), serie, líneas sin dato)
_serie_inumet: dict[str, tuple[tuple[str, int, int], list[dict], int]] = {}


INUMET_VARIABLES = tuple(n for n, (_, _, horaria) in inumet.DATASETS.items() if horaria)


# Solo la lluvia se acumula: la suma de las horas de una temperatura (641,2 °C en un día) no es un dato.
SUMABLES_INUMET = ("precipitacion",)


def _sello_archivo(ruta: Path) -> tuple[str, int, int]:
    estado = ruta.stat()
    return (str(ruta), estado.st_mtime_ns, estado.st_size)


def _inumet(variable: str) -> tuple[list[dict], Path, int]:
    if variable not in INUMET_VARIABLES:
        raise ValueError(f"variable {variable!r} desconocida; las horarias son {', '.join(INUMET_VARIABLES)}")
    ruta = cache.directorio() / "inumet" / f"inumet_{variable}.csv"
    memo = _serie_inumet.get(variable)
    if memo is not None and not cache.vencido(ruta, cache.DIA) and memo[0] == _sello_archivo(ruta):
        # `cache.archivo` lee el CSV entero en cada llamada (8 s con el real): con la serie en memoria
        # alcanza con anotar la copia como respaldo de la respuesta.
        cache.anotar_lectura(ruta)
        return memo[1], ruta, memo[2]
    serie, ruta = cache.archivo(
        ruta,
        lambda destino: inumet.descargar(variable, destino),
        lambda r: inumet.valor_por_estacion(r, variable),
        cache.DIA,
    )
    _serie_inumet.clear()
    _serie_inumet[variable] = (_sello_archivo(ruta), serie, inumet.filas_sin_dato(ruta))
    return serie, ruta, _serie_inumet[variable][2]


def _dia_local(valor: date | datetime) -> date:
    """El día local (UTC-3) de una marca de tiempo de INUMET, o la fecha tal cual si ya es `date`."""
    if isinstance(valor, datetime):
        return (valor + timedelta(hours=inumet.DESFASE_LOCAL)).date()
    return valor


def observaciones_inumet(
    variable: str, estacion: str = "", desde: str = "", hasta: str = "", agregacion: str = ""
) -> ObservacionesInumet:
    """Observaciones horarias de INUMET agregadas al dia local. **Sale a la red.**

    Sin `estacion`: la cobertura de las estaciones (filas, dias completos, nulos y extremos). Con
    `estacion` (el nombre, o una parte: "salto" resuelve "Salto G3"), `desde`, `hasta` y `agregacion`:
    una fila por dia local. La agregacion no tiene valor por defecto: para la temperatura el dia es
    el `max` o el `min`, para la lluvia la `suma`, y elegir por quien llama es lo que esto no hace.
    `desde`/`hasta` aceptan `hoy`, `ayer` y `ultimo_habil`; con un solo extremo, el que falta se completa
    con el primer o el ultimo dia de la serie ya descargada.
    """
    if variable not in INUMET_VARIABLES:
        raise ValueError(f"variable {variable!r} desconocida; las horarias son {', '.join(INUMET_VARIABLES)}")
    palabras_ultimo = ("ultimo", "último")
    hay_desde, hay_hasta = bool(desde.strip()), bool(hasta.strip())
    if not estacion:
        if desde or hasta or agregacion:
            raise ValueError("observaciones_inumet: `desde`, `hasta` y `agregacion` piden tambien `estacion`.")
    else:
        if not agregacion or not (hay_desde or hay_hasta):
            raise ValueError(
                "observaciones_inumet: con `estacion` van tambien `desde` o `hasta` (AAAA-MM-DD) y `agregacion` "
                f"({', '.join(inumet.AGREGACIONES)}): no se adivina ninguna."
            )
        if agregacion not in inumet.AGREGACIONES:
            raise ValueError(
                f"agregacion {agregacion!r} desconocida; las declaradas son {', '.join(inumet.AGREGACIONES)}"
            )
        if agregacion == "suma" and variable not in SUMABLES_INUMET:
            raise ValueError(
                f"agregacion 'suma' no tiene sentido para {variable}: sumar las horas de una temperatura, una presión "
                f"o una humedad da un número sin unidad física. Se suma solo {', '.join(SUMABLES_INUMET)}; para "
                f"{variable}, max, min o promedio."
            )
        d_ultimo = hay_desde and desde.strip().lower() in palabras_ultimo
        h_ultimo = hay_hasta and hasta.strip().lower() in palabras_ultimo
        ini = _fecha_relativa(desde, "desde") if hay_desde and not d_ultimo else None
        fin = _fecha_relativa(hasta, "hasta") if hay_hasta and not h_ultimo else None
        if ini is not None and fin is not None:
            if fin < ini:
                raise ValueError("hasta es anterior a desde")
            if (fin - ini).days >= MAX_DIAS:
                raise ValueError(f"rango demasiado largo: hasta {MAX_DIAS} dias por consulta")
        buscado = _sin_tildes(estacion)
        candidatas = [e for e in inumet.ESTACIONES if buscado in _sin_tildes(e)]
        if len(candidatas) != 1:
            raise ValueError(
                f"estacion {estacion!r}: {len(candidatas)} coincidencias. Las siete son {', '.join(inumet.ESTACIONES)}."
            )
        nombre = candidatas[0]
    # Medido el 2026-12-10: bajar el CSV (8 s la primera vez, 39,7 s en total para rechazar) antes de
    # validar convertia un pedido imposible en una espera. Todo lo que se decide con los parametros se
    # decide arriba; la red se toca solo con un pedido que puede responder.
    serie, ruta, sin_dato = _inumet(variable)
    base: ObservacionesInumet = {
        "variable": variable,
        "lineas_sin_dato": sin_dato,
        "nota": (
            "La fuente publica la hora en UTC; los dias se cuentan en hora local de Uruguay (UTC-3). "
            "Un dia al que le falta alguna observacion devuelve valor null, no cero. "
            "El viento se publica cada dos horas (12 por dia). Las series con cotas medidas traen `calidad` "
            "(rango, sin_dato y, donde repetir el valor no es normal, plano); las demas no la traen."
        ),
        "fuente": FUENTE_INUMET,
        "bajado": cache.sello(ruta),
    }
    if estacion:
        fila = inumet.resumen(serie)["estaciones"][nombre]
        ultima = fila["ultima"]
        if ini is None:
            ini = _dia_local(ultima) if d_ultimo else _dia_local(fila["primera"])
        if fin is None:
            fin = _dia_local(ultima)
        if fin < ini:
            raise ValueError("hasta es anterior a desde")
        if (fin - ini).days >= MAX_DIAS:
            raise ValueError(f"rango demasiado largo: hasta {MAX_DIAS} dias por consulta")
        base["nota"] += (
            f" La copia es una foto diaria, con datos hasta {ultima.isoformat()}: lo posterior no está y el último "
            "día puede seguir incompleto."
        )
    if not estacion:
        r = inumet.resumen(serie)
        return {
            **base,
            "estaciones": [
                {
                    "estacion": nombre,
                    "primera": d["primera"].isoformat(),
                    "ultima": d["ultima"].isoformat(),
                    "filas": d["filas"],
                    "dias": d["dias"],
                    "dias_completos": d["dias_completos"],
                    "nulos": d["nulos"],
                    "extremos": d["extremos"],
                }
                for nombre, d in r["estaciones"].items()
            ],
        }
    series: list[SerieInumet] = []
    for columna in inumet.DATASETS[variable][1]:
        dias = [d for d in inumet.serie_diaria(serie, nombre, columna, agregacion) if ini <= d["fecha"] <= fin]
        una: SerieInumet = {
            "columna": columna,
            "agregacion": agregacion,
            "dias": [
                {
                    "fecha": d["fecha"].isoformat(),
                    "valor": d["valor"],
                    "observaciones": d["horas"],
                    "nulos": d["nulos"],
                }
                for d in dias
            ],
        }
        if (columna, agregacion) in CALIDAD_INUMET:
            una["calidad"] = _calidad_serie(
                [d["valor"] for d in dias],
                [{"fecha": d["fecha"].isoformat()} for d in dias],
                *CALIDAD_INUMET[(columna, agregacion)],
            )
        series.append(una)
    return {**base, "estacion": nombre, "series": series}


def estaciones_cercanas(
    lat: Optional[float] = None,
    lon: Optional[float] = None,
    cantidad: int = 5,
    localidad: str = "",
    departamento: str = "",
) -> EstacionesCercanas:
    if lat is None and lon is None:
        from mcp_uruguay.herramientas.territorio import coordenadas_de_localidad

        punto = coordenadas_de_localidad(localidad, departamento)
        lat, lon = float(punto["lat"]), float(punto["lon"])
        lugar = {
            "localidad": punto["localidad"],
            "departamento": punto["departamento"],
            "lat": lat,
            "lon": lon,
            "nota": "centro aproximado de la localidad en la capa del INE; no es un centroide",
        }
    elif lat is None or lon is None:
        raise ValueError("estaciones_cercanas: van `lat` y `lon` juntos, o `localidad`/`departamento`")
    else:
        lugar = None
    _coordenadas(lat, lon)
    _cantidad(cantidad, 50)
    estaciones, ruta = cache.archivo(
        cache.directorio() / "salto_grande.xml",
        salto_grande.descargar_lista,
        salto_grande.leer_estaciones,
        cache.DIA,
    )
    cerca = salto_grande.estaciones_cerca_de(estaciones, lat, lon)[:cantidad]
    salida: EstacionesCercanas = {
        "estaciones": [
            {
                "id": e["id"],
                "nombre": e["nombre"],
                "distancia_km": round(d, 1),
                "variables": e["variables"],
                "ultimo_dato": e["fecha"],
            }
            for e, d in cerca
        ],
        "nota": (
            "Distancia en línea recta. El servicio no declara las unidades de las variables (P, H, Q): "
            "`unidades` las infiere por convención (P pluvial en mm, H altura en m, Q caudal en m³/s) y no "
            "son una declaración de la fuente. Tampoco declara el cero de cada escala: no comparar H de "
            "esta red con la de una escala del INA."
        ),
        "unidades": {"P": "mm", "H": "m", "Q": "m³/s"},
        "fuente": FUENTE_CTM,
        "bajado": cache.sello(ruta),
    }
    if lugar is not None:
        salida["lugar"] = lugar
    return salida


class EstacionRio(TypedDict):
    id: str
    nombre: str


class DiaRio(TypedDict):
    """Un día de lecturas de altura: mínimo, media y máximo, y cuántas lecturas con dato lo forman."""

    dia: str
    min: Optional[float]
    media: Optional[float]
    max: Optional[float]
    lecturas: int
    #: El día en curso, con menos de las 96 lecturas: su media y el extremo del período son parciales.
    parcial: NotRequired[bool]


class LecturaRio(TypedDict):
    fecha: str
    H: float


class CoberturaRio(TypedDict):
    esperadas: int
    recibidas: int
    con_H: int
    #: Hasta cuándo se contaron las esperadas, cuando el rango llega al día en curso.
    hasta: NotRequired[str]


class NivelRio(cache.Procedencia, TypedDict):
    """La respuesta de `nivel_rio()`."""

    estacion: EstacionRio
    dias: list[DiaRio]
    ultima_lectura: Optional[LecturaRio]
    variacion_en_el_periodo: Optional[float]
    caudal_Q_media: Optional[float]
    cobertura: CoberturaRio
    nota: str
    fuente: str
    bajado: str
    copia_vencida: NotRequired[bool]
    aviso: NotRequired[str]


class VentanaActual(TypedDict):
    desde: str
    hasta: str
    media: float
    cobertura: float


class VentanaAnterior(TypedDict):
    anio: int
    desde: str
    hasta: str
    media: float


class Posicion(TypedDict):
    lugar: int
    de: int
    orden: str


class NivelRioComparado(cache.Procedencia, TypedDict):
    """La respuesta de `nivel_rio_comparado()`."""

    estacion: EstacionRio
    actual: VentanaActual
    anios_anteriores: list[VentanaAnterior]
    anios_excluidos: list[int]
    posicion: Posicion
    nota: str
    fuente: str
    bajado: str
    copia_vencida: NotRequired[bool]
    aviso: NotRequired[str]


ESTACION_SALTO = "A501258E"


MAX_DIAS_RIO = 92


PRIMER_ANIO_RIO = 2017  # desde cuándo hay lecturas en la estación Salto (medido el 10/10/2026)


COBERTURA_MINIMA = 0.5


def _estacion(estacion: str) -> dict:
    """Resuelve una estación por id o por nombre (sin importar tildes ni mayúsculas)."""
    estaciones, _ = cache.archivo(
        cache.directorio() / "salto_grande.xml",
        salto_grande.descargar_lista,
        salto_grande.leer_estaciones,
        cache.DIA,
    )
    buscado = _sin_tildes(estacion)
    for e in estaciones:
        if e["id"].upper() == buscado or _sin_tildes(e["nombre"]) == buscado:
            return e
    parecidas = [e["nombre"] for e in estaciones if any(p in _sin_tildes(e["nombre"]) for p in buscado.split())]
    if not parecidas:
        import difflib

        por_nombre = {_sin_tildes(e["nombre"]): e["nombre"] for e in estaciones}
        parecidas = [por_nombre[c] for c in difflib.get_close_matches(buscado, list(por_nombre), n=3, cutoff=0.3)]
    raise ValueError(
        f"estación {estacion!r} no existe. Parecidas: {parecidas[:3] or 'ninguna'}. "
        "`nivel_rio` acepta el nombre o el id que lista `catalogo(tipo='estaciones_ctm')`."
    )


def _lecturas(estacion: dict, desde: date, hasta: date, hoy: Optional[date]) -> tuple[list[dict], str]:
    return cache.sg_lecturas(estacion["id"], desde, hasta, hoy=hoy)


def nivel_rio(estacion: str = "Salto", desde: str = "", hasta: str = "", hoy: Optional[date] = None) -> NivelRio:
    hoy_ = hoy or cache.hoy()
    fin = _fecha_relativa(hasta, "hasta", hoy=hoy_) if hasta.strip() else hoy_
    ini = _fecha_relativa(desde, "desde", hoy=hoy_, ultimo=fin) if desde.strip() else fin - timedelta(days=13)
    if ini > fin:
        raise ValueError(f"desde {ini} es posterior a hasta {fin}")
    if (fin - ini).days >= MAX_DIAS_RIO:
        raise ValueError(f"rango demasiado largo: hasta {MAX_DIAS_RIO} días por consulta")
    e = _estacion(estacion)
    lecturas, bajado = _lecturas(e, ini, fin, hoy)
    dias = salto_grande.resumen_diario(lecturas, "H")
    con_dato = [d for d in dias if d["media"] is not None]
    con_h = [f for f in lecturas if f["H"] is not None]
    caudal = [f["Q"] for f in lecturas if f["Q"] is not None]
    cobertura = salto_grande.cobertura(lecturas, ini, min(fin, hoy_))
    if min(fin, hoy_) == hoy_ and hoy_ == cache.hoy():
        # El día en curso no terminó: se cuentan las lecturas que ya deberían existir, no las 96.
        ahora = cache.ahora()
        indice_ahora = min(salto_grande.LECTURAS_POR_DIA, ahora.hour * 4 + ahora.minute // 15 + 1)
        indice_ultima = 0
        if con_h and con_h[-1]["fecha"].date() == hoy_:
            ultima = con_h[-1]["fecha"]
            indice_ultima = min(salto_grande.LECTURAS_POR_DIA, ultima.hour * 4 + ultima.minute // 15 + 1)
        cobertura["esperadas"] = (hoy_ - ini).days * salto_grande.LECTURAS_POR_DIA + max(indice_ahora, indice_ultima)
        cobertura["hasta"] = ahora.strftime("%Y-%m-%d %H:%M")
    salida_dias = [{**d, "dia": d["dia"].isoformat()} for d in dias]
    if (
        salida_dias
        and salida_dias[-1]["dia"] == hoy_.isoformat()
        and salida_dias[-1]["lecturas"] < salto_grande.LECTURAS_POR_DIA
    ):
        salida_dias[-1]["parcial"] = True
    return {
        "estacion": {"id": e["id"], "nombre": e["nombre"]},
        "dias": salida_dias,
        "ultima_lectura": (
            {"fecha": con_h[-1]["fecha"].strftime("%Y-%m-%d %H:%M"), "H": con_h[-1]["H"]} if con_h else None
        ),
        "variacion_en_el_periodo": (
            round(con_dato[-1]["media"] - con_dato[0]["media"], 3) if len(con_dato) > 1 else None
        ),
        "caudal_Q_media": round(sum(caudal) / len(caudal), 1) if caudal else None,
        "cobertura": cobertura,
        "nota": (
            "H es la altura del río tal como la publica la CTM, una lectura cada 15 minutos; el servicio no "
            "declara la unidad. variacion_en_el_periodo es la media del último día menos la del primero. "
            "Q (caudal) es null cuando la estación no lo mide: la fuente usa -999 para 'sin dato'."
            + (
                " El último es el día en curso: su media y la variación son parciales."
                if con_dato and str(con_dato[-1]["dia"]) == hoy_.isoformat()
                else ""
            )
        ),
        "fuente": FUENTE_CTM,
        "bajado": bajado,
    }


def _misma_ventana(anio: int, desde: date, hasta: date) -> tuple[date, date]:
    """La misma ventana de calendario, corrida para que termine en `anio`. Una ventana que cruza el
    año nuevo empieza en el anterior. El 29/02 cae en el 28/02."""
    corrimiento = hasta.year - anio

    def mover(d: date) -> date:
        try:
            return d.replace(year=d.year - corrimiento)
        except ValueError:
            return d.replace(year=d.year - corrimiento, day=28)

    return mover(desde), mover(hasta)


def nivel_rio_comparado(
    estacion: str = "Salto", dias: int = 7, hasta: str = "", hoy: Optional[date] = None
) -> NivelRioComparado:
    hoy_ = hoy or cache.hoy()
    if not 1 <= dias <= 31:
        raise ValueError("dias: de 1 a 31")
    fin = _fecha(hasta, "hasta") if hasta else hoy_
    if fin > hoy_:
        raise ValueError(f"hasta {fin} es posterior a hoy ({hoy_}): no hay lecturas del futuro")
    ini = fin - timedelta(days=dias - 1)
    e = _estacion(estacion)

    def media(desde: date, hasta_: date) -> tuple[Optional[float], float, str]:
        lecturas, bajado_ventana = _lecturas(e, desde, hasta_, hoy)
        valores = [f["H"] for f in lecturas if f["H"] is not None]
        esperadas = ((min(hasta_, hoy_) - desde).days + 1) * salto_grande.LECTURAS_POR_DIA
        return (round(sum(valores) / len(valores), 3) if valores else None), len(valores) / esperadas, bajado_ventana

    actual, cob_actual, bajado_actual = media(ini, fin)
    if actual is None:
        raise ValueError(f"la estación {e['nombre']} no tiene lecturas de altura entre {ini} y {fin}")
    anteriores, excluidos = [], []
    for anio in range(PRIMER_ANIO_RIO, fin.year):
        a_ini, a_fin = _misma_ventana(anio, ini, fin)
        m, cob, _ = media(a_ini, a_fin)
        if m is None or cob < COBERTURA_MINIMA:
            excluidos.append(anio)
        else:
            anteriores.append({"anio": anio, "desde": a_ini.isoformat(), "hasta": a_fin.isoformat(), "media": m})
    todas = sorted([actual] + [a["media"] for a in anteriores], reverse=True)
    return {
        "estacion": {"id": e["id"], "nombre": e["nombre"]},
        "actual": {
            "desde": ini.isoformat(),
            "hasta": fin.isoformat(),
            "media": actual,
            "cobertura": round(cob_actual, 3),
        },
        "anios_anteriores": anteriores,
        "anios_excluidos": excluidos,
        "posicion": {"lugar": todas.index(actual) + 1, "de": len(todas), "orden": "de mayor a menor"},
        "nota": (
            f"Media de la altura H en los mismos {dias} días de calendario de cada año desde {PRIMER_ANIO_RIO}. "
            f"Un año con menos del {int(COBERTURA_MINIMA * 100)}% de las lecturas esperadas se excluye y se "
            "lista en anios_excluidos. La primera consulta baja un mes por año y puede tardar; después queda en caché."
        ),
        "fuente": FUENTE_CTM,
        # La copia que trae la ventana actual: antes se citaba `salto_grande.xml`, la lista de
        # estaciones, que no aporta ninguna lectura a esta respuesta.
        "bajado": bajado_actual,
    }


class PuntoRioIna(TypedDict):
    """Un período de la serie: mínimo y máximo de las lecturas y media de las medias diarias."""

    periodo: str
    min: float
    media: float
    max: float
    lecturas: int
    pocos_dias: NotRequired[bool]
    completo: NotRequired[bool]


class UmbralIna(TypedDict):
    valor: float
    unidad: str


class NivelesIna(TypedDict):
    alerta: Optional[UmbralIna]
    evacuacion: Optional[UmbralIna]
    aguas_bajas: Optional[UmbralIna]


class HuecoIna(TypedDict):
    desde: str
    hasta: str
    dias: int


class CoberturaIna(TypedDict):
    """Qué parte del rango pedido tiene dato. Un día sin lectura es un hueco: no se rellena."""

    dias_pedidos: int
    dias_con_dato: int
    huecos: list[HuecoIna]
    huecos_omitidos: NotRequired[int]
    dias_por_periodo: dict[str, int]


class NivelRioIna(cache.Procedencia, TypedDict):
    """La respuesta de `nivel_rio_ina()`."""

    escala: str
    variable: str
    unidad: str
    serie_id: int
    agregacion: str
    puntos: list[PuntoRioIna]
    ultima_lectura: str
    ultima_carga: str
    dias_de_atraso: int
    niveles: NivelesIna
    cobertura: CoberturaIna
    calidad: CalidadSerie
    nota: str
    fuente: str
    bajado: str
    copia_vencida: NotRequired[bool]
    aviso: NotRequired[str]


FUENTE_INA = "INA (Argentina), sistema de alerta del INFORM, alerta.ina.gob.ar: escalas de Prefectura Naval"


# Cotas de sensatez por (escala, variable), no límites de operación. Salen del historial completo de
# cada serie (medido 2026-11-21): Concordia H -0,24 a 17,82 m (1931-2026); caudales hasta 35.389 m³/s
# (Concordia), 33.837 (Salto Grande Arriba) y 30.437 (Abajo). Un caudal no baja de 0. El embalse
# (Salto Grande Arriba H) tiene mediana 34,5 m y 76 lecturas en 0,0 o casi (2009-2020): son un sensor
# caído, por eso su piso es 20. Salto Grande Abajo H no tiene piso útil: su 2016 son meses de lecturas
# enteras (0, 1, 2) trabadas, que esta prueba atrapa por `plano` y no por rango. Estas cotas son más
# estrechas que `ina.RANGO_FISICO` (H -10 a 60, Q 0 a 60.000), que rechaza el archivo entero como
# defecto de la fuente: acá una lectura rara solo se marca y el resto de la serie se responde.
LIMITES_INA: dict[tuple[str, str], tuple[float, float]] = {
    ("Concordia", "H"): (-1.0, 25.0),
    ("Concordia", "Q"): (0.0, 50000.0),
    ("Salto Grande Arriba", "H"): (20.0, 45.0),
    ("Salto Grande Arriba", "Q"): (0.0, 50000.0),
    ("Salto Grande Abajo", "H"): (-1.0, 45.0),
    ("Salto Grande Abajo", "Q"): (0.0, 50000.0),
}

MAX_MARCADAS = 20  # tope de lecturas marcadas por serie en la respuesta; el conteo es de todas
PRUEBAS_INA = ["rango", "plano"]  # sin_dato no aplica (el lector rechaza filas vacías); el salto, ver la nota


PRIMER_DIA_INA = date(1931, 1, 1)


AGREGACIONES_INA = ("diaria", "mensual", "anual", "decadal")  # de la más fina a la más gruesa
DIAS_DIARIO_INA = 400  # sin `agregacion`: hasta acá, un punto por día
DIAS_MENSUAL_INA = 30 * 366  # y hasta acá, uno por mes; más largo, uno por año
MAX_CARACTERES_INA = 40_000  # medido sobre el JSON compacto que recibe el cliente: pasado esto se rechaza, no se trunca
MAX_HUECOS = 50  # se listan los más largos; `dias_con_dato` cuenta todo


ATRASO_AVISO_INA = 7


def _serie_ina(escala: str, variable: str) -> int:
    buscada = _sin_tildes(escala)
    escalas = sorted({s["nombre"] for s in ina.SERIES.values()})
    for sid, s in ina.SERIES.items():
        if _sin_tildes(s["nombre"]) == buscada and s["var"] == variable:
            return sid
    raise ValueError(f"escala {escala!r}: las del río Uruguay en el INA son {escalas}")


def _niveles_ina(serie: int) -> dict:
    datos, _ = cache.archivo(
        cache.directorio() / "ina" / f"meta_{serie}.json",
        lambda r: r.write_text(json.dumps(ina.metadata(serie), ensure_ascii=False), encoding="utf-8"),
        lambda r: json.loads(r.read_text(encoding="utf-8")),
        30 * cache.DIA,
    )
    return datos


PRUEBAS_COMPLETAS = ("rango", "plano", "sin_dato")
PRUEBAS_SIN_PLANO = ("rango", "sin_dato")  # donde repetir el valor es normal: ver CALIDAD_CLIMA y CALIDAD_INUMET

# INIA Salto Grande, diario. Cotas de sensatez sobre la serie completa (medido 2026-11-21, 20.587 días
# desde 1970): tmax 4,9 a 41,8; tmin -5,8 a 29,0; lluvia 0 a 257,5 mm. `plano` solo en temperaturas: en 56
# años la tmax y la tmin nunca repitieron el valor más de 3 días seguidos, y la lluvia tiene 1.028 rachas de
# 6 o más días en 0 mm (el 53% de los días): es el clima, no un sensor trabado.
CALIDAD_CLIMA: dict[str, tuple[float, float, tuple[str, ...]]] = {
    "tmax": (-5.0, 47.0, PRUEBAS_COMPLETAS),
    "tmin": (-15.0, 35.0, PRUEBAS_COMPLETAS),
    "lluvia_mm": (0.0, 400.0, PRUEBAS_SIN_PLANO),
}

# INUMET, valor diario por (columna, agregación). Medido 2026-11-21 sobre 7 estaciones desde 2020: temperatura
# horaria -6,3 a 41,9; presión 990,3 a 1037,4; lluvia diaria hasta 152,5 mm. `plano` solo donde en el historial
# no hubo ninguna racha de 6 días iguales (temperatura y presión en las tres agregaciones; humedad promedio y
# mínima). Humedad máxima y lluvia no: la humedad máxima estuvo en 100 durante 27 días seguidos (saturación) y
# la lluvia tiene rachas de ceros de hasta 42 días. Sin entrada = sin cotas medidas = sin `calidad` (el viento
# no está: la fuente trae hoy dos recursos de datos y el lector la rechaza; la dirección es circular).
_TEMPERATURA = (-15.0, 47.0, PRUEBAS_COMPLETAS)
_PRESION = (950.0, 1060.0, PRUEBAS_COMPLETAS)
CALIDAD_INUMET: dict[tuple[str, str], tuple[float, float, tuple[str, ...]]] = {
    ("temp_aire", "max"): _TEMPERATURA,
    ("temp_aire", "min"): _TEMPERATURA,
    ("temp_aire", "promedio"): _TEMPERATURA,
    ("pres_atm_mar", "max"): _PRESION,
    ("pres_atm_mar", "min"): _PRESION,
    ("pres_atm_mar", "promedio"): _PRESION,
    ("hum_relativa", "promedio"): (0.0, 100.0, PRUEBAS_COMPLETAS),
    ("hum_relativa", "min"): (0.0, 100.0, PRUEBAS_COMPLETAS),
    ("hum_relativa", "max"): (0.0, 100.0, PRUEBAS_SIN_PLANO),
    ("precip_horario", "suma"): (0.0, 400.0, PRUEBAS_SIN_PLANO),
}


def _calidad_serie(
    valores: list[Optional[float]], rotulos: list[dict], minimo: float, maximo: float, pruebas: tuple[str, ...]
) -> CalidadSerie:
    """Marca una serie con `uydatos.calidad`: una marca por valor, alineada con su rótulo (`fecha` o `instancia`).

    Si `plano` no está en `pruebas`, se pide una racha más larga que la serie: nunca se alcanza. Las marcas
    que no se probaron no figuran en el conteo, para que un cero signifique "se probó y no hubo".
    """
    repeticiones = 6 if "plano" in pruebas else max(2, len(valores) + 1)
    marcas = calidad.marcar(valores, minimo=minimo, maximo=maximo, repeticiones=repeticiones)
    conteo = {k: v for k, v in calidad.resumen(marcas).items() if k == calidad.OK or k in pruebas}
    marcadas: list[Marcada] = [
        {**rotulo, "valor": v, "marca": m} for rotulo, v, m in zip(rotulos, valores, marcas) if m != calidad.OK
    ]
    resultado: CalidadSerie = {
        "pruebas": list(pruebas),
        "lecturas": len(valores),
        "marcas": conteo,
        "marcadas": marcadas[:MAX_MARCADAS],
    }
    if len(marcadas) > MAX_MARCADAS:
        resultado["marcadas_omitidas"] = len(marcadas) - MAX_MARCADAS
    return resultado


def _calidad_ina(filas: list[dict], escala: str, variable: str) -> CalidadSerie:
    """Marca las lecturas crudas (en orden de instancia) con las pruebas de `uydatos.calidad`."""
    minimo, maximo = LIMITES_INA[(escala, variable)]
    ordenadas = sorted(filas, key=lambda f: f["instancia"])
    return _calidad_serie(
        [f["valor"] for f in ordenadas],
        [{"instancia": f["instancia"].strftime("%Y-%m-%d %H:%MZ")} for f in ordenadas],
        minimo,
        maximo,
        tuple(PRUEBAS_INA),
    )


def _periodo_ina(dia: date, agregacion: str) -> str:
    if agregacion == "diaria":
        return dia.isoformat()
    if agregacion == "mensual":
        return f"{dia:%Y-%m}"
    if agregacion == "anual":
        return str(dia.year)
    decada = dia.year // 10 * 10
    return f"{decada}-{decada + 9}"


def _limites_periodo_ina(clave: str, agregacion: str) -> tuple[date, date]:
    """Primer y último día del período `clave` (mes `AAAA-MM`, año `AAAA` o década `AAAA-AAAA`)."""
    if agregacion == "mensual":
        primero = date(int(clave[:4]), int(clave[5:7]), 1)
        return primero, (primero + timedelta(days=32)).replace(day=1) - timedelta(days=1)
    anio = int(clave[:4])
    return date(anio, 1, 1), date(anio + (9 if agregacion == "decadal" else 0), 12, 31)


def _resumir_ina(
    filas: list[dict], ini: date, fin: date, agregacion: str, hoy: Optional[date] = None
) -> tuple[list[PuntoRioIna], CoberturaIna]:
    """Los puntos y la cobertura del rango. La media de un período es la de sus medias diarias.

    `dias_por_periodo` va por mes cuando los puntos son diarios. Un período tiene `pocos_dias` si hay dato en
    menos de `COBERTURA_MINIMA` de sus días dentro del rango pedido.
    """
    por_dia: dict[date, list[float]] = {}
    for f in filas:
        por_dia.setdefault(f["dia_local"], []).append(f["valor"])
    conteo = "mensual" if agregacion == "diaria" else agregacion
    pedidos: dict[str, int] = {}
    con_dato: dict[str, int] = {}
    grupos: dict[str, list[list[float]]] = {}
    huecos: list[HuecoIna] = []
    anterior_vacio = False
    for n in range((fin - ini).days + 1):
        dia = ini + timedelta(days=n)
        clave = _periodo_ina(dia, conteo)
        pedidos[clave] = pedidos.get(clave, 0) + 1
        con_dato.setdefault(clave, 0)
        valores = por_dia.get(dia)
        if valores:
            con_dato[clave] += 1
            grupos.setdefault(_periodo_ina(dia, agregacion), []).append(valores)
        elif anterior_vacio:
            huecos[-1]["hasta"] = dia.isoformat()
            huecos[-1]["dias"] += 1
        else:
            huecos.append({"desde": dia.isoformat(), "hasta": dia.isoformat(), "dias": 1})
        anterior_vacio = not valores

    puntos: list[PuntoRioIna] = []
    for clave, dias in grupos.items():
        punto: PuntoRioIna = {
            "periodo": clave,
            "min": min(min(v) for v in dias),
            "media": round(sum(sum(v) / len(v) for v in dias) / len(dias), 3),
            "max": max(max(v) for v in dias),
            "lecturas": sum(len(v) for v in dias),
        }
        if agregacion != "diaria" and len(dias) < COBERTURA_MINIMA * pedidos[clave]:
            punto["pocos_dias"] = True
        if agregacion != "diaria":
            # Un período que el rango corta, o el que está en curso, no es el período: junio de 1992 pedido
            # hasta el 15 da 23.829 m³/s y el mes entero 17.646. `pocos_dias` no lo marca (15 de 15 pedidos).
            primero, ultimo = _limites_periodo_ina(clave, agregacion)
            punto["completo"] = ini <= primero and ultimo <= fin and (hoy is None or ultimo < hoy)
        puntos.append(punto)

    cobertura: CoberturaIna = {
        "dias_pedidos": sum(pedidos.values()),
        "dias_con_dato": sum(con_dato.values()),
        "huecos": sorted(sorted(huecos, key=lambda h: -h["dias"])[:MAX_HUECOS], key=lambda h: h["desde"]),
        "dias_por_periodo": con_dato,
    }
    if len(huecos) > MAX_HUECOS:
        cobertura["huecos_omitidos"] = len(huecos) - MAX_HUECOS
    return puntos, cobertura


def _tamano(respuesta: dict) -> int:
    """Caracteres de la respuesta como la ve el cliente: JSON compacto, como lo arma `servidor._compacta`."""
    return len(json.dumps(respuesta, ensure_ascii=False, separators=(",", ":")))


def nivel_rio_ina(
    escala: str = "Concordia",
    variable: Literal["H", "Q"] = "H",
    desde: str = "",
    hasta: str = "",
    hoy: Optional[date] = None,
    agregacion: str = "",
) -> NivelRioIna:
    if agregacion and agregacion not in AGREGACIONES_INA:
        raise ValueError(f"agregacion {agregacion!r}: las que hay son {', '.join(AGREGACIONES_INA)}")
    if variable not in ("H", "Q"):
        raise ValueError(f"variable {variable!r}: H (altura, m) o Q (caudal, m³/s)")
    serie = _serie_ina(escala, variable)
    hoy_ = hoy or date.today()
    fin = _fecha_relativa(hasta, "hasta", hoy=hoy_) if hasta.strip() else hoy_
    ini = _fecha_relativa(desde, "desde", hoy=hoy_, ultimo=fin) if desde.strip() else fin - timedelta(days=30)
    if ini >= fin:
        raise ValueError(f"desde {ini} tiene que ser anterior a hasta {fin}")
    if ini < PRIMER_DIA_INA:
        raise ValueError(f"desde {ini}: la serie más larga empieza en {PRIMER_DIA_INA}")
    fin = min(fin, hoy_)
    # Un rango que termina antes de ayer es cerrado; el que llega a hoy vence a la hora: el dato del
    # día se carga por la tarde (medido: 12:43 a 18:01 UY).
    ttl = cache.HORA if fin >= hoy_ - timedelta(days=1) else 30 * cache.DIA
    filas, ruta = cache.archivo(
        cache.directorio() / "ina" / f"serie_{serie}_{ini}_{fin}.csv",
        lambda r: red.bajar(ina.url_observaciones(serie, ini, fin), r),
        lambda r: ina.observaciones(serie, ini, fin, crudo=r),
        ttl,
    )
    if not agregacion:
        dias = (fin - ini).days
        agregacion = "diaria" if dias <= DIAS_DIARIO_INA else "mensual" if dias <= DIAS_MENSUAL_INA else "anual"
    puntos, cobertura = _resumir_ina(filas, ini, fin, agregacion, hoy_)
    ultima = max(filas, key=lambda f: f["instancia"])
    carga = max(f["carga"] for f in filas)
    atraso = (hoy_ - ultima["dia_local"]).days
    s = ina.SERIES[serie]
    calidad_ = _calidad_ina(filas, s["nombre"], variable)

    advertencias: list[str] = []
    # Un rango histórico cerrado no habla de hoy: el atraso solo se avisa si se pidió hasta ahora.
    if atraso > ATRASO_AVISO_INA and (hoy_ - fin).days <= ATRASO_AVISO_INA:
        advertencias.append(
            f"ATENCIÓN: la última lectura es de hace {atraso} días; la serie viene con atraso en la fuente. "
            "No presentarla como el dato de hoy."
        )
    sin_dato = cobertura["dias_pedidos"] - cobertura["dias_con_dato"]
    if sin_dato:
        advertencias.append(f"Hay {sin_dato} días sin dato en el rango: ver `cobertura.huecos`. No se rellenan.")
    cortados = [p["periodo"] for p in puntos if p.get("completo") is False]
    if cortados:
        advertencias.append(
            f"Períodos que el rango corta o que están en curso ({', '.join(cortados[:3])}"
            f"{'…' if len(cortados) > 3 else ''}): `completo` es false y su media no es la del período entero."
        )
    pocos = sum(1 for p in puntos if p.get("pocos_dias"))
    if pocos:
        advertencias.append(
            f"{pocos} períodos con dato en menos de la mitad de sus días (`pocos_dias`): su media no los representa."
        )
    marcadas = {k: v for k, v in calidad_["marcas"].items() if k != calidad.OK and v}
    if marcadas:
        detalle = ", ".join(f"{k}: {v}" for k, v in marcadas.items())
        advertencias.append(f"Lecturas marcadas en `calidad` ({detalle}): siguen incluidas en los puntos.")

    # Los umbrales de la metadata son cotas de altura (m): con caudal no se devuelven.
    meta = _niveles_ina(serie) if variable == "H" else {}
    if variable == "Q":
        advertencias.append("Sin umbrales: los de alerta son alturas en metros; pedirlos con variable H.")
    niveles: NivelesIna = {
        k: None if meta.get(f"nivel_{k}") is None else {"valor": meta[f"nivel_{k}"], "unidad": ina.UNIDADES["H"]}
        for k in ("alerta", "evacuacion", "aguas_bajas")
    }

    respuesta: NivelRioIna = {
        "escala": s["nombre"],
        "variable": variable,
        "unidad": ina.UNIDADES[variable],
        "serie_id": serie,
        "agregacion": agregacion,
        "puntos": puntos,
        "ultima_lectura": ultima["instancia"].strftime("%Y-%m-%d %H:%MZ"),
        "ultima_carga": carga.strftime("%Y-%m-%d %H:%MZ"),
        "dias_de_atraso": atraso,
        "niveles": niveles,
        "cobertura": cobertura,
        "calidad": calidad_,
        "nota": " ".join(advertencias),
        "fuente": FUENTE_INA,
        "bajado": cache.sello(ruta),
    }
    tamano = _tamano(respuesta)
    if tamano > MAX_CARACTERES_INA:
        for otra in AGREGACIONES_INA[AGREGACIONES_INA.index(agregacion) + 1 :]:
            p, c = _resumir_ina(filas, ini, fin, otra, hoy_)
            if _tamano({**respuesta, "puntos": p, "cobertura": c}) <= MAX_CARACTERES_INA:
                raise ValueError(
                    f"con agregacion={agregacion!r} la respuesta tendría {tamano} caracteres (tope "
                    f"{MAX_CARACTERES_INA}): pedir agregacion={otra!r} o un rango más corto"
                )
        raise ValueError(f"la respuesta tendría {tamano} caracteres (tope {MAX_CARACTERES_INA}): acortar el rango")
    return respuesta
