"""Lo que se mira antes de contratar con el Estado o de firmar: llamados abiertos y antecedentes.

`debida_diligencia` consulta datos personales: solo por un número dado, en vivo para PEP y RUPE, y sin
escribir el número ni la respuesta en el disco. Una fuente que no contesta queda como «no consultada»,
nunca como limpia.
"""

from __future__ import annotations

import re
from typing import Any, Callable, Optional

# En Python < 3.12, pydantic no arma el esquema de un `typing.TypedDict`: el SDK se queda sin
# esquema de salida y la respuesta sin `structuredContent`. Medido en el CI de 3.10 y 3.11.
from typing_extensions import NotRequired, TypedDict
from uydatos import arce_llamados, rupe, sanciones, senaclaft_pep
from uydatos.errores import DatosInvalidos

from mcp_uruguay import cache
from mcp_uruguay.herramientas.comun import _cantidad, _fecha, _sin_tildes

FUENTE_LLAMADOS = "ARCE, llamados de compras estatales, comprasestatales.gub.uy"
FUENTE_DILIGENCIA = "SENACLAFT (PEP) y ARCE (RUPE), catalogodatos.gub.uy; Defensa del Consumidor, sanciones a empresas"
TTL_LLAMADOS = 60 * 60
MAX_LLAMADOS = 50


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
    elegidos = [
        x
        for x in vigentes
        if (not limite or x["cierra"][:10] <= limite)
        and (not org or _sin_tildes(x["organismo"] or "") == org)
        and all(p in _sin_tildes(f"{x['titulo']} {x['objeto'] or ''}") for p in palabras)
    ]
    pagina = elegidos[desde : desde + cantidad]
    respuesta: LlamadosAbiertos = {
        "total": len(elegidos),
        "siguiente": desde + cantidad if desde + cantidad < len(elegidos) else None,
        "llamados": [
            {**{k: x[k] for k in Llamado.__annotations__ if k in x}, "procedimiento": x["titulo"].partition(" - ")[0]}
            for x in pagina
        ],
        "nota": (
            "Solo llamados con plazo sin vencer; `cierra` es hora de Uruguay. `texto` se busca en el título y en el "
            "objeto, no en el pliego: «Artigas» trae también una obra en la Avenida Artigas de otro departamento; "
            "para un comprador, `organismo`. Verificá el plazo y las aclaraciones en la publicación (`url`): "
            "pueden cambiar. Si `siguiente` no es null, hay más: pedilos con `desde`."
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


def _sanciones(numero: str) -> Consulta:
    filas, ruta = cache.archivo(
        cache.directorio() / "sanciones" / "sanciones.csv", sanciones.descargar, sanciones.leer, cache.DIA
    )
    buscado = numero.lstrip("0")
    suyas = [f for f in filas if f["rut"] and re.sub(r"\D", "", f["rut"]).lstrip("0") == buscado]
    detalle = [
        {
            "razon_social": f["razon_social"],
            "fecha": f["fecha"].isoformat(),
            "motivo": f["motivo"],
            "tipo": f["tipo"],
            "monto_ur": f["monto_ur"],
        }
        for f in suyas
    ]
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
    return consulta


def debida_diligencia(documento: str) -> DebidaDiligencia:
    """PEP, proveedor del Estado y sanciones de una cédula o un RUT."""
    digitos = re.sub(r"[.\-\s]", "", documento)
    if len(digitos) == 12:
        tipo, numero = "rut", rupe.normalizar_documento(digitos)
    else:
        tipo, numero = "ci", senaclaft_pep.normalizar_ci(digitos)
    es_ci = tipo == "ci"
    pep = _consultar(lambda: _pep(numero)) if es_ci else _no_aplica("la lista PEP es de personas: va con cédula")
    proveedor = _consultar(lambda: _proveedor(numero))
    multas = _no_aplica("las sanciones se publican por RUT") if es_ci else _consultar(lambda: _sanciones(numero))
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
