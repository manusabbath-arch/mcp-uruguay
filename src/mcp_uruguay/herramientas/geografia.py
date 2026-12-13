"""Capas geográficas oficiales: cuencas, áreas protegidas, playas, balnearios, aguas navegables y asentamientos."""

from __future__ import annotations

from pathlib import Path
from typing import Optional, Union

# En Python < 3.12, pydantic no arma el esquema de un `typing.TypedDict`: ver `territorio.py`.
from typing_extensions import NotRequired, TypedDict
from uydatos import capas, limites

from mcp_uruguay import cache
from mcp_uruguay.herramientas.comun import _cantidad, _coordenadas, _sin_tildes

# Las capas cambian con años de distancia (la de asentamientos es de 2014): 30 días alcanzan.
TTL_CAPAS = 30 * cache.DIA
MAXIMO_ELEMENTOS = 100
#: Uruguay con margen: fuera de este rectángulo (o con latitud y longitud cruzadas) se rechaza.
_LAT = (-37.5, -29.0)
_LON = (-60.0, -50.0)

_DEPARTAMENTOS = (
    "Artigas",
    "Canelones",
    "Cerro Largo",
    "Colonia",
    "Durazno",
    "Flores",
    "Florida",
    "Lavalleja",
    "Maldonado",
    "Montevideo",
    "Paysandú",
    "Río Negro",
    "Rivera",
    "Rocha",
    "Salto",
    "San José",
    "Soriano",
    "Tacuarembó",
    "Treinta y Tres",
)

FUENTES_CAPAS = {
    "cuencas": "DINAGUA, cuencas hidrográficas (ambiente.gub.uy)",
    "areas_protegidas": "Ministerio de Ambiente, áreas protegidas (ambiente.gub.uy)",
    "playas": "Ministerio de Ambiente, playas (ambiente.gub.uy)",
    "planos_balnearios": "MTOP, planos de fraccionamiento de balnearios (geoservicios.mtop.gub.uy)",
    "cursos_navegables": "MTOP, cursos de agua navegables y flotables (geoservicios.mtop.gub.uy)",
    "lagunas": "MTOP, lagunas públicas (geoservicios.mtop.gub.uy)",
    "asentamientos": "PMB, asentamientos irregulares, capa 2014 publicada por el MIDES (mapas.mides.gub.uy)",
}

_NOTAS = {
    "cuencas": (
        "El código de una cuenca tiene tantos dígitos como su nivel y los primeros son los de la cuenca que la "
        "contiene."
    ),
    "areas_protegidas": (
        "No todas están ingresadas al SNAP: mirar `estado`. El ingreso más reciente de la capa es del 2023-09-19."
    ),
    "playas": "Es el punto que publica el Ministerio, no el largo de la playa ni si está habilitada para bañarse.",
    "planos_balnearios": (
        "Son planos de fraccionamiento registrados entre 1912 y 2016, agrupados por balneario: que un balneario "
        "figure no dice que hoy exista, esté habitado o tenga servicios. La capa cubre 5 departamentos (Canelones, "
        "Maldonado, Rocha, San José y Colonia)."
    ),
    "cursos_navegables": "Son los declarados navegables o flotables, no todos los ríos y arroyos del país.",
    "lagunas": "Son las lagunas declaradas públicas, no todas las lagunas del país.",
    "asentamientos": (
        "Es la foto de 2014: NO es la situación actual. No sirve para contar los asentamientos ni los hogares de hoy."
    ),
}


class Punto(TypedDict):
    lat: float
    lon: float


class ElementoCapa(TypedDict):
    nombre: str
    codigo: Optional[int]
    departamento: Optional[str]
    datos: dict[str, Union[str, int, float, None]]
    centro_aproximado: Punto
    adentro: Optional[bool]
    distancia_km: Optional[float]


class CapaGeografica(cache.Procedencia, TypedDict):
    """La respuesta de `capa_geografica()`."""

    capa: str
    total: int
    resultados: list[ElementoCapa]
    url_geojson: str
    nota: str
    fuente: str
    bajado: str
    copia_vencida: NotRequired[bool]
    aviso: NotRequired[str]


class CuencaDelPunto(TypedDict):
    gran_cuenca: Optional[str]
    tramo: Optional[str]
    codigo: Optional[int]
    area_km2: Optional[float]
    nota: str


_leidas: dict[tuple[str, float], list[dict]] = {}


def _leer(capa: str, ruta: Path) -> list[dict]:
    """`capas.leer`, con un solo tipo de rechazo: `uydatos` 0.22.7 suelta `KeyError`, `TypeError` o un
    `ValueError` sin motivo ante una geometría rota, y quien llama no puede atrapar eso como dato malo."""
    try:
        return capas.leer(capa, ruta)
    except capas.CapasInvalido:
        raise
    except (KeyError, IndexError, TypeError, ValueError):
        raise capas.CapasInvalido(f"capa {capa}: un elemento tiene una geometría que no se puede leer") from None


def _capa(capa: str) -> tuple[list[dict], str]:
    """Una capa de `uydatos.capas`, de la caché y leída una sola vez por copia."""
    ruta = cache.directorio() / "capas" / f"{capa}.geojson"
    url = capas.CAPAS[capa]["url"]
    if cache.vencido(ruta, TTL_CAPAS):
        cache.archivo(ruta, lambda p: capas.descargar(capa, p), lambda p: _leer(capa, p), TTL_CAPAS, url=url)
    clave = (capa, ruta.stat().st_mtime)
    # La referencia se toma una vez: las llamadas corren en hilos y otra puede vaciar el diccionario.
    elementos = _leidas.get(clave)
    if elementos is None:
        if len(_leidas) > 4:  # la de nivel 5 pesa 8 MB en disco: no se acumulan las once en memoria
            _leidas.clear()
        elementos = _leidas[clave] = _leer(capa, ruta)
    cache.anotar_lectura(ruta, url)
    return elementos, cache.sello(ruta)


def cuenca_del_punto(lat: float, lon: float) -> CuencaDelPunto:
    """La gran cuenca (nivel 1) y el tramo (nivel 3) en que cae un punto.

    Levanta `OSError` o `DatosInvalidos` si no se pudieron bajar o leer las capas: quien llama decide."""
    grandes, _ = _capa("cuencas_1")
    tramos, _ = _capa("cuencas_3")
    grande = limites.ubicar(grandes, lat, lon)
    tramo = limites.ubicar(tramos, lat, lon)
    return {
        "gran_cuenca": grande["nombre"] if grande else None,
        "tramo": tramo["nombre"] if tramo else None,
        "codigo": tramo["codigo"] if tramo else None,
        "area_km2": tramo["datos"]["area_km2"] if tramo else None,
        "nota": (
            "Cuencas de DINAGUA: gran_cuenca es la de nivel 1; tramo, codigo y area_km2 son de la de nivel 3."
            if grande or tramo
            else "El punto no cae en ninguna cuenca de la capa (mar, río limítrofe o fuera de Uruguay)."
        ),
    }


def _vertices(e: dict) -> list[tuple[float, float]]:
    if "punto" in e:
        return [e["punto"]]
    if "lineas" in e:
        return [p for linea in e["lineas"] for p in linea]
    # Todos los anillos: desde adentro de un hueco, el borde más cercano es el del hueco.
    return [p for poli in e["poligonos"] for anillo in poli for p in anillo]


def _distancia(e: dict, lat: float, lon: float) -> tuple[Optional[bool], float]:
    """(adentro, km). `adentro` es None en puntos y líneas; la distancia es al vértice más cercano."""
    adentro = limites.contiene(e, lat, lon) if "poligonos" in e else None
    if adentro:
        return True, 0.0
    return adentro, min(limites.distancia_km(lat, lon, y, x) for x, y in _vertices(e))


def _por_balneario(elementos: list[dict]) -> list[dict]:
    """Un elemento por balneario y departamento, con la cantidad de planos y sus fechas."""
    grupos: dict[tuple[str, str], list[dict]] = {}
    for e in elementos:
        grupos.setdefault((e["nombre"], e["departamento"] or ""), []).append(e)
    salida = []
    for (nombre, departamento), planos in grupos.items():
        fechas = sorted(p["datos"]["fecha_registro"] for p in planos if p["datos"]["fecha_registro"])
        salida.append(
            {
                "codigo": None,
                "nombre": nombre,
                "departamento": departamento or None,
                "datos": {
                    "planos": len(planos),
                    "primer_registro": fechas[0] if fechas else None,
                    "ultimo_registro": fechas[-1] if fechas else None,
                },
                "bbox": (
                    min(p["bbox"][0] for p in planos),
                    min(p["bbox"][1] for p in planos),
                    max(p["bbox"][2] for p in planos),
                    max(p["bbox"][3] for p in planos),
                ),
                "poligonos": [poli for p in planos for poli in p["poligonos"]],
            }
        )
    return salida


def capa_geografica(
    capa: str,
    nombre: str = "",
    departamento: str = "",
    lat: Optional[float] = None,
    lon: Optional[float] = None,
    cantidad: int = 20,
) -> CapaGeografica:
    if capa not in capas.CAPAS:
        raise ValueError(f"capa {capa!r}: las que hay son {', '.join(capas.CAPAS)}")
    _cantidad(cantidad, MAXIMO_ELEMENTOS)
    if (lat is None) != (lon is None):
        raise ValueError("`lat` y `lon` van juntas: un punto necesita las dos")
    if lat is not None and lon is not None:
        _coordenadas(lat, lon)
        if not (_LAT[0] <= lat <= _LAT[1] and _LON[0] <= lon <= _LON[1]):
            raise ValueError(
                f"el punto ({lat}, {lon}) está fuera de Uruguay. En Uruguay la latitud va de -30 a -35 y la "
                "longitud de -53 a -58."
            )
    pedido, buscado = _sin_tildes(departamento), _sin_tildes(nombre)
    # `_sin_tildes` descarta lo que no es latino: un filtro que queda vacío no puede volverse «sin filtro».
    for campo, escrito, queda in (("nombre", nombre, buscado), ("departamento", departamento, pedido)):
        if escrito.strip() and not queda:
            raise ValueError(f"{campo} {escrito!r}: no tiene letras ni números que buscar")
    if pedido:
        if not capas.CAPAS[capa]["departamento"]:
            con = ", ".join(n for n, c in capas.CAPAS.items() if c["departamento"])
            raise ValueError(f"la capa {capa} no trae departamento; lo traen: {con}. Usar `lat` y `lon`")
        validos = {_sin_tildes(d): d for d in _DEPARTAMENTOS}
        if pedido not in validos:
            raise ValueError(f"departamento {departamento!r}: los que hay son {', '.join(validos.values())}")

    elementos, bajado = _capa(capa)
    if capa == "planos_balnearios":
        elementos = _por_balneario(elementos)
    elegidos = [
        e
        for e in elementos
        if (not buscado or buscado in _sin_tildes(e["nombre"]))
        and (not pedido or _sin_tildes(e["departamento"] or "") == pedido)
    ]
    if lat is not None and lon is not None:
        medidos = sorted(((e, *_distancia(e, lat, lon)) for e in elegidos), key=lambda m: m[2])
    else:
        elegidos.sort(key=lambda e: (e["departamento"] or "", e["codigo"] or 0, e["nombre"]))
        medidos = [(e, None, None) for e in elegidos]

    familia = "cuencas" if capa.startswith("cuencas_") else capa
    notas = [
        _NOTAS[familia],
        "centro_aproximado es el centro del rectángulo que contiene al elemento, no un centroide. Las geometrías "
        "completas están en url_geojson.",
    ]
    if lat is not None:
        notas.append("distancia_km es en línea recta al vértice más cercano; 0 si el punto está adentro.")
    if not medidos:
        notas.append(
            "Ningún elemento de la capa cumple el filtro: eso no dice que no exista en el país, solo que la capa "
            "no lo trae."
        )
    return {
        "capa": capa,
        "total": len(medidos),
        "resultados": [
            {
                "nombre": e["nombre"],
                "codigo": e["codigo"],
                "departamento": e["departamento"],
                "datos": e["datos"],
                "centro_aproximado": {
                    "lat": round((e["bbox"][1] + e["bbox"][3]) / 2, 5),
                    "lon": round((e["bbox"][0] + e["bbox"][2]) / 2, 5),
                },
                "adentro": adentro,
                "distancia_km": None if km is None else round(km, 2),
            }
            for e, adentro, km in medidos[:cantidad]
        ],
        "url_geojson": capas.CAPAS[capa]["url"],
        "nota": " ".join(notas),
        "fuente": FUENTES_CAPAS[familia],
        "bajado": bajado,
    }


__all__ = [
    "FUENTES_CAPAS",
    "CapaGeografica",
    "CuencaDelPunto",
    "ElementoCapa",
    "capa_geografica",
    "cuenca_del_punto",
]
