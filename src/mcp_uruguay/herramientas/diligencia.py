"""Lo que se mira antes de contratar con el Estado o de firmar: llamados abiertos y antecedentes.

`debida_diligencia` consulta datos personales: solo por un número dado, en vivo para PEP y RUPE, y sin
escribir el número ni la respuesta en el disco. Una fuente que no contesta queda como «no consultada»,
nunca como limpia.
"""

from __future__ import annotations

import re
from datetime import datetime, timedelta
from typing import Any, Callable, Optional

# En Python < 3.12, pydantic no arma el esquema de un `typing.TypedDict`: el SDK se queda sin
# esquema de salida y la respuesta sin `structuredContent`. Medido en el CI de 3.10 y 3.11.
from typing_extensions import NotRequired, TypedDict
from uydatos import arce_adjudicaciones, arce_llamados, rupe, sanciones, senaclaft_pep
from uydatos.errores import DatosInvalidos

from mcp_uruguay import cache
from mcp_uruguay.herramientas.comun import _cantidad, _fecha, _sin_archivo, _sin_tildes

FUENTE_LLAMADOS = "ARCE, llamados de compras estatales, comprasestatales.gub.uy"
FUENTE_ADJUDICACIONES = "ARCE, publicaciones de adjudicación (RSS y página de detalle), comprasestatales.gub.uy"
FUENTE_DILIGENCIA = "SENACLAFT (PEP) y ARCE (RUPE), catalogodatos.gub.uy; Defensa del Consumidor, sanciones a empresas"
TTL_LLAMADOS = 60 * 60
MAX_LLAMADOS = 50
TTL_ADJUDICACIONES = 6 * 60 * 60
#: El RSS de ARCE tarda en publicar y el detalle de una compra cerrada casi no cambia.
TTL_DETALLE = 7 * 24 * 60 * 60
DIAS_POR_DEFECTO = 30
MAX_DIAS = 366
#: Unidades de tiempo: con cantidad 1, el monto puede ser una tarifa (por hora, por mes). Con más, ya es el total.
UNIDADES_DE_TIEMPO = frozenset(
    {"HORA", "HORAS", "DIA", "DIAS", "JORNAL", "JORNALES", "SEMANA", "MES", "MESES", "MENSUAL", "ANO", "ANUAL"}
)


class Llamado(TypedDict):
    id: str
    procedimiento: str
    titulo: str
    organismo: Optional[str]
    unidad: Optional[str]
    objeto: Optional[str]
    cierra: str
    publicado: Optional[str]
    url: str


class LlamadosAbiertos(cache.Procedencia, TypedDict):
    """La respuesta de `llamados_abiertos()`."""

    total: int
    siguiente: Optional[int]
    llamados: list[Llamado]
    nota: str
    fuente: str
    bajado: str
    copia_vencida: NotRequired[bool]
    aviso: NotRequired[str]


def _parecidos(pedido: str, organismos: set[str]) -> list[str]:
    """Organismos con alguna palabra distintiva del pedido: «Intendencia de Artigas» sugiere las otras
    intendencias, no los ministerios."""
    palabras = set(pedido.split())
    return sorted(o for o in organismos if palabras & set(_sin_tildes(o).split()) - {"DE", "DEL", "LA", "Y"})[:5]


def llamados_abiertos(
    texto: str = "", inciso: int = 0, cierra_antes: str = "", cantidad: int = 20, organismo: str = "", desde: int = 0
) -> LlamadosAbiertos:
    """Los llamados que todavía reciben ofertas, el que cierra primero adelante."""
    _cantidad(cantidad, MAX_LLAMADOS)
    if inciso < 0:
        raise ValueError(f"inciso {inciso}: se espera el número del organismo, o 0 para todos")
    if desde < 0:
        raise ValueError(f"desde {desde}: es la posición del primer llamado a devolver, 0 o más")
    limite = _fecha(cierra_antes, "cierra_antes").isoformat() if cierra_antes.strip() else ""
    if limite and limite < cache.ahora().date().isoformat():
        raise ValueError(f"cierra_antes {cierra_antes}: ya pasó, y acá solo hay llamados con plazo sin vencer")
    llamados, ruta = cache.archivo(
        cache.directorio() / "llamados" / f"{inciso or 'todos'}.xml",
        lambda destino: arce_llamados.descargar(destino, inciso or None),
        arce_llamados.leer,
        TTL_LLAMADOS,
        url=arce_llamados.url(inciso or None),
    )
    # La copia puede tener hasta una hora, y el plazo lleva hora: se filtra contra el reloj de ahora.
    ahora = cache.ahora().strftime("%Y-%m-%dT%H:%M")
    palabras = _sin_tildes(texto).split()
    org = _sin_tildes(organismo)
    vigentes = [x for x in llamados if x["cierra"] >= ahora]
    # Las posiciones son las de la copia: lo que seguía abierto cuando se bajó. Si un llamado vence entre una
    # página y la siguiente, las posiciones no se corren y no se pierde otro (revisión del PR #70); lo vencido
    # se saca de cada página, que entonces puede traer menos que `cantidad`. La hora de la copia se acota por
    # el reloj: nunca es posterior a ahora.
    copia = datetime.fromtimestamp(ruta.stat().st_mtime, cache._zona()).strftime("%Y-%m-%dT%H:%M")
    referencia = min(copia, ahora)
    candidatos = [
        x
        for x in llamados
        if x["cierra"] >= referencia
        and (not limite or x["cierra"][:10] <= limite)
        and (not org or _sin_tildes(x["organismo"] or "") == org)
        and all(p in _sin_tildes(f"{x['titulo']} {x['objeto'] or ''}") for p in palabras)
    ]
    elegidos = [x for x in candidatos if x["cierra"] >= ahora]
    pagina = [x for x in candidatos[desde : desde + cantidad] if x["cierra"] >= ahora]
    respuesta: LlamadosAbiertos = {
        "total": len(elegidos),
        "siguiente": desde + cantidad if desde + cantidad < len(candidatos) else None,
        "llamados": [
            {**{k: x[k] for k in Llamado.__annotations__ if k in x}, "procedimiento": x["titulo"].partition(" - ")[0]}
            for x in pagina
        ],
        "nota": (
            "Solo llamados con plazo sin vencer; `cierra` es hora de Uruguay. `texto` se busca en el título y en el "
            "objeto, no en el pliego: «Artigas» trae también una obra en la Avenida Artigas de otro departamento; "
            "para un comprador, `organismo`. Verificá el plazo y las aclaraciones en la publicación (`url`): "
            "pueden cambiar. Si `siguiente` no es null, hay más: pedilos con `desde`. Una página puede traer menos que "
            "`cantidad` si algo venció entre una página y otra."
        ),
        "fuente": FUENTE_LLAMADOS,
        "bajado": cache.sello(ruta),
    }
    if org and not any(_sin_tildes(x["organismo"] or "") == org for x in vigentes):
        parecidos = _parecidos(org, {x["organismo"] for x in vigentes if x["organismo"]})
        respuesta["aviso"] = (
            f"«{organismo}» no tiene llamados abiertos en esta copia: puede no tener ninguno hoy o estar escrito "
            "distinto." + (f" Organismos con llamados abiertos parecidos: {', '.join(parecidos)}." if parecidos else "")
        )
    elif inciso and not vigentes:
        respuesta["aviso"] = (
            f"el inciso {inciso} no devolvió llamados: puede no existir (ARCE contesta igual, vacío) o no tener "
            "ninguno abierto. Con `organismo` se filtra por nombre sin conocer el número."
        )
    return respuesta


class Consulta(TypedDict):
    """El resultado de una fuente. `figura` es `None` si no se consultó o no se puede saber: no es un «no»."""

    aplica: bool
    consultado: bool
    figura: Optional[bool]
    detalle: list[dict]
    copia_del: Optional[str]
    motivo: Optional[str]
    resoluciones_sin_rut_legible: NotRequired[int]
    coincidencias_por_razon_social: NotRequired[list[dict]]


class DebidaDiligencia(cache.Procedencia, TypedDict):
    """La respuesta de `debida_diligencia()`."""

    tipo_documento: str
    pep: Consulta
    proveedor_estado: Consulta
    sanciones_consumidor: Consulta
    nota: str
    fuente: str
    bajado: str
    copia_vencida: NotRequired[bool]
    aviso: NotRequired[str]


def _no_aplica(motivo: str) -> Consulta:
    return {"aplica": False, "consultado": False, "figura": None, "detalle": [], "copia_del": None, "motivo": motivo}


def _consultar(pedir: Callable[[], Consulta]) -> Consulta:
    try:
        return pedir()
    except DatosInvalidos as e:
        motivo = str(e)
    except OSError:
        # El texto del error puede traer la URL o la ruta, y con ellas el documento.
        motivo = "la fuente no respondió: reintentar más tarde"
    return {"aplica": True, "consultado": False, "figura": None, "detalle": [], "copia_del": None, "motivo": motivo}


def _respondida(figura: bool, detalle: list[Any], copia_del: Optional[str]) -> Consulta:
    return {
        "aplica": True,
        "consultado": True,
        "figura": figura,
        "detalle": detalle,
        "copia_del": copia_del,
        "motivo": None,
    }


def _pep(numero: str) -> Consulta:
    r = senaclaft_pep.buscar(numero)
    return _respondida(r["figura"], r["cargos"], r["modificado"])


def _proveedor(numero: str) -> Consulta:
    r = rupe.buscar(numero)
    return _respondida(r["figura"], r["proveedores"], r["mes"])


def _fila_sancion(f: dict) -> dict:
    return {
        "razon_social": f["razon_social"],
        "fecha": f["fecha"].isoformat(),
        "motivo": f["motivo"],
        "tipo": f["tipo"],
        "monto_ur": f["monto_ur"],
    }


def _sanciones(numero: str, razon_social: str = "") -> Consulta:
    filas, ruta = cache.archivo(
        cache.directorio() / "sanciones" / "sanciones.csv", sanciones.descargar, sanciones.leer, cache.DIA
    )
    buscado = numero.lstrip("0")
    suyas = [f for f in filas if f["rut"] and re.sub(r"\D", "", f["rut"]).lstrip("0") == buscado]
    detalle = [_fila_sancion(f) for f in suyas]
    ultima = max(f["fecha"] for f in filas).isoformat()
    consulta = _respondida(bool(suyas), detalle, f"resoluciones hasta {ultima}, bajada {cache.sello(ruta)[:10]}")
    ilegibles = sum(f["rut"] is None for f in filas)
    consulta["resoluciones_sin_rut_legible"] = ilegibles
    if not suyas and ilegibles:
        consulta["figura"] = None
        consulta["motivo"] = (
            f"no concluyente: {ilegibles} de {len(filas)} resoluciones traen el RUT ilegible en la fuente; "
            "buscá por razón social en el dataset"
        )
    palabras = _sin_tildes(razon_social).replace(".", " ").split()
    if palabras:
        # Solo entre las filas sin RUT legible: las que tienen RUT ya se cruzaron por número.
        por_nombre = [
            f
            for f in filas
            if f["rut"] is None
            and all(p in _sin_tildes(f["razon_social"] or "").replace(".", " ").split() for p in palabras)
        ]
        consulta["coincidencias_por_razon_social"] = [_fila_sancion(f) for f in por_nombre]
        if not suyas:
            consulta["motivo"] = (
                f"{len(por_nombre)} resoluciones sin RUT legible coinciden por razón social: el nombre no prueba que "
                f"sean de este RUT (homónimos, cambios de nombre). De {len(filas)} resoluciones, {ilegibles} traen el "
                "RUT ilegible."
            )
    return consulta


def debida_diligencia(documento: str, razon_social: str = "") -> DebidaDiligencia:
    """PEP, proveedor del Estado y sanciones de una cédula o un RUT."""
    digitos = re.sub(r"[.\-\s]", "", documento)
    if digitos.isdigit() and len(digitos) not in (7, 8, 12):
        raise ValueError(
            f"{len(digitos)} dígitos: un RUT tiene 12 y una cédula 7 u 8 (con el verificador). Revisá el número."
        )
    if razon_social.strip() and len(digitos) != 12:
        raise ValueError("razon_social va con un RUT: las sanciones se publican por empresa")
    if len(digitos) == 12:
        tipo, numero = "rut", rupe.normalizar_documento(digitos)
    else:
        tipo, numero = "ci", senaclaft_pep.normalizar_ci(digitos)
    es_ci = tipo == "ci"
    pep = _consultar(lambda: _pep(numero)) if es_ci else _no_aplica("la lista PEP es de personas: va con cédula")
    proveedor = _consultar(lambda: _proveedor(numero))
    multas = (
        _no_aplica("las sanciones se publican por RUT")
        if es_ci
        else _consultar(lambda: _sanciones(numero, razon_social))
    )
    aplicables = [c for c in (pep, proveedor, multas) if c["aplica"]]
    if not any(c["consultado"] for c in aplicables):
        raise OSError("ninguna fuente respondió: no se puede informar nada sobre este documento")
    return {
        "tipo_documento": tipo,
        "pep": pep,
        "proveedor_estado": proveedor,
        "sanciones_consumidor": multas,
        "nota": (
            "`figura: false` es «no figura en la copia consultada» (`copia_del`), no un certificado; `null` es que "
            "no se consultó o no se puede saber (ver `motivo`). No prueba identidad, "
            "y no reemplaza certificados de DGI, BPS ni registrales. En sanciones, `copia_del` trae dos fechas: "
            "el límite es la de la última resolución, no la de bajada. Un `tipo` de apercibimiento no es una "
            "multa de 0."
        ),
        "fuente": FUENTE_DILIGENCIA,
        "bajado": cache.ahora().isoformat(timespec="minutes"),
    }


class Adjudicacion(TypedDict):
    id: str
    procedimiento: str
    organismo: Optional[str]
    unidad: Optional[str]
    objeto: Optional[str]
    publicado: Optional[str]
    url: str


class AdjudicacionesRecientes(cache.Procedencia, TypedDict):
    """La respuesta de `adjudicaciones_recientes()`."""

    inciso: Optional[int]
    publicado_desde: str
    publicado_hasta: str
    total: int
    truncada: bool
    siguiente: Optional[int]
    adjudicaciones: list[Adjudicacion]
    nota: str
    fuente: str
    bajado: str
    copia_vencida: NotRequired[bool]
    aviso: NotRequired[str]


def _incisos() -> dict[int, str]:
    incisos, _ = cache.archivo(
        cache.directorio() / "adjudicaciones" / "incisos.html",
        arce_adjudicaciones.descargar_incisos,
        arce_adjudicaciones.leer_incisos,
        30 * cache.DIA,
        url=arce_adjudicaciones.URL_INCISOS,
    )
    return incisos


def _inciso_de(organismo: str) -> int:
    incisos = _incisos()
    org = _sin_tildes(organismo)
    for numero, nombre in incisos.items():
        if _sin_tildes(nombre) == org:
            return numero
    parecidos = _parecidos(org, set(incisos.values()))
    raise ValueError(
        f"«{organismo}» no es un organismo de la lista de ARCE (sus incisos)."
        + (f" Parecidos: {', '.join(parecidos)}." if parecidos else "")
    )


def adjudicaciones_recientes(
    organismo: str = "",
    inciso: int = 0,
    publicado_desde: str = "",
    publicado_hasta: str = "",
    cantidad: int = 20,
    desde: int = 0,
) -> AdjudicacionesRecientes:
    """Las compras adjudicadas que ARCE publicó en un rango, de un organismo, la más reciente primero."""
    _cantidad(cantidad, MAX_LLAMADOS)
    if desde < 0:
        raise ValueError(f"desde {desde}: es la posición de la primera a devolver, 0 o más")
    if organismo.strip() and inciso:
        raise ValueError("organismo o inciso, no los dos")
    if not organismo.strip() and inciso <= 0:
        raise ValueError(
            "falta organismo (o inciso): sin él, ARCE corta en 1.000 publicaciones, que son unos cuatro días"
        )
    numero = _inciso_de(organismo) if organismo.strip() else inciso
    hoy = cache.hoy()
    hasta = _fecha(publicado_hasta, "publicado_hasta") if publicado_hasta.strip() else hoy
    inicio = (
        _fecha(publicado_desde, "publicado_desde")
        if publicado_desde.strip()
        else hasta - timedelta(days=DIAS_POR_DEFECTO)
    )
    if hasta > hoy:
        raise ValueError(f"publicado_hasta {hasta}: es futuro")
    if inicio > hasta:
        raise ValueError(f"publicado_desde {inicio} es posterior a publicado_hasta {hasta}")
    if (hasta - inicio).days > MAX_DIAS:
        raise ValueError(f"rango de {(hasta - inicio).days} días: hasta {MAX_DIAS}; para años cerrados, compras_estado")
    try:
        publicaciones, ruta = cache.archivo(
            cache.directorio() / "adjudicaciones" / f"{numero}_{inicio}_{hasta}.xml",
            lambda destino: arce_adjudicaciones.descargar(destino, numero, inicio, hasta),
            arce_adjudicaciones.leer,
            TTL_ADJUDICACIONES,
            url=arce_adjudicaciones.url(numero, inicio, hasta),
        )
    except arce_adjudicaciones.AdjudicacionInvalida as e:
        raise ValueError(f"inciso {numero}: {_sin_archivo(e)}") from None
    truncada = len(publicaciones) >= arce_adjudicaciones.TOPE_RSS
    pagina = publicaciones[desde : desde + cantidad]
    respuesta: AdjudicacionesRecientes = {
        "inciso": numero,
        "publicado_desde": inicio.isoformat(),
        "publicado_hasta": hasta.isoformat(),
        "total": len(publicaciones),
        "truncada": truncada,
        "siguiente": desde + cantidad if desde + cantidad < len(publicaciones) else None,
        "adjudicaciones": [{k: x[k] for k in Adjudicacion.__annotations__} for x in pagina],
        "nota": (
            "Publicaciones de adjudicación de ARCE en el rango, por fecha de publicación (no de resolución). "
            "Sin monto ni proveedor: están en `adjudicacion` con el `id`. Es el año en curso que `compras_estado` "
            "todavía no tiene; para años cerrados, `compras_estado`. Si `siguiente` no es null, hay más."
        ),
        "fuente": FUENTE_ADJUDICACIONES,
        "bajado": cache.sello(ruta),
    }
    if truncada:
        respuesta["aviso"] = (
            f"ARCE devolvió {arce_adjudicaciones.TOPE_RSS}, su tope: puede haber más en el rango y faltan sin "
            "avisar. Acortá el rango y pedí por partes."
        )
    return respuesta


class ProveedorAdjudicado(TypedDict):
    nombre: str
    tipo: str
    documento: str


class ItemAdjudicado(TypedDict):
    numero: int
    descripcion: str
    articulo: Optional[str]
    proveedor: ProveedorAdjudicado
    variacion: Optional[str]
    cantidad: float
    unidad: str
    moneda: str
    precio_unitario_sin_impuestos: float
    total_con_impuestos: float


class Monto(TypedDict):
    moneda: str
    importe: float


class DetalleAdjudicacion(cache.Procedencia, TypedDict):
    """La respuesta de `adjudicacion()`."""

    id: Optional[str]
    procedimiento: Optional[str]
    organismo: Optional[str]
    unidad: Optional[str]
    publicado: str
    resolucion: str
    resolucion_numero: Optional[str]
    fecha: Optional[str]
    fecha_tipo: Optional[str]
    monto_total: Monto
    participantes: list[ProveedorAdjudicado]
    items: list[ItemAdjudicado]
    url: str
    nota: str
    fuente: str
    bajado: str
    copia_vencida: NotRequired[bool]
    aviso: NotRequired[str]


def adjudicacion(id: str) -> DetalleAdjudicacion:
    """Una compra de ARCE por su id: estado, monto total, participantes e ítems con adjudicatario."""
    url = arce_adjudicaciones.url_detalle(id)  # valida el id antes de armar una ruta o salir a la red
    id = id.strip()
    try:
        compra, ruta = cache.archivo(
            cache.directorio() / "adjudicaciones" / "detalle" / f"{id}.html",
            lambda destino: arce_adjudicaciones.descargar_detalle(id, destino),
            arce_adjudicaciones.leer_detalle,
            TTL_DETALLE,
            url=url,
        )
    except arce_adjudicaciones.AdjudicacionInvalida as e:
        raise ValueError(f"compra {id}: {_sin_archivo(e)}") from None
    respuesta: DetalleAdjudicacion = {
        **compra,
        "participantes": [
            {"nombre": p["nombre"], "tipo": p["tipo"], "documento": p["documento"]} for p in compra["participantes"]
        ],
        "url": url,
        "nota": (
            "`monto_total` es el que publica ARCE para la compra; cada ítem trae su adjudicatario, cantidad y unidad. "
            "`fecha_tipo` dice si `fecha` es la de la resolución o la de la compra. «Declarada sin efecto» y «Todas "
            "las ofertas rechazadas» no traen ítems. Un proveedor extranjero trae otro documento que un RUT."
        ),
        "fuente": FUENTE_ADJUDICACIONES,
        "bajado": cache.sello(ruta),
    }
    tarifas = [
        i
        for i in compra["items"]
        if i["cantidad"] == 1
        and _sin_tildes(i["unidad"]).split()[:1]
        and _sin_tildes(i["unidad"]).split()[0] in UNIDADES_DE_TIEMPO
    ]
    if tarifas:
        unidades = sorted({i["unidad"] for i in tarifas})
        respuesta["aviso"] = (
            f"{len(tarifas)} de {len(compra['items'])} ítems son por 1 {', '.join(unidades)}: ese importe puede ser "
            "una tarifa y no lo que cuesta el contrato entero. ARCE no lo aclara: hay que verlo en la resolución."
        )
    return respuesta
