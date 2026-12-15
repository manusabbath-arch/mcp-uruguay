"""La cartera del Fondo de Desarrollo del Interior por departamento, del tablero de la OPP."""

from __future__ import annotations

import math
from typing import Optional

# En Python < 3.12, pydantic no arma el esquema de un `typing.TypedDict` (ver diligencia.py).
from typing_extensions import NotRequired, TypedDict
from uydatos import opp_fdi

from mcp_uruguay import cache
from mcp_uruguay.herramientas.comun import _sin_archivo, _sin_tildes

FUENTE_FDI = "OPP, tablero de ejecución del Fondo de Desarrollo del Interior, opp.gub.uy"
TTL_FDI = cache.DIA


class ProyectoFdi(TypedDict):
    codigo: str
    nombre: str
    categoria: str
    estado: str
    financiamiento_opp: int
    certificado: int
    saldo: int
    ultima_certificacion: Optional[str]


class ProyectosFdi(cache.Procedencia, TypedDict):
    """La respuesta de `proyectos_fdi()`."""

    departamento: str
    anio: int
    alicuota_pct: float
    presupuesto: int
    comprometido: int
    certificado_con_ajustes: int
    total: int
    proyectos: list[ProyectoFdi]
    nota: str
    fuente: str
    bajado: str
    copia_vencida: NotRequired[bool]
    aviso: NotRequired[str]


def _departamentos() -> dict[int, str]:
    deptos, _ = cache.archivo(
        cache.directorio() / "fdi" / "tablero.html",
        opp_fdi.descargar_departamentos,
        opp_fdi.leer_departamentos,
        30 * cache.DIA,
        url=opp_fdi.URL_TABLERO,
    )
    return deptos


def _ultima(meses: dict, anio: int) -> Optional[str]:
    con_monto = [m for m, v in meses.items() if v]
    return f"{anio}-{max(con_monto):02d}" if con_monto else None


def _leer_cartera(ruta) -> dict:
    """`opp_fdi.leer` más el rechazo de una alícuota no finita: `float()` acepta «NaN» e «Infinity» y uydatos
    0.22.14 no la controla. Al rechazar dentro de la lectura, la caché conserva la copia anterior."""
    cartera = opp_fdi.leer(ruta)
    if not math.isfinite(cartera["alicuota_pct"]):
        raise opp_fdi.FdiInvalido(f"{ruta.name}: alícuota {cartera['alicuota_pct']} no es un porcentaje finito")
    return cartera


def proyectos_fdi(departamento: str, anio: int = 0, estado: str = "", buscar: str = "") -> ProyectosFdi:
    hoy = cache.hoy()
    anio = anio or hoy.year
    if not opp_fdi.PRIMER_ANIO <= anio <= hoy.year:
        raise ValueError(f"año {anio}: el tablero va de {opp_fdi.PRIMER_ANIO} a {hoy.year}")
    est = _sin_tildes(estado)
    conocidos = {_sin_tildes(e) for e in opp_fdi.ESTADOS}
    if est and est not in conocidos:
        raise ValueError(f"estado «{estado}»: los del tablero son {', '.join(sorted(opp_fdi.ESTADOS))}")
    deptos = _departamentos()
    pedido = _sin_tildes(departamento)
    numero = next((n for n, nombre in deptos.items() if _sin_tildes(nombre) == pedido), None)
    if numero is None:
        parecidos = [n for n in deptos.values() if _sin_tildes(n)[:3] == pedido[:3]] or sorted(deptos.values())
        raise ValueError(f"departamento «{departamento}»: no está en el tablero. Hay: {', '.join(parecidos)}")
    try:
        cartera, ruta = cache.archivo(
            cache.directorio() / "fdi" / f"{numero}_{anio}.html",
            lambda destino: opp_fdi.descargar(destino, numero, anio),
            _leer_cartera,
            TTL_FDI,
            url=opp_fdi.url(numero, anio),
        )
    except opp_fdi.FdiInvalido as e:
        raise ValueError(f"{deptos[numero]} {anio}: {_sin_archivo(e)}") from None
    palabras = _sin_tildes(buscar).split()
    proyectos: list[ProyectoFdi] = [
        {**p, "ultima_certificacion": _ultima(cartera["certificaciones_por_mes"].get(p["codigo"], {}), anio)}
        for p in cartera["proyectos"]
        if (not est or _sin_tildes(p["estado"]) == est) and all(w in _sin_tildes(p["nombre"]) for w in palabras)
    ]
    return {
        "departamento": cartera["departamento"],
        "anio": cartera["anio"],
        "alicuota_pct": cartera["alicuota_pct"],
        "presupuesto": cartera["presupuesto"],
        "comprometido": cartera["comprometido"],
        "certificado_con_ajustes": cartera["certificado_con_ajustes"],
        "total": len(proyectos),
        "proyectos": proyectos,
        "nota": (
            "Cartera del FDI del departamento en el año, con proyectos de años anteriores todavía abiertos. "
            "`financiamiento_opp` es lo que paga el Fondo (85 % en la regla general, con ampliaciones): no es el "
            "costo de la obra. `ultima_certificacion` es el último mes con avance de obra pagado: un proyecto en "
            "EJECUCIÓN con certificaciones ya tiene contratista. Pesos corrientes."
        ),
        "fuente": FUENTE_FDI,
        "bajado": cache.sello(ruta),
    }
