"""Ambiente: los avisos de INUMET y los ríos y embalses de todo el país (DINAGUA)."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Literal, Optional

# En Python < 3.12, pydantic no arma el esquema de un `typing.TypedDict`: el SDK se queda sin
# esquema de salida y la respuesta sin `structuredContent`. Medido en el CI de 3.10 y 3.11.
from typing_extensions import NotRequired, TypedDict
from uydatos import dinagua, inumet_avisos

from mcp_uruguay import cache
from mcp_uruguay.herramientas.comun import _cantidad, _coordenadas

FUENTE_AVISOS = "INUMET, avisos meteorológicos vigentes, inumet.gub.uy/tiempo/avisos"
FUENTE_DINAGUA = "DINAGUA (Ministerio de Ambiente), Observatorio Hidrológico, ambiente.gub.uy/dinagua-obh"

#: El sitio de INUMET sirve con `max-age=60`: cinco minutos alcanzan para no pegarle por cada pregunta y un
#: aviso nuevo llega rápido.
TTL_AVISOS = 5 * 60
#: Las lecturas son de cada 15 minutos a cada 3 horas según el proveedor, y la API trae unos 6 días.
TTL_DINAGUA = 30 * 60
MAX_ESTACIONES = 25
#: Cu\u00e1ntos d\u00edas de la serie acumulada se pueden pedir de una vez (la respuesta trae un resumen por d\u00eda).
MAX_DIAS_SERIE = 400
#: Cuánto se aleja de «24 horas antes» una lectura para valer como la de ayer a esa hora (los proveedores
#: publican cada 15 minutos a cada 3 horas).
TOLERANCIA_24H = timedelta(hours=3)


# --- avisos de INUMET ----------------------------------------------------------------------------------


class AvisoInumet(TypedDict):
    emitido: str
    vence: str
    vigente: bool
    titulo: str
    parrafos: list[str]


class AvisosInumet(cache.Procedencia, TypedDict):
    """La respuesta de `avisos_inumet()`."""

    hoy: str
    vigentes: int
    vencidos: NotRequired[int]
    incluir_vencidos: NotRequired[bool]
    avisos: list[AvisoInumet]
    nota: str
    fuente: str
    bajado: str
    copia_vencida: NotRequired[bool]
    aviso: NotRequired[str]


def avisos_inumet(hoy: Optional[date] = None, incluir_vencidos: bool = False) -> AvisosInumet:
    hoy_ = hoy or cache.hoy()
    ruta = cache.directorio() / "inumet_avisos" / "avisos.json"
    avisos, ruta = cache.archivo(ruta, inumet_avisos.descargar, inumet_avisos.leer, TTL_AVISOS, url=inumet_avisos.URL)
    vigentes = {id(a) for a in inumet_avisos.vigentes(avisos, hoy_)}
    mostrados = avisos if incluir_vencidos else [a for a in avisos if id(a) in vigentes]
    vencidos = len(avisos) - len(vigentes)
    return {
        "hoy": hoy_.isoformat(),
        "vigentes": len(vigentes),
        "vencidos": vencidos,
        "incluir_vencidos": incluir_vencidos,
        "avisos": [
            {
                "emitido": a["emitido"].isoformat(),
                "vence": a["vence"].isoformat(),
                "vigente": id(a) in vigentes,
                "titulo": a["titulo"],
                "parrafos": a["parrafos"],
            }
            for a in mostrados
        ],
        "nota": (
            "Son los avisos que INUMET publica en este momento, sin histórico. `vence` es una fecha sin hora: "
            "la hora, si la hay, está en el texto. Una lista vacía es lo que el sitio publica, no una garantía "
            "de buen tiempo, y esto no reemplaza el aviso oficial de INUMET ni los de emergencias. No se "
            "deducen zonas, umbrales ni colores que el aviso no diga."
            + (
                f" Avisos vencidos en la lista: {vencidos}. Activos son solo los de `vigente: true`."
                if (vencidos := len(avisos) - len(vigentes))
                else ""
            )
        ),
        "fuente": FUENTE_AVISOS,
        "bajado": cache.sello(ruta),
    }


# --- ríos y embalses de DINAGUA ------------------------------------------------------------------------


class LecturaHidro(TypedDict):
    fecha: str
    hora: str
    valor: float


class DiaHidro(TypedDict):
    """Un día de la ventana. El primero y el último están cortados: mirar `lecturas`."""

    fecha: str
    media: Optional[float]
    minimo: Optional[float]
    maximo: Optional[float]
    lecturas: int


class EstacionHidro(TypedDict):
    proveedor: str
    nombre: str
    id: str
    lat: Optional[float]
    lon: Optional[float]
    distancia_km: NotRequired[float]
    unidad: str
    ultima: Optional[LecturaHidro]
    dias_de_atraso: Optional[int]
    variacion_24h: Optional[float]
    minimo: Optional[float]
    maximo: Optional[float]
    lecturas: int
    con_valor: int
    por_dia: list[DiaHidro]


class PuntoReserva(TypedDict):
    fecha: str
    valor: Optional[float]


class Reserva(TypedDict):
    id: str
    nombre: str
    ultima: dict[str, Optional[PuntoReserva]]
    parametros: dict[str, list[PuntoReserva]]


class Ventana(TypedDict):
    desde: Optional[str]
    hasta: Optional[str]


class RiosDelPais(cache.Procedencia, TypedDict):
    """La respuesta de `rios_del_pais()`: estaciones o reservas, según `variable`."""

    variable: str
    encontradas: int
    estaciones: list[EstacionHidro]
    reservas: list[Reserva]
    ventana: Ventana
    conflictos: int
    sin_dato: int
    nota: str
    fuente: str
    bajado: str
    huecos: NotRequired[list[str]]
    copia_vencida: NotRequired[bool]
    aviso: NotRequired[str]


def _instante(lectura: dict) -> datetime:
    return datetime.fromisoformat(f"{lectura['fecha']}T{lectura['hora']}")


def _variacion_24h(lecturas: list[dict]) -> Optional[float]:
    """La última lectura menos la más cercana a 24 horas antes, si hay una dentro de la tolerancia."""
    if not lecturas:
        return None
    ultima = lecturas[-1]
    objetivo = _instante(ultima) - timedelta(hours=24)
    previa = min(lecturas, key=lambda x: abs(_instante(x) - objetivo))
    if abs(_instante(previa) - objetivo) > TOLERANCIA_24H:
        return None
    return round(ultima["valor"] - previa["valor"], 3)


def _por_dia(lecturas: list[dict]) -> list[DiaHidro]:
    dias: dict[str, list[Optional[float]]] = {}
    for x in lecturas:
        dias.setdefault(x["fecha"], []).append(x["valor"])
    salida: list[DiaHidro] = []
    for fecha in sorted(dias):
        valores = [v for v in dias[fecha] if v is not None]
        salida.append(
            {
                "fecha": fecha,
                "media": round(sum(valores) / len(valores), 3) if valores else None,
                "minimo": min(valores) if valores else None,
                "maximo": max(valores) if valores else None,
                "lecturas": len(valores),
            }
        )
    return salida


def _estacion(e: dict, hoy: date, distancia: Optional[float] = None) -> EstacionHidro:
    con_valor = [x for x in e["lecturas"] if x["valor"] is not None]
    ultima = con_valor[-1] if con_valor else None
    salida: EstacionHidro = {
        "proveedor": e["proveedor"],
        "nombre": e["nombre"],
        "id": e["id"],
        "lat": e["lat"],
        "lon": e["lon"],
        "unidad": e["unidad"],
        "ultima": {"fecha": ultima["fecha"], "hora": ultima["hora"], "valor": ultima["valor"]} if ultima else None,
        "dias_de_atraso": (hoy - date.fromisoformat(ultima["fecha"])).days if ultima else None,
        "variacion_24h": _variacion_24h(con_valor),
        "minimo": min((x["valor"] for x in con_valor), default=None),
        "maximo": max((x["valor"] for x in con_valor), default=None),
        "lecturas": len(e["lecturas"]),
        "con_valor": len(con_valor),
        "por_dia": _por_dia(e["lecturas"]),
    }
    if distancia is not None:
        salida["distancia_km"] = round(distancia, 1)
    return salida


def _reserva(r: dict) -> Reserva:
    ultima: dict[str, Optional[PuntoReserva]] = {}
    for param, serie in r["parametros"].items():
        con_valor = [p for p in serie if p["valor"] is not None]
        ultima[param] = con_valor[-1] if con_valor else None
    return {"id": r["id"], "nombre": r["nombre"], "ultima": ultima, "parametros": r["parametros"]}


def _ejemplos(estaciones: list[dict], cuantos: int = 8) -> str:
    return ", ".join(sorted({e["nombre"] for e in estaciones})[:cuantos])


def rios_del_pais(
    variable: Literal["nivel", "caudal", "reservas"] = "nivel",
    buscar: str = "",
    lat: Optional[float] = None,
    lon: Optional[float] = None,
    proveedor: str = "",
    cantidad: int = 10,
    dias: int = 0,
    hoy: Optional[date] = None,
) -> RiosDelPais:
    hoy_ = hoy or cache.hoy()
    cantidad = _cantidad(cantidad, MAX_ESTACIONES)
    if isinstance(dias, bool) or not isinstance(dias, int) or not 0 <= dias <= MAX_DIAS_SERIE:
        raise ValueError(f"dias va de 0 (la ventana de la API) a {MAX_DIAS_SERIE}, y se pidi\u00f3 {dias!r}")
    if dias and (variable == "reservas" or lat is not None or not buscar):
        raise ValueError(
            "dias (la serie acumulada) pide nivel o caudal y `buscar` con el lugar de una sola estaci\u00f3n; "
            "no se combina con reservas ni con lat y lon"
        )
    if (lat is None) != (lon is None):
        raise ValueError("lat y lon van juntas: para buscar por cercanía hacen falta las dos")
    if lat is not None and lon is not None:
        _coordenadas(lat, lon)
    base = cache.directorio() / "dinagua"
    if variable == "reservas":
        if lat is not None or proveedor:
            raise ValueError("variable reservas: solo se filtra por `buscar` (el nombre del embalse)")
        reservas, ruta = cache.archivo(
            base / "reservas.json",
            dinagua.descargar_reservas,
            dinagua.leer_reservas,
            TTL_DINAGUA,
            url=dinagua.URL_RESERVAS,
        )
        elegidas = [r for r in reservas if not buscar or dinagua.buscar([{"nombre": r["nombre"]}], buscar)]
        if not elegidas:
            raise ValueError(
                f"buscar {buscar!r}: no coincide con ninguna reserva. Las que publica la fuente: "
                + ", ".join(r["nombre"] for r in reservas)
            )
        fechas = [p["fecha"] for r in elegidas for s in r["parametros"].values() for p in s]
        return {
            "variable": variable,
            "encontradas": len(elegidas),
            "estaciones": [],
            "reservas": [_reserva(r) for r in elegidas],
            "ventana": {"desde": min(fechas, default=None), "hasta": max(fechas, default=None)},
            "conflictos": 0,
            "sin_dato": sum(1 for r in elegidas for s in r["parametros"].values() for p in s if p["valor"] is None),
            "nota": _NOTA_RESERVAS,
            "fuente": FUENTE_DINAGUA,
            "bajado": cache.sello(ruta),
        }
    if not buscar and not proveedor and lat is None:
        raise ValueError(
            "hay más de cien estaciones: pasar `buscar` (parte del nombre del lugar, por ejemplo «paso de los toros» "
            "o «santa lucia»), `lat` y `lon` (las más cercanas) o `proveedor`. Ninguna se llama como su río"
        )
    datos, ruta = cache.archivo(
        base / "datos.json", dinagua.descargar_datos, dinagua.leer_datos, TTL_DINAGUA, url=dinagua.URL_DATOS
    )
    todas = datos[variable]
    elegidas = todas
    if proveedor:
        proveedores = sorted({e["proveedor"] for e in todas})
        pedido = proveedor.strip().lower()
        elegidas = [e for e in todas if e["proveedor"].lower() == pedido]
        if not elegidas:
            raise ValueError(f"proveedor {proveedor!r}: los de {variable} son {', '.join(proveedores)}")
    if buscar:
        elegidas = dinagua.buscar(elegidas, buscar)
        if not elegidas:
            raise ValueError(
                f"buscar {buscar!r}: no coincide con el nombre de ninguna estación de {variable}. Se llaman por su "
                f"lugar y no por su río. Algunas: {_ejemplos(todas)}"
            )
    if dias:
        return _rios_historia(variable, elegidas, dias, hoy_)
    if lat is not None and lon is not None:
        cercanas = dinagua.cerca_de(elegidas, lat, lon, cantidad)
        salida = [_estacion(e, hoy_, km) for e, km in cercanas]
    else:
        salida = [_estacion(e, hoy_) for e in sorted(elegidas, key=lambda e: (e["nombre"], e["proveedor"]))[:cantidad]]
    fechas = [x["fecha"] for e in elegidas for x in e["lecturas"]]
    return {
        "variable": variable,
        "encontradas": len(elegidas),
        "estaciones": salida,
        "reservas": [],
        "ventana": {"desde": min(fechas, default=None), "hasta": max(fechas, default=None)},
        "conflictos": datos["conflictos"],
        "sin_dato": datos["sin_dato"],
        "nota": _NOTA_ESTACIONES.format(unidad="m" if variable == "nivel" else "m³/s")
        + " `conflictos` y `sin_dato` cuentan toda la API, no solo las estaciones devueltas.",
        "fuente": FUENTE_DINAGUA,
        "bajado": cache.sello(ruta),
    }


def _rios_historia(variable: str, elegidas: list[dict], dias: int, hoy: date) -> RiosDelPais:
    """La serie acumulada por la captura diaria de una sola estaci\u00f3n: los \u00faltimos `dias` d\u00edas."""
    if len(elegidas) != 1:
        raise ValueError(
            f"dias lee la serie de una estaci\u00f3n y `buscar` coincide con {len(elegidas)}: "
            + ", ".join(f"{e['nombre']} ({e['proveedor']})" for e in elegidas[:8])
            + ". Precisar el nombre o pasar `proveedor`"
        )
    e = elegidas[0]
    directorio = cache.directorio() / "dinagua-serie"
    if not (directorio / dinagua.SERIE).exists():
        raise ValueError(
            "todav\u00eda no hay serie acumulada: la captura diaria de DINAGUA no corri\u00f3 en esta m\u00e1quina "
            f"(`python -m uydatos.dinagua capturar {directorio}`). Sin ella solo est\u00e1n los 6 d\u00edas de la API"
        )
    s = dinagua.serie(directorio, e["nombre"], variable=variable, proveedor=e["proveedor"])
    if (s["id"], s["nombre"], s["proveedor"]) != (e["id"], e["nombre"], e["proveedor"]):
        raise ValueError(
            f"{e['nombre']} ({e['proveedor']}) no est\u00e1 en la serie acumulada, y la coincidencia m\u00e1s "
            f"cercana fue otra estaci\u00f3n ({s['nombre']}): se rechaza en vez de devolver la equivocada"
        )
    corte = (hoy - timedelta(days=dias)).isoformat()
    lecturas = [x for x in s["lecturas"] if x["fecha"] >= corte]
    huecos = [h for h in s["huecos"] if h >= corte]
    estacion = _estacion({**e, "lecturas": lecturas}, hoy)
    fechas = [x["fecha"] for x in lecturas]
    captura = datetime.fromisoformat(s["actualizado"]).replace(tzinfo=cache._zona())
    return {
        "variable": variable,
        "encontradas": 1,
        "estaciones": [estacion],
        "reservas": [],
        "ventana": {"desde": min(fechas, default=None), "hasta": max(fechas, default=None)},
        "conflictos": 0,
        "sin_dato": len(lecturas) - estacion["con_valor"],
        "nota": _NOTA_SERIE.format(
            dias=dias, huecos=len(huecos), revisiones=len(s["revisiones"]), lista=", ".join(huecos[:10])
        ),
        "fuente": FUENTE_DINAGUA,
        "bajado": captura.isoformat(timespec="minutes"),
        "huecos": huecos,
    }


_NOTA_SERIE = (
    "Serie acumulada por la captura diaria propia (la API solo trae 6 d\u00edas): los \u00faltimos {dias} d\u00edas "
    "con lo que se haya capturado, no es historia oficial y empieza el d\u00eda en que arranc\u00f3 la captura. "
    "`huecos` ({huecos}) son los d\u00edas sin ninguna lectura, que no se rellenan; la serie guarda {revisiones} "
    "lecturas revisadas por la fuente (gan\u00f3 el valor nuevo). `bajado` es la \u00faltima captura, en hora de "
    "Montevideo. La altura no es comparable entre estaciones ni proveedores."
)

_NOTA_ESTACIONES = (
    "La API trae unos 6 días por estación: no hay historia. La altura ({unidad}) no es comparable entre "
    "estaciones ni entre proveedores: el cero de la escala cambia (hay valores negativos y de cientos de metros). "
    "Las estaciones se llaman por su lugar, no por su río. `ultima` es la última lectura con valor y `hora` es la "
    "que publica la fuente, sin zona declarada. `variacion_24h` es la última menos la más cercana a 24 horas antes "
    "(si hay una a menos de 3 h). El primer y el último día de `por_dia` están cortados por la ventana. "
    "`conflictos` cuenta las lecturas que dos trozos de la API traían con valor distinto (gana el posterior); "
    "`sin_dato` las que venían como -999. La fuente no explica qué son los proveedores `cessHQ` y `cessQ`: se "
    "devuelven tal cual."
)

_NOTA_RESERVAS = (
    "La fuente publica los parámetros sin unidad ni definición: `H.obs` calza con una cota en metros y `V.cal` y "
    "`V.val` con volúmenes, pero eso no está declarado y no se afirma. El `-999.0` de la fuente es sin dato y sale "
    "como null: el último día de la serie suele venir así. Unos 6 días, sin historia."
)
