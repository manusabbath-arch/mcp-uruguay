"""Balance hídrico de INIA-GRAS por grilla: IBH, ANR o PAD de la celda más cercana a un punto.

No son mediciones: es la salida de un modelo de balance hídrico diario para una pastura en crecimiento
sobre 179 celdas de unos 30 por 30 km. La fuente no declara umbrales de sequía, así que acá no se
clasifica ninguna celda como «en sequía» ni se inventa un corte: se devuelve el valor y su unidad.

El año en curso se publica con el último mes a medio cerrar. El lector lo separa en `meses_parciales`: acá
no va en `meses` y la `nota` dice cuál falta. Si no hay ningún mes cerrado, se rechaza. El año por defecto es
el último cerrado; el año en curso se pide explícito.
"""

from __future__ import annotations

from pathlib import Path
from typing import Literal, Optional

from typing_extensions import NotRequired, TypedDict
from uydatos import inia_grilla

from mcp_uruguay import cache


class _SinArchivoEnCatalogo(inia_grilla.GrillaInvalida):
    """El catálogo de INIA no ofrece el CSV de esa variable y año: lo distingue de un CSV mal formado."""


FUENTE_INIA_GRILLA = "INIA-GRAS, balance hídrico por grilla (IBH, ANR, PAD), catálogo de datos abiertos"

VariableGrilla = Literal["ibh", "anr", "pad"]

NOTA = (
    "Salida de un modelo de balance hídrico diario para una pastura en crecimiento, por celda de unos "
    "30 km: no es una medición en un campo. La fuente no declara umbrales de sequía y acá no se clasifica "
    "ninguna celda. IBH y PAD van de 0 a 100 (cuanto menor, más estrés hídrico en IBH); ANR es "
    "escurrimiento más excesos, en milímetros. `decadas` son las tres décadas del mes y `promedio` el "
    "valor mensual que publica la fuente, que pondera por días. La celda es la del centroide más cercano "
    "al punto pedido; a más de 40 km de toda celda el punto se rechaza."
)


class CeldaGrilla(TypedDict):
    """La celda de la grilla que se usó y a qué distancia quedó del punto pedido."""

    lat: float
    lon: float
    id: Optional[int]
    distancia_km: float


class DecadaBalance(TypedDict):
    """Una de las tres décadas del mes, con su número (1, 2 o 3) para no depender de la posición."""

    decada: int
    valor: float


class MesBalance(TypedDict):
    """Un mes de la celda. `promedio` es el valor mensual de la fuente; `decadas`, las tres del mes."""

    mes: str
    promedio: float
    decadas: list[DecadaBalance]


class BalanceHidrico(cache.Procedencia, TypedDict):
    """La respuesta de `balance_hidrico()`."""

    variable: str
    anio: int
    unidad: str
    celda: CeldaGrilla
    meses: list[MesBalance]
    nota: str
    fuente: str
    bajado: str
    copia_vencida: NotRequired[bool]
    aviso: NotRequired[str]


def balance_hidrico(lat: float, lon: float, variable: VariableGrilla = "ibh", anio: int = 0) -> BalanceHidrico:
    """El balance hídrico de INIA-GRAS en la celda más cercana a (`lat`, `lon`), mes a mes.

    `variable`: ibh (evapotranspiración real sobre potencial, 0 a 100), anr (escurrimiento y excesos,
    mm) o pad (agua disponible en el suelo, 0 a 100). `anio` por defecto es el último cerrado; el año en
    curso se pide explícito y trae solo los meses cerrados."""
    if variable not in inia_grilla.DATASETS:
        raise ValueError(f"variable {variable!r}: se espera ibh, anr o pad")
    if not -90 <= lat <= 90 or not -180 <= lon <= 180:
        raise ValueError(
            f"latitud {lat} / longitud {lon}: coordenadas imposibles (grados decimales, latitud primero; "
            "Uruguay está cerca de -33, -56)"
        )
    este_anio = cache.hoy().year
    if anio == 0:
        anio = este_anio - 1
    if anio > este_anio:
        raise ValueError(f"año {anio}: todavía no se publicó (estamos en {este_anio})")
    if anio < inia_grilla.PRIMER_ANIO:
        raise ValueError(f"año {anio}: la serie empieza en {inia_grilla.PRIMER_ANIO}")

    def bajar(destino: Path) -> Path:
        try:
            return inia_grilla.descargar(variable, anio, destino)
        except inia_grilla.GrillaInvalida as e:
            raise _SinArchivoEnCatalogo(str(e)) from e

    try:
        datos, ruta = cache.archivo(
            cache.directorio() / "inia_grilla" / f"{variable}_{anio}.csv",
            bajar,
            lambda p: inia_grilla.leer(p, variable, anio),
            cache.DIA,
        )
    except _SinArchivoEnCatalogo as e:
        # Variable y año ya se validaron arriba: lo que falta es el archivo en el catálogo de INIA.
        # Llega acá solo sin copia propia; con una, `cache.archivo` la sirve marcada como vencida.
        raise cache.SinDatos(
            f"INIA no publica hoy {variable.upper()} de {anio}: su catálogo no ofrece ese archivo. "
            f"El pedido es válido; otro año u otra variable pueden responder. Detalle: {e}"
        ) from e
    parciales = ", ".join(datos["meses_parciales"])
    if not datos["meses"]:
        raise ValueError(f"año {anio}: todavía no hay ningún mes cerrado ({parciales} está a medio publicar)")
    celda, distancia = inia_grilla.celda_mas_cercana(datos, lat, lon)
    return {
        "variable": variable,
        "anio": anio,
        "unidad": datos["unidad"],
        "celda": {
            "lat": celda["lat"],
            "lon": celda["lon"],
            "id": celda["id"],
            "distancia_km": round(distancia, 2),
        },
        "meses": [
            {
                "mes": mes,
                "promedio": round(celda["valores"][mes]["mes"], 1),
                "decadas": [{"decada": i, "valor": round(celda["valores"][mes][f"d{i}"], 1)} for i in (1, 2, 3)],
            }
            for mes in datos["meses"]
        ],
        "nota": NOTA + (f" {parciales} está a medio publicar y no se incluye." if parciales else ""),
        "fuente": FUENTE_INIA_GRILLA,
        "bajado": cache.sello(ruta),
    }
