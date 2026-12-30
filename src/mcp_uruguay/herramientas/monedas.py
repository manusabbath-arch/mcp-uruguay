"""Monedas e índices de precios: BCU, IPC de Argentina e IPCA de Brasil, y la variación real."""

from __future__ import annotations

import math
from datetime import date, timedelta
from typing import Literal, Optional

# En Python < 3.12, pydantic no arma el esquema de un `typing.TypedDict`: el SDK se queda sin
# esquema de salida y la respuesta sin `structuredContent`. Medido en el CI de 3.10 y 3.11.
from typing_extensions import NotRequired, TypedDict
from uydatos import bcu, ibge, indec, ine_ipc
from uydatos import feriados as _feriados

from mcp_uruguay import cache
from mcp_uruguay.herramientas.alquileres import FUENTE_IPC
from mcp_uruguay.herramientas.comun import VariacionReal, _fecha_relativa, _mes, _orden, _pide_ultimo

Moneda = Literal["USD", "UI", "ARS", "BRL"]


MONEDAS: dict[str, int] = {"USD": 2225, "UI": 9800, "ARS": 501, "BRL": 1001}


SerieDolar = Literal["billete", "cable", "promedio_fondo"]


#: The dollar series of the BCU "cotizaciones interbancarias" table: BCU code and the name
#: `awsbcumonedas` returns for it (checked 2026-12-09). The BCU names them; it does not define them.
#: Code 2222 (DOLAR USA) belongs to the international arbitrage group and is left out.
SERIES_DOLAR: dict[str, tuple[int, str]] = {
    "billete": (2225, "DLS. USA BILLETE"),
    "cable": (2224, "DLS. USA CABLE"),
    "promedio_fondo": (2230, "DLS.PROMED.FONDO"),
}


# `bcu.descargar` rejects codes that `bcu.MONEDAS` does not declare, and uydatos (up to 0.22) only declares
# the billete. Declare the other two here until uydatos does; `setdefault` keeps its names if it does.
for _codigo_serie, _nombre_serie in SERIES_DOLAR.values():
    bcu.MONEDAS.setdefault(_codigo_serie, _nombre_serie)


FUENTE_BCU = "Banco Central del Uruguay, web service de cotizaciones (cotizaciones.bcu.gub.uy)"


FUENTE_INDEC = "INDEC, vía la API de series de tiempo de datos.gob.ar (serie 148.3_INIVELNAL_DICI_M_26)"


FUENTE_IBGE = "IBGE, API SIDRA, tabla 1737, variable 2266 (IPCA número-índice)"


class Cotizacion(cache.Procedencia, TypedDict):
    """La respuesta de `cotizacion()`."""

    moneda: str
    nombre_bcu: str
    fecha_pedida: str
    fecha_cotizacion: Optional[str]
    valor_en_pesos: Optional[float]
    nota: str
    fuente: str
    bajado: str
    copia_vencida: NotRequired[bool]
    aviso: NotRequired[str]


class MesBCU(TypedDict):
    """Una fila de `cotizacion_mensual()`: el promedio de un mes y cuantos dias entraron."""

    mes: str
    promedio: float
    dias: int
    completo: bool


class CotizacionMensual(cache.Procedencia, TypedDict):
    """La respuesta de `cotizacion_mensual()`."""

    moneda: str
    nombre_bcu: str
    meses: list[MesBCU]
    nota: str
    fuente: str
    bajado: str
    copia_vencida: NotRequired[bool]
    aviso: NotRequired[str]


class PesosConstantes(cache.Procedencia, TypedDict):
    """La respuesta de `pesos_constantes()`."""

    base: str
    indice: str
    montos_en_pesos_de_la_base: dict[str, float]
    indice_usado: dict[str, float]
    metodo: str
    fuente: str
    bajado: str
    copia_vencida: NotRequired[bool]
    aviso: NotRequired[str]


class PuntoIndice(TypedDict):
    """Un mes de una serie de precios: el indice, no la variacion."""

    periodo: str
    valor: float


class IpcArgentina(cache.Procedencia, TypedDict):
    """La respuesta de `ipc_argentina()`."""

    serie: str
    puntos: list[PuntoIndice]
    nota: str
    fuente: str
    bajado: str
    copia_vencida: NotRequired[bool]
    aviso: NotRequired[str]


class IpcaBrasil(cache.Procedencia, TypedDict):
    """La respuesta de `ipca_brasil()`."""

    serie: str
    puntos: list[PuntoIndice]
    nota: str
    fuente: str
    bajado: str
    copia_vencida: NotRequired[bool]
    aviso: NotRequired[str]


class IpcUruguay(cache.Procedencia, TypedDict):
    """La respuesta de `ipc_uruguay()`."""

    serie: str
    puntos: list[PuntoIndice]
    nota: str
    fuente: str
    bajado: str
    copia_vencida: NotRequired[bool]
    aviso: NotRequired[str]


MAX_MESES = 240


def _bcu_serie(*args, **kwargs):
    """Traduce el rechazo crudo del BCU a un motivo legible; el XML queda en `detalle_tecnico`.

    El web service devuelve `status 0, codigoerror 100` para meses que no publica (por ejemplo
    1990) y el lector lo rechaza con el nombre del archivo. Quien llama necesita saber que el BCU no
    publica esa fecha y qué probar, no un nombre de XML interno.
    """
    try:
        return cache.bcu_serie(*args, **kwargs)
    except bcu.BcuInvalido as e:
        texto = str(e)
        if "codigoerror" in texto or "sin datos" in texto:
            error = ValueError(
                "El BCU no publica cotización para el período pedido: su servicio rechazó el mes "
                "(status 0 o codigoerror). Probá un año posterior, pedí `cotizacion_mensual` o "
                "consultá `hoy` para ver la serie vigente."
            )
            error.detalle_tecnico = texto  # type: ignore[attr-defined]
            raise error from e
        raise


def _fin_de_mes(d: date) -> date:
    return (d.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)


def _codigo(moneda: str, serie_dolar: str = "billete") -> int:
    if moneda not in MONEDAS:
        raise ValueError(f"moneda {moneda!r}: las disponibles son {', '.join(MONEDAS)}")
    if serie_dolar not in SERIES_DOLAR:
        raise ValueError(f"serie_dolar {serie_dolar!r}: las válidas son {', '.join(SERIES_DOLAR)}")
    if moneda == "USD":
        return SERIES_DOLAR[serie_dolar][0]
    if serie_dolar != "billete":
        raise ValueError(f"serie_dolar {serie_dolar!r}: solo se elige con moneda USD, no con {moneda}")
    return MONEDAS[moneda]


def _tipo_de_dia(dia: date) -> str:
    """Qué se sabe del día pedido. No afirma que sea la causa de que falte la publicación."""
    if dia.year >= _feriados.ANIO_MINIMO:
        nombres = [f.nombre for f in _feriados.feriados_de(dia)]
        if nombres:
            return f"es feriado nacional ({' y '.join(nombres)})"
    if dia.weekday() >= 5:
        return "es sábado" if dia.weekday() == 5 else "es domingo"
    if dia.year < _feriados.ANIO_MINIMO:
        return "puede ser feriado o un día sin cotización"
    return "no es fin de semana ni feriado nacional"


def cotizacion(
    moneda: Moneda,
    fecha: str,
    hacia_atras: bool = False,
    hoy: Optional[date] = None,
    serie_dolar: SerieDolar = "billete",
) -> Cotizacion:
    hoy_ = hoy or cache.hoy()
    dia = _fecha_relativa(fecha, "fecha", hoy=hoy_)
    codigo = _codigo(moneda, serie_dolar)
    if dia > hoy_:
        raise ValueError(f"fecha {dia} es posterior a hoy ({hoy_}): el BCU no publica el futuro")
    desde = dia - timedelta(days=bcu.MAX_DIAS_ATRAS) if hacia_atras else dia
    serie, bajado = _bcu_serie(codigo, desde, dia, hoy=hoy_)
    valor = bcu.cotizacion_del_dia(serie, dia, hacia_atras=hacia_atras)
    if valor is None and dia == hoy_:
        # La cotización del día se publica durante la mañana: si todavía no está, se reintenta una vez
        # antes de responder. Un fallo de red en el reintento no tapa lo que ya se sabe.
        try:
            serie, bajado = _bcu_serie(codigo, desde, dia, hoy=hoy_, forzar=True)
        except (OSError, bcu.BcuInvalido):
            pass
        else:
            valor = bcu.cotizacion_del_dia(serie, dia, hacia_atras=hacia_atras)
    usada = next((d for d in sorted(serie, reverse=True) if d <= dia), None) if valor is not None else None
    if valor is None:
        if dia == hoy_:
            nota = (
                "El BCU publica la cotización del día durante la mañana: si a esta hora todavía no está, no es que "
                "falte el dato. Se reintentó la descarga; volver a consultar más tarde o pedir hacia_atras=true para "
                "usar el último día hábil previo."
            )
        else:
            nota = (
                f"Sin publicación ese día: {_tipo_de_dia(dia)}. "
                "Pedir hacia_atras=true para usar el último día hábil previo, hasta una semana."
                if not hacia_atras
                else f"Sin publicación en los {bcu.MAX_DIAS_ATRAS} días previos: falta el dato, no es un fin de semana."
            )
    elif usada != dia:
        nota = f"Se usó la cotización del {usada}, último día publicado antes del {dia}."
    else:
        nota = "Cotización publicada ese mismo día."
    return {
        "moneda": moneda,
        "nombre_bcu": bcu.MONEDAS[codigo],
        "fecha_pedida": dia.isoformat(),
        "fecha_cotizacion": usada.isoformat() if usada else None,
        "valor_en_pesos": valor,
        # Qué serie se usó es de esta llamada y va en la nota; el uso fiscal viaja como criterio
        # (`crit-cotizacion-fiscal-dgi`).
        "nota": nota + (f" Esta serie es la «{bcu.MONEDAS[codigo]}» del BCU." if moneda != "UI" else ""),
        "fuente": FUENTE_BCU,
        "bajado": bajado,
    }


def cotizacion_mensual(
    moneda: Moneda,
    desde: str = "",
    hasta: str = "",
    hoy: Optional[date] = None,
    serie_dolar: SerieDolar = "billete",
) -> CotizacionMensual:
    hoy_ = hoy or cache.hoy()
    inicio, fin = desde.strip(), hasta.strip()
    d = _mes(inicio, "desde") if inicio else None
    h = _mes(fin, "hasta") if fin else None
    if d is not None and h is not None:
        ini, fin_m = d, h
        _orden(ini, fin_m)
    elif d is None and h is None:
        fin_m = date(hoy_.year, hoy_.month, 1)
        ini = _mes_menos(fin_m, 12)  # el mes en curso y los doce anteriores
    elif d is not None:
        ini, fin_m = d, date(hoy_.year, hoy_.month, 1)
        _orden(ini, fin_m)
    else:
        fin_m = h
        ini = _mes_menos(fin_m, MAX_MESES - 1)  # el tramo consultable que termina en `hasta`
    if (fin_m.year - ini.year) * 12 + fin_m.month - ini.month >= MAX_MESES:
        raise ValueError(f"rango demasiado largo: hasta {MAX_MESES} meses por consulta")
    fin_dia = _fin_de_mes(fin_m)
    codigo = _codigo(moneda, serie_dolar)
    serie, bajado = _bcu_serie(codigo, ini, fin_dia, hoy=hoy_)
    meses = bcu.promedio_mensual(serie)
    for m in meses:
        m["completo"] = m["mes"] != f"{hoy_:%Y-%m}"
    return {
        "moneda": moneda,
        "nombre_bcu": bcu.MONEDAS[codigo],
        "meses": meses,
        "nota": "Promedio simple de los días publicados; `dias` dice cuántos. El mes en curso es parcial."
        + (
            " El peso argentino se publica con tres decimales (0,027): el promedio mensual puede moverse cerca "
            "de un 2 % por el redondeo."
            if moneda == "ARS"
            else ""
        )
        + (
            f" `hasta` {hasta} es posterior a hoy: la respuesta llega a {meses[-1]['mes']}."
            if meses and fin_dia > _fin_de_mes(hoy_)
            else ""
        ),
        "fuente": FUENTE_BCU,
        "bajado": bajado,
    }


def _ui_promedio(meses: list[date], hoy: Optional[date]) -> tuple[dict[str, float], str]:
    """La UI promedio de cada mes pedido, bajando solo esos meses.

    Comparar enero de 2020 con octubre de 2026 pedía el rango entero: 82 archivos mensuales bajados y
    citados en la procedencia (~14 KB) para usar dos. `bajado` es el de la copia que aportó el
    promedio más nuevo de los que entraron en el resultado, no el de la más vieja.
    """
    ui: dict[str, float] = {}
    sello_de_mes: dict[str, str] = {}
    for mes in sorted(set(meses)):
        serie, bajado = _bcu_serie(MONEDAS["UI"], mes, _fin_de_mes(mes), hoy=hoy)
        promedios = {f["mes"]: f["promedio"] for f in bcu.promedio_mensual(serie)}
        ui.update(promedios)
        if bajado:
            sello_de_mes[f"{mes:%Y-%m}"] = bajado
    # La copia que contiene el promedio más nuevo del resultado; si no hay ninguno, la leída más nueva.
    bajado_final = (
        sello_de_mes[max(ui)] if ui and max(ui) in sello_de_mes else max(sello_de_mes.values()) if sello_de_mes else ""
    )
    return ui, bajado_final


def _finito(valor: float, campo: str) -> float:
    """Rechaza un número que no es finito (NaN o infinito). El JSON no los transporta, pero una
    llamada directa o una serie corrupta sí: ``null`` en la respuesta no es un error visible."""
    if not math.isfinite(valor):
        raise ValueError(f"{campo}: {valor!r} no es un monto finito")
    return valor


def _resultado_finito(valor: float, campo: str) -> float:
    """Rechaza un resultado que se desbordó a infinito o quedó en NaN pese a una entrada finita.

    ``monto * UI(base)`` puede superar el máximo float aunque el monto entre bien: convertir ese
    ``inf`` en ``null`` (o dejarlo pasar) da una respuesta de éxito sin cifra. El rechazo lo convierte
    el decorador del servidor en un error de herramienta con este motivo.
    """
    if not math.isfinite(valor):
        raise ValueError(f"{campo}: el resultado no es representable como número finito ({valor!r})")
    return valor


def _pct(cociente: float, campo: str) -> float:
    """`(cociente - 1) * 100` redondeado a cuatro decimales, después de comprobar que el porcentaje
    cabe en un float. El cociente puede ser finito y aun así desbordar al multiplicarlo por 100
    (`(1e307 - 1) * 100 = inf`): se rechaza antes de redondear, que convertiría el `inf` en `None`."""
    porcentaje = (cociente - 1) * 100
    _resultado_finito(porcentaje, campo)
    return round(porcentaje, 4)


def _ipc_ine() -> tuple[dict[str, float], str]:
    """El IPC del total del país del INE como {AAAA-MM: índice}, el mismo archivo que lee `ajuste_alquiler`."""
    datos, ruta = cache.archivo(
        cache.directorio() / "ine" / "ipc.xlsx", ine_ipc.descargar, ine_ipc.leer, cache.DIA, url=ine_ipc.URL
    )
    return datos["indice"], cache.sello(ruta)


Deflactor = Literal["UI", "IPC"]


def _ultimo_mes(indice: str, hoy: Optional[date]) -> str:
    """El último mes con valor publicado de ese índice: el que se usa cuando se pide «ultimo».

    La UI se publica día a día y el mes en curso puede no tener ninguno: se miran los últimos 62 días
    (el mes en curso y los dos anteriores) y se toma el más nuevo con promedio. Las series del IPC se
    leen enteras, así que ahí el último es el máximo de la serie.
    """
    if indice == "UI":
        hoy_ = hoy or cache.hoy()
        serie, _ = _bcu_serie(MONEDAS["UI"], hoy_ - timedelta(days=62), hoy_, hoy=hoy_)
        meses = [f["mes"] for f in bcu.promedio_mensual(serie)]
        if not meses:
            raise ValueError(
                f"sin UI publicada entre {hoy_ - timedelta(days=62)} y {hoy_}: el BCU no devolvió ningún día"
            )
        return max(meses)
    valores, _, _ = _indice_mensual(indice, [], hoy)
    if not valores:
        raise ValueError(f"{indice}: la serie llegó vacía")
    return max(valores)


def _montos_validos(montos) -> dict[str, float]:
    """Acepta `{mes: monto}` o una lista `[{"mes": ..., "monto": ...}]` (o pares [mes, monto])."""
    if isinstance(montos, list):
        salida: dict[str, float] = {}
        for i, item in enumerate(montos):
            if isinstance(item, dict) and "mes" in item and "monto" in item:
                mes, monto = item["mes"], item["monto"]
            elif isinstance(item, (list, tuple)) and len(item) == 2:
                mes, monto = item
            else:
                raise ValueError(f"montos[{i}]: se espera {{'mes': 'AAAA-MM', 'monto': número}} o {{'AAAA-MM': monto}}")
            mes = str(mes)
            if mes in salida:
                raise ValueError(f"montos: el mes {mes} aparece dos veces; unir los montos en uno solo")
            salida[mes] = monto
        return salida
    if not isinstance(montos, dict):
        raise ValueError("montos: se espera {'AAAA-MM': pesos corrientes} o una lista de {'mes', 'monto'}")
    return montos


def pesos_constantes(
    montos: dict[str, float] | list[dict], base: str, hoy: Optional[date] = None, indice: Deflactor = "UI"
) -> PesosConstantes:
    if indice not in ("UI", "IPC"):
        raise ValueError(f"indice {indice!r}: se espera UI (Unidad Indexada del BCU) o IPC (INE)")
    montos = _montos_validos(montos)
    if not montos:
        raise ValueError("montos vacío: se espera {'AAAA-MM': pesos corrientes}")
    pedido_ultimo = _pide_ultimo(base)
    if pedido_ultimo:
        base = _ultimo_mes(indice, hoy)
    for mes, monto in montos.items():
        _mes(mes, "montos")
        _finito(monto, f"monto de {mes}")
    meses = sorted({*montos, base})
    _mes(base, "base")
    if indice == "UI":
        valores, bajado = _ui_promedio([_mes(m, "montos") for m in meses], hoy)
        convertidos = bcu.a_pesos_de(montos, base, valores)
        metodo = "monto x UI(base) / UI(mes), con la UI promedio de cada mes."
        fuente = FUENTE_BCU + " (Unidad Indexada, código 9800)"
    else:
        valores, bajado = _ipc_ine()
        faltan = [m for m in meses if m not in valores]
        if faltan:
            raise ValueError(
                f"sin IPC para {faltan}: el INE no publicó el IPC de ese mes (la serie va de {min(valores)} a "
                f"{max(valores)}). Para el mes en curso, la Unidad Indexada con `indice` UI"
            )
        convertidos = {m: v * valores[base] / valores[m] for m, v in montos.items()}
        metodo = "monto x IPC(base) / IPC(mes), con el IPC del total del país del INE (base octubre 2022 = 100)."
        fuente = FUENTE_IPC
    if pedido_ultimo:
        metodo = f"{metodo} La base se pidió como «ultimo» y se usó {base}, el último mes publicado."
    for mes, valor in convertidos.items():
        _resultado_finito(valor, f"conversión de {mes}")
    return {
        "base": base,
        "indice": indice,
        "montos_en_pesos_de_la_base": {m: round(v, 2) for m, v in convertidos.items()},
        "indice_usado": {m: valores[m] for m in meses},
        "metodo": metodo,
        "fuente": fuente,
        "bajado": bajado,
    }


def _recortar(serie: list[dict], desde: str, hasta: str) -> list[dict]:
    return [p for p in serie if desde <= p["periodo"] <= hasta]


def _fuera_de_serie(serie: list[dict], desde: str, hasta: str) -> str:
    """El agregado a la nota cuando el rango pedido sale de lo publicado, por cualquiera de los extremos."""
    periodos = [p["periodo"] for p in serie]
    if not periodos:
        return ""
    primero, ultimo = min(periodos), max(periodos)
    antes = f" La serie publicada arranca en {primero}: lo anterior no está." if desde < primero else ""
    return antes + (f" La serie publicada llega a {ultimo}: lo posterior no está." if hasta > ultimo else "")


def _validar_rango_mensual(desde: str, hasta: str) -> None:
    _orden(_mes(desde, "desde"), _mes(hasta, "hasta"))


def ipc_argentina(desde: str, hasta: str) -> IpcArgentina:
    _validar_rango_mensual(desde, hasta)
    serie, ruta = cache.archivo(cache.directorio() / "indec_ipc.json", indec.descargar, indec.leer, cache.DIA)
    puntos = _recortar(serie, desde, hasta)
    return {
        "serie": "IPC nacional de Argentina, base diciembre 2016 = 100",
        "puntos": puntos,
        "nota": "Es un índice, no una inflación. La variación entre dos meses es índice(b)/índice(a) - 1."
        + _fuera_de_serie(serie, desde, hasta),
        "fuente": FUENTE_INDEC,
        "bajado": cache.sello(ruta),
    }


def ipca_brasil(desde: str, hasta: str) -> IpcaBrasil:
    _validar_rango_mensual(desde, hasta)
    serie, ruta = cache.archivo(cache.directorio() / "ibge_ipca.json", ibge.descargar, ibge.leer, cache.DIA)
    puntos = _recortar(serie, desde, hasta)
    return {
        "serie": "IPCA de Brasil, número-índice, base diciembre 1993 = 100",
        "puntos": puntos,
        "nota": "Es un índice, no una inflación. La variación entre dos meses es índice(b)/índice(a) - 1."
        + _fuera_de_serie(serie, desde, hasta),
        "fuente": FUENTE_IBGE,
        "bajado": cache.sello(ruta),
    }


def ipc_uruguay(desde: str = "", hasta: str = "") -> IpcUruguay:
    """El IPC del total del país del INE, como índice mensual (base octubre 2022 = 100).

    Sin fechas devuelve el último mes publicado; con las dos, el rango inclusivo. Con un solo
    extremo, el que falta se completa con el inicio o el fin publicado de la planilla. Un rango
    invertido o un rango sin ningún mes publicado se rechazan con el motivo."""
    inicio, fin = desde.strip(), hasta.strip()
    d = _mes(inicio, "desde") if inicio else None
    h = _mes(fin, "hasta") if fin else None
    if d is not None and h is not None:
        _orden(d, h)
        inicio, fin = d.strftime("%Y-%m"), h.strftime("%Y-%m")
    serie, bajado = _ipc_ine()
    if not serie:
        raise ValueError("IPC del INE: la planilla llegó sin ningún mes")
    cobertura = f"{min(serie)} a {max(serie)}"
    if d is None and h is None:
        ultimo = max(serie)
        puntos = [{"periodo": ultimo, "valor": serie[ultimo]}]
    else:
        if d is None:
            d = _mes(min(serie), "desde")
        if h is None:
            h = _mes(max(serie), "hasta")
        inicio, fin = d.strftime("%Y-%m"), h.strftime("%Y-%m")
        puntos = [{"periodo": mes, "valor": serie[mes]} for mes in sorted(serie) if inicio <= mes <= fin]
        if not puntos:
            raise ValueError(
                f"sin IPC del INE entre {inicio} y {fin}: la planilla va de {cobertura}. No se estiman meses."
            )
    return {
        "serie": "IPC del total del país, base octubre 2022 = 100",
        "puntos": puntos,
        "nota": (
            "Es un índice, no una inflación: la variación entre dos meses es índice(b)/índice(a) - 1, y no es "
            f"una variación publicada por el INE. La planilla va de {cobertura}; un mes que falta no se interpola."
        ),
        "fuente": FUENTE_IPC,
        "bajado": bajado,
    }


INDICES = {
    "UI": ("pesos uruguayos", "Unidad Indexada promedio del mes, BCU"),
    "IPC": ("pesos uruguayos", "IPC del total del país (INE), base octubre 2022 = 100"),
    "IPC_AR": ("pesos argentinos", "IPC nacional de Argentina, INDEC"),
    "IPCA_BR": ("reales", "IPCA de Brasil, IBGE"),
}


def _indice_mensual(indice: str, meses: list[str], hoy: Optional[date]) -> tuple[dict[str, float], str, str]:
    if indice == "UI":
        ui, bajado = _ui_promedio([_mes(m, "mes") for m in meses], hoy)
        return ui, bajado, FUENTE_BCU
    if indice == "IPC":
        serie, bajado = _ipc_ine()
        return serie, bajado, FUENTE_IPC
    if indice == "IPC_AR":
        serie, ruta = cache.archivo(cache.directorio() / "indec_ipc.json", indec.descargar, indec.leer, cache.DIA)
        return {p_["periodo"]: p_["valor"] for p_ in serie}, cache.sello(ruta), FUENTE_INDEC
    if indice == "IPCA_BR":
        serie, ruta = cache.archivo(cache.directorio() / "ibge_ipca.json", ibge.descargar, ibge.leer, cache.DIA)
        return {p_["periodo"]: p_["valor"] for p_ in serie}, cache.sello(ruta), FUENTE_IBGE
    raise ValueError(f"indice {indice!r}: {', '.join(INDICES)}")


def variacion_real(
    monto_inicial: float,
    mes_inicial: str,
    monto_final: float,
    mes_final: str,
    indice: Literal["UI", "IPC", "IPC_AR", "IPCA_BR"] = "UI",
    hoy: Optional[date] = None,
) -> VariacionReal:
    _finito(monto_inicial, "monto_inicial")
    _finito(monto_final, "monto_final")
    if monto_inicial <= 0:
        raise ValueError(
            f"monto_inicial {monto_inicial}: tiene que ser positivo. Con cero la variación no está definida y con un "
            "negativo el porcentaje cambia de signo y no se puede leer como suba o baja."
        )
    if monto_final < 0:
        raise ValueError(f"monto_final {monto_final}: no puede ser negativo (cero sí: es una caída del 100%)")
    if indice not in INDICES:
        raise ValueError(f"indice {indice!r}: {', '.join(INDICES)}")
    pedido_ultimo = _pide_ultimo(mes_final)
    if pedido_ultimo:
        mes_final = _ultimo_mes(indice, hoy)
    _orden(_mes(mes_inicial, "mes_inicial"), _mes(mes_final, "mes_final"), ("mes_inicial", "mes_final"))
    valores, bajado, fuente = _indice_mensual(indice, [mes_inicial, mes_final], hoy)
    faltan = [m for m in (mes_inicial, mes_final) if m not in valores]
    if faltan:
        ultimo = max(valores) if valores else "ninguno"
        raise ValueError(
            f"sin {indice} para {faltan}: todavía no se publicó o está fuera de la serie (último: {ultimo})"
        )
    factor = valores[mes_final] / valores[mes_inicial]
    nominal = monto_final / monto_inicial
    moneda, descripcion = INDICES[indice]
    _resultado_finito(factor, "inflación del período")
    _resultado_finito(nominal, "variación nominal")
    real = nominal / factor
    _resultado_finito(real, "variación real")
    en_final = monto_inicial * factor
    _resultado_finito(en_final, "monto en moneda final")
    return {
        "variacion_nominal_pct": _pct(nominal, "variación nominal"),
        "inflacion_del_periodo_pct": _pct(factor, "inflación del período"),
        "variacion_real_pct": _pct(real, "variación real"),
        "monto_inicial_en_moneda_final": round(en_final, 2),
        "moneda": moneda,
        "indice": {mes_inicial: valores[mes_inicial], mes_final: valores[mes_final], "descripcion": descripcion},
        "nota": (
            "real = (final / inicial) / (índice final / índice inicial) - 1. monto_inicial_en_moneda_final es lo "
            f"que valdría el monto inicial en {moneda} de {mes_final}. Con la UI, el mes en curso usa los días "
            "publicados hasta hoy."
            + (
                f" El mes final se pidió como «ultimo» y se usó {mes_final}, el último publicado de ese índice."
                if pedido_ultimo
                else ""
            )
        ),
        "fuente": fuente,
        "bajado": bajado,
    }


# --- serie genérica -----------------------------------------------------------------------------------

_CODIGOS_SERIE: dict[str, int] = {
    "USD": 2225,
    "USD_cable": 2224,
    "UI": 9800,
    "UR": 9900,
    "ARS": 501,
    "BRL": 1001,
}
_INDICADORES_IPC = ("IPC", "IPC_AR", "IPCA_BR")
INDICADORES_SERIE = tuple(_CODIGOS_SERIE) + _INDICADORES_IPC
MAX_MESES_SERIE = 240
MAX_DIAS_SERIE = 400


class PuntoSerie(TypedDict):
    periodo: str
    valor: float


class Serie(cache.Procedencia, TypedDict):
    """La respuesta de `serie()`: una serie mensual o diaria con su unidad y fuente."""

    indicador: str
    nombre: str
    unidad: str
    agregacion: str
    puntos: list[PuntoSerie]
    nota: str
    fuente: str
    bajado: str
    copia_vencida: NotRequired[bool]
    aviso: NotRequired[str]


def _mes_menos(mes: date, n: int) -> date:
    total = mes.year * 12 + (mes.month - 1) - n
    return date(total // 12, total % 12 + 1, 1)


def serie(
    indicador: str = "USD",
    desde: str = "",
    hasta: str = "",
    agregacion: str = "mensual",
    hoy: Optional[date] = None,
) -> Serie:
    """Serie genérica de una cotización del BCU o de un índice de precios, mensual o diaria.

    `indicador`: USD, USD_cable, UI, UR, ARS, BRL (BCU) o IPC, IPC_AR, IPCA_BR (índices). Mensual por
    defecto; `desde`/`hasta` en AAAA-MM, o AAAA-MM-DD con `agregacion="diaria"` (solo BCU). Sin fechas,
    los últimos 24 meses; con un solo extremo, el otro se completa con el inicio o el fin de la serie.
    Es el sustrato para calcular tendencias y deflactar; `cotizacion_mensual`, `pesos_constantes` y
    `ajuste_alquiler` siguen siendo los atajos para sus casos.
    """
    if indicador not in INDICADORES_SERIE:
        raise ValueError(f"indicador {indicador!r}: los disponibles son {', '.join(INDICADORES_SERIE)}")
    if agregacion not in ("mensual", "diaria"):
        raise ValueError(f"agregacion {agregacion!r}: se espera mensual o diaria")
    hoy_ = hoy or cache.hoy()
    if indicador in _INDICADORES_IPC:
        if agregacion == "diaria":
            raise ValueError(f"{indicador} es mensual: no hay serie diaria de ese índice")
        valores, bajado, fuente = _indice_mensual(indicador, [], hoy)
        meses = sorted(valores)
        if not meses:
            raise ValueError(f"{indicador}: la serie llegó vacía")
        pedido_ultimo = _pide_ultimo(hasta)
        if not desde.strip() and not hasta.strip():
            ini_s, fin_s = meses[-min(24, len(meses))], meses[-1]
        else:
            ini_s = meses[0] if not desde.strip() else _mes(desde, "desde").strftime("%Y-%m")
            fin_s = meses[-1] if (not hasta.strip() or pedido_ultimo) else _mes(hasta, "hasta").strftime("%Y-%m")
            if ini_s > fin_s:
                raise ValueError(f"desde {ini_s} es posterior a hasta {fin_s}")
            if ini_s < meses[0] or fin_s > meses[-1]:
                raise ValueError(
                    f"la serie {indicador} va de {meses[0]} a {meses[-1]}: fuera de ese rango la fuente no "
                    "publica y no se estima"
                )
        if (int(fin_s[:4]) - int(ini_s[:4])) * 12 + int(fin_s[5:7]) - int(ini_s[5:7]) + 1 > MAX_MESES_SERIE:
            raise ValueError(f"rango demasiado largo: hasta {MAX_MESES_SERIE} meses por consulta")
        puntos = [{"periodo": m, "valor": valores[m]} for m in meses if ini_s <= m <= fin_s]
        if not puntos:
            raise ValueError(f"sin valores de {indicador} entre {ini_s} y {fin_s}")
        nombre = INDICES[indicador][1]
        return {
            "indicador": indicador,
            "nombre": nombre,
            "unidad": "índice",
            "agregacion": "mensual",
            "puntos": puntos,
            "nota": "Índice de la fuente, no variación porcentual: la inflación se calcula entre dos puntos. "
            "`IPC` es el total del país del INE (base octubre 2022 = 100); IPC_AR e IPCA_BR son índices nacionales.",
            "fuente": fuente,
            "bajado": bajado,
        }
    codigo = _CODIGOS_SERIE[indicador]
    if agregacion == "diaria":
        fin = _fecha_relativa(hasta, "hasta", hoy=hoy_) if hasta.strip() else hoy_
        ini = _fecha_relativa(desde, "desde", hoy=hoy_, ultimo=fin) if desde.strip() else fin - timedelta(days=30)
        _orden(ini, fin)
        if (fin - ini).days >= MAX_DIAS_SERIE:
            raise ValueError(
                f"rango demasiado largo en diaria: hasta {MAX_DIAS_SERIE} días por consulta; usar agregacion='mensual'"
            )
        datos, bajado = _bcu_serie(codigo, ini, fin, hoy=hoy_)
        puntos = [{"periodo": d.isoformat(), "valor": v} for d, v in sorted(datos.items())]
        if not puntos:
            raise ValueError(f"sin cotizaciones de {indicador} entre {ini} y {fin}")
        return {
            "indicador": indicador,
            "nombre": bcu.MONEDAS[codigo],
            "unidad": "pesos uruguayos por unidad",
            "agregacion": "diaria",
            "puntos": puntos,
            "nota": "Cotización diaria tal como la publica el BCU; fines de semana y feriados no tienen fila. "
            "Un día sin publicación no es cero.",
            "fuente": FUENTE_BCU,
            "bajado": bajado,
        }
    if hasta.strip() and not _pide_ultimo(hasta):
        fin_m = _mes(hasta, "hasta")
    elif hasta.strip() and _pide_ultimo(hasta):
        fin_m = date(hoy_.year, hoy_.month, 1)
    elif not hasta.strip() and desde.strip():
        fin_m = date(hoy_.year, hoy_.month, 1)
    else:
        fin_m = date(hoy_.year, hoy_.month, 1)
    if desde.strip():
        if _pide_ultimo(desde):
            raise ValueError("desde='ultimo' no tiene sentido: omitir `desde` para usar los últimos 24 meses")
        ini_m = _mes(desde, "desde")
    else:
        ini_m = _mes_menos(fin_m, 23)
    _orden(ini_m, fin_m)
    cuantos = (fin_m.year - ini_m.year) * 12 + fin_m.month - ini_m.month + 1
    if cuantos > MAX_MESES_SERIE:
        raise ValueError(f"{cuantos} meses: hasta {MAX_MESES_SERIE} por consulta; acortar el rango")
    datos, bajado = _bcu_serie(codigo, ini_m, _fin_de_mes(fin_m), hoy=hoy_)
    meses = bcu.promedio_mensual(datos)
    puntos = [{"periodo": m["mes"], "valor": m["promedio"]} for m in meses]
    if not puntos:
        raise ValueError(
            f"sin cotizaciones de {indicador} entre {ini_m:%Y-%m} y {fin_m:%Y-%m}: el BCU no publicó esos meses"
        )
    return {
        "indicador": indicador,
        "nombre": bcu.MONEDAS[codigo],
        "unidad": "pesos uruguayos por unidad (promedio mensual simple)",
        "agregacion": "mensual",
        "puntos": puntos,
        "nota": "Promedio simple de los días publicados de cada mes; el mes en curso puede ser parcial. "
        "Para la serie diaria usar agregacion='diaria'.",
        "fuente": FUENTE_BCU,
        "bajado": bajado,
    }
