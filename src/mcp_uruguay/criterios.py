"""Criterios de uso: lo que alguien tiene que saber antes de usar un número en su trabajo.

Una trampa (`uru://trampas`) dice qué desconfiar de la fuente. Un criterio dice cómo se usa el dato:
qué cotización pide la DGI, qué no prueba un dígito verificador, qué plazos no cuenta `feriados`. Viaja
en la misma respuesta que el número, en `criterios`, para que el modelo no tenga que ir a buscarlo.

Cada criterio tiene `id` estable, las herramientas a las que aplica, un texto de 1 a 3 oraciones, su
fuente o autor y la fecha en que se revisó. Los primeros salen de lo que el proyecto ya tenía escrito y
revisado (`docs/escribanias.md`, la nota fiscal de `cotizacion`); los que sigan se escriben con quienes
usan el servidor en su trabajo, con su nombre si quieren figurar. La lista para leer está en
`docs/criterios.md`, y `tests/test_criterios.py` exige que esté al día.

No se agrega un criterio sin fuente: uno que no se puede rastrear es una opinión del servidor.
"""

from __future__ import annotations

from typing import Any, Callable, Optional

from typing_extensions import TypedDict


class CriterioUso(TypedDict):
    """Lo que viaja en la respuesta: el criterio sin la lista de herramientas, que ya es esta."""

    id: str
    texto: str
    fuente: str
    revisado: str  # AAAA-MM-DD


class Criterio(TypedDict):
    id: str
    herramientas: tuple[str, ...]
    texto: str
    fuente: str
    revisado: str
    # Si aplica a esta llamada, mirando los argumentos y el resultado; sin condición, aplica siempre.
    aplica: Optional[Callable[[dict[str, Any], Any], bool]]


_ESCRIBANIAS = "mcp-uruguay, docs/escribanias.md"

CRITERIOS: tuple[Criterio, ...] = (
    {
        "id": "crit-cotizacion-fiscal-dgi",
        "herramientas": ("cotizacion",),
        "texto": (
            "La guía de la DGI «Operaciones en moneda extranjera» (26/09/2023) indica el tipo de cambio "
            "interbancario del día anterior a la operación, o el del último día hábil anterior: con esta "
            "herramienta es pedir la fecha del día anterior con hacia_atras=true. Hay guías privadas que indican "
            "la compra del BROU, y e-Factura no especifica el campo. Confirmarlo con el contador."
        ),
        "fuente": (
            "DGI, guía «Operaciones en moneda extranjera» (26/09/2023); las otras versiones, relevadas en "
            "docs/2026-11-27-clientes-problemas-y-lo-que-ya-existe.md"
        ),
        "revisado": "2026-11-27",
        "aplica": lambda argumentos, _: argumentos.get("moneda") != "UI",
    },
    {
        "id": "crit-tipo-de-cambio-lo-decide-el-profesional",
        "herramientas": ("cotizacion", "cotizacion_mensual"),
        "texto": (
            "La herramienta devuelve la serie que publica el BCU y no decide qué cotización corresponde a un fin "
            "fiscal o a lo pactado en un contrato. Eso lo confirma el profesional."
        ),
        "fuente": _ESCRIBANIAS,
        "revisado": "2026-12-13",
        "aplica": None,
    },
    {
        "id": "crit-ui-promedio-del-mes",
        "herramientas": ("pesos_constantes", "variacion_real"),
        "texto": (
            "Con UI se usa el promedio del mes, no el valor de un día, y el mes en curso llega solo hasta hoy. "
            "No sirve para un cálculo diario sin redondeo: los índices van con seis decimales y los importes "
            "con dos."
        ),
        "fuente": _ESCRIBANIAS,
        "revisado": "2026-12-13",
        "aplica": lambda argumentos, _: argumentos.get("indice", "UI") == "UI",
    },
    {
        "id": "crit-digito-verificador-no-es-registral",
        "herramientas": ("validar_documento",),
        "texto": (
            "Comprobar el dígito verificador no identifica a una persona ni a una empresa, y no acredita su "
            "inscripción ni su situación ante DGI o BPS. Completar un número corto con ceros tampoco equivale "
            "a una consulta registral."
        ),
        "fuente": _ESCRIBANIAS,
        "revisado": "2026-12-13",
        "aplica": None,
    },
    {
        "id": "crit-habiles-no-son-plazos-procesales",
        "herramientas": ("feriados",),
        "texto": (
            "El rango incluye los dos extremos y se devuelven dos definiciones de día hábil: hay que decir cuál "
            "se usó. No cuenta ferias judiciales, feriados departamentales ni de convenios, y el régimen del "
            "plazo lo determina el profesional."
        ),
        "fuente": _ESCRIBANIAS,
        "revisado": "2026-12-13",
        # Con `anio` devuelve la lista del año, no un rango de días hábiles: el criterio no aplica.
        "aplica": lambda argumentos, _: bool(argumentos.get("desde") or argumentos.get("hasta")),
    },
    {
        "id": "crit-leyes-vacio-no-es-ausencia",
        "herramientas": ("leyes",),
        "texto": (
            "Cubre leyes promulgadas desde 1985: un resultado vacío fuera de esa cobertura no prueba que no haya "
            "normas, y un timeout no es una búsqueda sin resultados. El enlace a IMPO lleva al texto, no a una "
            "opinión sobre su vigencia."
        ),
        "fuente": _ESCRIBANIAS,
        "revisado": "2026-12-13",
        "aplica": None,
    },
    {
        "id": "crit-direccion-no-es-padron",
        "herramientas": ("geocodificar_direccion",),
        "texto": (
            "Hay que confirmar la `direccion_devuelta`: `puerta_exacta` describe la coincidencia dentro de la "
            "localidad devuelta. No prueba que sea el inmueble buscado ni identifica padrón, titularidad o "
            "linderos."
        ),
        "fuente": _ESCRIBANIAS,
        "revisado": "2026-12-13",
        "aplica": None,
    },
    {
        "id": "crit-el-indice-lo-fija-el-contrato",
        "herramientas": ("ajuste_alquiler",),
        "texto": (
            "El índice y los meses del ajuste los fija el contrato: la herramienta aplica los que se le piden "
            "y no los elige."
        ),
        "fuente": "mcp-uruguay, descripción de ajuste_alquiler",
        "revisado": "2026-12-13",
        "aplica": None,
    },
)

#: herramienta -> sus criterios, en el orden de `CRITERIOS`.
POR_HERRAMIENTA: dict[str, tuple[Criterio, ...]] = {}
for _criterio in CRITERIOS:
    for _nombre in _criterio["herramientas"]:
        POR_HERRAMIENTA[_nombre] = (*POR_HERRAMIENTA.get(_nombre, ()), _criterio)


def aplicables(herramienta: str, argumentos: dict[str, Any], resultado: Any) -> list[CriterioUso]:
    """Los criterios de esta herramienta que aplican a esta llamada, en la forma que viaja."""
    salida: list[CriterioUso] = []
    for c in POR_HERRAMIENTA.get(herramienta, ()):
        condicion = c["aplica"]
        if condicion is None or condicion(argumentos, resultado):
            salida.append({"id": c["id"], "texto": c["texto"], "fuente": c["fuente"], "revisado": c["revisado"]})
    return salida
