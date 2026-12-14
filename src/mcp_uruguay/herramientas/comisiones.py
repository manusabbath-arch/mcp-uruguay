"""Las comisiones del Parlamento: qué se reúne, y lo necesario para participar en una.

Todo sale de `parlamento.gub.uy` por `uydatos.parlamento_comisiones`. A quién recibió una comisión
queda en el texto libre de las actas: que alguien no aparezca no prueba que no haya sido recibido.
"""

from __future__ import annotations

import json
from datetime import date, timedelta
from typing import Any, Callable, Optional

# En Python < 3.12, pydantic no arma el esquema de un `typing.TypedDict`: el SDK se queda sin
# esquema de salida y la respuesta sin `structuredContent`. Medido en el CI de 3.10 y 3.11.
from typing_extensions import NotRequired, TypedDict
from uydatos import parlamento_comisiones as pc
from uydatos import red

from mcp_uruguay import cache
from mcp_uruguay.herramientas.comun import _cantidad, _fecha, _orden, _sin_tildes

FUENTE_COMISIONES = "Parlamento del Uruguay, comisiones, parlamento.gub.uy"
TTL_COMISIONES = 60 * 60
#: El catálogo de comisiones y el número de sus páginas casi no cambian.
TTL_CATALOGO = cache.DIA
MAX_DIAS_AGENDA = 92
MAX_ACTAS = 10
MAX_ASUNTOS = 30


def _leido(nombre: str, url: str, leer: Callable[[bytes], Any], ttl: float = TTL_COMISIONES) -> tuple[Any, str]:
    """`url` bajada a la caché y leída; devuelve el dato y el `bajado` de la copia."""
    dato, ruta = cache.archivo(
        cache.directorio() / "comisiones" / nombre,
        lambda destino: destino.write_bytes(red.pedir(url)),
        lambda destino: leer(destino.read_bytes()),
        ttl,
        url=url,
    )
    return dato, cache.sello(ruta)


def _camaras(camara: str) -> list[str]:
    if not camara.strip():
        return ["senado", "diputados"]
    if camara not in pc.CAMARAS:
        raise ValueError(f"camara {camara!r}: se espera senado o diputados")
    return [camara]


def _citaciones(camara: str, desde: date, hasta: date) -> tuple[list[dict], str]:
    leido = _leido(
        f"citaciones-{camara}-{desde}-{hasta}.json", pc.url_citaciones(camara, desde, hasta), pc.leer_citaciones
    )
    # Cada rango pedido deja su propia copia y nadie la renueva. La vigencia (una hora) solo decide
    # cuándo actualizar: una copia vencida sigue siendo el respaldo si la fuente no responde
    # (`copia_vencida`), así que se borra recién al día siguiente, cuando ya no describe la semana
    # que se pregunta. Así un cliente que enumera rangos no llena la caché compartida.
    for vieja in (cache.directorio() / "comisiones").glob("citaciones-*.json"):
        if cache.vencido(vieja, cache.DIA):
            vieja.unlink(missing_ok=True)
    return leido


# --- agenda ------------------------------------------------------------------------------------------


class Citacion(TypedDict):
    fecha_hora: str
    camara: str
    comision: Optional[str]
    comision_codigo: Optional[int]
    sala: Optional[str]
    anulada: bool
    url: Optional[str]


class AgendaComisiones(cache.Procedencia, TypedDict):
    """La respuesta de `agenda_comisiones()`."""

    desde: str
    hasta: str
    citaciones: list[Citacion]
    nota: str
    fuente: str
    bajado: str
    copia_vencida: NotRequired[bool]
    aviso: NotRequired[str]


def agenda_comisiones(camara: str = "", texto: str = "", desde: str = "", hasta: str = "") -> AgendaComisiones:
    """Las citaciones entre `desde` y `hasta` (por defecto, de hoy a catorce días)."""
    inicio = _fecha(desde, "desde") if desde.strip() else cache.hoy()
    fin = _fecha(hasta, "hasta") if hasta.strip() else inicio + timedelta(days=14)
    _orden(inicio, fin)
    if (fin - inicio).days > MAX_DIAS_AGENDA:
        raise ValueError(f"{(fin - inicio).days} días: hasta {MAX_DIAS_AGENDA} por consulta")
    palabras = _sin_tildes(texto).split()
    elegidas, sellos = [], {}
    for c in _camaras(camara):
        filas, sello = _citaciones(c, inicio, fin)
        sellos[c] = sello
        elegidas += [{**x, "camara": c} for x in filas if all(p in _sin_tildes(x["comision"] or "") for p in palabras)]
    # `bajado` cita a la cámara que aportó la citación más nueva de la respuesta, no a la copia
    # leída más reciente: una cámara sin citaciones en el rango no aportó nada. Sin citaciones, la
    # copia leída más nueva (docs/estabilidad.md).
    if elegidas:
        bajado = sellos[max(elegidas, key=lambda x: x["fecha_hora"])["camara"]]
    else:
        bajado = max(sellos.values())
    return {
        "desde": inicio.isoformat(),
        "hasta": fin.isoformat(),
        "citaciones": sorted(elegidas, key=lambda x: (x["fecha_hora"], x["camara"], x["comision"] or "")),
        "nota": (
            "Hora de Uruguay. `anulada: true` no se reúne. `texto` mira solo el nombre de la comisión; para saber qué "
            "se trata, `comision_parlamentaria`. Sin citación en el rango puede ser que todavía no la citaron."
        ),
        "fuente": FUENTE_COMISIONES,
        "bajado": bajado,
    }


# --- una comisión ------------------------------------------------------------------------------------


class ProximaCitacion(TypedDict):
    fecha_hora: str
    sala: Optional[str]
    orden_del_dia: Optional[str]
    url: Optional[str]


class ComisionParlamentaria(cache.Procedencia, TypedDict):
    """La respuesta de `comision_parlamentaria()`."""

    camara: str
    codigo: int
    nombre: Optional[str]
    tipo: Optional[str]
    correo: Optional[str]
    se_reune: Optional[str]
    url: str
    proximas_citaciones: list[ProximaCitacion]
    asuntos_total: int
    asuntos_en_estudio: list[dict]
    actas_total: int
    actas: list[dict]
    nota: str
    fuente: str
    bajado: str
    copia_vencida: NotRequired[bool]
    aviso: NotRequired[str]


def _resolver(comision: str, camara: str) -> tuple[dict, str]:
    """La comisión vigente que nombra `comision` (su código o palabras de su nombre) y el sello de la
    copia del catálogo. Rechaza si no es una."""
    catalogo, sello = _leido(f"catalogo-{camara}.json", pc.url_comisiones(camara), pc.leer_comisiones, TTL_CATALOGO)
    vigentes = [c for c in catalogo if c["vigente"]]
    pedido = _sin_tildes(comision.strip())
    if not pedido:
        raise ValueError("comision vacía: el código o el nombre")
    if pedido.isdigit():
        candidatas = [c for c in vigentes if c["codigo"] == int(pedido)]
    else:
        exactas = [c for c in vigentes if _sin_tildes(c["nombre"] or "") == pedido]
        candidatas = exactas or [
            c for c in vigentes if all(p in _sin_tildes(c["nombre"] or "") for p in pedido.split())
        ]
    if len(candidatas) == 1:
        return candidatas[0], sello
    lista = "; ".join(f"{c['codigo']} {c['nombre']}" for c in (candidatas or vigentes))
    cuantas = "ninguna" if not candidatas else str(len(candidatas))
    raise ValueError(f"{comision!r} coincide con {cuantas} comisión vigente de {camara}. Elegí una: {lista}")


def _nombra(palabras: list[str], *textos: Optional[str]) -> bool:
    todo = _sin_tildes(" ".join(t for t in textos if t))
    return all(p in todo for p in palabras)


def comision_parlamentaria(comision: str, camara: str, texto: str = "", actas: int = 3) -> ComisionParlamentaria:
    """Cómo participar en una comisión y qué está tratando."""
    _cantidad(actas, MAX_ACTAS, "actas")
    if camara not in pc.CAMARAS:
        raise ValueError(f"camara {camara!r}: se espera senado o diputados")
    elegida, sello_catalogo = _resolver(comision, camara)
    codigo = elegida["codigo"]
    nodo, _ = _leido(
        f"nodo-{camara}-{codigo}.html",
        pc.url_ficha(camara, codigo),
        lambda cuerpo: pc.leer_nodo(cuerpo, codigo),
        TTL_CATALOGO,
    )
    ficha, sello_ficha = _leido(f"ficha-{nodo}.html", pc.url_de_ficha(nodo), pc.leer_ficha)
    estudio, sello_asuntos = _leido(f"asuntos-{nodo}.json", pc.url_asuntos(nodo), pc.leer_asuntos)
    registro, sello_actas = _leido(f"actas-{nodo}.html", pc.url_actuaciones(nodo), pc.leer_actuaciones)
    hoy = cache.hoy()
    citaciones, sello_cit = _citaciones(camara, hoy, hoy + timedelta(days=60))
    ahora = cache.ahora().strftime("%Y-%m-%dT%H:%M")
    proximas, sellos_orden = [], []
    for c in citaciones:
        if c["comision_codigo"] != codigo or c["anulada"] or c["fecha_hora"] < ahora:
            continue
        orden = None
        if c["url"]:
            leida, sello_orden = _leido(f"citacion-{c['url'].rsplit('/', 1)[-1]}.html", c["url"], pc.leer_citacion)
            orden = leida["orden_del_dia"]
            if orden:  # la copia de la citación se cita si su página aportó el orden del día
                sellos_orden.append(sello_orden)
        proximas.append({"fecha_hora": c["fecha_hora"], "sala": c["sala"], "orden_del_dia": orden, "url": c["url"]})
        if len(proximas) == 3:
            break
    palabras = _sin_tildes(texto).split()
    asuntos = [a for a in estudio if _nombra(palabras, a["titulo"], a["carpeta"])]
    sesiones = [
        s
        for s in registro["actuaciones"]
        if _nombra(palabras, json.dumps([s["temas"], s["asuntos"], s["entrados"]], ensure_ascii=False))
    ]
    # `bajado` cita a la copia leída más nueva de las que aportaron algo (docs/estabilidad.md): el
    # catálogo (el nombre) y la ficha aportan siempre; los asuntos y las actas, si traen filas; las
    # citaciones, si hay próximas, y su orden del día, si la página lo trajo.
    sellos = [sello_catalogo, sello_ficha]
    if estudio:
        sellos.append(sello_asuntos)
    if registro["actuaciones"]:
        sellos.append(sello_actas)
    if proximas:
        sellos.append(sello_cit)
        sellos += sellos_orden
    return {
        "camara": camara,
        "codigo": codigo,
        "nombre": elegida["nombre"],
        "tipo": ficha["tipo"],
        "correo": ficha["correo"],
        "se_reune": ficha["se_reune"],
        "url": pc.url_ficha(camara, codigo),
        "proximas_citaciones": proximas,
        "asuntos_total": len(asuntos),
        "asuntos_en_estudio": asuntos[:MAX_ASUNTOS],
        "actas_total": registro["total"],
        "actas": sesiones[:actas],
        "nota": (
            "Las audiencias se piden a la comisión (`correo`). `actas` sale de las 10 más recientes; `texto` filtra "
            "asuntos y actas. A quién recibió figura en el texto libre de `temas` y `tratamiento`: que alguien no "
            "aparezca no prueba que no haya sido recibido."
            + (
                " Con `texto`, asuntos_total cuenta los que coinciden y actas_total es el total sin filtrar."
                if palabras
                else ""
            )
            + (f" Se muestran {MAX_ASUNTOS} de {len(asuntos)} asuntos." if len(asuntos) > MAX_ASUNTOS else "")
        ),
        "fuente": FUENTE_COMISIONES,
        "bajado": max(sellos),
    }
