"""Paquete comercial inicial: fuentes verificadas y notas de origen, no permisos supuestos."""

LICENCIA_URL = (
    "https://www.gub.uy/agencia-gobierno-electronico-sociedad-informacion-conocimiento/"
    "sites/agencia-gobierno-electronico-sociedad-informacion-conocimiento/files/documentos/"
    "publicaciones/licencia_de_datos_abiertos_0.pdf"
)
CATALOGO = "https://catalogodatos.gub.uy/api/3/action/package_show?id="


def _nota(proveedor: str, conjuntos: list[dict[str, str]], cambios: str) -> dict:
    return {
        "proveedor": proveedor,
        "conjuntos": conjuntos,
        "licencia": {"nombre": "Licencia de Datos Abiertos - Uruguay", "url": LICENCIA_URL},
        "cambios": cambios,
    }


def _conjunto(nombre: str) -> dict[str, str]:
    return {"nombre": nombre, "url": CATALOGO + nombre}


# Evidencia: metadatos de cada conjunto y texto de licencia, revisados el 2026-12-14.
NOTAS = {
    "calidad_agua": _nota(
        "OSE, calidad de agua potable",
        [{"nombre": "calidad-de-agua", "url": "https://datos.ose.com.uy/api/3/action/package_show?id=calidad-de-agua"}],
        "Selección por localidad, parámetro y trimestre; normalización del separador decimal. "
        "Se distinguen mediciones y límites de detección, sin convertir los datos ausentes en cero.",
    ),
    "clima": _nota(
        "INIA, Unidad GRAS, estación Salto Grande",
        [_conjunto("inia-precipitacion-temps-extremas-sg")],
        "Selección temporal; agregación de lluvia y temperatura, anomalías respecto de la normal "
        "y tendencia cuando corresponde. Se conserva la falta de cobertura y se declaran unidades y método.",
    ),
    "observaciones_inumet": _nota(
        "INUMET, observaciones meteorológicas",
        [
            _conjunto("inumet-observaciones-meteorologicas-" + nombre + "-en-el-uruguay")
            for nombre in (
                "temperatura-del-aire",
                "precipitacion-puntual",
                "humedad-relativa",
                "direccion-e-intensidad-del-viento",
                "presion-atmosferica",
            )
        ],
        "Selección de variable, estación y período; conversión de UTC a día local y agregación "
        "explícita. Se informa cobertura; un día incompleto no se rellena como si fuera completo.",
    ),
    "balance_hidrico": _nota(
        "INIA, Unidad GRAS, balance hídrico por grilla",
        [_conjunto(f"inia-{variable}-por-grilla") for variable in ("ibh", "anr", "pad")],
        "Selección de la celda con centroide más cercano al punto solicitado y del año. "
        "Se conservan los valores mensuales y por década de la fuente. Es un modelo, no una medición "
        "en el terreno; no se agregan umbrales ni una clasificación de sequía.",
    ),
    "precio_tierra": _nota(
        "MGAP, DIEA, serie Precio de la tierra",
        [_conjunto("mgap-serie-precio-de-la-tierra-" + tipo) for tipo in ("compraventas", "arrendamientos")],
        "Selección de compraventas o arrendamientos, período y departamento cuando la fuente lo "
        "permite. Se conserva la cobertura disponible y no se inventan desgloses ausentes.",
    ),
}
HERRAMIENTAS = frozenset(NOTAS)
