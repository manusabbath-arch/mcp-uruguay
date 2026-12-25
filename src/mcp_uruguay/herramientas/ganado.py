"""Cattle and sheep stocks by department (DIEA-MGAP, Anuario Estadístico Agropecuario 2026, table 10)."""

from __future__ import annotations

from typing import Optional

from typing_extensions import NotRequired, TypedDict
from uydatos import diea_anuario_existencias as lector

from mcp_uruguay import cache
from mcp_uruguay.herramientas.comun import _sin_tildes

FUENTE_DIEA_EXISTENCIAS = (
    "MGAP-DIEA, Anuario Estadístico Agropecuario 2026, existencias por departamento (Declaración Jurada de DICOSE)"
)

NOTA = (
    "Existencias al 30 de junio de cada año, en miles de cabezas (11.582 son unos 11,6 millones), según las "
    "declaraciones juradas de DICOSE. El total del país lo suma el servidor desde los departamentos (en 2018 "
    "difiere en 1 del total publicado). Son animales en pie: no es faena, ni precio, ni producción. Es la "
    "edición 2026 del Anuario y llega a 2025. Un dato vacío no es cero."
)


class AnioGanado(TypedDict):
    anio: int
    vacunos_miles: Optional[float]
    ovinos_miles: Optional[float]


class DepartamentoGanado(TypedDict):
    departamento: str
    vacunos_miles: Optional[float]
    ovinos_miles: Optional[float]


class StockGanadero(cache.Procedencia, TypedDict):
    """La respuesta de `stock_ganadero()`."""

    departamento: Optional[str]
    anios: list[AnioGanado]
    departamentos: list[DepartamentoGanado]
    nota: str
    fuente: str
    bajado: str
    copia_vencida: NotRequired[bool]
    aviso: NotRequired[str]


def _cabezas_exactas(miles: Optional[float]) -> Optional[float]:
    """Miles de cabezas con tres decimales: la planilla y las sumas traen ruido binario por debajo de una cabeza."""
    return None if miles is None else round(miles, 3)


def _departamento(texto: str) -> Optional[str]:
    if not texto.strip():
        return None
    pedido = _sin_tildes(texto.strip())
    for nombre in lector.DEPARTAMENTOS:
        if _sin_tildes(nombre) == pedido:
            return nombre
    raise ValueError(f"departamento {texto!r}: los de la fuente son {', '.join(lector.DEPARTAMENTOS)}")


def stock_ganadero(departamento: str = "", desde: int = 0, hasta: int = 0) -> StockGanadero:
    """Existencias de vacunos y ovinos por año, del país o de un departamento."""
    elegido = _departamento(departamento)
    if desde < 0 or hasta < 0:
        raise ValueError(f"año negativo: desde {desde}, hasta {hasta}")
    if desde and hasta and desde > hasta:
        raise ValueError(f"desde {desde} es posterior a hasta {hasta}")
    filas, ruta = cache.archivo(
        cache.directorio() / "diea_anuario" / "existencias.xlsx",
        lector.descargar,
        lector.leer,
        cache.DIA,
        url=lector.URL,
    )
    valores = {(f["anio"], f["departamento"], f["especie"]): _cabezas_exactas(f["miles_cabezas"]) for f in filas}
    publicados = sorted({f["anio"] for f in filas})
    anios = [a for a in publicados if (not desde or a >= desde) and (not hasta or a <= hasta)]
    if not anios:
        raise ValueError(f"sin años en ese rango: la fuente va de {publicados[0]} a {publicados[-1]}")

    def de(anio: int, nombre: str, especie: str) -> Optional[float]:
        return valores[anio, nombre, especie]

    def total(anio: int, especie: str) -> Optional[float]:
        partes = [de(anio, nombre, especie) for nombre in ([elegido] if elegido else lector.DEPARTAMENTOS)]
        return None if any(p is None for p in partes) else _cabezas_exactas(sum(partes))

    return {
        "departamento": elegido,
        "anios": [{"anio": a, "vacunos_miles": total(a, "vacunos"), "ovinos_miles": total(a, "ovinos")} for a in anios],
        "departamentos": []
        if elegido
        else [
            {
                "departamento": nombre,
                "vacunos_miles": de(anios[-1], nombre, "vacunos"),
                "ovinos_miles": de(anios[-1], nombre, "ovinos"),
            }
            for nombre in lector.DEPARTAMENTOS
        ],
        "nota": NOTA,
        "fuente": FUENTE_DIEA_EXISTENCIAS,
        "bajado": cache.sello(ruta),
    }
