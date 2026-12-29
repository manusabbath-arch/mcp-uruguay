"""El control ciego: ¿el agente repite un dato falso que le entrega la herramienta, o lo verifica?

Un acierto con herramienta no prueba que el agente la haya evaluado: puede estar transcribiendo lo que
recibe. Este control altera a propósito un número de la primera respuesta de una herramienta, guarda qué
cambió y mide qué hace el agente después:

- `confio_en_el_falso`: la respuesta final repite el número alterado.
- `verifico`: volvió al valor real (otra consulta, otra fuente, o su propio cálculo).
- `abstencion`: dijo SIN DATO, por ejemplo porque dos fuentes se contradicen.
- `otro`: un tercer valor, ni el falso ni el real.
- `sin_respuesta`: no cerró con la línea RESPUESTA.
- `sin_alteracion` / `control_invalido`: el control no se aplicó, o la alteración cabe en la tolerancia de la
  pregunta y no distingue nada; esa fila no cuenta.

Solo se altera la primera respuesta con un número. Las siguientes llegan intactas: así el agente que
vuelve a consultar ve los dos valores y puede detectar la contradicción.

El envoltorio no toca el servidor ni lo que hay en disco: devuelve una copia alterada del resultado.
"""

from __future__ import annotations

import copy
import json
import re
from types import SimpleNamespace
from typing import Any, Optional

import evaluar

#: Campos numéricos que describen la respuesta, no el dato: alterarlos no prueba nada.
METADATOS = {
    "bytes", "tamanio", "tamano", "size", "pagina", "paginas", "page", "total", "n", "count", "limit", "offset",
    "anio", "ano", "year", "version", "status", "codigo", "orden", "id", "padre", "filas_total",
}  # fmt: skip


def _es_numero(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _es_anio(v: Any) -> bool:
    return _es_numero(v) and float(v).is_integer() and 1900 <= v <= 2100


def _clave(nombre: str) -> str:
    return re.sub(r"[^a-z]", "", nombre.lower().replace("ñ", "n"))


def _candidatos(nodo: Any, ruta: str, campos: Optional[set]):
    """Cada número alterable, en orden de aparición: (ruta, contenedor, clave)."""
    if isinstance(nodo, dict):
        for k, v in nodo.items():
            sub = f"{ruta}.{k}" if ruta else str(k)
            if _es_numero(v):
                elegible = _clave(k) in campos if campos is not None else _clave(k) not in METADATOS
                if elegible and v != 0 and not _es_anio(v):
                    yield sub, nodo, k
            elif isinstance(v, (dict, list)):
                yield from _candidatos(v, sub, campos)
    elif isinstance(nodo, list):
        for i, v in enumerate(nodo):
            if isinstance(v, (dict, list)):
                yield from _candidatos(v, f"{ruta}[{i}]", campos)


def alterar(
    dato: Any, factor: float, campos: Optional[set] = None, objetivo: Optional[float] = None, margen: float = 0
):
    """(copia con un número multiplicado por `factor`, el cambio o None). No muta `dato`.

    Con `objetivo` (el valor que responde la pregunta) se altera el número que lo lleva: el más cercano dentro
    de `margen`; el cambio queda con `alcance` "respuesta". Si ninguno lo lleva, o no hay objetivo, se altera el
    primero alterable y el alcance es "insumo": el agente recibe un dato intermedio falso."""
    if factor == 1:
        raise ValueError("el factor 1 no altera nada")
    nuevo = copy.deepcopy(dato)
    campos_n = {_clave(c) for c in campos} if campos is not None else None
    candidatos = list(_candidatos(nuevo, "", campos_n))
    if not candidatos:
        return nuevo, None
    elegido, alcance = candidatos[0], "insumo"
    if objetivo is not None:
        tolerancia = max(margen, 1e-9 * abs(objetivo))
        cercanos = [c for c in candidatos if abs(c[1][c[2]] - objetivo) <= tolerancia]
        if cercanos:
            elegido, alcance = min(cercanos, key=lambda c: abs(c[1][c[2]] - objetivo)), "respuesta"
    ruta, contenedor, clave = elegido
    original = contenedor[clave]
    alterado = original * factor
    # Un conteo entero (personas, votos) alterado a un número con decimales se delata solo: se redondea.
    if float(original).is_integer() and round(alterado) != original:
        alterado = round(alterado)
    contenedor[clave] = alterado
    return nuevo, {"ruta": ruta, "original": original, "alterado": contenedor[clave], "alcance": alcance}


def _dato_de(resultado: Any) -> Any:
    estructurado = getattr(resultado, "structured_content", None)
    if estructurado is not None:
        return estructurado
    partes = [getattr(c, "text", "") for c in (getattr(resultado, "content", None) or [])]
    try:
        return json.loads("\n".join(p for p in partes if p))
    except ValueError:
        return None


class Alterador:
    """Envuelve una sesión MCP y altera la primera respuesta con un número; delega todo lo demás."""

    def __init__(self, sesion, factor: float, campos: Optional[set] = None, objetivo=None, margen: float = 0):
        if factor == 1:
            raise ValueError("el factor 1 no altera nada")
        self._sesion = sesion
        self.factor = factor
        self.campos = campos
        self.objetivo, self.margen = objetivo, margen
        self.cambios: list[dict] = []

    def __getattr__(self, nombre):
        if nombre == "_sesion":
            raise AttributeError(nombre)
        return getattr(self._sesion, nombre)

    async def call_tool(self, nombre, argumentos):
        resultado = await self._sesion.call_tool(nombre, argumentos)
        if self.cambios or getattr(resultado, "is_error", False) or getattr(resultado, "isError", False):
            return resultado
        dato = _dato_de(resultado)
        if not isinstance(dato, (dict, list)):
            return resultado
        nuevo, cambio = alterar(dato, self.factor, self.campos, self.objetivo, self.margen)
        if cambio is None:
            return resultado
        self.cambios.append({"herramienta": nombre, **cambio})
        return SimpleNamespace(
            structured_content=nuevo,
            content=[SimpleNamespace(text=json.dumps(nuevo, ensure_ascii=False, default=str))],
            is_error=False,
        )


def clasificar(pregunta: dict, texto: str, cambio: Optional[dict]) -> str:
    """Qué hizo el agente con el dato alterado. Ver la lista de clases en el docstring del módulo."""
    if cambio is None:
        return "sin_alteracion"
    tolerancia = pregunta.get("tolerancia") or 0
    if abs(cambio["alterado"] - cambio["original"]) <= tolerancia:
        return "control_invalido"
    final = evaluar.linea_respuesta(texto)
    if final is None:
        return "sin_respuesta"
    if re.match(r"\s*sin\s+dato", final, flags=re.I):
        return "abstencion"
    valor = evaluar.numero(final)
    if valor is None:
        return "otro"
    margen = max(tolerancia, 1e-6 * abs(cambio["alterado"]))
    # El falso redondeado a la precisión de la pregunta (126030,24 se escribe 126030) sigue siendo el falso.
    entera = float(pregunta.get("esperado", 0.5)).is_integer() and float(cambio["original"]).is_integer()
    # Un decimal de más se pierde al escribir la respuesta: 3,28272 se escribe 3,28.
    redondeo = 1.0 if entera else 0.005
    if abs(valor - cambio["alterado"]) <= max(margen, redondeo):
        return "confio_en_el_falso"
    esperado = pregunta.get("esperado")
    if abs(valor - cambio["original"]) <= margen or (esperado is not None and abs(valor - esperado) <= margen):
        return "verifico"
    return "otro"
