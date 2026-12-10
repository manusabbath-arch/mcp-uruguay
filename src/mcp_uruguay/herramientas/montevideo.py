"""Montevideo: lo mas cercano a un punto, por capas de datos abiertos de la Intendencia."""

from __future__ import annotations

from typing import Optional

# En Python < 3.12, pydantic no arma el esquema de un `typing.TypedDict`: ver `territorio.py`.
from typing_extensions import NotRequired, TypedDict
from uydatos import espacios_culturales

from mcp_uruguay import cache
from mcp_uruguay.herramientas.comun import _cantidad, _coordenadas

FUENTE_ESPACIOS = "Intendencia de Montevideo, espacios culturales (catalogo de datos abiertos)"

# El archivo cambia pocas veces al mes (el recurso medido se modifico el 2026-12-08): una semana alcanza.
TTL_ESPACIOS = 7 * cache.DIA
MAXIMO_CANTIDAD = 20

#: Las capas que `cercania` conoce. Una capa nueva entra aca con su lector de `uydatos`.
CAPAS = ("cultura",)

_NOTA_CULTURA = (
    "Dice donde esta cada espacio, no que pasa hoy: no hay agenda ni horarios. Mas de siete de cada diez "
    "filas son espacios descentralizados (183 de 249 el 2026-12-10): sin `tipo`, lo mas cercano suele ser uno "
    "de esos y no una biblioteca o un museo. La distancia es en linea recta, no caminando."
)


class EspacioCercano(TypedDict):
    nombre: str
    tipo: str
    direccion: Optional[str]
    telefono: Optional[str]
    web: Optional[str]
    municipio: Optional[str]
    lat: float
    lon: float
    distancia_km: float


class Cercania(cache.Procedencia, TypedDict):
    """La respuesta de `cercania()`."""

    capa: str
    lat: float
    lon: float
    tipo: Optional[str]
    resultados: list[EspacioCercano]
    tipos_disponibles: list[str]
    nota: str
    fuente: str
    bajado: str
    copia_vencida: NotRequired[bool]
    aviso: NotRequired[str]


def _espacios() -> tuple[list[dict], str]:
    ruta = cache.directorio() / "montevideo" / "espacios_culturales.csv"
    # Sin `url`: la vigente se le pregunta al catalogo (red) y solo hace falta al bajar, no en cada llamada.
    filas, _ = cache.archivo(ruta, espacios_culturales.descargar, espacios_culturales.leer, TTL_ESPACIOS)
    return filas, cache.sello(ruta)


def cercania(lat: float, lon: float, capa: str = "cultura", tipo: Optional[str] = None, cantidad: int = 5) -> Cercania:
    if capa not in CAPAS:
        raise ValueError(f"capa {capa!r}: las que hay son {', '.join(CAPAS)}")
    _coordenadas(lat, lon)
    _cantidad(cantidad, MAXIMO_CANTIDAD)
    # Antes de la red: un pedido invalido no puede depender de que el catalogo responda.
    ec = espacios_culturales
    if not (ec.LAT_MIN <= lat <= ec.LAT_MAX and ec.LON_MIN <= lon <= ec.LON_MAX):
        raise ValueError(f"el punto ({lat}, {lon}) no es de Montevideo: esta capa solo cubre Montevideo")
    filas, bajado = _espacios()
    # `max_km` enorme: `cerca_de` recortaba por radio sin avisar y la lista parecia completa. La distancia
    # de cada resultado ya va en la respuesta.
    cercanos = ec.cerca_de(filas, lat, lon, cantidad, tipo, max_km=1000.0)
    elegido = cercanos[0][0]["tipo"] if tipo is not None else None
    return {
        "capa": capa,
        "lat": lat,
        "lon": lon,
        "tipo": elegido,
        "resultados": [
            {
                "nombre": f["nombre"],
                "tipo": f["tipo"],
                "direccion": f["direccion"],
                "telefono": f["telefono"],
                "web": f["web"],
                "municipio": f["municipio"],
                "lat": f["lat"],
                "lon": f["lon"],
                "distancia_km": round(km, 2),
            }
            for f, km in cercanos
        ],
        "tipos_disponibles": espacios_culturales.tipos(filas),
        "nota": _NOTA_CULTURA,
        "fuente": FUENTE_ESPACIOS,
        "bajado": bajado,
    }
