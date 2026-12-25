"""Qué puede consultar cada perfil: la puerta de entrada de quien no sabe por dónde empezar.

Quien conecta el servidor por primera vez no conoce los nombres de las herramientas. `que_puedo_consultar`
le da, para su trabajo, las herramientas que le sirven y tres preguntas que puede copiar tal cual. Cada
herramienta y cada pregunta dicen si se pueden usar en la URL pública (`en_remoto`) o solo con la
instalación local, porque el plan pone la URL pública como el único camino de entrada para no técnicos.

`tests/test_perfiles.py` exige que cada nombre exista y que cada pregunta use herramientas de su perfil.
Las páginas largas, con tareas resueltas paso a paso, están en `docs/perfil-escribano.md` y
`docs/perfil-contador.md`.
"""

from __future__ import annotations

from collections.abc import Collection

from typing_extensions import TypedDict

from mcp_uruguay import cache


class _Perfil(TypedDict):
    descripcion: str
    herramientas: tuple[tuple[str, str], ...]  # (nombre, para qué le sirve a este perfil)
    preguntas: tuple[tuple[str, tuple[str, ...]], ...]  # (pregunta modelo, herramientas que la responden)


PERFILES: dict[str, _Perfil] = {
    "escribano": {
        "descripcion": "Escrituras, compraventas y contratos: cotizaciones, índices, plazos y documentos.",
        "herramientas": (
            ("cotizacion", "la cotización del BCU de un día, con su fecha efectiva"),
            ("cotizacion_mensual", "el promedio mensual del BCU, mes a mes"),
            ("pesos_constantes", "llevar un monto de una fecha a pesos de otra, con UI o IPC"),
            ("ajuste_alquiler", "el ajuste de un alquiler por el índice que fija el contrato"),
            ("validar_documento", "el dígito verificador de una cédula o un RUT"),
            ("feriados", "feriados del año y días hábiles de un rango"),
            ("semana", "la semana ISO de una fecha"),
            ("leyes", "leyes promulgadas desde 1985, con enlace a IMPO"),
            ("norma_impo", "el texto de una norma en IMPO"),
            ("geocodificar_direccion", "ubicar una dirección (no identifica padrón)"),
            ("debida_diligencia", "si una cédula o un RUT figura como PEP, proveedor del Estado o sancionado"),
        ),
        "preguntas": (
            (
                "¿Cuál fue la cotización del dólar billete del BCU del último día hábil anterior al "
                "15 de noviembre de 2026?",
                ("cotizacion",),
            ),
            (
                "¿Cuántos días hábiles hay entre el 2 y el 31 de enero de 2027, y qué feriados caen en ese rango?",
                ("feriados",),
            ),
            ("¿Es correcto el dígito verificador de la cédula 1.234.567-2?", ("validar_documento",)),
        ),
    },
    "contador": {
        "descripcion": "Liquidaciones, balances y ajustes: tipo de cambio, inflación e índices.",
        "herramientas": (
            ("cotizacion", "la cotización del BCU de un día, con su fecha efectiva"),
            ("cotizacion_mensual", "el promedio mensual del BCU, mes a mes"),
            ("pesos_constantes", "llevar montos a pesos de una fecha base, con UI o IPC"),
            ("ajuste_alquiler", "el ajuste de un alquiler por CRA, IPC, UR o URA"),
            ("validar_documento", "el dígito verificador de un RUT o una cédula, también en lote"),
            ("feriados", "feriados del año y días hábiles de un rango"),
            ("variacion_real", "la variación de un monto descontada la inflación"),
            ("vencimientos_dgi", "cuándo vence una obligación en el calendario de la DGI"),
            ("tasas_dgi", "las tasas de interés mensuales de la DGI (mora, facilidades)"),
            ("valor_bps", "salario mínimo, BPC, BFC o UR vigentes en un mes"),
            ("ipc_uruguay", "el IPC mensual del INE"),
        ),
        "preguntas": (
            ("¿Cuál fue el promedio mensual del dólar del BCU en cada mes de 2026?", ("cotizacion_mensual",)),
            (
                "Llevá $100.000 de enero de 2024 a pesos de octubre de 2026 con la UI.",
                ("pesos_constantes",),
            ),
            (
                "Un alquiler de $25.000 pactado en marzo de 2025 se ajusta por IPC en marzo de 2026: ¿cuánto queda?",
                ("ajuste_alquiler",),
            ),
        ),
    },
    "periodista": {
        "descripcion": "Notas con datos: ríos, clima, compras del Estado, Parlamento y datos abiertos.",
        "herramientas": (
            ("nivel_rio", "el nivel de un río en una estación, día a día"),
            ("nivel_rio_comparado", "el nivel de los últimos días contra los mismos días de otros años"),
            ("clima", "lluvia y temperatura diarias de INIA Salto Grande desde 1970"),
            ("avisos_inumet", "los avisos vigentes de INUMET"),
            ("buscar_datasets_catalogo", "buscar datasets en el catálogo de datos abiertos"),
            ("recursos_catalogo", "los archivos de un dataset del catálogo"),
            ("compras_estado", "compras del Estado por texto, organismo o proveedor"),
            ("adjudicaciones_recientes", "compras adjudicadas recientes de un organismo (ARCE)"),
            ("asistencia_parlamentaria", "asistencia de legisladores a las sesiones"),
            ("proyectos_parlamento", "proyectos entrados al Parlamento"),
            ("pedidos_de_informes", "pedidos de informes de legisladores"),
            ("resultados_electorales", "resultados de una elección, del país o de un departamento"),
        ),
        "preguntas": (
            (
                "¿Cómo está hoy el río Uruguay en Salto comparado con los mismos días de otros años?",
                ("nivel_rio_comparado",),
            ),
            (
                "¿Qué datasets abiertos hay sobre accidentes de tránsito y qué archivos tiene el primero?",
                ("buscar_datasets_catalogo", "recursos_catalogo"),
            ),
            ("¿Qué compras del Estado de 2026 mencionan ambulancias?", ("compras_estado",)),
        ),
    },
    "investigador": {
        "descripcion": "Series para analizar: indicadores sociales, agua, agro, clima y datos abiertos.",
        "herramientas": (
            ("buscar_indicador_social", "buscar indicadores sociales del Observatorio del MIDES"),
            ("indicador_social", "la tabla de un indicador social, por período y dimensión"),
            ("buscar_datasets_catalogo", "buscar datasets en el catálogo de datos abiertos"),
            ("recursos_catalogo", "los archivos de un dataset del catálogo"),
            ("filas_catalogo", "las filas de una tabla del catálogo cargada en su datastore"),
            ("calidad_agua", "los análisis de OSE del agua potable, por localidad"),
            ("balance_hidrico", "el balance hídrico que modela INIA-GRAS en una celda de 30 km"),
            ("observaciones_inumet", "observaciones de siete estaciones de INUMET, agregadas por día"),
            ("precio_hacienda", "el precio mensual de la hacienda gorda (INAC)"),
            ("precio_racion", "el precio de raciones a retirar de planta (Cámara Mercantil)"),
            ("remision_leche", "litros de leche remitidos a planta y su composición (INALE)"),
            ("ipc_uruguay", "el IPC mensual del INE"),
            ("desempleo_ine", "la tasa de desempleo de la ECH del INE, por área"),
        ),
        "preguntas": (
            (
                "¿Qué indicadores sociales hay sobre pobreza y qué valores tiene el primero por departamento?",
                ("buscar_indicador_social", "indicador_social"),
            ),
            (
                "¿Cómo estuvo el agua disponible en el suelo mes a mes en Tacuarembó (lat -31.71, lon -55.98)?",
                ("balance_hidrico",),
            ),
            (
                "Buscá en el catálogo de datos abiertos datasets del INE sobre población y listá sus archivos.",
                ("buscar_datasets_catalogo", "recursos_catalogo"),
            ),
        ),
    },
}


class HerramientaDelPerfil(TypedDict):
    nombre: str
    para_que: str
    en_remoto: bool


class PreguntaModelo(TypedDict):
    pregunta: str
    herramientas: list[str]
    en_remoto: bool


class QuePuedoConsultar(cache.Procedencia, TypedDict):
    perfil: str
    descripcion: str
    herramientas: list[HerramientaDelPerfil]
    preguntas: list[PreguntaModelo]
    nota: str


NOTA = (
    "en_remoto=true: se puede usar en la URL pública (https://mcp.cuantocuestauruguay.com/mcp); false: solo "
    "con la instalación local (uvx mcp-uruguay). La instancia pública puede ir en una versión anterior. Cada "
    "respuesta trae su fuente y su fecha de descarga: citarlas junto al número."
)


def sin_documentos(datos: QuePuedoConsultar) -> QuePuedoConsultar:
    """El piloto no sugiere enviar documentos, ni siquiera como pregunta de ejemplo."""
    alternativa: PreguntaModelo = {
        "pregunta": "¿Cuál fue el promedio mensual del dólar del BCU en enero de 2026?",
        "herramientas": ["cotizacion_mensual"],
        "en_remoto": True,
    }
    return {
        **datos,
        "herramientas": [h for h in datos["herramientas"] if h["nombre"] != "validar_documento"],
        "preguntas": [alternativa if "validar_documento" in p["herramientas"] else p for p in datos["preguntas"]],
    }


def consultar(perfil: str, remotas: Collection[str]) -> QuePuedoConsultar:
    """Las herramientas y las preguntas modelo de `perfil`, marcando cuáles atiende la URL pública."""
    datos = PERFILES.get(perfil.strip().lower()) if isinstance(perfil, str) else None
    if datos is None:
        raise ValueError(f"perfil desconocido: {perfil!r}. Perfiles: {', '.join(PERFILES)}.")
    return {
        "perfil": perfil.strip().lower(),
        "descripcion": datos["descripcion"],
        "herramientas": [
            {"nombre": nombre, "para_que": para_que, "en_remoto": nombre in remotas}
            for nombre, para_que in datos["herramientas"]
        ],
        "preguntas": [
            {"pregunta": texto, "herramientas": list(usadas), "en_remoto": all(n in remotas for n in usadas)}
            for texto, usadas in datos["preguntas"]
        ],
        "nota": NOTA,
    }
