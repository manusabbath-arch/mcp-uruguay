"""Qué herramientas ve el cliente: la superficie del servidor, y cómo se encuentra una que no se ve.

Cada herramienta que el servidor publica va en el `tools/list` de cada sesión: las 72 pesan unos 189.000
caracteres. Los clientes con búsqueda propia (Claude Code, OpenCode) difieren esas definiciones solos; los
simples y los modelos chicos no. Por eso hay tres superficies, elegidas con `MCP_URUGUAY_SUPERFICIE`:

- `nucleo` (por defecto): las de uso más frecuente, más `que_puedo_consultar`, `buscar_herramientas` y
  `usar_herramienta` para el resto. El peso de `tools/list` queda fijo aunque el catálogo crezca.
- `completa`: todas las herramientas, cada una con su esquema, sus anotaciones y su salida tipada. Es lo que
  conviene cuando el cliente tiene búsqueda nativa.
- `MCP_URUGUAY_MODULOS`: solo los módulos pedidos (por ejemplo `rio,clima`), en cualquiera de las dos.

Este archivo no importa el servidor: es el catálogo (módulo y palabras clave de cada herramienta) y el
buscador. `tests/test_superficie.py` exige que cada herramienta tenga su entrada, como `guias.TRAMPAS`.
"""

from __future__ import annotations

import math
import os
import re
import unicodedata
from collections import Counter
from typing import Mapping, Optional, Sequence

SUPERFICIES = ("completa", "nucleo")

# Paquete público de agua y agro, compartido por el piloto MCP y la API JSON.
AGUA_AGRO = frozenset(
    {
        "calidad_agua",
        "rios_del_pais",
        "nivel_rio",
        "nivel_rio_comparado",
        "nivel_rio_ina",
        "estaciones_cercanas",
        "clima",
        "observaciones_inumet",
        "avisos_inumet",
        "balance_hidrico",
        "precio_tierra",
        "stock_ganadero",
        "remision_leche",
        "poder_compra_leche",
        "precio_industria_lactea",
    }
)

#: Herramientas que leen datos del BCU (cotizaciones o Unidad Indexada). Hasta tener autorización
#: expresa del BCU no se publican en el servidor remoto: quedan solo para la instalación local (#134).
LEEN_BCU = frozenset({"cotizacion", "cotizacion_mensual", "pesos_constantes", "variacion_real", "serie"})

#: herramienta -> (módulo, palabras con las que la busca alguien que no sabe cómo se llama).
#: Las palabras van sin tildes: la búsqueda las quita de la consulta y del texto.
CATALOGO: dict[str, tuple[str, str]] = {
    "cotizacion": (
        "moneda",
        "dolar dolares tipo de cambio cotizacion bcu peso uruguayo ui unidad indexada real argentino fecha dia billete",
    ),
    "cotizacion_mensual": ("moneda", "promedio mensual dolar cotizacion serie meses bcu tipo de cambio historico"),
    "pesos_constantes": (
        "moneda",
        "pesos constantes inflacion deflactar ajustar monto de un año vale hoy poder de compra ui actualizar valor",
    ),
    "ajuste_alquiler": (
        "moneda",
        "alquiler ajuste reajuste arrendamiento inquilino propietario cra ura unidad reajustable ipc contrato "
        "actualizar",
    ),
    "precio_hacienda": (
        "agro",
        "hacienda ganado novillo vaca vaquillona cordero oveja ovino precio kilo en pie balanza gancho frigorifico "
        "faena inac productor rural",
    ),
    "precio_racion": (
        "agro",
        "racion raciones alimento balanceado feedlot corral ternero lechera parrillero camara mercantil cmpp "
        "usd kilo planta criadero",
    ),
    "stock_ganadero": (
        "agro",
        "stock ganadero existencias rodeo cuanto ganado cuantas vacas vacunos ovinos ovejas cabezas departamento "
        "dicose diea mgap",
    ),
    "precio_tierra": (
        "agro",
        "tierra hectarea campo arrendamiento arriendo renta compraventa precio hectarea departamento soriano "
        "agropecuario diea mgap rural productor",
    ),
    "valor_bps": (
        "impuestos",
        "salario minimo nacional bpc base prestaciones contribuciones bfc ficta ur bps valor vigente smn sueldo "
        "multa jornal",
    ),
    "bps_menu": ("trabajo", "bps observatorio cifras menu nodos previsional seguridad social"),
    "bps_paneles": ("trabajo", "bps observatorio paneles bloques indicadores previsional seguridad social"),
    "bps_indicador": (
        "trabajo",
        "bps observatorio indicador jubilaciones pensiones cotizantes recaudacion prestaciones bloque tabla serie",
    ),
    "vencimientos_dgi": (
        "impuestos",
        "vencimiento dgi impuesto iva irpf iae irae cede no cede presentar pagar declaracion jurada fecha limite "
        "prorroga contador calendario",
    ),
    "tasas_dgi": (
        "impuestos",
        "tasa interes dgi recargo mora facilidades reducida mensual porcentaje deuda aportes convenio",
    ),
    "ipc_argentina": ("moneda", "ipc argentina inflacion indec indice precios consumidor pesos argentinos"),
    "ipca_brasil": ("moneda", "ipca brasil inflacion ibge indice precios real reales"),
    "ipc_uruguay": (
        "moneda",
        "ipc uruguay ine inflacion indice precios consumidor uruguayo total pais base octubre 2022",
    ),
    "desempleo_ine": (
        "trabajo",
        "desempleo tasa desocupacion empleo trabajo ine ech mercado laboral montevideo interior localidades",
    ),
    "costo_construccion": (
        "moneda",
        "construccion costo icc iccv edificacion vivienda obra indice material mano de obra ine actualizar presupuesto",
    ),
    "indice_salarios": (
        "trabajo",
        "salarios sueldos ims indice medio salarios nominal nominales ine cuanto aumentaron ajuste salarial",
    ),
    "remision_leche": (
        "agro",
        "leche remision tambos plantas inale litros solidos grasa proteina lacteo produccion tambo",
    ),
    "poder_compra_leche": (
        "agro",
        "poder de compra leche indice relacion de precios tambo lecheria rentabilidad margen inale insumos",
    ),
    "precio_industria_lactea": (
        "agro",
        "precio industria lactea leche equivalente exportacion mercado interno venta lacteos inale dolares litro",
    ),
    "variacion_real": (
        "moneda",
        "variacion real inflacion nominal subio bajo descontando ventas sueldos alquiler salario poder de compra",
    ),
    "combustible_ancap": (
        "combustibles",
        "nafta gasoil gasolina combustible precio surtidor ancap super premium litro",
    ),
    "ventas_combustible": ("combustibles", "ventas combustible volumen litros m3 ancap mercado consumo"),
    "paridad_combustibles": (
        "combustibles",
        "paridad importacion ex planta ursea precio internacional ancap importar combustible",
    ),
    "balance_hidrico": (
        "agro",
        "balance hidrico sequia pastura ibh pad anr agua suelo inia gras grilla celda modelo lluvia deficit",
    ),
    "clima": ("clima", "clima lluvia precipitacion temperatura salto inia salto grande tendencia anomalia normal"),
    "observaciones_inumet": (
        "clima",
        "inumet temperatura viento humedad presion lluvia estacion artigas colonia mercedes rocha observaciones ciudad",
    ),
    "estaciones_cercanas": (
        "rio",
        "estacion cercana hidrometeorologica ctm salto grande cuenca rio uruguay latitud longitud punto",
    ),
    "nivel_rio": ("rio", "nivel rio uruguay salto altura agua hoy ctm crecida cota"),
    "nivel_rio_comparado": ("rio", "nivel rio alto bajo epoca comparado años anteriores historico crecida sequia"),
    "nivel_rio_ina": (
        "rio",
        "caudal concordia rio uruguay historia decadas alerta evacuacion prefectura ina altura salto grande represa",
    ),
    "rios_del_pais": (
        "rio",
        "rio nivel caudal embalse reserva represa santa lucia negro cuareim tacuarembo yi paso severino canelon "
        "dinagua observatorio hidrologico estacion cuenca",
    ),
    "avisos_inumet": (
        "clima",
        "aviso alerta tormenta temporal viento granizo ola de calor frio inumet vigente advertencia pronostico",
    ),
    "calidad_agua": ("agua", "agua potable ose calidad localidad coliformes turbidez ph analisis laboratorio"),
    "cercania": (
        "territorio",
        "cerca cercano biblioteca museo teatro parque cultura montevideo espacio cultural donde hay cerca de mi",
    ),
    "ubicar_punto": ("territorio", "ubicar punto coordenadas latitud longitud departamento localidad donde cae"),
    "capa_geografica": (
        "territorio",
        "playas playa balneario balnearios area protegida parque nacional snap cuenca cuencas hidrografica arroyo "
        "rio navegable laguna asentamiento asentamientos mapa capa geografica geojson cerca de",
    ),
    "localidad": (
        "territorio",
        "poblacion habitantes localidad censo 2023 ine viviendas departamento cuanta gente vive",
    ),
    "geocodificar_direccion": (
        "territorio",
        "direccion geocodificar coordenadas calle esquina ide donde queda ubicar numero de puerta",
    ),
    "resultados_electorales": (
        "territorio",
        "elecciones votos resultados corte electoral balotaje departamentales nacionales partido candidato",
    ),
    "compras_estado": (
        "estado",
        "compras estado licitacion adjudicaciones arce organismo proveedor precio unitario gasto publico",
    ),
    "compras_proveedor": (
        "estado",
        "proveedor empresa rut cedula cuanto le vendio al estado adjudicaciones concentracion arce ocid",
    ),
    "asistencia_parlamentaria": (
        "parlamento",
        "asistencia legisladores diputados senadores faltas sesiones parlamento",
    ),
    "pedidos_de_informes": ("parlamento", "pedidos de informes diputados ministerios respuesta oficio articulo 118"),
    "leyes": ("parlamento", "leyes promulgadas ley numero texto impo parlamento fecha"),
    "norma_impo": ("parlamento", "norma ley decreto resolucion texto articulo impo constitucion codigo"),
    "agenda_comisiones": (
        "parlamento",
        "agenda comision citacion reunion parlamento cuando se reune semana sesion senado diputados",
    ),
    "comision_parlamentaria": (
        "parlamento",
        "comision audiencia participar pedir correo orden del dia asuntos a estudio actas delegacion recibida",
    ),
    "proyectos_parlamento": ("parlamento", "proyectos de ley parlamento entrados legislatura minuta declaracion"),
    "validar_documento": ("utilidades", "validar cedula ci rut digito verificador documento dgi"),
    "que_puedo_consultar": (
        "utilidades",
        "que puedo consultar empezar ayuda perfil escribano contador periodista investigador preguntas ejemplo",
    ),
    "semana": ("utilidades", "semana iso numero de semana fecha lunes domingo"),
    "feriados": ("utilidades", "feriados dias habiles plazo laborables carnaval turismo calendario dias corridos"),
    "costo_ute": (
        "utilidades",
        "ute luz electricidad energia consumo tarifa punta llano valle factura plan inteligente csv contador",
    ),
    "buscar_indicador_social": (
        "indicadores",
        "indicador social pobreza empleo desempleo educacion vivienda salud ingresos mides departamento buscar",
    ),
    "indicador_social": ("indicadores", "indicador social tabla pobreza mides valores departamento año ficha"),
    "buscar_datasets_catalogo": ("catalogo", "catalogo datos abiertos dataset buscar fuente tema ckan"),
    "recursos_catalogo": ("catalogo", "recursos archivos dataset catalogo url csv descargar"),
    "filas_catalogo": ("catalogo", "filas datastore tabla columnas registro consulta dataset catalogo"),
    "llamados_abiertos": (
        "estado",
        "licitacion llamado abierto vigente oferta ofertar plazo cierra compra directa concurso arce proveedor",
    ),
    "adjudicaciones_recientes": (
        "estado",
        "adjudicacion adjudicada compra ganador proveedor licitacion arce intendencia organismo año en curso reciente",
    ),
    "adjudicacion": (
        "estado",
        "adjudicacion detalle compra id monto proveedor ganador rut items precio unitario cantidad arce",
    ),
    "proyectos_fdi": (
        "estado",
        "fdi fondo desarrollo interior opp proyecto obra intendencia departamento certificacion ejecucion cartera",
    ),
    "debida_diligencia": (
        "estado",
        "pep persona expuesta politicamente rupe proveedor estado inscripto sancion multa antecedentes rut cedula "
        "lavado senaclaft escribano contador",
    ),
    "diagnostico": ("sistema", "diagnostico cache copia version fuente atraso ultimo dato frescura"),
    "estado_fuentes": ("sistema", "estado fuentes cache frescura atraso fallo caida fuente"),
    "catalogo": ("catalogo", "catalogo valores canonicos estaciones localidades escalas hacienda datasets"),
    "buscar_recursos": ("catalogo", "buscar recursos archivos distribucion dataset ckan formato anio"),
    "vista_previa": ("catalogo", "vista previa dataset columnas esquema primeras filas datastore ckan"),
    "serie": ("moneda", "serie generica cotizacion indice ipc ui ur usd mensual diaria tendencia"),
}

#: Las que se publican en `nucleo`, que es la superficie por defecto: las de uso más frecuente entre quienes
#: preguntan por plata, el río, el clima, la gente, los plazos y las compras del Estado, más
#: `que_puedo_consultar` como puerta de entrada. El resto se encuentra con `buscar_herramientas`.
#:
#: `diagnostico` quedó afuera el 2026-12-11 y no del servidor: la guía la describe como herramienta de
#: depuración, no de consulta normal, y pesaba 2.948 caracteres del núcleo. Se sigue llamando con
#: `usar_herramienta("diagnostico", ...)`, con la misma validación y la misma procedencia.
NUCLEO: tuple[str, ...] = (
    "que_puedo_consultar",
    "cotizacion",
    "pesos_constantes",
    "variacion_real",
    "combustible_ancap",
    "nivel_rio",
    "nivel_rio_comparado",
    "clima",
    "localidad",
    "feriados",
    "validar_documento",
    "compras_estado",
)

MODULOS: tuple[str, ...] = tuple(sorted({modulo for modulo, _ in CATALOGO.values()}))

_PALABRAS = re.compile(r"[a-z0-9]+")
#: Lo que no discrimina en una consulta en castellano.
_VACIAS = frozenset(
    "de la el en un una y a o los las del al por con para que es se su sus lo mi como cual cuanto cuantos hay hoy "
    "me te le esta este esto ese esa son ser fue ha han mas menos muy sin sobre entre desde hasta ya otro otra otros "
    "otras".split()
)


def _sin_tildes(texto: str) -> str:
    return unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode().lower()


def _palabras(texto: str) -> list[str]:
    return [p for p in _PALABRAS.findall(_sin_tildes(texto)) if p not in _VACIAS]


def _coinciden(consulta: str, texto: str) -> bool:
    """Misma palabra, plural simple, o una el comienzo de la otra desde 5 letras (dolar y dolares).

    Con 4 letras «impo» (el sitio de leyes) coincidía con «importar» y mandaba una pregunta de nafta a `leyes`.
    """
    if consulta == texto:
        return True
    corta, larga = sorted((consulta, texto), key=len)
    return larga == corta + "s" or (len(corta) >= 5 and larga.startswith(corta))


def buscar(
    consulta: str,
    fichas: Mapping[str, str],
    *,
    limite: int = 5,
    permitidas: Optional[Sequence[str]] = None,
) -> list[tuple[str, float]]:
    """Las herramientas que mejor responden a `consulta`, de mayor a menor puntaje.

    BM25 simplificado sobre un texto por herramienta (`fichas`: nombre -> texto con su nombre, título,
    palabras clave y descripción). Sin dependencias ni modelo: una consulta en castellano con o sin tildes y
    una lista de 39 herramientas no piden más. Empata por nombre, para que el orden no cambie entre corridas.
    """
    nombres = [n for n in fichas if permitidas is None or n in permitidas]
    pedidas = list(dict.fromkeys(_palabras(consulta)))
    if not nombres or not pedidas:
        return []
    docs = {n: _palabras(fichas[n].replace("_", " ")) for n in nombres}
    largo_medio = sum(len(d) for d in docs.values()) / len(docs)
    ranking: list[tuple[str, float]] = []
    for nombre, doc in docs.items():
        tf = Counter(doc)
        puntaje = 0.0
        for pedida in pedidas:
            veces = sum(c for palabra, c in tf.items() if _coinciden(pedida, palabra))
            if not veces:
                continue
            con_la_palabra = sum(1 for d in docs.values() if any(_coinciden(pedida, p) for p in d))
            idf = math.log(1 + (len(docs) - con_la_palabra + 0.5) / (con_la_palabra + 0.5))
            puntaje += idf * (veces * 2.2) / (veces + 1.2 * (0.25 + 0.75 * len(doc) / largo_medio))
        if puntaje > 0:
            ranking.append((nombre, round(puntaje, 4)))
    ranking.sort(key=lambda par: (-par[1], par[0]))
    return ranking[:limite]


def superficie_del_entorno(entorno: Optional[Mapping[str, str]] = None) -> tuple[str, Optional[frozenset[str]]]:
    """`(superficie, módulos)` según `MCP_URUGUAY_SUPERFICIE` y `MCP_URUGUAY_MODULOS`.

    Sin `MCP_URUGUAY_SUPERFICIE` corre la superficie `nucleo`, la acotada; la completa se pide explícita. Un
    valor que no existe corta el arranque nombrando la variable y lo que llegó: callar y volver a la
    superficie acotada dejaría a quien configuró otra creyendo que la tiene.
    """
    entorno = os.environ if entorno is None else entorno
    superficie = (entorno.get("MCP_URUGUAY_SUPERFICIE") or "nucleo").strip().lower()
    if superficie not in SUPERFICIES:
        raise SystemExit(f"MCP_URUGUAY_SUPERFICIE tiene que ser una de {', '.join(SUPERFICIES)}; llegó: {superficie!r}")
    crudo = (entorno.get("MCP_URUGUAY_MODULOS") or "").strip()
    if not crudo:
        return superficie, None
    pedidos = frozenset(m.strip().lower() for m in crudo.split(",") if m.strip())
    desconocidos = sorted(pedidos - set(MODULOS))
    if desconocidos:
        raise SystemExit(
            f"MCP_URUGUAY_MODULOS: no existen {', '.join(desconocidos)}; los módulos son {', '.join(MODULOS)}"
        )
    return superficie, pedidos
