"""Contrato de datos v1.0: las series de valores del remoto descritas, con la misma forma.

`procedencia` dice de dónde salió la respuesta. `contrato_datos` dice qué es cada número: en qué unidad,
de qué período, si la fuente lo publica así o lo calculó el servidor, y si es provisorio o definitivo. La
lista para leer está en `CONTRATO.md`.

La forma es por serie, no valor por valor (decisión del 2026-12-18): una serie apunta a sus valores dentro
de la respuesta y declara una vez lo que comparten. Copiar cada valor con sus campos multiplicaba la
respuesta (`clima` puede traer 400 días con cinco variables), y la mayoría de los números del remoto son
agregados del servidor, que así quedan marcados en `calculo` en vez de pasar por publicados.

    serie              qué se mide
    valores_en         dónde están los valores (ruta, ver `leer`)
    periodos_en        dónde está el período de cada valor, o `None`
    periodo            el período de todos los valores, si es uno solo, o `None`
    unidad             la unidad, o `None`
    unidad_en          dónde está la unidad, cuando la trae la respuesta, o `None`
    estado             provisorio, definitivo o revisado, si la fuente lo dice, o `None`
    fecha_publicacion  cuándo lo publicó la fuente (de `procedencia`), o `None`
    url_fuente         la URL que repite la consulta (de `procedencia`), o `None`
    calculo            cómo lo obtuvo el servidor; `None` es que la fuente lo publica así
    faltantes          {campo: motivo} de cada campo que quedó sin saber

La regla es la de `contrato`: declarar, no arreglar. Una unidad que la respuesta no trae no se supone.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Callable, Optional, Union

from typing_extensions import NotRequired, TypedDict

VERSION = "1.0"
ESTADOS = ("provisorio", "definitivo", "revisado")

_SIN_ESTADO = "la fuente no publica si el valor es provisorio, definitivo o revisado"
_SIN_UNIDAD = "la respuesta no trae la unidad y el servidor no la supone"

Texto = Union[str, Callable[[dict, dict], Optional[str]], None]


class SerieDatos(TypedDict):
    serie: str
    valores_en: str
    periodos_en: Optional[str]
    periodo: Optional[str]
    unidad: Optional[str]
    unidad_en: Optional[str]
    estado: Optional[str]
    fecha_publicacion: Optional[str]
    url_fuente: Optional[str]
    calculo: Optional[str]
    faltantes: dict[str, str]


class ContratoDatos(TypedDict):
    version: str
    series: list[SerieDatos]
    sin_valores: NotRequired[str]


_TRAMO = re.compile(r"^([^.\[\]{}]+)((?:\[\]|\[\d+\]|\{\}|\{\d+\}|\{clave\})*)$")
_SUFIJO = re.compile(r"\[\]|\[\d+\]|\{\}|\{\d+\}|\{clave\}")


def _aplicar(sufijo: str, valor: Any) -> list[Any]:
    """Lo que da un sufijo sobre un valor: `[]` y `{}` lo recorren, `[N]` y `{N}` toman uno, `{clave}` las claves."""
    if sufijo == "[]":
        return list(valor) if isinstance(valor, list) else []
    if sufijo == "{}":
        return list(valor.values()) if isinstance(valor, dict) else []
    if sufijo == "{clave}":
        return list(valor.keys()) if isinstance(valor, dict) else []
    n = int(sufijo[1:-1])
    elementos = valor if sufijo[0] == "[" and isinstance(valor, list) else None
    if sufijo[0] == "{" and isinstance(valor, dict):
        elementos = list(valor.values())
    return [elementos[n]] if elementos is not None and n < len(elementos) else []


def leer(resultado: Any, ruta: str) -> list[Any]:
    """Los valores de `ruta` en la respuesta. `a.b` entra en un objeto, `a[]` recorre una lista y `a[2]`
    toma su elemento 2 (desde 0); `a{}` toma los valores de un diccionario, `a{2}` su valor 2 (en el orden
    de la respuesta) y `a{clave}` sus claves. Los sufijos se encadenan: `a{0}[]` recorre la lista que es el
    primer valor de `a`. Un `null` al final de la ruta conserva su lugar, para que valores y períodos sigan
    alineados; un tramo del medio que falta no aporta nada."""
    actuales = [resultado]
    partes = ruta.split(".")
    for i, parte in enumerate(partes):
        tramo = _TRAMO.match(parte)
        if tramo is None:
            raise ValueError(
                f"ruta {ruta!r}: el tramo {parte!r} no es un nombre seguido de [], [N], {{}}, {{N}} o {{clave}}"
            )
        nombre, sufijos = tramo.group(1), _SUFIJO.findall(tramo.group(2))
        ultima_simple = i == len(partes) - 1 and not sufijos
        siguientes: list[Any] = []
        for actual in actuales:
            valor = actual.get(nombre) if isinstance(actual, dict) else None
            if valor is None:
                if ultima_simple and isinstance(actual, dict):
                    siguientes.append(None)
                continue
            valores = [valor]
            for sufijo in sufijos:
                valores = [x for v in valores for x in _aplicar(sufijo, v)]
            siguientes.extend(valores)
        actuales = siguientes
    return actuales


@dataclass(frozen=True)
class Serie:
    """Lo que se sabe de una serie de una herramienta. Los textos pueden depender de la respuesta."""

    serie: Texto
    valores_en: str
    fuente: Union[str, Callable[[dict, dict], str]]  # una clave de `contrato.FUENTES`
    periodos_en: Optional[str] = None
    periodo: Texto = None
    unidad: Texto = None
    unidad_en: Texto = None
    calculo: Texto = None
    estado: Optional[str] = None
    motivo_unidad: str = _SIN_UNIDAD
    motivo_periodo: str = "la respuesta no trae el período de estos valores"


def _texto(valor: Texto, r: dict, a: dict) -> Optional[str]:
    return valor(r, a) if callable(valor) else valor


def _fuente(clave: str) -> Any:
    """La fuente fija de `contrato`. Se importa al usarla: `cache` importa este módulo por sus tipos."""
    from mcp_uruguay import contrato

    return contrato.FUENTES[clave]


def _bloque_de(procedencia: list[dict], clave: str) -> Optional[dict]:
    nombre = _fuente(clave).fuente
    return next((b for b in procedencia if isinstance(b, dict) and b.get("fuente") == nombre), None)


def _describir_serie(s: Serie, r: dict, a: dict, procedencia: list[dict]) -> SerieDatos:
    faltantes: dict[str, str] = {}
    periodo = _texto(s.periodo, r, a)
    if s.periodos_en is None and periodo is None:
        faltantes["periodo"] = s.motivo_periodo
    unidad = _texto(s.unidad, r, a)
    unidad_en = _texto(s.unidad_en, r, a)
    if unidad is None and unidad_en is None:
        faltantes["unidad"] = s.motivo_unidad
    if s.estado is None:
        faltantes["estado"] = _SIN_ESTADO
    clave = s.fuente(r, a) if callable(s.fuente) else s.fuente
    bloque = _bloque_de(procedencia, clave) or {}
    motivos = bloque.get("faltantes") or {}
    publicado, url = bloque.get("publicado"), bloque.get("url")
    if publicado is None:
        faltantes["fecha_publicacion"] = motivos.get("publicado") or _fuente(clave).motivo_publicado
    if url is None:
        faltantes["url_fuente"] = motivos.get("url") or _fuente(clave).motivo_url
    return {
        "serie": _texto(s.serie, r, a) or s.valores_en,
        "valores_en": s.valores_en,
        "periodos_en": s.periodos_en,
        "periodo": periodo,
        "unidad": unidad,
        "unidad_en": unidad_en,
        "estado": s.estado,
        "fecha_publicacion": publicado,
        "url_fuente": url,
        "calculo": _texto(s.calculo, r, a),
        "faltantes": faltantes,
    }


@dataclass(frozen=True)
class Especificacion:
    series: tuple[Serie, ...] = ()
    sin_valores: str = "la respuesta no trae valores numéricos de una fuente"
    # Series que dependen de la respuesta: una por columna o por parámetro, para no mezclar magnitudes.
    por_respuesta: Optional[Callable[[dict, dict], tuple[Serie, ...]]] = None


def _rango(r: dict, _: dict) -> Optional[str]:
    return f"{r['desde']}/{r['hasta']}" if r.get("desde") and r.get("hasta") else None


# --- Monedas e índices ----------------------------------------------------------------------------------

_UNIDAD_INDICE = {
    "UI": "UYU por UI (promedio del mes)",
    "IPC": "índice, base octubre 2022 = 100",
}
_UNIDAD_ALQUILER = {"ipc": "índice, base octubre 2022 = 100", "cra": "coeficiente, sin unidad"}


_FUENTE_VARIACION = {"UI": "bcu", "IPC": "ine_ipc", "IPC_AR": "indec", "IPCA_BR": "ibge"}


def _fuente_variacion(_: dict, a: dict) -> str:
    return _FUENTE_VARIACION.get(a.get("indice", "UI"), "bcu")


def _mes_del_indice(r: dict, i: int) -> Optional[str]:
    """El mes `i` (0 inicial, 1 final) que la respuesta usó de verdad: las claves de `indice`, no lo pedido."""
    meses = [k for k in (r.get("indice") or {}) if k != "descripcion"]
    return meses[i] if i < len(meses) else None


def _rango_variacion(r: dict, _: dict) -> Optional[str]:
    inicial, final = _mes_del_indice(r, 0), _mes_del_indice(r, 1)
    return f"{inicial}/{final}" if inicial and final else None


def _indice_alquiler(r: dict, _: dict) -> str:
    return "ine_ipc" if r.get("indice") == "ipc" else "impo_valores"


def _serie_alquiler(extremo: str) -> Serie:
    return Serie(
        serie=lambda r, a: f"{str(r.get('indice', '')).upper()}, valor {extremo}",
        valores_en=f"valor_{extremo}.valor",
        periodos_en=f"valor_{extremo}.mes",
        fuente=_indice_alquiler,
        unidad=lambda r, a: _UNIDAD_ALQUILER.get(r.get("indice", "")),
        unidad_en=lambda r, a: f"valor_{extremo}.moneda" if (r.get(f"valor_{extremo}") or {}).get("moneda") else None,
        motivo_unidad="la fuente no dio la moneda de este valor",
    )


def _series_de_reservas(r: dict) -> tuple[Serie, ...]:
    """Una serie por parámetro de cada reserva: cota y volumen no se mezclan. Los nombres de la fuente
    llevan punto (`H.obs`), así que la ruta toma el parámetro por su posición en `parametros`."""
    return tuple(
        Serie(
            serie=f"parámetro {parametro}, {reserva.get('nombre')}",
            valores_en=f"reservas[{i}].parametros{{{j}}}[].valor",
            periodos_en=f"reservas[{i}].parametros{{{j}}}[].fecha",
            fuente="dinagua",
            motivo_unidad="la fuente no publica la unidad de los parámetros de las reservas",
        )
        for i, reserva in enumerate(r.get("reservas") or [])
        if isinstance(reserva, dict) and isinstance(reserva.get("parametros"), dict)
        for j, parametro in enumerate(reserva["parametros"])
    )


def _series_de_inumet(r: dict, a: dict) -> tuple[Serie, ...]:
    """Una serie por columna: la dirección y la intensidad del viento no se mezclan."""
    lugar = r.get("estacion") or a.get("estacion")
    return tuple(
        Serie(
            serie=f"{r.get('variable') or a.get('variable')}, columna {s.get('columna')}, {lugar}",
            valores_en=f"series[{i}].dias[].valor",
            periodos_en=f"series[{i}].dias[].fecha",
            fuente="inumet",
            calculo=f"{s.get('agregacion')} del día local (UTC-3); null si el día está incompleto",
        )
        for i, s in enumerate(r.get("series") or [])
        if isinstance(s, dict)
    )


ESPECIFICACIONES: dict[str, Especificacion] = {
    "cotizacion": Especificacion(
        (
            Serie(
                serie=lambda r, a: r.get("nombre_bcu"),
                valores_en="valor_en_pesos",
                periodos_en="fecha_cotizacion",
                unidad=lambda r, a: f"UYU por {r['moneda']}" if r.get("moneda") else None,
                fuente="bcu",
            ),
        )
    ),
    "cotizacion_mensual": Especificacion(
        (
            Serie(
                serie=lambda r, a: r.get("nombre_bcu"),
                valores_en="meses[].promedio",
                periodos_en="meses[].mes",
                unidad=lambda r, a: f"UYU por {r['moneda']}" if r.get("moneda") else None,
                fuente="bcu",
                calculo=(
                    "promedio de las cotizaciones diarias que el BCU publicó en el mes (`dias`); "
                    "`completo` false es un mes sin cerrar"
                ),
            ),
        )
    ),
    "pesos_constantes": Especificacion(
        (
            Serie(
                serie=lambda r, a: f"{r.get('indice', 'UI')} usado",
                valores_en="indice_usado{}",
                periodos_en="indice_usado{clave}",
                unidad=lambda r, a: _UNIDAD_INDICE.get(r.get("indice", "UI")),
                fuente=lambda r, a: "ine_ipc" if r.get("indice") == "IPC" else "bcu",
                calculo=lambda r, a: (
                    "promedio mensual de la UI diaria del BCU" if r.get("indice", "UI") == "UI" else None
                ),
            ),
            Serie(
                serie=lambda r, a: f"montos en pesos de {r.get('base')}",
                valores_en="montos_en_pesos_de_la_base{}",
                periodos_en="montos_en_pesos_de_la_base{clave}",
                unidad=lambda r, a: f"UYU de {r['base']}" if r.get("base") else None,
                fuente=lambda r, a: "ine_ipc" if r.get("indice") == "IPC" else "bcu",
                calculo=lambda r, a: f"lo calcula el servidor: {r.get('metodo') or 'ver `metodo`'}",
            ),
        )
    ),
    "ajuste_alquiler": Especificacion(
        (
            _serie_alquiler("inicial"),
            _serie_alquiler("final"),
            Serie(
                serie="factor de ajuste",
                valores_en="factor",
                periodo=_rango,
                unidad="coeficiente, sin unidad",
                fuente=_indice_alquiler,
                calculo=lambda r, a: f"lo calcula el servidor: {r.get('formula') or 'valor final / valor inicial'}",
            ),
            Serie(
                serie="variación del período",
                valores_en="variacion_pct",
                periodo=_rango,
                unidad="%",
                fuente=_indice_alquiler,
                calculo="lo calcula el servidor: (factor − 1) × 100",
            ),
            Serie(
                serie="monto ajustado",
                valores_en="monto_ajustado",
                periodo=lambda r, a: r.get("hasta"),
                unidad="UYU",
                fuente=_indice_alquiler,
                calculo=lambda r, a: f"lo calcula el servidor: monto × {r.get('formula') or 'factor'}",
            ),
        )
    ),
    "feriados": Especificacion(
        tuple(
            Serie(
                serie=f"días {nombre} en el rango",
                valores_en=f"dias_habiles.{campo}",
                periodo=_rango,
                unidad="días",
                fuente="feriados",
                calculo="lo cuenta el servidor, con los dos extremos incluidos",
            )
            for campo, nombre in (
                ("lunes_a_viernes", "de lunes a viernes"),
                ("sin_ningun_feriado", "hábiles sin ningún feriado"),
                ("sin_feriados_pagos", "hábiles sin feriados pagos"),
            )
        ),
        sin_valores="con `anio` devuelve la lista de feriados, sin valores numéricos",
    ),
    # --- Agua y agro ------------------------------------------------------------------------------------
    "calidad_agua": Especificacion(
        tuple(
            Serie(
                serie=f"{extremo} de las mediciones exactas de cada parámetro (nombre en `parametro`)",
                valores_en=f"trimestres[].numericos[].{campo}",
                periodos_en=None,
                unidad_en="trimestres[].numericos[].unidad",
                fuente="ose",
                calculo=f"{extremo} de los análisis del trimestre que no son un límite de detección",
                motivo_periodo="el trimestre es el de la fila de `trimestres` que contiene el valor",
            )
            for extremo, campo in (("mínimo", "min_exacto"), ("máximo", "max_exacto"))
        ),
        sin_valores="sin `localidad` devuelve la lista de localidades, sin valores",
    ),
    "clima": Especificacion(
        (
            *(
                Serie(
                    serie=f"{nombre}, estación INIA Salto Grande",
                    valores_en=f"dias[].{campo}",
                    periodos_en="dias[].fecha",
                    unidad=unidad,
                    fuente="inia",
                    calculo=calculo,
                )
                for campo, nombre, unidad, calculo in (
                    ("tmax", "temperatura máxima", "°C", None),
                    ("tmin", "temperatura mínima", "°C", None),
                    ("lluvia_mm", "lluvia", "mm", None),
                    ("anomalia_tmax", "anomalía de la máxima", "°C", "diferencia con la normal 1971-2025"),
                    ("anomalia_tmin", "anomalía de la mínima", "°C", "diferencia con la normal 1971-2025"),
                )
            ),
            *(
                Serie(
                    serie=f"{nombre}, estación INIA Salto Grande",
                    valores_en=f"periodos[].{campo}",
                    periodos_en="periodos[].periodo",
                    unidad=unidad,
                    fuente="inia",
                    calculo=calculo,
                )
                for campo, nombre, unidad, calculo in (
                    ("lluvia_mm", "lluvia del período", "mm", "suma de la lluvia diaria; null si falta un día"),
                    ("tmax_media", "media de las máximas", "°C", "promedio de las máximas diarias"),
                    ("tmin_media", "media de las mínimas", "°C", "promedio de las mínimas diarias"),
                )
            ),
            Serie(
                serie="tendencia de la temperatura, estación INIA Salto Grande",
                valores_en="tendencia_c_por_decada{}.por_decada",
                periodo=lambda r, a: r.get("periodo"),
                unidad="°C por década",
                fuente="inia",
                calculo="pendiente de las medias anuales, con su error estándar",
            ),
        )
    ),
    "nivel_rio": Especificacion(
        (
            *(
                Serie(
                    serie=f"altura H, {nombre} del día",
                    valores_en=f"dias[].{campo}",
                    periodos_en="dias[].dia",
                    fuente="ctm",
                    calculo=f"{nombre} de las lecturas del día (cada 15 minutos); `parcial` si faltan",
                )
                for campo, nombre in (("min", "mínimo"), ("media", "media"), ("max", "máximo"))
            ),
            Serie(
                serie="altura H, última lectura",
                valores_en="ultima_lectura.H",
                periodos_en="ultima_lectura.fecha",
                fuente="ctm",
            ),
        )
    ),
    "nivel_rio_comparado": Especificacion(
        (
            Serie(
                serie="altura H media de la ventana actual",
                valores_en="actual.media",
                periodo=lambda r, a: _rango(r.get("actual") or {}, a),
                fuente="ctm",
                calculo="media de las lecturas de la ventana",
            ),
            Serie(
                serie="altura H media de la misma ventana en años anteriores",
                valores_en="anios_anteriores[].media",
                periodos_en="anios_anteriores[].anio",
                fuente="ctm",
                calculo="media de las lecturas de los mismos días de cada año",
            ),
        )
    ),
    "nivel_rio_ina": Especificacion(
        tuple(
            Serie(
                serie=lambda r, a, n=nombre: f"{r.get('variable', '')} {n} del período, {r.get('escala', '')}".strip(),
                valores_en=f"puntos[].{campo}",
                periodos_en="puntos[].periodo",
                unidad=lambda r, a: r.get("unidad"),
                fuente="ina",
                calculo=calculo,
            )
            for campo, nombre, calculo in (
                ("min", "mínimo", "mínimo de las lecturas del período"),
                ("media", "media", "media de las medias diarias del período"),
                ("max", "máximo", "máximo de las lecturas del período"),
            )
        )
    ),
    "rios_del_pais": Especificacion(
        (
            Serie(
                serie="última lectura de cada estación",
                valores_en="estaciones[].ultima.valor",
                periodos_en="estaciones[].ultima.fecha",
                unidad_en="estaciones[].unidad",
                fuente="dinagua",
            ),
            *(
                Serie(
                    serie=f"{nombre} diario de cada estación",
                    valores_en=f"estaciones[].por_dia[].{campo}",
                    periodos_en="estaciones[].por_dia[].fecha",
                    unidad_en="estaciones[].unidad",
                    fuente="dinagua",
                    calculo=f"{nombre} de las lecturas del día",
                )
                for campo, nombre in (("media", "media"), ("minimo", "mínimo"), ("maximo", "máximo"))
            ),
        ),
        sin_valores="no hay estaciones ni reservas con lecturas en la respuesta",
        por_respuesta=lambda r, a: _series_de_reservas(r),
    ),
    "observaciones_inumet": Especificacion(
        sin_valores="solo con `variable` devuelve la cobertura de cada estación, sin valores",
        por_respuesta=lambda r, a: _series_de_inumet(r, a),
    ),
    "balance_hidrico": Especificacion(
        (
            Serie(
                serie=lambda r, a: (
                    f"{r.get('variable') or a.get('variable') or 'balance hídrico'}, celda INIA-GRAS "
                    "(salida de un modelo, no una medición)"
                ),
                valores_en="meses[].promedio",
                periodos_en="meses[].mes",
                unidad=lambda r, a: r.get("unidad"),
                fuente="inia_grilla",
            ),
        )
    ),
    "precio_tierra": Especificacion(
        (
            Serie(
                serie=lambda r, a: f"precio por hectárea, {r.get('tipo') or ''}".strip(", "),
                valores_en="anios[].precio_usd_ha",
                periodos_en="anios[].anio",
                unidad=lambda r, a: r.get("unidad_del_precio"),
                fuente="diea_tierra",
                calculo="lo calcula el servidor: `monto_usd` sobre `hectareas` del año",
            ),
            *(
                Serie(
                    serie=nombre,
                    valores_en=f"anios[].{campo}",
                    periodos_en="anios[].anio",
                    unidad=unidad,
                    fuente="diea_tierra",
                    calculo=(
                        "lo suma el servidor: los semestres y los contratos sin semestre del año y, sin "
                        "`departamento`, todos los departamentos"
                    ),
                )
                for campo, nombre, unidad in (
                    ("contratos", "contratos", "contratos"),
                    ("hectareas", "superficie", "hectáreas"),
                    ("monto_usd", "monto", "USD corrientes"),
                )
            ),
        )
    ),
    "stock_ganadero": Especificacion(
        tuple(
            Serie(
                serie=nombre,
                valores_en=f"anios[].{campo}",
                periodos_en="anios[].anio",
                unidad="miles de cabezas",
                fuente="diea_existencias",
                calculo="lo suma el servidor: sin `departamento`, los 19 departamentos",
            )
            for campo, nombre in (("vacunos_miles", "vacunos"), ("ovinos_miles", "ovinos"))
        )
    ),
    "remision_leche": Especificacion(
        tuple(
            Serie(
                serie=nombre,
                valores_en=f"meses[].{campo}",
                periodos_en="meses[].mes",
                unidad=unidad,
                fuente="inale_leche",
            )
            for campo, nombre, unidad in (
                ("litros", "leche remitida a planta", "litros"),
                ("solidos_kg", "sólidos remitidos", "kg"),
                ("grasa", "grasa", "fracción, no porcentaje"),
                ("proteina", "proteína", "fracción, no porcentaje"),
            )
        )
    ),
    "poder_compra_leche": Especificacion(
        tuple(
            Serie(
                serie=nombre,
                valores_en=f"meses[].{campo}",
                periodos_en="meses[].mes",
                unidad=unidad,
                fuente="inale_poder_compra",
            )
            for campo, nombre, unidad in (
                ("poder_compra_pesos_2014", "poder de compra en pesos, base 2014", "índice, marzo 2014 = 100"),
                ("poder_compra_pesos_2024", "poder de compra en pesos, base 2024", "índice, marzo 2024 = 100"),
                ("poder_compra_usd_2014", "poder de compra en dólares, base 2014", "índice, marzo 2014 = 100"),
                ("poder_compra_usd_2024", "poder de compra en dólares, base 2024", "índice, marzo 2024 = 100"),
            )
        )
    ),
    "precio_industria_lactea": Especificacion(
        tuple(
            Serie(
                serie=nombre,
                valores_en=f"meses[].{campo}",
                periodos_en="meses[].mes",
                unidad=unidad,
                fuente="inale_industria",
            )
            for campo, nombre, unidad in (
                ("tipo_cambio", "tipo de cambio", "pesos por dólar"),
                ("promedio_usd", "precio promedio de la industria en dólares", "US$ por litro de leche equivalente"),
                ("promedio_pesos", "precio promedio de la industria en pesos", "$ por litro de leche equivalente"),
                ("interno_usd", "precio mercado interno en dólares", "US$ por litro de leche equivalente"),
                ("interno_pesos", "precio mercado interno en pesos", "$ por litro de leche equivalente"),
                ("exportacion_usd", "precio de exportación en dólares", "US$ por litro de leche equivalente"),
                ("exportacion_pesos", "precio de exportación en pesos", "$ por litro de leche equivalente"),
            )
        )
    ),
    # --- Kit fiscal del perfil contador ---------------------------------------------------------------------
    "tasas_dgi": Especificacion(
        (
            Serie(
                serie=lambda r, a: f"tasa de interés de la DGI, {r.get('serie') or a.get('serie') or 'mora'}",
                valores_en="puntos[].tasa",
                periodos_en="puntos[].periodo",
                unidad_en="unidad",
                fuente="dgi_tasas",
            ),
        )
    ),
    "variacion_real": Especificacion(
        (
            *(
                Serie(
                    serie=f"índice del mes {extremo}",
                    valores_en=f"indice{{{i}}}",
                    periodo=lambda r, a, i=i: _mes_del_indice(r, i),
                    unidad=lambda r, a: _UNIDAD_INDICE.get(a.get("indice", "UI")),
                    fuente=_fuente_variacion,
                    calculo=lambda r, a: (
                        "promedio mensual de la UI diaria del BCU" if a.get("indice", "UI") == "UI" else None
                    ),
                )
                for i, extremo in ((0, "inicial"), (1, "final"))
            ),
            *(
                Serie(
                    serie=nombre,
                    valores_en=campo,
                    periodo=_rango_variacion,
                    unidad=unidad,
                    unidad_en="moneda" if unidad is None else None,
                    fuente=_fuente_variacion,
                    calculo=calculo,
                )
                for campo, nombre, unidad, calculo in (
                    ("variacion_nominal_pct", "variación nominal", "%", "lo calcula el servidor: final / inicial − 1"),
                    (
                        "inflacion_del_periodo_pct",
                        "inflación del período",
                        "%",
                        "lo calcula el servidor: índice final / índice inicial − 1",
                    ),
                    (
                        "variacion_real_pct",
                        "variación real",
                        "%",
                        "lo calcula el servidor: (final / inicial) / (índice final / índice inicial) − 1",
                    ),
                    (
                        "monto_inicial_en_moneda_final",
                        "monto inicial en moneda del mes final",
                        None,
                        "lo calcula el servidor: monto inicial × índice final / índice inicial",
                    ),
                )
            ),
        )
    ),
    "vencimientos_dgi": Especificacion(
        sin_valores=("son fechas del calendario de la DGI; `dias_para_vencer` lo cuenta el servidor desde `hoy`")
    ),
    # --- Sin valores numéricos de una fuente --------------------------------------------------------------
    "validar_documento": Especificacion(sin_valores="es una comprobación del dígito verificador, sin valores"),
    "semana": Especificacion(sin_valores="es un cálculo de calendario, sin valores"),
    "que_puedo_consultar": Especificacion(sin_valores="es una guía de uso, sin valores"),
    "buscar_datasets_catalogo": Especificacion(sin_valores="son metadatos del catálogo, sin valores"),
    "recursos_catalogo": Especificacion(sin_valores="son archivos de un dataset, sin valores"),
    "avisos_inumet": Especificacion(sin_valores="son textos de avisos, sin valores"),
    "estaciones_cercanas": Especificacion(
        sin_valores="es un catálogo de estaciones; `distancia_km` la calcula el servidor y `ultimo_dato` es una fecha"
    ),
}


def describir(herramienta: str, resultado: dict, argumentos: dict, procedencia: list[dict]) -> ContratoDatos:
    """El bloque `contrato_datos` de una respuesta: las series cuyos valores están en ella."""
    especificacion = ESPECIFICACIONES[herramienta]
    dinamicas = especificacion.por_respuesta(resultado, argumentos) if especificacion.por_respuesta else ()
    series = [
        _describir_serie(s, resultado, argumentos, procedencia)
        for s in (*especificacion.series, *dinamicas)
        if any(v is not None for v in leer(resultado, s.valores_en))
    ]
    if series:
        return {"version": VERSION, "series": series}
    return {"version": VERSION, "series": [], "sin_valores": especificacion.sin_valores}
