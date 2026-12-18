"""Política de frescura uniforme para las respuestas que salen de una copia en disco.

Una copia servida no dice por sí sola si sigue siendo razonable confiar en ella. Cada respuesta con
copias agrega:

- `edad_horas`: horas desde que se bajó la copia más reciente que respaldó la respuesta.
- `desactualizado`: si esa edad supera el umbral de frescura de la fuente.
- `vigente_hasta`: hasta cuándo esa copia se considera fresca.
- `copia_vencida` + `aviso`: cuando está desactualizada (o cuando el refresco falló y se sirvió la
  copia anterior), con el mismo patrón que ya usaba `precio_tierra`.
- `datos_hasta`: la fecha del último dato real de la serie, cuando la respuesta la trae sin
  adivinarla. Un `null` por día incompleto no se confunde con un atraso de carga.

Los umbrales son deliberadamente conservadores y viven en un solo lugar. Un mes cerrado del BCU no
cambia nunca, pero su copia igual envejece: el aviso dice de cuándo es la copia, no afirma que el
dato sea falso.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any, Optional

from mcp_uruguay import cache

#: Horas que una copia se considera fresca, por fuente. Las fuentes de río se publican a diario y
#: se consultan para “hoy”; el BCU publica la cotización del día durante la mañana; INIA, OSE e
#: INUMET actualizan con días o meses de por medio. El resto usa un mes por defecto.
UMBRALES_HORAS: dict[str, float] = {
    "bcu": 24,
    "ctm": 12,
    "salto_grande": 12,
    "ina": 12,
    "dinagua": 12,
    "inia": 365 * 24,
    "inia_grilla": 365 * 24,
    "ose": 365 * 24,
    "inumet": 365 * 24,
    "inumet_avisos": 1,
}
UMBRAL_POR_DEFECTO = 30 * 24


def umbral_de_fuente(fuente: str) -> float:
    """El umbral de frescura, en horas, para el nombre de una fuente o de una carpeta de caché."""
    return float(UMBRALES_HORAS.get(fuente, UMBRAL_POR_DEFECTO))


def _umbral_de_copia(archivo: str) -> float:
    from mcp_uruguay import contrato

    clave = contrato._clasificar(archivo)  # noqa: SLF001 - es la única clasificación de copias
    carpeta = archivo.replace("\\", "/").partition("/")[0]
    if clave and clave in UMBRALES_HORAS:
        return float(UMBRALES_HORAS[clave])
    return umbral_de_fuente(carpeta)


def _instante(texto: str) -> Optional[datetime]:
    try:
        return datetime.fromisoformat(texto)
    except (TypeError, ValueError):
        return None


def _datos_hasta(herramienta: str, r: dict[str, Any]) -> Optional[str]:
    """La fecha del último dato real que la respuesta ya declara, sin deducir de más."""
    candidatos: list[Any] = []
    if herramienta == "cotizacion":
        candidatos.append(r.get("fecha_cotizacion"))
    elif herramienta == "cotizacion_mensual":
        meses = [m.get("mes") for m in r.get("meses") or [] if isinstance(m, dict)]
        candidatos.append(meses[-1] if meses else None)
    elif herramienta == "nivel_rio":
        ultima = r.get("ultima_lectura") or {}
        candidatos.append(ultima.get("fecha") if isinstance(ultima, dict) else None)
    elif herramienta == "nivel_rio_comparado":
        actual = r.get("actual") or {}
        candidatos.append(actual.get("hasta") if isinstance(actual, dict) else None)
    elif herramienta == "nivel_rio_ina":
        candidatos.append(str(r.get("ultima_lectura") or "")[:10] or None)
    elif herramienta == "clima":
        candidatos.append(r.get("ultimo_dato"))
        periodo = r.get("periodo")
        if isinstance(periodo, str) and " a " in periodo:
            candidatos.append(periodo.rsplit(" a ", 1)[-1].strip())
    elif herramienta == "calidad_agua":
        trimestres = [t.get("trimestre") for t in r.get("trimestres") or [] if isinstance(t, dict)]
        candidatos.append(trimestres[-1] if trimestres else None)
    for clave in ("datos_hasta", "ultimo_dato", "ultima_lectura", "fecha_cotizacion", "ultima"):
        valor = r.get(clave)
        if isinstance(valor, dict):
            valor = valor.get("fecha") or valor.get("fecha_hora")
        candidatos.append(valor)
    for valor in candidatos:
        if isinstance(valor, str) and valor.strip():
            return valor.strip()
    return None


def enriquecer(herramienta: str, resultado: Any, copias: list[cache.CopiaUsada]) -> Any:
    """Agrega los campos de frescura a una respuesta que usó copias del disco.

    No toca respuestas que no son diccionarios ni cálculos sin copias. Si ya venía un
    `copia_vencida` por un refresco fallido, se conserva su aviso y se suma el de frescura solo si
    la copia además superó el umbral.
    """
    if not isinstance(resultado, dict) or not copias:
        return resultado
    instantes = [i for i in (_instante(c.get("bajado") or "") for c in copias) if i is not None]
    if not instantes:
        return resultado
    ahora = cache.ahora()
    mas_reciente = max(instantes)
    edad = max(0.0, (ahora - mas_reciente).total_seconds() / 3600.0)
    edad_horas = round(edad, 1)
    copia_reciente = max(
        (c for c in copias if _instante(c.get("bajado") or "") == mas_reciente),
        key=lambda c: len(c.get("archivo", "")),
    )
    umbral = _umbral_de_copia(copia_reciente.get("archivo") or "")
    desactualizado = edad > umbral
    vigente_hasta = (mas_reciente + timedelta(hours=umbral)).isoformat(timespec="minutes")

    datos: dict[str, Any] = {
        **resultado,
        "edad_horas": edad_horas,
        "desactualizado": desactualizado,
        "vigente_hasta": vigente_hasta,
    }
    hasta = _datos_hasta(herramienta, resultado)
    if hasta:
        datos["datos_hasta"] = hasta

    if desactualizado:
        aviso = (
            f"La copia usada se bajó hace {edad_horas} h y el umbral de frescura de esta fuente es "
            f"{umbral:g} h (vigente hasta {vigente_hasta}): puede estar desactualizada. Citá su `bajado`."
        )
        propio = datos.get("aviso")
        if propio:
            aviso = f"{propio} Además: {aviso}"
        datos["copia_vencida"] = True
        datos["aviso"] = aviso
    return datos
