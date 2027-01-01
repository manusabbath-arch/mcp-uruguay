"""Guías para quien consume el servidor: flujos con sus trampas (prompts) y referencias (recursos).

Las herramientas devuelven datos; lo que no devuelven es el orden en que conviene pedirlos ni lo que
hay que desconfiar de cada fuente. Esto lo pone al alcance del cliente MCP sin cargar el contexto:
un prompt es una receta que el usuario elige, un recurso es una página de referencia que el cliente
lee cuando la necesita.

Cada flujo nombra herramientas reales y `tests/test_guias.py` falla si una deja de existir o cambia
de nombre. Las trampas son las que cada módulo declara en su docstring, medidas contra las fuentes
reales; no se agregan acá trampas que no estén medidas.
"""

from __future__ import annotations

from mcp_uruguay import guia3
from mcp_uruguay import herramientas as h

# --- Trampas por herramienta -----------------------------------------------------------------------
# herramienta -> la trampa que declara (una línea). `tests/test_guias.py` exige una por herramienta.
TRAMPAS: dict[str, str] = {
    "buscar_recursos": (
        "búsqueda a nivel de archivo en CKAN; `total` no aplica el filtro de formato y una página puede no "
        "tener el formato pedido"
    ),
    "vista_previa": (
        "es la copia del datastore de CKAN, no el archivo original; los valores vuelven como texto y `total` "
        "incluye el encabezado"
    ),
    "serie": (
        "devuelve el índice o la cotización, no la variación; el promedio mensual es simple y el mes en curso "
        "puede ser parcial"
    ),
    "catalogo": (
        "lee copias locales; localidades_ose puede bajar el dataset anual de OSE (decenas de MB) la primera vez"
    ),
    "estado_fuentes": (
        "estado local de la caché: no consulta las fuentes en vivo; `dias_de_atraso` es la edad de la "
        "copia, no el atraso del dato"
    ),
    "agenda_comisiones": "una citación anulada sigue en la lista; sin citación no quiere decir que no trabaje",
    "comision_parlamentaria": (
        "a quién recibió está en texto libre de las actas, no en un campo; `actas` sale de las 10 más recientes de la "
        "legislatura en curso"
    ),
    "llamados_abiertos": (
        "el plazo y las aclaraciones pueden cambiar después: se confirma en la publicación; cero con un inciso "
        "puede ser que el número no exista"
    ),
    "adjudicaciones_recientes": (
        "es por fecha de publicación, no de resolución; ARCE corta en 1000 sin avisar (lo marca `truncada`); "
        "no trae montos: van en `adjudicacion`"
    ),
    "adjudicacion": (
        "un monto por 1 HORA o 1 MES puede ser una tarifa y no el contrato; sin efecto o rechazadas no traen ítems; "
        "un proveedor extranjero no trae RUT"
    ),
    "proyectos_fdi": (
        "el financiamiento OPP no es el costo de la obra; la cartera de un año trae proyectos de años anteriores; "
        "Montevideo no recibe FDI; una aprobación reciente puede no figurar todavía"
    ),
    "debida_diligencia": (
        "«no figura» es de la copia consultada, no un certificado; `null` es no consultado; una cédula con "
        "dígito verificador inválido se rechaza antes de consultar; la mayoría de las sanciones traen el RUT "
        "ilegible y no se pueden cruzar"
    ),
    "cotizacion": (
        "un fin de semana o feriado no tiene cotización (la UI sí, todos los días): devuelve null salvo "
        "`hacia_atras`, y no salta más de una semana"
    ),
    "cotizacion_mensual": "el mes en curso es parcial y lo dice",
    "pesos_constantes": (
        "usa la Unidad Indexada promedio del mes; el mes en curso usa solo los días publicados hasta hoy, no "
        "el mes completo; es una decisión de análisis, no una lectura"
    ),
    "variacion_real": "con la UI, el mes en curso usa los días publicados",
    "ipc_argentina": "es un índice, no una inflación; la API sigue sirviendo bases discontinuadas",
    "ipca_brasil": "la tabla trae varias variables: una variación leída como índice no da error",
    "ipc_uruguay": (
        "es un índice, no una inflación; la base es octubre 2022 = 100 y la nota dice desde y hasta qué mes "
        "va la planilla: no se estiman meses faltantes"
    ),
    "desempleo_ine": (
        "el último dato publicado puede tener al menos un mes de atraso y las cifras están sujetas a revisión "
        "con el cierre anual de la base; mensual, trimestral y anual son frecuencias distintas: el trimestre es "
        "el promedio publicado de las estimaciones mensuales sin redondear y no se recalcula; un período con "
        "etiqueta y sin valor no se estima"
    ),
    "costo_construccion": (
        "es un índice con base junio 2023 = 100, no una inflación ni un precio; `general` y `privada` empiezan "
        "en 2023 y solo `publica` llega a 1976; un mes puede traer un salto brusco de variación mensual sin "
        "explicación en el resultado; los meses con nota al pie traen el índice corregido"
    ),
    "indice_salarios": (
        "son salarios nominales: no descuentan inflación (el real es otra planilla); es un índice con base julio "
        "2008 = 100, no pesos; sirve para cocientes, no para leerse solo"
    ),
    "combustible_ancap": "es el máximo al público con IVA; el precio ex planta es otro dataset y otro número",
    "ventas_combustible": (
        "la columna Unidad mezcla miles de m3 con toneladas; la ventana tiene huecos; comparar totales "
        "anuales sin mirar cuántos meses tiene cada año da comparaciones falsas"
    ),
    "paridad_combustibles": (
        "se compara sin impuestos contra sin impuestos; el GLP no se compara ($/L contra $/kg); el desglose del "
        "último PPI puede mezclar unidades (m3 contra litros) y traer ventanas descartadas por imposible sin "
        "decir cuál se usó en su lugar"
    ),
    "clima": (
        "el día va de 9 a 9; un vacío es nulo, no cero; la fuente se actualiza cada quincena y un rango más "
        "allá del último dato devuelve vacío sin aviso"
    ),
    "observaciones_inumet": (
        "la fuente publica en UTC y el día es el local (UTC-3); un día incompleto devuelve "
        "null; la agregación es obligatoria"
    ),
    "nivel_rio": "declara la cobertura; una estación sin lecturas no es un cero",
    "nivel_rio_comparado": (
        "la unidad de la altura la publica el servicio sin declararla y la cifra es viva: cambia entre dos corridas"
    ),
    "nivel_rio_ina": (
        "el id es de serie y no de estación (hay una 'Concordia' de Brasil); `dias_de_atraso: 0` solo garantiza "
        "para alturas (H), para caudales (Q) el dato viene con meses de atraso; el dato del día se carga por la "
        "tarde: mirar `dias_de_atraso`; un período que el rango corta viene con `completo: false`"
    ),
    "balance_hidrico": (
        "es la salida de un modelo para una pastura, no una medición en un campo; la fuente no declara "
        "umbrales de sequía y no se clasifica; la celda más cercana está a 30 km y el año en curso se publica "
        "con el mes a medio cerrar (no se incluye, y la `nota` dice cuál falta)"
    ),
    "precio_hacienda": (
        "en pie, 4ta balanza y en gancho son bases distintas y no se comparan; es el promedio mensual en USD "
        "corrientes, no el precio de la semana, y una celda vacía no es cero"
    ),
    "precio_racion": (
        "es USD/kg a retirar de planta, no el gordo ni el grano; USD 0.000 es cero publicado; la hoja ENGLISH "
        "no se lee; el GET puede devolver HTML de WAF"
    ),
    "costo_ute": (
        "los feriados sin punta son los 15 días que publica UTE (incluye los laborables), no los 5 pagos; la punta "
        "se elige entre 17–21, 18–22 y 19–23 y el pliego no incluye IVA; TRS va por mes calendario, no por el "
        "período de facturación"
    ),
    "remision_leche": (
        "es la remisión a plantas, no la producción total de leche; grasa y proteína son fracciones (0,0352 = "
        "3,52 %) aunque la planilla diga «%»; una parte de la serie es estimada y la fuente no dice qué meses"
    ),
    "stock_ganadero": (
        "son miles de cabezas, no cabezas, al 30 de junio; el total del país es la suma de los departamentos; son "
        "existencias y no dicen nada de precio ni de faena; la serie llega a 2025 (edición 2026 del Anuario)"
    ),
    "poder_compra_leche": (
        "es un índice (base 100), no pesos ni dólares; no es la rentabilidad de un tambo en particular"
    ),
    "precio_industria_lactea": (
        "es lo que vende la industria por litro de leche equivalente, no lo que cobra el tambo; los pesos no "
        "siempre son dólares por tipo de cambio"
    ),
    "precio_tierra": (
        "solo operaciones de 10 o más hectáreas; el precio es monto total sobre superficie total y en arrendamientos "
        "es por año; dólares corrientes; el semestre 999 es sin dato y se suma al año; un año que falta no es cero"
    ),
    "valor_bps": (
        "antes de 1993 los valores están en N$ y no se convierten; la vigencia es un mes y el valor rige hasta la "
        "siguiente; la UR del BPS difiere de la de IMPO en 8 meses; un mes futuro se rechaza"
    ),
    "bps_menu": "trae días conmemorativos y nodos de prueba; los nombres son del sitio, no un índice de indicadores",
    "bps_paneles": (
        "la mayoría de los bloques de los paneles no publica datos: el indicador lo dice con encontrado=false"
    ),
    "bps_indicador": (
        "una lista vacía es un bloque sin datos (16 de 118 responden); los valores son heterogéneos y no se "
        "convierten; pagina no siempre pagina"
    ),
    "vencimientos_dgi": (
        "el mes es el del vencimiento y no el del período; una fecha con resolución está prorrogada y la página no "
        "dice la original; vale desde `bajado`, la DGI prorroga durante el año; rangos y cuotas salen como texto"
    ),
    "tasas_dgi": (
        "el año entero va publicado por adelantado; es porcentaje mensual con coma y la historia solo está en los "
        ".ods, que no se leen"
    ),
    "ajuste_alquiler": (
        "el CRA no siempre es el cociente del IPC (desde 2023-02 sí; antes difiere hasta 0,03); antes de 1993 los "
        "valores están en N$; la fuente tiene typos que se rechazan con el mes; el decreto de la URA va corrido "
        "un mes; IMPO puede publicar la UR después que el BPS"
    ),
    "rios_del_pais": (
        "trae unos 6 días, sin historia; la altura no es comparable entre estaciones ni proveedores (el cero de la "
        "escala cambia); las estaciones se llaman por su lugar y no por su río; `cessHQ` y `cessQ` no se explican "
        "en la fuente; en reservas, `H.obs`, `V.cal` y `V.val` van sin unidad declarada y un -999 es sin dato"
    ),
    "avisos_inumet": (
        "sin histórico; una lista vacía no es una garantía de buen tiempo; `vence` no trae hora (está en el "
        "texto); la lista puede traer avisos vencidos (`vigente`); no se deducen zonas, umbrales ni colores "
        "que el aviso no diga"
    ),
    "calidad_agua": (
        "un `<5` es un límite de detección, no una medición, y no se promedia; el separador decimal cambia por "
        "localidad; una muestra puede tener varios laboratorios"
    ),
    "estaciones_cercanas": "buscar por el nombre del campo del servicio da lista vacía sin error",
    "geocodificar_direccion": (
        "ante lo que no encuentra devuelve el centro de la localidad, una puerta vecina u "
        "otra calle, sin error: mirar la calidad y `direccion_devuelta`, e indicar la localidad"
    ),
    "cercania": (
        "183 de 249 espacios son descentralizados: sin `tipo`, lo cercano rara vez es una biblioteca o un museo; "
        "es ubicación, no agenda; la distancia es en línea recta"
    ),
    "ubicar_punto": (
        "sin srsName=EPSG:4326 la capa llega en metros y ningún punto cae adentro; poblacion_2023 es la de la "
        "capa: la cifra que se cita es poblacion_oficial_2023"
    ),
    "capa_geografica": (
        "planos_balnearios son planos de fraccionamiento, no balnearios habilitados; asentamientos es la foto de "
        "2014, no la situación de hoy; una capa sin un elemento no dice que no exista"
    ),
    "localidad": (
        "el año sale del nombre del campo; el centro aproximado es el del rectángulo, no un centroide; "
        "pob_tot_23 no es la cifra oficial, y las localidades no suman el departamento ni el país"
    ),
    "resultados_electorales": (
        "los porcentajes van sobre emitidos con observados incluidos, así que los porcentajes "
        "de partido no suman 100 %; los observados no se reparten por partido ni localidad"
    ),
    "compras_estado": (
        "el importe es cantidad por precio unitario; un solo ítem puede dominar el total; hasta nueve de "
        "cada diez adjudicaciones pueden no traer modalidad (sin_modalidad), nunca como compra directa; "
        "revisar los atípicos antes de citar un total; `senales` no aplica el filtro `modalidad` y sus "
        "porcentajes de proveedores son sobre el importe con proveedor, con la cobertura aparte; la falta "
        "de modalidad por proceso no es la cifra por adjudicación; el ranking de `por_organismo` va por "
        "importe, no por concentración"
    ),
    "compras_proveedor": (
        "el documento lo aporta quien pregunta y la respuesta no trae el nombre: el `ocid` es la cita; un "
        "proveedor que no figura no es «no vendió»; si el documento es de una persona física, lo que le "
        "vendió al Estado es un dato personal; con `ocid` se ve al mismo proveedor en otros organismos sin "
        "saber quién es"
    ),
    "asistencia_parlamentaria": (
        "hay más personas que bancas (suplentes) y no hay identificador de persona: los homónimos se confunden"
    ),
    "leyes": "las filas no son leyes: hay duplicadas y una ley 0",
    "norma_impo": (
        "el texto es el publicado en esa ficha; no resuelve vigencia ni reformas y buscar por texto sigue en leyes"
    ),
    "pedidos_de_informes": "las respuestas llegan tarde: se compara la misma cohorte, no el total",
    "proyectos_parlamento": "un proyecto puede aparecer en dos legislaturas: las filas no son proyectos",
    "validar_documento": (
        "Excel convierte el RUT en número y se come el cero inicial; la validez es aritmética, no inscripción"
    ),
    "que_puedo_consultar": "en_remoto=false es solo la instalación local; la pública puede ir en otra versión",
    "semana": "el año de la semana ISO puede no ser el del día",
    "feriados": (
        "el 19/4, el 18/5 y el 12/10 se observan el lunes más cercano; hábil tiene dos definiciones; "
        "no incluye el día del Censo ni feriados departamentales"
    ),
    "buscar_datasets_catalogo": "cero coincidencias para una consulta no demuestra que no existan datos",
    "recursos_catalogo": "las URLs cambian cuando el organismo resube el archivo",
    "filas_catalogo": "es la copia del datastore, no el archivo; los valores son texto y total cuenta el encabezado",
    "buscar_indicador_social": "los nombres salen del título sin tildes; la copia del catálogo abierto es vieja",
    "indicador_social": "trae filas Total mezcladas, puede venir parcial y los mapas pueden traer un solo año",
    "diagnostico": "es la caché de esta máquina: una fuente que no aparece nunca se pidió",
}

# --- Fuentes que hoy no responden ------------------------------------------------------------------
# herramienta -> por qué no responde y desde cuándo, medido. No es una trampa del dato: es el estado de
# la fuente, y se saca de acá el día que vuelve. `scripts/humo.py` lleva la misma lista y
# `tests/test_guias.py` falla si se desincronizan.
# El 403 del Parlamento se resolvió con el `User-Agent` de uydatos 0.19.1
# (docs/2026-11-27-parlamento-403-es-el-user-agent.md) y los tres volvieron. `leyes` era la única que
# quedaba por su CSV de ~65 s contra el límite de CloudFront; el 2026-12-13 volvió a responder entero
# (dos bajadas frescas de 1.088.290 bytes) y salió de la lista. Si el CSV se corta otra vez, se
# re-agrega con el issue #2, que sigue abierto para el seguimiento. Siete semanas después el
# Parlamento pasó a 405 para `asistencia_parlamentaria` y `proyectos_parlamento`: entran en la lista.
# El 405 depende del origen: el 2026-12-21 lo recibieron los runners de GitHub y el 2026-12-26 las dos
# respondieron con datos desde una conexión en Uruguay, con la caché vacía.
_PARLAMENTO_405 = (
    "el Parlamento rechaza con 405 los pedidos desde algunos orígenes (los runners de GitHub el "
    "2026-12-21; desde una conexión en Uruguay respondió el 2026-12-26); "
    "issue #2: https://github.com/manusabbath-arch/mcp-uruguay/issues/2"
)
CAIDAS: dict[str, str] = {
    "asistencia_parlamentaria": _PARLAMENTO_405,
    "proyectos_parlamento": _PARLAMENTO_405,
}


def vecinos() -> str:
    """El texto de `uru://vecinos`."""
    return VECINOS


def estado() -> str:
    """El estado de las fuentes como página de referencia (`uru://estado`)."""
    import json

    datos = h.estado_fuentes()
    filas = "\n".join(
        "- `{fuente}`: última descarga {ultima}; atraso {dias} días; caché {cache}; {bytes} bytes; "
        "umbral {umbral:g} h; desactualizado {des}; último fallo {fallo}".format(
            fuente=f["fuente"],
            ultima=f["ultima_descarga"] or "—",
            dias=f["dias_de_atraso"] if f["dias_de_atraso"] is not None else "—",
            cache="sí" if f["cache_disponible"] else "no",
            bytes=f["bytes"],
            umbral=f["umbral_frescura_horas"],
            des="sí" if f["desactualizado"] else ("no" if f["desactualizado"] is False else "—"),
            fallo=f["ultimo_intento_fallido"] or "—",
        )
        for f in datos["fuentes"]
    )
    return (
        "# Estado de las fuentes\n\n"
        "Estado local de la caché; no consulta las fuentes.\n\n"
        f"{filas or 'Todavía no hay copias en esta máquina.'}\n\n"
        f"```json\n{json.dumps(datos, ensure_ascii=False, separators=(',', ':'))}\n```\n"
    )


def trampas() -> str:
    """Una página con la trampa de cada herramienta, en el orden en que las declara el servidor."""
    return _trampas(TRAMPAS)


def trampas_piloto() -> str:
    return _trampas({k: v for k, v in TRAMPAS.items() if k != "validar_documento"})


def _trampas(trampas: dict[str, str]) -> str:
    filas = "\n".join(f"- `{nombre}`: {texto}" for nombre, texto in trampas.items())
    if CAIDAS:
        caidas = "\n".join(f"- `{nombre}`: {texto}" for nombre, texto in CAIDAS.items())
        filas += f"\n\n## Fuentes que hoy no responden\n\n{caidas}"
    return (
        "# Trampas de cada herramienta\n\n"
        "Lo que cada lector sabe de su fuente y un cliente no ve en el número. Un null es sin dato, nunca cero; "
        "los lectores rechazan en vez de arreglar, y una respuesta sin error no es una respuesta sin trampa.\n\n"
        f"{filas}\n"
    )


def fuentes() -> str:
    """De dónde sale cada dato, tal como lo cita la propia respuesta en su campo `fuente`."""
    constantes = sorted(
        (nombre, valor) for nombre, valor in vars(h).items() if nombre.startswith("FUENTE_") and isinstance(valor, str)
    )
    filas = "\n".join(f"- {valor}" for _, valor in constantes)
    return (
        "# Fuentes\n\n"
        "Cada respuesta trae `fuente` (quién publica) y `bajado` (cuándo se obtuvo la copia usada, en hora de "
        "Uruguay, `-03:00`). Si la respuesta se arma con varias copias, `bajado` es la de la que aportó el "
        "dato más nuevo, y cada una conserva la suya en `procedencia`. Si se usó una copia vencida porque la "
        "fuente no respondió, trae también `copia_vencida: true` y un `aviso`. "
        "Citá las dos junto con el número.\n\n"
        f"{filas}\n"
    )


def estaciones_inumet() -> str:
    """Las siete estaciones de INUMET que acepta `observaciones_inumet`, con el nombre exacto."""
    from uydatos import inumet

    filas = "\n".join(f"- {nombre}" for nombre in inumet.ESTACIONES)
    return (
        "# Estaciones de INUMET\n\n"
        "`observaciones_inumet` acepta el nombre o una parte (por ejemplo `salto` resuelve a la de Salto). "
        "Si el texto coincide con más de una estación rechaza en vez de elegir.\n\n"
        f"{filas}\n"
    )


MONEDAS_BCU = (
    "# Monedas del BCU\n\n"
    "- `USD`: dólar estadounidense billete. Con `serie_dolar` se elige entre `billete` (DLS. USA BILLETE), "
    "`cable` (DLS. USA CABLE) y `promedio_fondo` (DLS.PROMED.FONDO), las tres que el BCU lista como "
    "cotizaciones interbancarias. No hay valor comprador y vendedor aparte: el web service da el mismo.\n"
    "- `UI`: Unidad Indexada, la que se usa para llevar pesos corrientes a pesos constantes.\n"
    "- `ARS`: peso argentino billete.\n"
    "- `BRL`: real brasileño billete.\n\n"
    "Todas se expresan en pesos uruguayos. Un fin de semana o feriado no tienen cotización, salvo la UI.\n"
)

# --- Referencias (recursos) ------------------------------------------------------------------------
# Un mismo cierre para todos los flujos: qué entregar. Evita que cada receta termine distinto.
ENTREGA = (
    "\n\nEntregá: (a) el resultado en una tabla o una frase, con su unidad; (b) `fuente` y `bajado` junto a "
    "cada número; (c) lo que no se pudo obtener y por qué, con el motivo que dio la herramienta. Un null es "
    "«sin dato», nunca cero. Si una herramienta rechaza, contá el motivo: no lo reemplaces con una estimación."
)

#: pregunta -> (herramienta que corresponde, herramienta con la que se confunde y por qué no).
ELEGIR: dict[str, tuple[str, str]] = {
    "¿Cuándo se reúne una comisión del Parlamento?": (
        "agenda_comisiones",
        "Citaciones por fecha. No `proyectos_parlamento`, que es lo que entró.",
    ),
    "¿Cómo pido audiencia en una comisión?": (
        "comision_parlamentaria",
        "Trae el correo, las próximas citaciones con orden del día y lo que tiene a estudio.",
    ),
    "¿Esta persona es PEP?": (
        "debida_diligencia",
        "Con la cédula. Cero es «no figura en la copia consultada», no un certificado.",
    ),
    "¿Quién ganó las compras de una intendencia este año?": (
        "adjudicaciones_recientes",
        "Con el organismo y el rango; después `adjudicacion` por cada id para monto y proveedor. No `compras_estado`, "
        "que recién tiene el año cuando termina.",
    ),
    "¿Qué obras financia el FDI en un departamento y en qué estado están?": (
        "proyectos_fdi",
        "Con el departamento. Un proyecto en EJECUCIÓN con `ultima_certificacion` ya tiene obra en marcha.",
    ),
    "¿Qué licitaciones puedo ofertar?": (
        "llamados_abiertos",
        "Lo que todavía recibe ofertas. No `compras_estado`, que es lo ya adjudicado.",
    ),
    "¿Cuánto le vendió esta empresa al Estado?": (
        "compras_proveedor",
        "Con el RUT o la cédula. No es `debida_diligencia`, que no dice montos, ni `compras_estado` si no "
        "sabés el organismo.",
    ),
    "¿Cómo está el río hoy en Salto?": (
        "nivel_rio",
        "No `nivel_rio_ina`: es otra escala (Concordia, Prefectura) y su caudal trae meses de atraso.",
    ),
    "¿El río está alto para la época?": (
        "nivel_rio_comparado",
        "No `nivel_rio`: da los días, no la comparación con otros años.",
    ),
    "¿Cómo fue el río en décadas pasadas, o está cerca de la alerta?": (
        "nivel_rio_ina",
        "No `nivel_rio`: la CTM cubre hasta 92 días por consulta y compara desde 2017.",
    ),
    "¿Cuánto llovió o qué temperatura hizo en Salto, con historia?": (
        "clima",
        "No `observaciones_inumet`: no trae la normal ni la anomalía.",
    ),
    "¿Qué temperatura, viento, humedad o presión hubo en otra ciudad?": (
        "observaciones_inumet",
        "No `clima`: es una sola estación, en Salto Grande. La agregación es obligatoria: max o min para "
        "temperatura, suma solo para lluvia.",
    ),
    "¿A cuánto estaba el dólar tal día?": (
        "cotizacion",
        "No `cotizacion_mensual`: es un promedio. Fin de semana o feriado: `hacia_atras=true`.",
    ),
    "¿Cuánto vale hoy un monto de otro año?": (
        "pesos_constantes",
        "No multipliques por la cotización del dólar: eso mide tipo de cambio, no inflación.",
    ),
    "¿Subió o bajó en términos reales?": (
        "variacion_real",
        "No restes inflación a la variación nominal: se dividen los factores.",
    ),
    "¿Cuánto sale la nafta?": (
        "combustible_ancap",
        "No `paridad_combustibles`: ese precio es ex planta y sin impuestos. Mirá el último mes con dato: "
        "la fuente puede estar meses atrasada.",
    ),
    "¿ANCAP cobra más que importar?": (
        "paridad_combustibles",
        "No `combustible_ancap`: el precio al público incluye impuestos y márgenes.",
    ),
    "¿Cuánta gente vive en tal lugar?": (
        "localidad",
        "No `ubicar_punto`: parte de coordenadas. Citar `poblacion_oficial_2023`.",
    ),
    "¿En qué departamento queda esta dirección?": (
        "geocodificar_direccion",
        "Después `ubicar_punto`. No al revés: `ubicar_punto` no busca por nombre.",
    ),
    "¿Cuál es la pobreza, el empleo o la educación?": (
        "buscar_indicador_social",
        "Después `indicador_social` con el nombre exacto. No adivines el nombre.",
    ),
    "¿Hay datos sobre un tema que ninguna herramienta cubre?": (
        "buscar_datasets_catalogo",
        "Devuelve fichas, no cifras. Decí que el servidor no calcula ese dato.",
    ),
    "¿Una cifra vieja viene de una copia vieja?": (
        "diagnostico",
        "No está en el núcleo: llamala con `usar_herramienta`. Lista muchos archivos, así que es para "
        "depurar, no para una consulta normal.",
    ),
}

#: herramienta -> qué pedir para que la respuesta no desborde. Medido sobre la 0.19.0.
TAMANO: dict[str, str] = {
    "nivel_rio_ina": (
        "hasta 400 días, diaria; hasta unos 15 años, mensual; más largo, anual o decadal. Una respuesta "
        "demasiado grande se rechaza y el error dice cuál pedir: para la serie entera, `decadal`"
    ),
    "nivel_rio": "hasta 92 días; para una pregunta de hoy alcanzan los 14 por defecto",
    "clima": "hasta 400 días; para un mes, pedir ese mes y no el año",
    "observaciones_inumet": "hasta 400 días por estación y variable; pedir una estación por llamada",
    "cotizacion_mensual": "hasta 240 meses; para dos fechas sueltas usar `cotizacion` dos veces",
    "compras_estado": "siempre con `organismo` o `buscar`, y `cantidad` baja; sin filtro resume el año entero",
    "calidad_agua": "siempre con `localidad`, `parametro` y un rango de uno o dos años",
    "localidad": "con `departamento`, bajar `cantidad` si solo importan las principales",
    "leyes": "acotar con `desde`/`hasta` o `buscar`; `cantidad` por defecto es 20",
    "capa_geografica": "filtrar por `departamento`, `nombre` o `lat`/`lon`; 100 balnearios son unos 28.000 caracteres",
}

#: herramienta -> cuánto tarda la primera vez. Medido el 9/12/2026 con la caché vacía y la 0.19.0, desde
#: un entorno en la nube: en una máquina local los tiempos son otros.
LENTAS: dict[str, str] = {
    "compras_estado": "varios minutos la primera vez de cada año (baja un ZIP de decenas de MB)",
    "clima": "más de un minuto la primera vez (unos 57 archivos)",
    "calidad_agua": "la primera consulta baja unos 122 MB",
    "observaciones_inumet": "la primera de cada variable baja su CSV entero (medido: 35 s en la de temperatura)",
    "pesos_constantes": "más de un minuto si los meses están separados por años: baja todos los intermedios",
    "variacion_real": "igual que `pesos_constantes` con el índice UI",
    "proyectos_parlamento": "sin `legislatura` baja nueve archivos",
    "leyes": "la fuente tarda unos 65 segundos en generar el archivo y a veces corta",
}

SIN_DATO = (
    "# Cuándo decir que no hay dato\n\n"
    "- **`null` en un valor**: la fuente no publicó ese punto. No es cero y no se interpola.\n"
    "- **Lista vacía sin error**: puede ser que no haya datos o que el pedido esté mal armado. Revisá los "
    "nombres y la ventana antes de concluir que no hay datos.\n"
    "- **Un hueco en `cobertura.huecos`**: días del rango sin lectura. Decí cuántos y de cuándo.\n"
    "- **`pocos_dias: true`**: el período tiene dato en menos de la mitad de sus días. Su media no lo representa.\n"
    "- **`completo: false`**: el período lo corta el rango pedido o es el que está en curso. Su total no se "
    "compara con los períodos enteros.\n"
    "- **`copia_vencida: true`**: la fuente no respondió y se usó una copia anterior. El dato existe pero "
    "puede estar desactualizado: citá la fecha de `bajado`.\n"
    "- **Error con motivo**: el lector rechazó el pedido o la fuente. Contá el motivo tal cual.\n"
    "- **`dias_de_atraso` alto**: la serie existe pero termina antes de hoy. No la presentes como actual.\n\n"
    "En todos los casos: decí cuál de estas situaciones es. «No hay datos» a secas no le sirve a quien pregunta.\n"
)

COMO_CITAR = (
    "# Cómo citar una cifra\n\n"
    "Plantilla: **valor y unidad**, organismo que publica (`fuente`), período del dato, y fecha en que se "
    "obtuvo la copia (`bajado`).\n\n"
    "Ejemplo: «El dólar billete cerró a $41,139 el 7 de diciembre de 2026 (Banco Central del Uruguay; "
    "consultado el 9 de diciembre de 2026).»\n\n"
    "- El período del dato y la fecha de consulta son dos fechas distintas: van las dos.\n"
    "- Cuando la respuesta se arma con **varias copias** (un rango que cruza meses, varios años, varios "
    "archivos), `bajado` es la fecha de la copia que aportó el dato **más nuevo**. Las demás, cada una con "
    "su fecha y su sha256, están en `procedencia`: la más vieja de esa lista es el límite de frescura de "
    "la respuesta.\n"
    "- Si el valor es un cálculo del servidor (pesos constantes, variación real, paridad), decilo y nombrá "
    "el método: no es una cifra oficial.\n"
    "- Si hubo `copia_vencida`, `pocos_dias` o un aviso, va en la misma frase que la cifra, no al final.\n"
    "- Este servidor no es oficial: si una cifra no coincide con la del organismo, vale la del organismo.\n\n"
    "## Constancia para un expediente\n\n"
    "Para adjuntar a un expediente hace falta además la pregunta y la versión del servidor, que no van en "
    "la respuesta: usá el flujo `constancia_de_consulta`. La constancia lleva la herramienta y los "
    "argumentos textuales, el resultado con su período, `fuente`, `bajado`, la `procedencia` con su "
    "`sha256` cuando venga, cada advertencia de la respuesta y la versión que informan las instrucciones "
    "y `diagnostico`.\n"
)

VECINOS = """\
Otros servidores y APIs para lo que este servidor no cubre. Se documenta en vez de copiar: una serie que \
otro publica mejor que acá no se duplica, se enlaza. Medido el 09/12/2026; lo agregado, el 13/12/2026; si \
algo de esta lista deja de responder, es más viejo que el dato.

## Energía: Balance Energético Nacional y matriz eléctrica

Un servidor MCP de la Open Knowledge Foundation, sobre el BEN que publica el MIEM en el catálogo nacional:
matriz eléctrica, potencia instalada, factor de emisión de la red, consumo final, abastecimiento primario,
importaciones de petróleo y gas, intercambio de electricidad y emisiones de CO2 por sector, con glosario.

- Documentación: https://mcp.okfn.org/docs/es/catalogs/uruguay/
- Código: https://github.com/okfn/mcp-datos-uruguay-ben
- Chat: https://mcp.okfn.org/ben-uruguay/

Acá no hay herramienta de energía: `combustible_ancap` es el precio al público del combustible, no el
balance. Para los datos crudos del BEN, el catálogo nacional también los tiene: `buscar_datasets_catalogo`.

## Macroeconomía

- **Banco Mundial** — la API responde y trae Uruguay por indicador:
  https://api.worldbank.org/v2/country/UY/indicator/NY.GDP.MKTP.CD?format=json (PIB en dólares corrientes;
  la respuesta trae su propio `lastupdated`). Sirve para el PIB, la población y los indicadores de
  desarrollo. Los valores son anuales y en dólares corrientes.
- **CEPALSTAT** — portal de datos de la CEPAL: https://statistics.cepal.org/portal/cepalstat/. Responde como
  sitio web; no se verificó una API pública para consultarlo por programa.
- **FMI** — no se enlaza: el 09/12/2026 la API del DataMapper contestó 403 a un pedido programático y el host
  del servicio SDMX (`dataservices.imf.org`) no resolvió. Si se necesita, mirar el portal a mano, no
  automatizarlo.
- **econuy** — biblioteca de Python para armar series macro de Uruguay desde el BCU y el INE (Apache-2.0,
  en PyPI: https://pypi.org/project/econuy/). No es una API ni una fuente oficial: es código para leer
  las fuentes; una cifra armada con econuy se cita con la fuente que él cita.

## Cotizaciones de calle: BROU y casas de cambio

`cotizacion` sirve la referencia del BCU; lo que paga una casa de cambio es otra cifra. Para eso:

- **datosUruguay** — API JSON propia, gratuita y sin clave, con 31 series de BCU, INE e INUMET y la
  compraventa del BROU cada 10 minutos: https://datosuruguay.com/api/v1/indicators. Licencia CC BY 4.0
  con atribución obligatoria, y límites de 20 pedidos cada 10 segundos y 300 por hora. Medido el
  13/12/2026: la serie del dólar del BCU llegaba al 11/12/2026. Es una tercera parte: no reemplaza al
  organismo.
- **DolarAPI Uruguay** — https://uy.dolarapi.com/v1/cotizaciones da compra y venta de casas de cambio.
  Es un scraper de DolarHoy, no una fuente oficial: medido el 13/12/2026, USD 40,30/42,80 con fecha de
  actualización propia.

Una cifra de estas se cita con la fuente que la publica, no como «del BCU».

## Estadísticas del INE

Un servidor MCP independiente sobre los cuadros del INE: desempleo, IPC, salario mínimo, población y otras
series. Responde preguntas simples, pero con un flujo de cinco pasos —buscar la operación, ubicar el cuadro,
listar sus series, elegir una y consultarla—: una pregunta simple cuesta varias llamadas.

- Servidor: https://mcp.cambio-uruguay.com/mcp/ine
- Código: https://github.com/eduair94/ine-uruguay-mcp

No es infraestructura oficial del INE. Su catálogo es una foto: el 29/11/2026 declaraba 228 cuadros legibles
de 341, con unas 14.005 series. Eso es lo que el parser informa, no una cobertura permanente ni la promesa de
que un cuadro siga con la misma forma. El 13/12/2026 su prueba de humo contestó desempleo, IPC y salario
mínimo desde cuadros reales del INE; el resto del catálogo no se validó uno por uno.

Su caché no es tan explícita como la de este servidor: si la descarga de un cuadro falla, puede servir una
copia anterior sin decirlo, y la respuesta no trae un `bajado` ni un `copia_vencida` equivalentes. Antes de
citar una cifra, mirá el período de la tabla y comprobala contra el cuadro oficial del INE.

Este servidor no lo proxya ni lo ejecuta: lo documenta. Una cifra que venga de ahí se cita con la fuente de
ese servidor, no con este de por medio.

## Texto de las leyes y qué decía un artículo en una fecha

`leyes` encuentra la ley y enlaza a IMPO, pero no trae su texto. Global law, de Lexifina, sí: el articulado de la
Constitución, códigos, leyes y decretos-ley tomado de IMPO, y para una parte de las normas también sus
versiones anteriores por fecha. Es gratuito y sin clave.

- Servidor MCP: https://global-law.lexifina.com/mcp
- API: https://global-law.lexifina.com/v1/search_law?query=licencia+anual&jurisdiction=uruguay
- Código y alcance: https://github.com/lexifina/uruguay-law

Medido el 10/12/2026: 15 artículos de 5 normas coincidieron con la página de IMPO. Límites: su registro
llegaba al 02/11/2026, la mayoría de las normas tiene una sola versión, y faltan la mayor parte de los decretos,
la normativa departamental y la jurisprudencia. Contesta 429 si se le pide muy seguido. Cada respuesta trae sus
advertencias (`caveats`): hay que leerlas. No es una fuente oficial: para citar, confirmar el texto en IMPO.

La propia IMPO publica su Banco de Datos como datos abiertos desde 2018: toda norma se sirve en JSON
agregando `?json=true` a su URL, con esquema en https://www.impo.com.uy/resources/basesIMPO.json (medido
el 13/12/2026: la Constitución completa llega en 351 KB, con articulado y URL por artículo, y la respuesta
declara ISO-8859-1, no UTF-8). Es la fuente oficial para leer el texto; este servidor todavía no la lee:
`leyes` enlaza y el texto se confirma ahí.

## Jurisprudencia y búsqueda en lenguaje natural

Lexifina no cubre la jurisprudencia. Uruleyes sí: indexa leyes, decretos, artículos y la Base
Jurisprudencial Nacional (BJN) con búsqueda híbrida. Sitio: https://uruleyes.com; API pública en
https://api.uruleyes.com (medida el 13/12/2026: `/health` responde `{"ok":true}`), con límite propio de
consultas. Código AGPL-3.0. No es una fuente oficial: para citar, el texto de IMPO o del BJN.

## Vivienda, autos usados y otras series de precio

Cambio Uruguay, del mismo autor del servidor del INE, publica comparadores de casas de cambio, alquileres
por barrio, autos usados y precios. API pública sin clave en https://api.cambio-uruguay.com; servidor MCP
hospedado en https://mcp.cambio-uruguay.com/mcp, con 39 herramientas (medido el 13/12/2026: la API respondió
con cotizaciones de casas de cambio). Código MIT, no oficial: cada cifra se cita con la suya.

## Catálogo de datos abiertos entre países

`buscar_datasets_catalogo` busca metadatos en catalogodatos.gub.uy. opendata-latam-mcp, un servidor local
(Python: https://github.com/alcastaro/opendata-latam-mcp), cruza siete portales CKAN —Uruguay entre
ellos— y lee filas donde el portal tiene DataStore: encontrar el dataset no es ver sus filas. No se
instala acá.

## Lo horario: ADME, UTE y el transporte de la IM

No se sirve y no se copia: UTE publica solo las últimas 24 horas de su demanda, así que tener la serie
exige una captura diaria propia, que este servidor no hace. ADME publica sus informes aparte. Quien
necesite la curva horaria, que la capture y la cite como propia: acá no está.

El transporte de Montevideo tampoco: la API que la Intendencia documentó (`transporteRest`, próximas
pasadas por parada) devolvió 302 y después 404 el 13/12/2026, sin JSON.

## La regla

`procedencia` y `diagnostico` hablan solo de las fuentes de este servidor. Una cifra que venga de un vecino
se cita con la fuente del vecino, no con este servidor de por medio.
"""

#: El parámetro de búsqueda libre de cada herramienta. Tiene cuatro nombres por historia, y renombrarlo rompe
#: a los clientes que ya llaman: se documenta y un test lo ata al registro (auditoría, 14/12/2026: un
#: agente llamó cuatro veces a `buscar_datasets_catalogo` con `texto`).
PARAMETRO_DE_TEXTO = {
    "buscar": ("compras_estado", "leyes", "proyectos_fdi", "proyectos_parlamento", "rios_del_pais"),
    "texto": ("llamados_abiertos", "comision_parlamentaria", "agenda_comisiones", "buscar_indicador_social"),
    "consulta": ("buscar_datasets_catalogo", "buscar_recursos"),
    "tema": ("pedidos_de_informes",),
}

GLOSARIO = (
    "# Glosario\n\n"
    "- **UI**: Unidad Indexada del BCU. Es el deflactor que usa `pesos_constantes` y `variacion_real` por "
    "defecto: una elección de análisis. El otro es el **IPC** del total del país del INE (`indice` IPC), que "
    "es el que se cita como inflación; los dos dan resultados distintos y hay que decir cuál se usó.\n"
    "- **IPC**: índice de precios al consumo. Es un índice, no una inflación: la inflación es la variación "
    "entre dos valores del índice.\n"
    "- **IPCA**: el índice de precios al consumo amplio de Brasil (IBGE). **IPC_AR**: el del INDEC, Argentina.\n"
    "- **Ex planta**: precio de salida de la refinería, sin impuestos ni márgenes. **Al público**: el máximo "
    "del surtidor, con IVA. No se comparan entre sí.\n"
    "- **Paridad de importación (PPI)**: precio que tendría importar el combustible, sin impuestos, calculado "
    "por URSEA. Es una referencia, no un precio vigente.\n"
    "- **Altura (H) y caudal (Q)**: metros sobre el cero de una escala y metros cúbicos por segundo. Escalas "
    "distintas no se comparan: la de Concordia (Prefectura/INA), la de Salto Grande Arriba o Abajo (INA) y "
    "la de Salto (CTM) no comparten cero, y las fuentes que lee este servidor no publican el datum de cada "
    "una; no se restan alturas entre escalas. En `estaciones_cercanas`, `unidades` (P mm, H m, Q m³/s) son "
    "inferidas por convención: el servicio de la CTM no las declara.\n"
    "- **Cota**: altura del terreno de un lugar respecto de un cero. Que el río esté a una altura no dice que "
    "el agua llegue a un lugar sin conocer la cota de ese lugar.\n"
    "- **Votos observados**: votos de mesa que se escrutan en mesas especiales. Por eso los emitidos no "
    "siempre cierran con la suma de opciones, anulados y en blanco.\n"
    "- **Población oficial**: la del Censo 2023 (`poblacion_oficial_2023`). La de la capa cartográfica "
    "(`poblacion_2023`) difiere y no es la que se cita.\n"
    "- **Copia vencida**: la fuente no respondió y se sirvió una copia anterior de la caché. El dato existe, "
    "pero su fecha es la de `bajado`.\n"
    "- **Null**: sin dato. No es cero y no se interpola.\n"
    "- **Fechas**: el formato que piden las descripciones es `AAAA-MM-DD`; además se acepta `DD/MM/AAAA`, "
    "que es como se escribe una fecha en Uruguay. Un día que no existe se rechaza igual.\n"
    "- **Buscar por texto**: el parámetro no se llama igual en todas. `buscar` en "
    + ", ".join(f"`{n}`" for n in PARAMETRO_DE_TEXTO["buscar"])
    + "; `texto` en "
    + ", ".join(f"`{n}`" for n in PARAMETRO_DE_TEXTO["texto"])
    + "; `consulta` en "
    + ", ".join(f"`{n}`" for n in PARAMETRO_DE_TEXTO["consulta"])
    + "; `tema` en "
    + ", ".join(f"`{n}`" for n in PARAMETRO_DE_TEXTO["tema"])
    + ".\n"
)


def elegir() -> str:
    """Qué herramienta responde cada pregunta, y con cuál no hay que confundirla."""
    filas = "\n".join(f"- **{pregunta}** `{h_}`. {por_que}" for pregunta, (h_, por_que) in ELEGIR.items())
    return f"# Qué herramienta elegir\n\n{filas}\n"


def tamano() -> str:
    """Qué rango y qué agregación pedir para que la respuesta no desborde, y qué tarda la primera vez."""
    pedir = "\n".join(f"- `{n}`: {t}" for n, t in TAMANO.items())
    lentas = "\n".join(f"- `{n}`: {t}" for n, t in LENTAS.items())
    return (
        "# Tamaño y tiempo de las respuestas\n\n"
        "Pedí el rango más corto y la agregación más gruesa que respondan la pregunta. Si hacen falta todas las "
        "filas, es un trabajo para un archivo, no para la conversación.\n\n"
        f"## Qué pedir\n\n{pedir}\n\n"
        "## Qué tarda la primera vez\n\n"
        "Avisale al usuario antes de llamar. Las siguientes llamadas salen del disco.\n\n"
        f"{lentas}\n"
    )


# --- Flujos (prompts) ------------------------------------------------------------------------------


def combustible_en_pesos_constantes(producto: str = "GASOIL 50-S", desde: str = "2022-02") -> str:
    """El precio de un combustible en pesos de un mismo mes, contra la paridad de importación."""
    return (
        f"Quiero saber cuánto costó de verdad {producto} desde {desde}, en pesos de un mismo mes, y cómo se ubica "
        "contra lo que costaría importarlo. Seguí este orden y no saltees pasos:\n\n"
        f"1. `combustible_ancap` con producto `{producto}` (sin argumentos lista los productos). Es el precio "
        "máximo al público con IVA, mensual y en pesos corrientes. Un mes sin cotización es un hueco: "
        "no lo interpoles.\n"
        '2. `pesos_constantes` con los montos {"AAAA-MM": precio} de ese paso y como base el último mes con '
        "Unidad Indexada publicada. Elegir la base es una decisión de análisis: decí cuál usaste.\n"
        "3. `variacion_real` entre el primer y el último mes: da la variación nominal, la inflación y la real.\n"
        "4. `paridad_combustibles` para el mismo producto: compara el precio ex planta de ANCAP contra la paridad "
        "de importación, sin impuestos contra sin impuestos. El ex planta NO es el precio al público.\n"
        "5. `ventas_combustible` para el volumen. La columna Unidad mezcla miles de m3 con toneladas y la ventana "
        "tiene huecos: compará promedios mensuales, no totales anuales, porque los años no tienen los mismos meses.\n\n"
        "Citá `fuente` y `bajado` de cada herramienta junto a cada número. Si alguna herramienta rechaza, "
        "contá el motivo: no lo reemplaces con una estimación."
    )


def clima_de_salto(desde: str, hasta: str) -> str:
    """Lluvia y temperatura de Salto en una ventana, desde las dos estaciones públicas disponibles."""
    return (
        f"Quiero la lluvia y la temperatura de Salto entre {desde} y {hasta}.\n\n"
        f"1. `clima` con desde `{desde}` y hasta `{hasta}`: estación de INIA en Salto Grande, serie desde 1970. "
        "Su día va de 9 a 9, un vacío es nulo (no cero) y se actualiza cada quincena: si `dias` viene vacío, la "
        "ventana pedida está más allá del último dato y hay que decirlo.\n"
        "2. `observaciones_inumet` con estación `salto` y agregación explícita: `max` o `min` para temperatura, "
        "`suma` para lluvia. El día es el local (UTC-3) y un día incompleto devuelve null.\n\n"
        "Las dos estaciones no están en el mismo punto ni cortan el día a la misma hora: la lluvia diaria de una "
        "no reproduce la de la otra. Compará acumulados de varios días, no días sueltos, y presentá las dos "
        "series por separado con su `fuente` y su `bajado` en vez de promediarlas."
    )


def el_rio_en_salto(dias: int = 7) -> str:
    """El nivel del río en Salto, comparado con la misma época de años anteriores."""
    return (
        f"¿Cómo está el río en Salto en los últimos {dias} días respecto a la misma época de otros años?\n\n"
        f"1. `nivel_rio_comparado` con estación `Salto` y dias `{dias}`: compara la media de la ventana contra las "
        "mismas fechas de cada año. Los años sin la ventana completa se excluyen y se declaran.\n"
        "2. `nivel_rio` para el detalle por día si hace falta, con su cobertura.\n"
        "3. `nivel_rio_ina` con escala `Concordia` (la escala de Prefectura frente a Salto): trae los niveles de "
        "alerta y evacuación de esa escala. Es otra estación y otra altura: no la mezcles con la de la CTM, y "
        "mirá `dias_de_atraso` antes de decir que es el dato de hoy.\n\n"
        "Dos advertencias: la unidad de la altura de la CTM la publica el servicio sin declararla, y la cifra es viva "
        "(la media del día en curso cambia entre dos corridas). Para decir si es mucho o poco, comparala contra las "
        "cotas oficiales del puerto que publica el organismo de emergencias, y no afirmes que el agua llega a un "
        "lugar sin conocer la cota del terreno de ese lugar."
    )


def campo_en_salto(desde: int = 2023, hasta: int = 2025) -> str:
    """Arrendamiento de la tierra, lluvia y agua en el suelo en Salto, año por año y sin mezclar alcances."""
    return (
        f"¿Cómo vienen el arrendamiento de la tierra, la lluvia y el agua en el suelo en Salto entre {desde} y "
        f"{hasta}? Usá años completos y seguí este orden:\n\n"
        f"1. `precio_tierra` con tipo `arrendamientos`, departamento `Salto`, desde `{desde}` y hasta `{hasta}`. "
        "Es el departamento entero, en dólares corrientes por hectárea y por año, solo con operaciones de 10 o "
        "más hectáreas: el monto total sobre la superficie total. Un promedio departamental no es la tasación "
        "de un campo, y un año que falta no es un cero.\n"
        f"2. `clima` con desde `{desde}`, hasta `{hasta}` y agregación `anio`: la estación de INIA en Salto "
        "Grande. Si al año le falta un día, `lluvia_mm` viene null; `dias_con_dato` dice cuánto falta.\n"
        "3. `observaciones_inumet` con variable `precipitacion`, estación `Salto` y agregación `suma`, una "
        "consulta por año (del 1 de enero al 31 de diciembre): acepta hasta 400 días por consulta. Devuelve "
        "días: el total del año lo sumás vos, y si hay un día en null no hay total, solo un piso con los días "
        "que tienen dato. Decí cuántos días son.\n"
        "4. `balance_hidrico` con lat `-31.38`, lon `-57.96` y variable `pad`, una consulta por año. Es la "
        "salida de un modelo para una celda de unos 30 km, no una medición en un campo: informá la celda y su "
        "distancia al punto. La fuente no declara umbrales de sequía, así que no clasifiques ningún mes. Si "
        "hace falta el estrés hídrico, repetí con variable `ibh`.\n\n"
        "Presentá cada serie con su alcance (departamento, estación o celda) y con su `fuente` y su `bajado`. "
        "Las dos estaciones de lluvia no están en el mismo punto ni cortan el día a la misma hora: mostralas "
        "por separado y no las promedies. Mostrá el precio y la lluvia juntos sin afirmar que uno explica al "
        "otro: pocos años no sostienen esa conclusión. Si una herramienta rechaza, contá el motivo en vez de "
        "estimar."
    )


def compras_del_estado(anio: int, producto: str) -> str:
    """Cuánto adjudicó el Estado de un producto en un año, sin dejar que un solo ítem engañe."""
    return (
        f"¿Cuánto adjudicó el Estado de «{producto}» en {anio}?\n\n"
        f"1. `compras_estado` con anio `{anio}` y buscar `{producto}`. Cuenta solo adjudicaciones activas; "
        "el importe es cantidad por precio unitario; llamados y anulaciones no son compras.\n"
        "2. Antes de citar un total, mirá `aviso` y `mayores_items`: un solo ítem puede ser la mitad del total "
        "y a veces es un registro imposible (el monto en la cantidad y precio 1). Si domina, decilo y citá "
        "`total_depurado` junto con `total_pesos`, no en lugar del primero: el depurado saca los avisos "
        "`registro_imposible`, no una obra grande que solo pasa el 20 %; `veces_la_mediana` dice si el precio "
        "del ítem se aparta del mismo catálogo y unidad. `posibles_duplicados` lista compras publicadas dos "
        "veces con otro ocid, que `total_depurado` cuenta una sola vez.\n"
        "3. Las monedas se suman aparte; lo que no se pudo convertir a pesos viene en `sin_convertir` y los ítems sin "
        "moneda en `sin_moneda`: no los descartes en silencio.\n"
        "4. La búsqueda es por texto de la descripción: probá singular y plural y la palabra sin tilde, y "
        "revisá que lo que coincidió sea el producto y no otra cosa con el mismo nombre.\n"
        "5. Para revisar quién se lleva el gasto, `senales.concentracion` da el importe de los 1, 5 y 10 mayores "
        "proveedores, y `senales.modalidad` cuántos procesos no traen modalidad. Citá siempre la base: "
        "`importe_pesos`, `proveedores`, `cobertura` y `procesos`. Un 80 % con cobertura del 60 % no es lo mismo "
        "que con cobertura del 100 %. No hay nombres de proveedores: `dominantes[].ocids` es el expediente donde "
        "está el nombre, y es lo que se cita. Sin filtro de organismo, `senales.por_organismo` trae las mismas "
        "dos señales para cada uno de los mayores compradores: ese es el ranking para elegir por dónde empezar, "
        "y va por importe, no por concentración.\n"
        "6. La falta de modalidad es «no se sabe», no «compra directa». `avisos` trae el mismo aviso que la prosa "
        "con un código estable; usá el código y el `ocid` de `evidencia`, no una conclusión propia."
    )


def real_o_nominal(monto_inicial: float, mes_inicial: str, monto_final: float, mes_final: str) -> str:
    """Si un monto subió o bajó descontando la inflación."""
    return (
        f"Un monto pasó de {monto_inicial} en {mes_inicial} a {monto_final} en {mes_final}. ¿Subió o bajó en "
        "términos reales?\n\n"
        f"Usá `variacion_real` con esos cuatro valores y el índice `UI`. Devuelve la variación nominal, la "
        "inflación del período y la variación real: informá las tres. El mes en curso usa solo los días "
        "publicados, y la Unidad Indexada es una elección de deflactor, no la única posible: decilo."
    )


def ajuste_de_alquiler(monto: float, desde: str, hasta: str = "ultimo") -> str:
    """Ajustar un alquiler sin elegir por el inquilino: qué dice el contrato y qué da cada índice."""
    return (
        f"Un alquiler de {monto} pesos que se ajusta desde {desde} hasta {hasta}. El índice lo fija el contrato, "
        "no esta consulta: si todavía no sabés cuál es, preguntá antes de calcular.\n\n"
        "1. Preguntá qué dice el contrato: qué índice manda (CRA, IPC, UR o URA), qué mes de ese índice toma (el "
        "del ajuste o el anterior) y cada cuántos meses se ajusta. Sin eso, cualquier número es una opción, no la "
        "respuesta.\n"
        f"2. Con la respuesta, `ajuste_alquiler` con monto `{monto}`, indice, desde `{desde}` y hasta `{hasta}`. "
        "Si el mes del ajuste todavía no está publicado, `hasta` `ultimo` resuelve al último mes que la fuente "
        "tiene de ese índice y lo devuelve en `hasta`: decí cuál se usó y que no es el mes pedido. `ultimo` no "
        "estima nada, y el CRA sigue exigiendo `desde` doce meses antes.\n"
        "3. Si el contrato no lo dice —o si quien pregunta quiere ver el abanico—, corré el paso 2 una vez por "
        "índice (cra, ipc, ur, ura) y mostralos lado a lado, en una tabla con el factor, el monto ajustado y el "
        "mes que cada uno devolvió en `hasta`. Los meses no coinciden: la URA puede ir uno atrás que la UR, y el "
        "IPC del INE no es el CRA del IMPO aunque desde 2023 suelan coincidir.\n"
        "4. Cerrá con dos cosas: que la diferencia entre los resultados es del índice y no del cálculo, y que "
        "elegir uno es una decisión del contrato. No promedies índices, no elijas el más alto ni el más bajo, y "
        "no compares el monto ajustado con el dólar: el alquiler se ajusta por el índice del contrato.\n\n"
        "Citá `fuente` y `bajado` de cada llamada y el decreto de `valor_final` cuando venga."
    )


def escribania(fecha_firma: str, monto_usd: str, serie_dolar: str = "billete") -> str:
    """Conversión a pesos y UI del día, documentos, plazos, inmueble, leyes y lo que queda sin verificar."""
    return (
        f"Soy de una escribanía. Compraventa por USD {monto_usd}, firma el {fecha_firma}. Juntá los datos públicos "
        "en este orden y separá siempre lo comprobado de lo pendiente:\n\n"
        "1. `validar_documento` por cada cédula (tipo `ci`) o RUT (tipo `rut`) que te dé; si no te di ninguno, "
        "pedilos. Solo comprueba el dígito verificador: no prueba identidad, existencia ni inscripción.\n"
        f"2. `cotizacion` con moneda `USD`, fecha `{fecha_firma}`, serie_dolar `{serie_dolar}` y hacia_atras=true. "
        "Decí la serie (`nombre_bcu`), el día pedido y el día usado (`fecha_cotizacion`). Es una cotización de "
        "referencia del BCU: no la elijas como criterio de la escritura o del impuesto.\n"
        f"3. `cotizacion` con moneda `UI`, fecha `{fecha_firma}` y hacia_atras=true. No uses `pesos_constantes` "
        "para esto: usa la UI promedio del mes, no la del día.\n"
        f"4. Pesos = {monto_usd} × cotización del dólar; UI = esos pesos / valor de la UI. Calculá en decimal, "
        "sin redondear pasos intermedios; informá cada resultado con 4 decimales y como respaldo la fracción "
        "exacta (numerador/denominador).\n"
        "5. `feriados` con `desde` y `hasta` para contar días hábiles, y con `anio` para listar los feriados. Decí "
        "qué definición de hábil usaste: no cubre ferias judiciales ni feriados departamentales.\n"
        "6. `geocodificar_direccion` con dirección, localidad y departamento del inmueble. Mostrá la dirección "
        "devuelta y la calidad: unas coordenadas no identifican un padrón, un titular ni linderos.\n"
        "7. `leyes` por número o por texto del título. Dá el enlace a IMPO y no opines sobre vigencia ni "
        "aplicación. Si la fuente falla, es un error, no una búsqueda sin resultados.\n"
        "8. `debida_diligencia` por cada cédula o RUT de las partes: PEP, proveedor del Estado y sanciones. "
        "Cero es «no figura en la copia consultada» (decí `copia_del`), no «no es PEP»; `figura: null` es que no "
        "se consultó. No consultes a nadie más que a las partes.\n\n"
        "Junto a cada cifra citá `fuente` y `bajado` (o `procedencia[].descargado`; si es `null`, el motivo). "
        "Si una herramienta rechaza o avisa `copia_vencida`, decilo: no estimes. Si la fecha de firma es futura "
        "todavía no hay cotización.\n\n"
        "Cerrá con la lista de lo que NO se pudo verificar: identidad y representación, padrón y titularidad, "
        "certificados registrales, situación ante DGI, situación ante BPS y criterio cambiario aplicable "
        "(serie, día y comprador o vendedor)."
    )


def ficha_de_un_departamento(departamento: str = "Salto") -> str:
    """Población, indicadores sociales, resultado electoral y agua de un departamento."""
    return (
        f"Armá una ficha del departamento de {departamento} con datos oficiales.\n\n"
        f"1. `localidad` con departamento `{departamento}` y sin nombre: lista sus localidades por población y da "
        "la población oficial del departamento. La cifra que se cita es `poblacion_oficial_2023`; "
        "`poblacion_2023` es la de la capa cartográfica y difiere. Las localidades no suman el departamento. "
        "El campo `capital` marca las capitales departamentales: usalo para nombrarla.\n"
        "2. `buscar_indicador_social` con el tema y la palabra `departamento` (por ejemplo `pobreza departamento`), "
        f"y después `indicador_social` con ese nombre y filtro `{departamento}`. Leé `avisos`: hay filas Total "
        "mezcladas y los datos llegan hasta 2023 o 2024, no hasta hoy.\n"
        f"3. `resultados_electorales` con la elección y departamento `{departamento}`. Los porcentajes son sobre "
        "votos emitidos. Los emitidos no cierran exactamente con la suma de opciones, anulados y en blanco: la "
        "diferencia viene del archivo de la Corte.\n"
        "4. `calidad_agua` con la capital u otra localidad, y `desde`/`hasta` acotados a uno o dos años. Un `<5` es "
        "un límite de detección, no una medición. La herramienta informa lo que OSE publicó: no dice si el agua "
        "cumple la norma. La primera consulta baja unos 122 MB y tarda: avisá antes de llamarla.\n\n"
        "Cada bloque tiene su propio año de referencia (Censo 2023, encuesta 2023-2024, elección 2024 o 2025): "
        "ponelo al lado de cada cifra y no las presentes como si fueran del mismo momento." + ENTREGA
    )


def de_una_direccion_a_sus_datos(direccion: str, localidad: str = "", departamento: str = "") -> str:
    """De una dirección a su departamento, su localidad y las estaciones cercanas."""
    return (
        f"Ubicá la dirección «{direccion}» y decime en qué localidad y departamento cae y qué estaciones tiene "
        "cerca.\n\n"
        f"1. `geocodificar_direccion` con direccion `{direccion}`"
        + (f", localidad `{localidad}`" if localidad else "")
        + (f", departamento `{departamento}`" if departamento else "")
        + ". Pasar localidad y departamento mejora mucho el resultado. Mirá `calidad`: solo `puerta_exacta`, "
        "`puerta_aproximada`, `esquina` y `calle_sin_numero` traen coordenada. Si viene `calle_distinta`, "
        "`localidad_descartada`, `esquina_ambigua` o `no_encontrado`, pará acá y decilo.\n"
        "2. `ubicar_punto` con la `lat` y la `lon` del paso 1, en ese orden. Rechaza un punto a más de 400 km de "
        "Uruguay y, si latitud y longitud vienen cruzadas, lo sugiere en el error: la latitud de Uruguay está "
        "cerca de -30 a -35 y la longitud cerca de -53 a -58.\n"
        "3. `estaciones_cercanas` con las mismas coordenadas. Son estaciones de la cuenca del río Uruguay: para "
        "un punto del sur o del este del país la más cercana puede estar a cientos de kilómetros. Mirá "
        "`distancia_km` antes de usarla.\n\n"
        "No conviertas la distancia a una estación en una afirmación sobre el clima o el río del lugar si la "
        "estación está lejos: decí a cuántos kilómetros queda." + ENTREGA
    )


def el_rio_en_perspectiva(desde_anio: int = 1931, variable: str = "Q") -> str:
    """El río Uruguay en Concordia por año o por década, leyendo la cobertura antes de comparar."""
    return (
        f"¿Cómo cambió el río Uruguay en Concordia desde {desde_anio}?\n\n"
        f"1. `nivel_rio_ina` con escala `Concordia`, variable `{variable}`, desde `{desde_anio}-01-01`, hasta hoy y "
        "agregacion `decadal` (o `anual` para más detalle). No pidas `diaria` ni `mensual` para rangos de décadas: "
        "la respuesta se rechaza por tamaño y el error dice cuál pedir.\n"
        "2. Antes de comparar períodos leé `cobertura`: `dias_por_periodo` dice cuántos días con dato tiene cada "
        "uno y `huecos` lista los vacíos. Un período con `pocos_dias` no se compara con los demás.\n"
        "3. Los períodos que el rango corta, y el que está en curso, vienen con `completo: false`: decilo al lado "
        "de la cifra y no los compares como si estuvieran completos. La década en curso tiene menos años que las "
        "otras.\n"
        "4. La media de cada período es la media de las medias diarias. `min` y `max` son de lecturas sueltas, "
        "no de promedios: no los compares con la media.\n"
        "5. Con variable `Q` no vienen umbrales de alerta, que son alturas. Para saber si el río está cerca de la "
        "alerta, pedí variable `H` en un rango corto.\n\n"
        "La escala de Concordia es de Prefectura Naval Argentina y no es la estación Salto de la CTM: sus alturas "
        "no son comparables con las de `nivel_rio`. No atribuyas un cambio entre décadas a una causa (represa, "
        "clima) si el dato no lo muestra: describí el cambio y marcá que la causa es una hipótesis." + ENTREGA
    )


def un_monto_en_la_region(monto: float, mes_inicial: str, mes_final: str) -> str:
    """Cuánto perdió o ganó poder de compra un monto en Uruguay, Argentina y Brasil en el mismo período."""
    return (
        f"Compará cuánto cambió el poder de compra de {monto} unidades de moneda local entre {mes_inicial} y "
        f"{mes_final} en Uruguay, Argentina y Brasil.\n\n"
        f"1. `variacion_real` con monto_inicial `{monto}`, monto_final `{monto}`, mes_inicial `{mes_inicial}`, "
        f"mes_final `{mes_final}` e indice `UI`. Con el mismo monto en los dos extremos, `inflacion_del_periodo_pct` "
        "es la inflación y `monto_inicial_en_moneda_final` lo que haría falta para comprar lo mismo.\n"
        "2. Lo mismo con indice `IPC_AR` (pesos argentinos) y con `IPCA_BR` (reales).\n"
        "3. `variacion_real` rechaza un monto negativo y meses en orden inverso; si la respuesta es un error, "
        "contá el motivo en vez de estimar.\n"
        "4. Si un índice no tiene el mes final, el error dice cuál es el último publicado: usá ese mes para los "
        "tres países, no un mes distinto para cada uno.\n\n"
        "Son tres monedas y tres canastas distintas: se comparan las inflaciones, no los montos entre sí. La "
        "Unidad Indexada es una elección de deflactor para Uruguay, no el IPC: decilo. Para pasar un monto de una "
        "moneda a otra hace falta además `cotizacion` del día, y eso es otra pregunta." + ENTREGA
    )


def un_tema_en_el_parlamento(tema: str, desde: str = "2020-03-01") -> str:
    """Proyectos, leyes y pedidos de informes sobre un mismo tema."""
    return (
        f"¿Qué pasó en el Parlamento con «{tema}» desde {desde}?\n\n"
        f"1. `proyectos_parlamento` con buscar `{tema}`. Busca en el título, sin tildes. Un proyecto puede aparecer "
        "en dos legislaturas y cuenta una vez. Sin legislatura baja nueve archivos y tarda: avisá.\n"
        f"2. `leyes` con buscar `{tema}` y desde `{desde}`. Devuelve el enlace al texto en IMPO. La fuente es "
        "intermitente: si rechaza o avisa `copia_vencida`, decí de qué fecha es la copia y no presentes la lista "
        "como completa.\n"
        f"3. `pedidos_de_informes` con tema `{tema}`. Solo cubre la legislatura actual y solo Diputados. Las "
        "respuestas llegan tarde: para comparar tasas de respuesta usá `presentados_hasta` y leé `nota`.\n\n"
        "La búsqueda es por palabras del título: probá sinónimos, singular y plural. Cero resultados no prueba "
        "que no exista: decí qué palabras buscaste. No infieras que un proyecto se aprobó porque existe una ley "
        "con título parecido: relacionalos solo si el número o el texto coinciden." + ENTREGA
    )


def participar_sobre_un_tema(tema: str, camara: str = "") -> str:
    """Del tema a la comisión que lo estudia y a cómo pedir que la escuchen."""
    donde = f" en {camara}" if camara else ""
    return (
        f"Quiero participar en el Parlamento sobre «{tema}»{donde}.\n\n"
        f"1. `proyectos_parlamento` con buscar `{tema}` y la legislatura actual: qué hay presentado. Probá sinónimos.\n"
        f"2. `agenda_comisiones` para ver qué comisiones se reúnen y elegir las que puedan tratarlo.\n"
        f"3. `comision_parlamentaria` con la comisión, su cámara y texto `{tema}`: si lo tiene a estudio, cuándo se "
        "reúne y con qué orden del día, y qué trató. Si no lo tiene, probá otra comisión; no lo des por tratado.\n"
        "4. Respondé: proyecto y carpeta, comisión, próxima citación, correo para pedir audiencia y quién figura "
        "recibido en las actas. Que alguien no figure no prueba que no lo hayan recibido.\n\n"
        "No redactes la opinión por mí ni digas que un proyecto se va a aprobar. Citá `fuente` y `bajado`." + ENTREGA
    )


def verificar_una_cifra(afirmacion: str) -> str:
    """Contrastar un número que alguien cita con el dato oficial."""
    return (
        f"Alguien afirma: «{afirmacion}». Verificalo contra la fuente oficial.\n\n"
        "1. Separá la afirmación en sus partes: qué magnitud, de qué lugar, de qué fecha o período y en qué unidad. "
        "Si falta alguna, decilo antes de buscar.\n"
        "2. Elegí la herramienta leyendo el recurso `uru://elegir`. Si ninguna herramienta de dominio cubre el "
        "dato, usá `buscar_datasets_catalogo` para ubicar la fuente y decí que el servidor no lo calcula.\n"
        "3. Traé el dato con el rango más corto que alcance. Mirá `copia_vencida`, `dias_de_atraso`, `cobertura` y "
        "`avisos` según la herramienta: una cifra con la fuente atrasada no desmiente una afirmación sobre hoy.\n"
        "4. Compará en la misma unidad y la misma definición. Diferencias frecuentes que no son errores: pesos "
        "corrientes contra constantes, precio al público contra ex planta, población oficial contra la de la "
        "capa, porcentaje sobre emitidos contra sobre válidos, promedio mensual contra valor de un día.\n\n"
        "Respondé con una de cuatro salidas: coincide, no coincide (con las dos cifras), no comparable (y por "
        "qué), o no se pudo verificar. No redondees para que coincida." + ENTREGA
    )


def dias_habiles_de_un_plazo(desde: str, hasta: str) -> str:
    """Cuántos días hábiles hay en un rango, con las dos definiciones de hábil."""
    return (
        f"¿Cuántos días hábiles hay entre {desde} y {hasta}?\n\n"
        f"1. `feriados` con desde `{desde}` y hasta `{hasta}` (no pases `anio` junto con el rango). Devuelve dos "
        "conteos: `sin_ningun_feriado` y `sin_feriados_pagos`. Son definiciones distintas y la diferencia puede "
        "ser de una semana entera en Turismo o Carnaval: informá las dos y preguntá cuál aplica si no está claro.\n"
        "2. Si el plazo se cuenta en semanas, `semana` con cada extremo: el año de la semana ISO puede no ser el "
        "del día (el 30 de diciembre de 2024 es de la semana 1 de 2025).\n\n"
        "No incluye feriados departamentales, el día del Censo ni los de convenios colectivos. Para un plazo "
        "legal o administrativo, la norma que lo fija dice qué días cuentan: esto es un cálculo de calendario, "
        "no una interpretación jurídica." + ENTREGA
    )


def constancia_de_consulta() -> str:
    """La constancia de una consulta ya hecha, para adjuntar a un expediente o a un informe."""
    return (
        "Armá la constancia de una consulta ya hecha, para adjuntarla a un expediente o a un informe.\n\n"
        "1. De la llamada, textuales: la herramienta y los argumentos. Si no los tenés a mano, repetí la "
        "consulta igual antes de escribir la constancia; dos cifras parecidas no sirven.\n"
        "2. De la respuesta, sin redondear: el valor con su unidad y el período del dato; `fuente`; "
        "`bajado` (cuándo se obtuvo la copia, que no es la fecha del dato); y `procedencia` (archivo, "
        "`sha256` y bytes) cuando venga.\n"
        "3. Copiá tal cual cada advertencia de esa respuesta: `copia_vencida`, `dias_de_atraso`, "
        "`pocos_dias`, `completo: false`, `cobertura.huecos`, `avisos`, y lo que quedó afuera en "
        "`sin_moneda`, `sin_convertir` o `excluidas_por_estado`. Una constancia sin sus advertencias no "
        "defiende la cifra: la deja expuesta.\n"
        "4. Decí si el número es una lectura de la fuente o un cálculo del servidor. Si es un cálculo "
        "(pesos constantes, variación real, paridad de importación, promedios de una serie), nombrá el "
        "método que da la propia respuesta: no es una cifra oficial.\n"
        "5. El nombre y la versión del servidor están en sus instrucciones y en `diagnostico` "
        "(`version`): copialos de ahí, con la fecha de la constancia.\n\n"
        "Cerrá siempre con estas dos líneas: los datos son del organismo que figura en `fuente` y este "
        "servidor no es oficial, así que ante una diferencia vale la cifra del organismo; y la constancia "
        "no reemplaza un aviso oficial de emergencia ni un precio de referencia de compras.\n\n"
        "No inventes ningún campo: si falta `bajado`, la `procedencia` o una advertencia, decí que falta "
        "y por qué en vez de completarlo."
    )


#: nombre del prompt -> (función, título). `servidor.py` los registra.
PROMPTS = {
    "combustible_en_pesos_constantes": (
        combustible_en_pesos_constantes,
        "Un combustible en pesos constantes contra la paridad",
    ),
    "clima_de_salto": (clima_de_salto, "Lluvia y temperatura de Salto desde dos estaciones"),
    "el_rio_en_salto": (el_rio_en_salto, "El río en Salto contra la misma época de otros años"),
    "campo_en_salto": (campo_en_salto, "Tierra, lluvia y agua en el suelo en Salto"),
    "compras_del_estado": (compras_del_estado, "Lo que el Estado adjudicó de un producto en un año"),
    "real_o_nominal": (real_o_nominal, "Si un monto subió en términos reales"),
    "ajuste_de_alquiler": (
        ajuste_de_alquiler,
        "Ajustar un alquiler por el índice del contrato",
    ),
    "ficha_de_un_departamento": (ficha_de_un_departamento, "Ficha de un departamento con datos oficiales"),
    "de_una_direccion_a_sus_datos": (
        de_una_direccion_a_sus_datos,
        "De una dirección a su localidad y estaciones",
    ),
    "el_rio_en_perspectiva": (el_rio_en_perspectiva, "El río Uruguay por año o por década"),
    "un_monto_en_la_region": (un_monto_en_la_region, "Poder de compra en Uruguay, Argentina y Brasil"),
    "un_tema_en_el_parlamento": (un_tema_en_el_parlamento, "Proyectos, leyes y pedidos sobre un tema"),
    "participar_sobre_un_tema": (participar_sobre_un_tema, "Del tema a la comisión y a cómo pedir audiencia"),
    "verificar_una_cifra": (verificar_una_cifra, "Contrastar una cifra con la fuente oficial"),
    "dias_habiles_de_un_plazo": (dias_habiles_de_un_plazo, "Días hábiles de un rango"),
    "constancia_de_consulta": (
        constancia_de_consulta,
        "Constancia de una consulta para un expediente",
    ),
    "escribania": (escribania, "Datos públicos para una escritura en dólares"),
    "informe_semanal_rio": (guia3.informe_semanal_rio, "Informe semanal del río Uruguay con varias fuentes"),
}

#: uri -> (función, título, descripción). `servidor.py` los registra.
RECURSOS = {
    "uru://trampas": (
        trampas,
        "Trampas de cada herramienta",
        "Lo que cada lector sabe de su fuente y el número no muestra.",
    ),
    "uru://fuentes": (fuentes, "Fuentes", "Quién publica cada dato, como lo cita el campo `fuente`."),
    "uru://inumet/estaciones": (
        estaciones_inumet,
        "Estaciones de INUMET",
        "Las siete estaciones de `observaciones_inumet`.",
    ),
    "uru://bcu/monedas": (lambda: MONEDAS_BCU, "Monedas del BCU", "Qué es cada moneda que acepta `cotizacion`."),
    "uru://elegir": (
        elegir,
        "Qué herramienta elegir",
        "La herramienta para cada pregunta y con cuál no confundirla.",
    ),
    "uru://tamano": (
        tamano,
        "Tamaño y tiempo",
        "Qué rango pedir para no desbordar y qué tarda la primera vez.",
    ),
    "uru://sin-dato": (
        lambda: SIN_DATO,
        "Cuándo decir que no hay dato",
        "Qué significa cada forma de «no hay».",
    ),
    "uru://citar": (lambda: COMO_CITAR, "Cómo citar una cifra", "Plantilla para citar valor, fuente y fechas."),
    "uru://vecinos": (
        vecinos,
        "Vecinos: otros servidores y APIs",
        "Para lo que no cubre este servidor: energía (BEN), macro y lo horario, con lo que responde y lo que no.",
    ),
    "uru://glosario": (
        lambda: GLOSARIO,
        "Glosario",
        "UI, IPC, ex planta, paridad, altura y caudal, votos observados, cota.",
    ),
    "uru://estado": (
        estado,
        "Estado de las fuentes",
        "Última descarga, último fallo, atraso, tamaño y frescura de cada fuente.",
    ),
    "uru://normas": (
        guia3.normas,
        "Normas de referencia",
        "Decreto 375/011 y UNIT 833:2008 para agua potable, citables sin veredicto.",
    ),
    "uru://recetas": (
        guia3.recetas,
        "Recetas",
        "Qué herramientas encadenar para las preguntas típicas.",
    ),
    "uru://estaciones/salto-grande": (
        guia3.estaciones_ctm,
        "Estaciones de Salto Grande",
        "Ids y nombres de las estaciones de la CTM y advertencia de escalas.",
    ),
    "uru://docs/en": (
        guia3.docs_en,
        "Quick reference (English)",
        "Resumen en inglés de campos, frescura y herramientas.",
    ),
}

#: uri con parámetros -> (función, título, descripción). Se registran como plantillas de recurso.
PLANTILLAS = {
    "uru://feriados/{anio}": (
        guia3.feriados_anio,
        "Feriados de un año",
        "Feriados nacionales y días hábiles de un año (2002 en adelante).",
    ),
}
