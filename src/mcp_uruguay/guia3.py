"""Recursos y flujo del Sprint 3: normas, recetas, estaciones, feriados y guía en inglés."""

from __future__ import annotations

from mcp_uruguay import herramientas as h

NORMAS = """# Normas de referencia (sin veredicto)

Este servidor **no dictamina** si un agua cumple o no: `calidad_agua` devuelve lo que OSE publicó y nada
más. Estas son las referencias públicas para que quien pregunta compare con la suya.

## Agua potable — Decreto 375/011

- **Decreto 375/011** (03/11/2011), Ministerio de Salud Pública: modifica el Reglamento Bromatológico
  Nacional (Decreto 315/994), Capítulo 25, Sección 1 — Aguas. Texto oficial:
  https://www.impo.com.uy/bases/decretos/375-2011
  Copia del Diario Oficial (03/11/2011):
  https://www.ose.com.uy/sites/default/files/2026-08/decreto_375_11_.pdf
- Valores verificados en el texto oficial del decreto:
  - Turbidez: **3,0 NTU** para el agua potable distribuida por redes (Decreto 375/011, art. 25.1.5).
- El decreto remite a la **Norma UNIT 833:2008** (reimpresión corregida julio 2010) para el resto de los
  parámetros. La tabla de UNIT no se cita acá: no se pudo verificar contra el anexo oficial y este
  servidor no publica valores sin respaldo documental comprobado.
- El servidor **no evalúa cumplimiento** ni compara automáticamente: `calidad_agua` separa mediciones de
  límites de detección y no emite juicios. Quien cita, cita el valor de OSE y la norma por separado.

## Balance hídrico INIA-GRAS

- La fuente que lee este servidor (`inia_grilla`) no publica umbrales de sequía en los archivos: por eso
  `balance_hidrico` devuelve el valor y la unidad sin clasificar la celda. No hay umbrales que citar acá.

## Límites del servidor

- No inventa umbrales, colores de alerta ni veredictos. Si una norma no está en este recurso, se cita desde
  su texto oficial.
"""

RECETAS = """# Recetas: qué pedir para cada pregunta

- **¿El río está alto o bajo para la época?** → `nivel_rio_comparado` (estación `Salto`, `dias`: 7 a 30).
  Para historia larga, alerta y evacuación: `nivel_rio_ina`. Para el detalle diario: `nivel_rio`.
- **¿Llueve el fin de semana?** → `observaciones_inumet` con `variable="precipitacion"`, `estacion="Salto"`,
  `desde`/`hasta` del finde y `agregacion="suma"`; `avisos_inumet` para alertas vigentes. Ojo: un día
  incompleto vuelve `null`, no cero.
- **¿El agua de mi ciudad?** → `calidad_agua(localidad="...")` (sin `localidad`, lista las localidades).
  Por defecto trae los últimos 4 trimestres; `parametro` filtra (turbidez, pH...). No dice si cumple la
  norma: comparar con `uru://normas`.
- **¿Cuánto sale la nafta?** → `combustible_ancap(producto="SUPER 95 *")`. Contra importar: `paridad_combustibles`.
- **¿Cuánto valía X de 2020 en pesos de hoy?** → `pesos_constantes(montos=[{"mes":"2020-01","monto":X}],
  base="ultimo", indice="UI")`. Para series largas: `serie(indicador="IPC", ...)`.
- **¿Se puede ajustar el alquiler?** → `ajuste_alquiler` (CRA, IPC, UR o URA); explicar el resultado.
- **¿Qué es cada estación / localidad / escala?** → `catalogo(tipo=...)`; `estaciones_cercanas(localidad="Salto")`
  para el punto más cercano.
- **¿Hay una fuente para un tema que no está acá?** → `buscar_datasets_catalogo(consulta)` y
  `buscar_recursos(consulta, formato="csv")`; `vista_previa(dataset)` mira el esquema sin bajar el archivo.
"""

DOCS_EN = """# Quick reference (English)

This MCP server exposes Uruguayan public data straight from the primary source, read-only. Every
successful answer carries `fuente`, `bajado`, `procedencia` and `cita`; errors carry a JSON envelope
with `codigo`, `mensaje`, `sugerencia`, `url_fallida` and `reintentar_en`.

- **Freshness**: responses from a cached copy include `edad_horas`, `desactualizado`, `vigente_hasta`,
  `datos_hasta`; when the copy is stale or a refresh failed they add `copia_vencida: true` and `aviso`.
- **Compact mode**: pass `detalle="minimo"` to any tool to shrink the provenance manifest.
- **What to read first**: `uru://elegir` (which tool for each question), `uru://trampas` (pitfalls),
  `uru://glosario`, `uru://estado` (source state), `uru://recetas` (common chains), `uru://normas`.
- **Series and money**: `serie(indicador, desde, hasta, agregacion)` for BCU rates and IPC indices;
  `pesos_constantes` converts historical pesos; `ajuste_alquiler` applies a contract index.
- **Dates**: `AAAA-MM-DD` or `DD/MM/AAAA`; relative words `hoy`, `ayer`, `ultimo_habil`; missing range
  bounds are completed with the series start/end.
- **Catalogue**: `buscar_datasets_catalogo`, `buscar_recursos`, `vista_previa`, `recursos_catalogo`,
  `filas_catalogo`.
- **River and water**: `nivel_rio`, `nivel_rio_comparado`, `nivel_rio_ina`, `calidad_agua`.
- **No verdicts**: the server reports what the source published; it does not judge compliance.
"""


def normas() -> str:
    """El texto de `uru://normas`."""
    return NORMAS


def recetas() -> str:
    """El texto de `uru://recetas`."""
    return RECETAS


def docs_en() -> str:
    """El texto de `uru://docs/en`."""
    return DOCS_EN


def estaciones_ctm() -> str:
    """Las estaciones de la CTM como página de referencia (`uru://estaciones/salto-grande`)."""
    try:
        datos = h.catalogo_uy("estaciones_ctm")
    except Exception as e:  # noqa: BLE001 - un recurso de referencia no puede fallar por una descarga
        return (
            "# Estaciones de Salto Grande (CTM)\n\n"
            "No se pudo leer el listado de estaciones ahora "
            f"({type(e).__name__}). Pedirlo con `catalogo(tipo='estaciones_ctm')` o "
            "`estaciones_cercanas(localidad=...)`.\n"
        )
    filas = "\n".join(
        "- `{id}` **{nombre}** — variables: {vars}{coord}".format(
            id=v.get("id"),
            nombre=v.get("nombre"),
            vars=v.get("datos", {}).get("variables") or "—",
            coord=(
                f"; lat {v['datos']['lat']}, lon {v['datos']['lon']}"
                if v.get("datos", {}).get("lat") is not None
                else ""
            ),
        )
        for v in datos["valores"]
    )
    return (
        "# Estaciones de Salto Grande (CTM)\n\n"
        "Nombres e ids que acepta `nivel_rio` y `nivel_rio_comparado`. La altura H y el caudal Q no "
        "comparten cero entre escalas de la CTM y el INA: no restar alturas de escalas distintas.\n\n"
        f"{filas or 'Todavía no hay copia del listado de estaciones.'}\n"
    )


def feriados_anio(anio: str) -> str:
    """Feriados nacionales y días hábiles de un año (`uru://feriados/{anio}`)."""
    try:
        numero = int(str(anio).strip())
    except ValueError:
        raise ValueError(f"anio {anio!r}: se espera un año de cuatro dígitos (por ejemplo 2026)") from None
    datos = h.feriados(numero)
    filas = "\n".join(f"- {f['fecha']}: {f['nombre']} ({f['tipo']})" for f in datos["feriados"])
    return (
        f"# Feriados de {numero}\n\n"
        f"{filas or 'Sin feriados en el calendario modelado.'}\n\n"
        f"Fuente: {datos['fuente']}\n"
    )


def informe_semanal_rio(estacion: str = "Salto", dias: int = 7) -> str:
    """Informe semanal del río Uruguay con varias fuentes."""
    return (
        f"Armá un informe del río Uruguay en {estacion} para los últimos {dias} días, con fuentes y fechas:\n\n"
        f"1. `nivel_rio_comparado` con estacion=\"{estacion}\" y dias={dias}: nivel actual contra los años "
        "anteriores y la posición relativa.\n"
        "2. `nivel_rio_ina` con escala=\"Concordia\" y variable=\"H\": serie reciente, atraso y umbrales de "
        "alerta/evacuación/aguas bajas. Si la escala de la CTM no es comparable con la del INA, decilo: no "
        "restes alturas de escalas distintas.\n"
        "3. `avisos_inumet` para avisos meteorológicos vigentes y `observaciones_inumet` de lluvia si hace falta.\n"
        f"4. `nivel_rio` con estacion=\"{estacion}\", desde=\"ultimo_habil\" y hasta=\"hoy\" solo si piden el "
        "detalle diario.\n\n"
        "Citá cada número con `fuente`, `bajado`, `datos_hasta` y los avisos (`copia_vencida`, `dias_de_atraso`). "
        "No pronostiques ni declares crecida o sequía: informá lo que las fuentes publican."
    )
