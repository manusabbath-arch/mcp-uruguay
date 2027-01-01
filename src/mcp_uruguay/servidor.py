"""El servidor MCP: registra las herramientas de `herramientas/` y corre por stdio."""

from __future__ import annotations

import functools
import http.client
import inspect
import json
import os
import time
from typing import Annotated, Any, Callable, Literal, Optional, Union

import anyio
from mcp.server.mcpserver import Context, MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import CallToolResult, Icon, TextContent, ToolAnnotations
from pydantic import Field

from mcp_uruguay import (
    __version__,
    cache,
    comercial,
    contrato,
    contrato_datos,
    criterios,
    ejemplos,
    errores,
    frescura,
    guias,
    perfiles,
    telemetria,
)
from mcp_uruguay import herramientas as h
from mcp_uruguay import superficie as sup
from mcp_uruguay.estado_comercial import ServidorComercial
from mcp_uruguay.perfiles import QuePuedoConsultar

INSTRUCCIONES = """\
Datos públicos de Uruguay y la región, leídos de la fuente primaria.

Cada respuesta trae `fuente` y `bajado` (cuándo se obtuvo la copia usada): citalos junto con el
número. Los lectores rechazan en vez de arreglar: un error con motivo es preferible a un número
plausible pero falso. Los índices de precios se devuelven como índices, no como inflación.
Un null es "sin dato", nunca cero.
Antes de citar una cifra, si podés leer recursos, consultá `uru://trampas`: qué desconfiar de cada
herramienta y qué fuentes hoy no responden.

Elegir bien la herramienta:
- Río hoy: `nivel_rio`. Contra otros años: `nivel_rio_comparado`. Historia larga o alertas: `nivel_rio_ina`.
  Otros ríos, embalses: `rios_del_pais`. Avisos meteorológicos: `avisos_inumet`.
- A cuánto se arrienda o se vende una hectárea: `precio_tierra`. Ganado gordo: `precio_hacienda`.
- Salario mínimo o BPC de un mes: `valor_bps`.
- Cuándo vence un impuesto: `vencimientos_dgi`.
- Ajustar un alquiler: `ajuste_alquiler` (CRA, IPC, UR o URA); no usa el dólar ni `pesos_constantes`.
- Clima de Salto con historia: `clima`. Otras ciudades o viento, humedad y presión: `observaciones_inumet`.
- Dólar de un día: `cotizacion`. Montos de otra fecha a pesos de hoy: `pesos_constantes`, no el dólar.
- Precio al público: `combustible_ancap`. Contra importar: `paridad_combustibles` (sin impuestos).
- Población: citar `poblacion_oficial_2023`. Dirección: `geocodificar_direccion` y después `ubicar_punto`.
Pedí el rango más corto y la agregación más gruesa que respondan la pregunta. Si podés leer recursos,
`uru://elegir` tiene el detalle, `uru://tamano` qué rango pedir, `uru://sin-dato` qué significa cada
forma de «no hay» y `uru://citar` cómo citar valor, fuente y fechas. Con `uru://trampas` alcanza si no
hay espacio para más. Para lo que este servidor no cubre (texto de leyes, energía, macro, lo horario),
`uru://vecinos` dice qué otro servidor o API usar; no se copia."""

# La versión va en las instrucciones y no solo en el manifiesto: un cliente que quedó en una copia
# vieja no tiene otra forma de notarlo (en las pruebas de diciembre, Claude siguió usando la 0.18
# después de publicada la 0.19).
INSTRUCCIONES += (
    f"\nEste servidor es la versión {__version__}: si un número no cierra, `diagnostico` dice de cuándo es "
    "la copia de cada fuente y hasta qué fecha llega el dato cuando el nombre del archivo lo dice."
)

#: Lo que un cliente muestra del servidor. El icono va por una URL de GitHub y no por la del despliegue: un cliente
#: que muestra el favicon del dominio mostraba el del sitio principal.
TITULO = "Uruguay: datos públicos"
SITIO = "https://github.com/manusabbath-arch/mcp-uruguay"
ICONOS = [
    Icon(
        src="https://raw.githubusercontent.com/manusabbath-arch/mcp-uruguay/main/plugin/.claude-plugin/icon.png",
        mime_type="image/png",
        sizes=["1024x1024"],
    )
]

servidor = MCPServer(
    name="mcp-uruguay",
    title=TITULO,
    website_url=SITIO,
    icons=ICONOS,
    version=__version__,
    instructions=INSTRUCCIONES,
)

servidor_piloto = MCPServer(
    name="mcp-uruguay",
    title=TITULO,
    website_url=SITIO,
    icons=ICONOS,
    version=__version__,
    instructions=(
        "Datos públicos de Uruguay, leídos de la fuente primaria. Este servidor público trae el paquete "
        "de agua y agro (ríos, clima, agua potable, balance hídrico, tierra y leche), el catálogo "
        "de datos abiertos y cálculos locales e índices. Cita la fuente, la fecha de descarga y la "
        "cobertura. Una ausencia de mediciones nunca equivale a cero."
    ),
)
servidor_comercial = ServidorComercial(
    name="mcp-uruguay-comercial",
    title="Uruguay: agua y agro, paquete comercial inicial",
    website_url=SITIO,
    icons=ICONOS,
    version=__version__,
    instructions=(
        "Cinco consultas de solo lectura: calidad_agua, clima, observaciones_inumet, balance_hidrico "
        "y precio_tierra. Cada respuesta conserva fuente, bajado y procedencia. Un null no es cero. "
        "Para reutilizar los datos, conservar la nota de origen: proveedor, conjunto, licencia y cambios. "
        "Las notas completas están en el recurso uru://origen-comercial y en GET /v1/origen.json. "
        "No incluye fuentes con condiciones de reutilización pendientes."
    ),
)


@servidor_comercial.resource("uru://origen-comercial", mime_type="application/json")
def origen_comercial() -> str:
    """Proveedor, conjuntos, licencia y transformaciones del paquete comercial inicial."""
    return json.dumps(comercial.NOTAS, ensure_ascii=False)


@servidor_comercial.resource("uru://estado-comercial", mime_type="application/json")
def estado_comercial() -> str:
    """Última respuesta observada de cada función; no consulta fuentes ni garantiza actualidad."""
    return json.dumps(servidor_comercial.estado_datos.leer(), ensure_ascii=False)


_HERRAMIENTAS_PILOTO = {
    *sup.AGUA_AGRO,
    # Catálogo del observatorio.
    "buscar_datasets_catalogo",
    "recursos_catalogo",
    # El cálculo de documentos no sale por HTTP: el propio argumento sería un identificador.
    "feriados",
    "semana",
    # Ajuste de alquiler: lee IMPO (CRA, UR, URA) e INE (IPC), no el BCU. Sale a la red la primera
    # vez y queda en caché.
    "ajuste_alquiler",
    # La puerta de entrada de quien no sabe qué preguntar: sin red, una tabla fija.
    "que_puedo_consultar",
    # El kit del perfil contador (`perfiles.py`, `docs/perfil-contador.md`): una página HTML de la DGI por
    # consulta (caché de 6 a 24 horas). `valor_bps` no está: el sitio del BPS no acepta conexiones desde el
    # VPS (fuera de Uruguay) y la consulta moría por timeout a los 187 s (precalentado del 2026-12-23).
    "vencimientos_dgi",
    "tasas_dgi",
    # Las herramientas que leen datos del BCU (`sup.LEEN_BCU`) no están acá: sin autorización del BCU
    # solo se ofrecen en la instalación local (#134). `tests/test_politica_remota.py` lo exige.
}
_cupos_piloto = anyio.CapacityLimiter(2)
_turnos_piloto = {nombre: anyio.Lock() for nombre in _HERRAMIENTAS_PILOTO}

#: True cuando el proceso corre via `--remoto` (M8, streamable-http). `diagnostico()` lo usa para
#: no devolver la ruta de disco del servidor a un llamador de internet. `main()` es quien lo pone
#: en True antes de arrancar; en stdio queda en False siempre.
EN_REMOTO = False

EN_RED = ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=True)
LOCAL = ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False)


def _codigo_http(error: BaseException) -> Optional[int]:
    """El código HTTP detrás de un `OSError` de la red, si lo hay: `uydatos` lo encadena como causa."""
    visto: Optional[BaseException] = error
    while visto is not None:
        codigo = getattr(visto, "code", None)
        if isinstance(codigo, int):
            return codigo
        visto = visto.__cause__
    return None


def motivo_de_red(nombre: str, error: Exception, con_detalle: bool = True) -> str:
    """Qué decirle a quien llamó cuando la fuente no respondió.

    Un 4xx es un rechazo: esperar no lo arregla, y decir «probar más tarde» manda al agente a
    reintentar en vano. Si la herramienta está en `guias.CAIDAS`, el motivo conocido va en el mensaje.
    `con_detalle=False` omite el texto del error: lo usa el piloto HTTP, donde ese texto (una ruta de
    disco dentro de un `OSError` de la caché, p. ej.) no se le muestra a un llamador de internet.
    """
    codigo = _codigo_http(error)
    detalle = f": {error}" if con_detalle else ""
    if codigo is not None and 400 <= codigo < 500:
        texto = f"La fuente rechazó el pedido{detalle}. No se arregla reintentando."
    else:
        texto = f"No se pudo consultar la fuente{detalle}. Probar de nuevo más tarde."
    conocido = guias.CAIDAS.get(nombre)
    return f"{texto} Estado conocido de esta fuente: {conocido}" if conocido else texto


def _con_aviso_de_copia(resultado: Any, vencidas: list[str]) -> Any:
    """Si para responder se usó una copia que ya debía refrescarse y no se pudo, la respuesta lo dice.

    El agente ve un `bajado` viejo, pero nada le dice que se **intentó** refrescar y la fuente no
    respondió: sin esto lo cita como si fuera la copia de siempre.
    """
    if not vencidas or not isinstance(resultado, dict):
        return resultado
    mas_vieja = min(vencidas)
    aviso = (
        "No se pudo refrescar el dato: la fuente no respondió o devolvió algo ilegible, y se usó la "
        f"copia que ya estaba guardada (bajada {mas_vieja}). Puede estar desactualizada: citá su "
        "`bajado` y reintentá más tarde."
    )
    # Una herramienta puede traer su propio aviso (p. ej. un ítem que domina el total de compras):
    # se conservan los dos, porque el propio es una advertencia de exactitud sobre el mismo dato.
    propio = resultado.get("aviso")
    if propio:
        aviso = f"{aviso} Además: {propio}"
    return {**resultado, "copia_vencida": True, "aviso": aviso}


def _cita_de(bloques: list[dict[str, Any]]) -> str:
    """Una línea reproducible para citar la respuesta: fuente, período, fecha de descarga y sha256.

    Se arma solo con lo que ya está en `procedencia`; si un bloque no tiene sha256 (un cálculo
    local, una consulta en vivo) simplemente no se nombra. Varias fuentes se unen con ` · `.
    """
    partes: list[str] = []
    for bloque in bloques:
        campos = [str(bloque["fuente"])]
        if bloque.get("periodo"):
            campos.append(str(bloque["periodo"]))
        if bloque.get("publicado"):
            campos.append(f"publicado {bloque['publicado']}")
        if bloque.get("descargado"):
            campos.append(f"descargado {bloque['descargado']}")
        archivos = bloque.get("archivos")
        sha = None
        if isinstance(archivos, list) and archivos and isinstance(archivos[0], dict):
            sha = archivos[0].get("sha256")
        elif bloque.get("sha256"):
            sha = bloque["sha256"]
        if sha:
            campos.append(f"sha256 {str(sha)[:8]}…")
        partes.append(", ".join(campos))
    return " · ".join(partes)


def _con_procedencia(
    herramienta: str,
    argumentos: dict[str, Any],
    resultado: Any,
    leidas: list[cache.CopiaUsada],
    detalle: str = "completo",
) -> Any:
    """Agrega `procedencia` y `cita`: de dónde sale cada dato, con la forma de `contrato`.

    Va acá y no en cada herramienta: una sola forma para todas, y el campo viaja en la salida (el
    trinquete de las definiciones no se mueve). Toda respuesta con un diccionario lleva al menos un bloque:
    una fuente sin copias en el disco (una consulta en vivo, un cálculo) se cita igual, y lo que no se
    sabe de ella se declara en `faltantes`. Los metadatos internos de la caché (p. ej.
    `ina/meta_79.json`) no se presentan como fuente: van en `cache`.
    """
    if not isinstance(resultado, dict):
        return resultado
    bloques = contrato.completar(herramienta, resultado, argumentos, leidas, detalle=detalle)
    completo: dict[str, Any] = {**resultado, "procedencia": bloques}
    if bloques:
        completo["cita"] = _cita_de(bloques)
    internas = [
        {"archivo": c["archivo"], "sha256": c.get("sha256"), "bytes": c.get("bytes"), "bajado": c.get("bajado")}
        for c in leidas
        if contrato.es_artefacto_interno(c["archivo"])
    ]
    if internas:
        completo["cache"] = internas
    if herramienta in contrato_datos.ESPECIFICACIONES:
        completo["contrato_datos"] = contrato_datos.describir(herramienta, resultado, argumentos, bloques)
    aplicables = criterios.aplicables(herramienta, argumentos, resultado)
    return {**completo, "criterios": aplicables} if aplicables else completo


def _compacta(resultado: Any) -> Any:
    """La respuesta con el texto en JSON sin sangría y el mismo contenido estructurado.

    El SDK arma el texto con `indent=2`: la sangría y los saltos eran el 38 % de una respuesta larga
    (caudal mensual de la serie entera: 104 KB contra 65 KB, medido el 08/12/2026), y ese texto es lo que
    lee el modelo. El contenido estructurado sale del mismo texto, así que los dos dicen lo mismo.
    """
    if not isinstance(resultado, dict):
        return resultado
    texto = json.dumps(resultado, ensure_ascii=False, separators=(",", ":"), default=str)
    return CallToolResult(content=[TextContent(type="text", text=texto)], structured_content=json.loads(texto))


#: Cada cuántos segundos una herramienta lenta avisa que sigue trabajando. Con la caché fría una
#: primera llamada tarda de 40 a 75 s (`leyes`, `compras_estado`, `clima`) y muchos clientes cortan
#: cerca de los 60 s: sin ningún aviso en ese rato, no hay forma de distinguirla de una colgada.
LATIDO_S = 10.0


async def _latido(ctx: Context, nombre: str) -> None:
    """Un aviso de progreso cada `LATIDO_S` mientras la herramienta trabaja.

    Es un no-op si el cliente no pidió progreso. Un fallo al avisar nunca rompe la herramienta.
    """
    inicio = time.monotonic()
    while True:
        await anyio.sleep(LATIDO_S)
        segundos = int(time.monotonic() - inicio)
        try:
            await ctx.report_progress(
                segundos,
                None,
                f"{nombre}: consultando la fuente, {segundos} s. "
                "La primera vez tarda; las siguientes salen de la caché.",
            )
        except Exception:  # un cliente que cerró o no entiende el aviso no es un error de la herramienta
            return


def _sin_titulos(esquema: Any) -> Any:
    """El esquema sin los `title` que pydantic pone en cada campo.

    No son contrato —JSON Schema los declara opcionales— y son 19.653 de los 85.595 caracteres que
    pesan los esquemas de salida (medido el 09/12/2026, 900 títulos). El nombre del campo ya está en
    la clave; el título es su versión legible.
    """
    if isinstance(esquema, dict):
        return {clave: _sin_titulos(valor) for clave, valor in esquema.items() if clave != "title"}
    if isinstance(esquema, list):
        return [_sin_titulos(valor) for valor in esquema]
    return esquema


def _resumir_procedencia(esquema: dict) -> dict:
    """`procedencia` queda como una lista de objetos, sin declarar cada campo de la copia.

    Son los metadatos de la copia que respaldó la respuesta, no el resultado: el modelo no los
    necesita para leer el dato. `CopiaUsada` viaja en los 33 esquemas y ocupa 16.718 caracteres del
    total (medido el 09/12/2026). La clave sigue declarada, así que el SDK no la descarta de la
    respuesta; lo que se achica es la definición publicada.
    """
    propiedades = esquema.get("properties")
    if not isinstance(propiedades, dict) or "procedencia" not in propiedades:
        return esquema
    return {
        **esquema,
        "properties": {**propiedades, "procedencia": {"type": "array", "items": {"type": "object"}}},
    }


def _publicar_criterios(nombre: str, esquema: dict) -> dict:
    """`criterios` se publica solo donde hay alguno, y como una lista de objetos.

    El tipo común de salida la declara para todas, pero cada clave del esquema viaja en cada
    `tools/list`: una herramienta sin criterios no la paga.
    """
    propiedades = esquema.get("properties")
    if not isinstance(propiedades, dict) or "criterios" not in propiedades:
        return esquema
    restantes = {clave: valor for clave, valor in propiedades.items() if clave != "criterios"}
    if nombre in criterios.POR_HERRAMIENTA:
        restantes["criterios"] = {"type": "array", "items": {"type": "object"}}
    return {**esquema, "properties": restantes}


def _publicar_contrato_datos(nombre: str, esquema: dict) -> dict:
    """`contrato_datos` se publica, como un objeto, solo en las herramientas que el contrato v1.0 cubre."""
    propiedades = esquema.get("properties")
    if not isinstance(propiedades, dict) or "contrato_datos" not in propiedades:
        return esquema
    restantes = {clave: valor for clave, valor in propiedades.items() if clave != "contrato_datos"}
    if nombre in contrato_datos.ESPECIFICACIONES:
        restantes["contrato_datos"] = {"type": "object"}
    return {**esquema, "properties": restantes}


def _podar_defs(esquema: dict) -> dict:
    """Deja en `$defs` solo las definiciones que algún `$ref` usa, y las que esas usan."""
    defs = esquema.get("$defs")
    if not isinstance(defs, dict):
        return esquema

    def referencias(nodo: Any) -> set[str]:
        vistas: set[str] = set()
        pila = [nodo]
        while pila:
            actual = pila.pop()
            if isinstance(actual, dict):
                referencia = actual.get("$ref")
                if isinstance(referencia, str) and referencia.startswith("#/$defs/"):
                    vistas.add(referencia.removeprefix("#/$defs/"))
                pila.extend(actual.values())
            elif isinstance(actual, list):
                pila.extend(actual)
        return vistas

    usados = referencias({clave: valor for clave, valor in esquema.items() if clave != "$defs"})
    while True:
        siguientes = usados | {nombre for usado in usados if usado in defs for nombre in referencias(defs[usado])}
        if siguientes == usados:
            break
        usados = siguientes
    restantes = {nombre: definicion for nombre, definicion in defs.items() if nombre in usados}
    podado = {**esquema, "$defs": restantes} if restantes else {k: v for k, v in esquema.items() if k != "$defs"}
    return podado


def _publicar_esquemas(servidor: MCPServer, nombre: str) -> None:
    """Ajusta lo que el servidor publica de cada herramienta: entrada estricta y salida liviana.

    Entrada: el SDK arma un modelo pydantic con la firma y lo valida con `extra="ignore"`. Una
    consulta escrita para otra versión (`agregacion`, `cantidad`) recibía la respuesta de los valores
    por defecto sin avisar (informe de fallas, 08/12/2026). Se pasa a `forbid` y se republica el
    esquema con `additionalProperties: false`, para que el cliente lo sepa antes de llamar.

    Salida: el `tools/list` pesa 116.914 caracteres y 85.595 son esquemas de salida, de los cuales
    19.653 son títulos y 16.718 la definición de `procedencia` repetida en cada herramienta. Se
    publican sin títulos, con `procedencia` como lista de objetos y sin las definiciones que ningún
    `$ref` usa. Las claves y los tipos de cada resultado siguen declarados: el modelo sigue sin
    poder inventar un campo.

    Es introspección del SDK (`_tool_manager`, `fn_metadata`): si cambia, los tests de argumentos
    desconocidos y de esquemas de salida fallan con un motivo legible, no en silencio.
    """
    registro = servidor._tool_manager.get_tool(nombre)
    if registro is None:  # el piloto registra un subconjunto
        return
    entrada = registro.fn_metadata.arg_model
    entrada.model_config["extra"] = "forbid"
    entrada.model_rebuild(force=True)
    registro.parameters = entrada.model_json_schema(by_alias=True)
    registro.parameters["examples"] = [ejemplos.ejemplo_para(nombre, registro.parameters)]
    salida = registro.fn_metadata.output_schema
    if isinstance(salida, dict):
        registro.fn_metadata.output_schema = _podar_defs(
            _publicar_contrato_datos(nombre, _publicar_criterios(nombre, _resumir_procedencia(_sin_titulos(salida))))
        )


#: nombre -> (función ya envuelta, opciones de registro): lo que `construir_servidor` necesita para publicar
#: las mismas herramientas en otro servidor con otra superficie, sin escribirlas dos veces.
_ENTRADAS: dict[str, tuple[Callable, dict[str, Any]]] = {}


_CLIENT_INFO = "io.modelcontextprotocol/clientInfo"


def _agente_de(ctx: Context) -> Optional[str]:
    """Cómo se identifica el cliente, solo para reducirlo a una familia en la telemetría.

    Primero el `clientInfo.name` que la spec 2026-07-28 manda en el `_meta` de cada pedido: es el
    cliente MCP. Si no viene (la era anterior lo mandaba solo en `initialize`), el User-Agent HTTP.
    """
    try:
        contexto = ctx.request_context
    except ValueError:  # fuera de un pedido
        return None
    meta = contexto.meta
    extra = meta if isinstance(meta, dict) else (getattr(meta, "model_extra", None) or {})
    info = extra.get(_CLIENT_INFO)
    nombre = info.get("name") if isinstance(info, dict) else getattr(info, "name", None)
    if isinstance(nombre, str) and nombre.strip():
        return nombre
    encabezados = getattr(contexto.request, "headers", None)
    return encabezados.get("user-agent") if encabezados is not None else None


def herramienta(titulo: str, anotaciones: ToolAnnotations, *, adaptar_piloto: Optional[Callable] = None) -> Callable:
    """Registra la función y convierte en `ToolError` (con el motivo visible) los errores esperables.

    Los `ValueError` de los lectores ya son mensajes escritos para quien llama: "respuesta mala del
    BCU", "producto inexistente". Un `OSError` es la fuente que no respondió. Cualquier otra
    excepción es un error de este servidor y el SDK la oculta detrás de un mensaje genérico.
    """

    def decorar(funcion: Callable) -> Callable:
        def llamar(args: tuple, kwargs: dict) -> Any:
            """El cuerpo, síncrono: corre en un hilo para que el aviso de progreso salga a tiempo."""
            argumentos_recibidos = dict(kwargs)
            detalle = argumentos_recibidos.pop("detalle", "completo")
            try:
                with cache.vigilar_copias() as vencidas, cache.vigilar_procedencia() as leidas:
                    resultado = funcion(*args, **argumentos_recibidos)
                argumentos = inspect.signature(funcion).bind_partial(*args, **argumentos_recibidos).arguments
                resultado = _con_aviso_de_copia(resultado, vencidas)
                resultado = frescura.enriquecer(funcion.__name__, resultado, leidas)
                return _con_procedencia(funcion.__name__, argumentos, resultado, leidas, detalle=detalle)
            except cache.SinDatos as e:
                raise ToolError(errores.para_valor(funcion.__name__, e, codigo=errores.SIN_DATOS)) from e
            except ValueError as e:
                raise ToolError(errores.para_valor(funcion.__name__, e, codigo=errores.codigo_de_valor(str(e)))) from e
            except (OSError, http.client.HTTPException) as e:
                # `IncompleteRead` (una descarga cortada) no es un `OSError`: sin esto salía como un
                # error genérico sin motivo. Pasó con `compras_estado` el 16/11/2026, a los 200 s.
                codigo = _codigo_http(e)
                reintentar = not (codigo is not None and 400 <= codigo < 500)
                cache.registrar_fallo(
                    funcion.__name__,
                    str(e),
                    url=errores.url_del_error(str(e)),
                    codigo_http=codigo,
                )
                raise ToolError(
                    errores.para_red(
                        funcion.__name__,
                        motivo_de_red(funcion.__name__, e, con_detalle=False),
                        e,
                        reintentar=reintentar,
                        con_detalle=True,
                        codigo_http=codigo,
                    )
                ) from e

        @functools.wraps(funcion)
        async def envuelta(*args: Any, ctx: Context, **kwargs: Any) -> Any:
            resultado: Any = None
            error: Optional[Exception] = None
            async with anyio.create_task_group() as grupo:
                grupo.start_soon(_latido, ctx, funcion.__name__)
                try:
                    resultado = await anyio.to_thread.run_sync(lambda: llamar(args, kwargs))
                except Exception as e:  # se re-lanza abajo, fuera del grupo (que lo envolvería)
                    error = e
                finally:
                    grupo.cancel_scope.cancel()
            if error is not None:
                raise error
            if adaptar_piloto is not None and ctx.mcp_server is servidor_piloto:
                resultado = adaptar_piloto(resultado)
            return _compacta(resultado)

        # El SDK inyecta el `Context` según la firma: la función registrada lo declara, y el esquema
        # de entrada de la herramienta no lo incluye.
        firma = inspect.signature(funcion, eval_str=True)  # con las anotaciones ya evaluadas
        envuelta.__signature__ = firma.replace(  # type: ignore[attr-defined]
            parameters=[
                *firma.parameters.values(),
                inspect.Parameter(
                    "detalle",
                    inspect.Parameter.KEYWORD_ONLY,
                    default="completo",
                    annotation=Literal["completo", "minimo"],
                ),
                inspect.Parameter("ctx", inspect.Parameter.KEYWORD_ONLY, annotation=Context),
            ]
        )
        envuelta.__annotations__ = {
            **{nombre: parametro.annotation for nombre, parametro in firma.parameters.items()},
            "return": firma.return_annotation,
            "detalle": Literal["completo", "minimo"],
            "ctx": Context,
        }

        opciones = {
            "title": titulo,
            "annotations": anotaciones,
            "description": inspect.cleandoc(funcion.__doc__ or ""),
        }
        if funcion.__name__ in _HERRAMIENTAS_PILOTO:

            @functools.wraps(funcion)
            async def en_piloto(*args: Any, ctx: Context, **kwargs: Any) -> Any:
                # Cómo terminó el pedido, para la telemetría: cualquier salida no prevista es "interno".
                resultado = "interno"
                try:
                    async with _turnos_piloto[funcion.__name__], _cupos_piloto:
                        try:
                            respuesta = await envuelta(*args, ctx=ctx, **kwargs)
                        except ToolError as e:
                            causa = e.__cause__
                            if isinstance(causa, ValueError):
                                # Un argumento o pedido inválido (hallazgo 2): el mismo motivo que por stdio.
                                # Los `ValueError` de los lectores están escritos para quien llama y no
                                # llevan rutas locales; quien lo recibe no reintenta: cambia el pedido.
                                resultado = "rechazo"
                                codigo_error = (
                                    errores.SIN_DATOS
                                    if isinstance(causa, cache.SinDatos)
                                    else errores.codigo_de_valor(str(causa))
                                )
                                raise ToolError(
                                    errores.para_valor(funcion.__name__, causa, codigo=codigo_error, con_detalle=False)
                                ) from None
                            if isinstance(causa, (OSError, http.client.HTTPException)):
                                # La fuente no respondió: el código y el consejo («reintentar más tarde»
                                # para un 5xx, «no se arregla reintentando» para un 4xx) sobreviven, pero no
                                # el texto del error, que por HTTP puede traer una ruta local del disco.
                                resultado = "fuente"
                                codigo_http = _codigo_http(causa)
                                reintentar = not (codigo_http is not None and 400 <= codigo_http < 500)
                                raise ToolError(
                                    errores.para_red(
                                        funcion.__name__,
                                        motivo_de_red(funcion.__name__, causa, con_detalle=False),
                                        causa,
                                        reintentar=reintentar,
                                        con_detalle=False,
                                        codigo_http=codigo_http,
                                    )
                                ) from None
                            # Un `ToolError` sin causa reconocida: ni el detalle ni la clase se publican.
                            raise ToolError(
                                "La consulta no pudo completarse. Revisa los argumentos o la fuente."
                            ) from None
                        resultado = "ok"
                        return respuesta
                finally:
                    telemetria.registrar(funcion.__name__, resultado, _agente_de(ctx))

            en_piloto.__signature__ = envuelta.__signature__  # type: ignore[attr-defined]
            en_piloto.__annotations__ = envuelta.__annotations__
            servidor_piloto.tool(**opciones)(en_piloto)
            _publicar_esquemas(servidor_piloto, funcion.__name__)
            if funcion.__name__ in comercial.HERRAMIENTAS:
                servidor_comercial.tool(**opciones)(en_piloto)
                _publicar_esquemas(servidor_comercial, funcion.__name__)
        registrada = servidor.tool(**opciones)(envuelta)
        _publicar_esquemas(servidor, funcion.__name__)
        _ENTRADAS[funcion.__name__] = (envuelta, opciones)
        return registrada

    return decorar


#: The enum is published in the schema but not enforced by the SDK validator, so an unknown series reaches
#: the tool and is rejected with the server's own reason in Spanish.
SerieDolarPublicada = Annotated[str, Field(json_schema_extra={"enum": ["billete", "cable", "promedio_fondo"]})]


@herramienta("Cotización del BCU de un día", EN_RED)
def cotizacion(
    moneda: Literal["USD", "UI", "ARS", "BRL"],
    fecha: str,
    hacia_atras: bool = False,
    serie_dolar: SerieDolarPublicada = "billete",
) -> h.Cotizacion:
    """Cotización oficial del Banco Central del Uruguay, en pesos uruguayos, para una fecha AAAA-MM-DD.
    Para el promedio de un mes, `cotizacion_mensual`; para la serie de cualquier cotización o índice, `serie`.

    Monedas: USD (dólar billete), UI (Unidad Indexada), ARS (peso argentino billete), BRL (real billete).
    `serie_dolar` (solo USD) elige la serie interbancaria del BCU; no hay comprador y vendedor aparte.
    Fines de semana y feriados no tienen publicación: con hacia_atras=true se usa el último día hábil
    previo (hasta 7 días) y la respuesta dice qué día se usó. La cotización del día se publica durante la
    mañana: si todavía no está, la respuesta lo dice en vez de darla por faltante."""
    return h.cotizacion(moneda, fecha, hacia_atras, serie_dolar=serie_dolar)


@herramienta("Promedio mensual de una cotización del BCU", EN_RED)
def cotizacion_mensual(
    moneda: Literal["USD", "UI", "ARS", "BRL"],
    desde: str,
    hasta: str,
    serie_dolar: SerieDolarPublicada = "billete",
) -> h.CotizacionMensual:
    """Promedio mensual de una cotización del BCU entre dos meses AAAA-MM (hasta 240 meses), con la
    cantidad de días publicados de cada mes. El mes en curso viene marcado como incompleto. `serie_dolar` como
    en cotizacion. Para un día, `cotizacion`; para los índices y otras series, `serie`."""
    return h.cotizacion_mensual(moneda, desde, hasta, serie_dolar=serie_dolar)


@herramienta("Pesos constantes: Unidad Indexada o IPC", EN_RED)
def pesos_constantes(
    montos: Union[dict[str, float], list[dict[str, Union[str, float]]]],
    base: str,
    indice: Literal["UI", "IPC"] = "UI",
) -> h.PesosConstantes:
    """Lleva montos en pesos corrientes de distintos meses a pesos de un mes base. `indice`: UI (Unidad
    Indexada promedio del BCU, por defecto) o IPC (total del país, INE). `montos` es {"AAAA-MM": monto}
    o una lista [{"mes":"AAAA-MM","monto":1000}, ...]; `base` es "AAAA-MM" o "ultimo". Compara en
    términos reales; la respuesta dice el índice. Para la variación entre dos meses de un monto,
    `variacion_real`; para un alquiler con su índice de contrato, `ajuste_alquiler`."""
    return h.pesos_constantes(montos, base, indice=indice)


@herramienta("IPC de Argentina (INDEC)", EN_RED)
def ipc_argentina(desde: str, hasta: str) -> h.IpcArgentina:
    """Índice de precios al consumidor nacional de Argentina, base dic-2016 = 100, entre dos meses AAAA-MM.
    Devuelve el índice, no la inflación."""
    return h.ipc_argentina(desde, hasta)


@herramienta("IPCA de Brasil (IBGE)", EN_RED)
def ipca_brasil(desde: str, hasta: str) -> h.IpcaBrasil:
    """IPCA de Brasil como número-índice (base dic-1993 = 100), entre dos meses AAAA-MM.
    Devuelve el índice, no la inflación."""
    return h.ipca_brasil(desde, hasta)


@herramienta("IPC del Uruguay (INE): índice mensual", EN_RED)
def ipc_uruguay(desde: str = "", hasta: str = "") -> h.IpcUruguay:
    """Índice de precios al consumo del total del país (INE), base octubre 2022 = 100, entre dos meses
    AAAA-MM. Sin fechas, el último mes publicado. Devuelve el índice, no la inflación. La serie de cualquier
    índice o cotización se pide con `serie`."""
    return h.ipc_uruguay(desde, hasta)


@herramienta("Tasa de desempleo del INE por área", EN_RED)
def desempleo_ine(
    zona: Literal[
        "total_pais", "montevideo", "interior", "localidades_5000_o_mas", "localidades_pequenas_rurales"
    ] = "total_pais",
    periodicidad: Literal["mensual", "trimestral", "anual"] = "mensual",
    desde: str = "",
    hasta: str = "",
) -> h.DesempleoIne:
    """Tasa de desempleo de la ECH (INE) por área y frecuencia. Sin fechas, el último período publicado;
    con `desde` y `hasta`, el rango inclusivo con la forma de la frecuencia: AAAA-MM, AAAA-T# o AAAA.
    No mezcla el mes con el trimestre ni con el total anual."""
    return h.desempleo_ine(zona, periodicidad, desde, hasta)


@herramienta("Costo de la construcción (ICCV) del INE: índice mensual", EN_RED)
def costo_construccion(
    serie: Literal["general", "publica", "privada"] = "general", desde: str = "", hasta: str = ""
) -> h.CostoConstruccion:
    """Índice del Costo de la Construcción de Vivienda (INE), base junio 2023 = 100, entre dos meses AAAA-MM;
    sin fechas, los últimos 13. `general` y `privada` empiezan en junio de 2023; `publica` llega a 1976 y es
    la única serie larga. Con los dos extremos, `factor` y `variacion_pct` entre ellos. Devuelve el índice, no
    la inflación. Para actualizar un alquiler: `ajuste_alquiler`."""
    return h.costo_construccion(serie, desde, hasta)


@herramienta("Índice Medio de Salarios (IMS) del INE: mensual, nominal", EN_RED)
def indice_salarios(desde: str = "", hasta: str = "") -> h.IndiceSalarios:
    """Salarios nominales de Uruguay (INE), base julio 2008 = 100, entre dos meses AAAA-MM; sin fechas, los
    últimos 13. Con los dos extremos, `factor` y `variacion_pct` entre ellos. No descuenta la inflación: el
    índice real es otra planilla. Para el salario mínimo o la BPC: `valor_bps`."""
    return h.indice_salarios(desde, hasta)


@herramienta("Remisión de leche a plantas y composición (INALE)", EN_RED)
def remision_leche(desde: str = "", hasta: str = "") -> h.RemisionLeche:
    """Litros de leche cruda remitidos a plantas industriales y su composición (sólidos, grasa y proteína) por
    mes, según INALE; sin fechas, los últimos 13. Grasa y proteína son fracciones, no porcentajes. No es la
    producción total de leche ni el precio."""
    return h.remision_leche(desde, hasta)


@herramienta("Poder de compra de la leche (INALE)", EN_RED)
def poder_compra_leche(desde: str = "", hasta: str = "") -> h.PoderCompraLeche:
    """Índice de poder de compra de la leche por mes, según INALE, en pesos y en dólares, base marzo 2014 y
    marzo 2024 = 100; sin fechas, los últimos 13. Es un índice, no un monto de dinero."""
    return h.poder_compra_leche(desde, hasta)


@herramienta("Precio de venta de la industria láctea (INALE)", EN_RED)
def precio_industria_lactea(desde: str = "", hasta: str = "") -> h.PrecioIndustriaLactea:
    """Precio de venta de la industria por litro de leche equivalente (promedio, mercado interno y
    exportación), por mes, según INALE; sin fechas, los últimos 13. No es el precio pagado al productor."""
    return h.precio_industria_lactea(desde, hasta)


@herramienta("Balance hídrico por celda de 30 km (INIA-GRAS)", EN_RED)
def balance_hidrico(
    lat: float, lon: float, variable: Literal["ibh", "anr", "pad"] = "ibh", anio: int = 0
) -> h.BalanceHidrico:
    """El balance hídrico de una pastura que modela INIA-GRAS en la celda de unos 30 km más cercana a
    (`lat`, `lon`), mes a mes: ibh (evapotranspiración real sobre potencial, 0 a 100), anr (escurrimiento y
    excesos, mm) o pad (agua disponible en el suelo, 0 a 100). Es un modelo, no una medición; la fuente no
    declara umbrales de sequía. `anio` por defecto es el último cerrado; el año en curso se pide explícito y
    trae solo los meses cerrados. Para lluvia y temperatura de una estación:
    `clima`."""
    return h.balance_hidrico(lat, lon, variable, anio)


@herramienta("Precios de combustibles de ANCAP", EN_RED)
def combustible_ancap(
    producto: Optional[str] = None, anio: Optional[int] = None, mes: Optional[int] = None
) -> h.CombustibleAncap:
    """Precio máximo al público, con IVA, de los combustibles de ANCAP fijado por el Poder Ejecutivo.
    Sin `producto`, lista los productos. Acepta nafta, súper, gasoil o supergás si coinciden con uno solo.
    Con `producto`, la serie mensual; con `anio` y `mes`, ese mes."""
    return h.combustible_ancap(producto, anio, mes)


@herramienta("Ventas de combustibles de ANCAP", EN_RED)
def ventas_combustible(linea: str = "", mercado: str = "", desde: str = "", hasta: str = "") -> h.VentasCombustible:
    """Cantidad vendida por ANCAP de cada combustible, por mes (volúmenes, no precios; para precios usar
    combustible_ancap). Sin `linea`, lista los productos (GAS OIL, GASOLINAS, JET A1, SUPERGAS...) con su
    familia, su unidad y los mercados, y los meses que la fuente no publicó. Con `linea`, la serie
    mensual y el total de cada año con cuántos meses lo forman: no comparar años con distinta cantidad
    de meses. `mercado`: INTERNO, Bunker, UTE, ZONA FRANCA o Exportaciones (vacío = todos). `desde` y
    `hasta` en AAAA-MM. Unidades: miles de m3, salvo el petcoke en toneladas."""
    return h.ventas_combustible(linea, mercado, desde, hasta)


@herramienta("Combustibles: ANCAP contra el precio de paridad de importación", EN_RED)
def paridad_combustibles(producto: str = "", desde: str = "", hasta: str = "") -> h.ParidadCombustibles:
    """¿ANCAP vende el combustible por encima o por debajo de lo que costaría importarlo? Compara el precio
    ex planta de ANCAP con el precio de paridad de importación (PPI) que calcula URSEA, los dos sin
    impuestos, en $/litro, mes a mes desde 2022. Sin `producto`: el último mes y el promedio de 12 meses de
    Gasolina Super 95, Gasolina Premium 97, Gasoil 50-S y Gasoil 10-S. Con `producto`: la serie (`desde` y
    `hasta` en AAAA-MM) y el desglose del último PPI desde el precio internacional (FOB) hasta los
    impuestos. Leer `metodo`: la comparación es una construcción de este servidor, no una cifra oficial."""
    return h.paridad_combustibles(producto, desde, hasta)


@herramienta("Clima en Salto Grande (INIA)", EN_RED)
def clima(desde: str = "", hasta: str = "", agregacion: Literal["dia", "mes", "anio"] = "dia") -> h.Clima:
    """Clima de la estacion INIA Salto Grande, la misma serie desde 1970.

    Sin fechas: la tendencia de las medias anuales de la máxima y de la mínima, en grados Celsius por decada,
    cada una con su error estandar. Con `desde` y `hasta` (AAAA-MM-DD, hasta 400 dias): la lluvia y las
    temperaturas maxima y minima de cada dia, con la anomalia respecto de la normal 1971-2025. Con `agregacion`
    `mes` (desde y hasta en AAAA-MM) o `anio` (AAAA): una fila por periodo con la lluvia sumada y la
    temperatura promediada —la lluvia no se promedia ni la temperatura se suma—, y la lluvia en null
    si al periodo le falta un dia. Una fecha sola completa el rango."""
    return h.clima(desde, hasta, agregacion)


@herramienta("Observaciones horarias de INUMET, por día local", EN_RED)
def observaciones_inumet(
    variable: Literal["temperatura", "precipitacion", "humedad", "viento", "presion"],
    estacion: str = "",
    desde: str = "",
    hasta: str = "",
    agregacion: Literal["", "promedio", "max", "min", "suma"] = "",
) -> h.ObservacionesInumet:
    """Observaciones meteorológicas de INUMET en siete estaciones del país (Salto, Artigas, Colonia,
    Mercedes, Paso de los Toros, Rocha y Aeropuerto Melilla).

    Solo con `variable`: la cobertura de cada estación (filas, días completos, nulos, extremos). Con
    `estacion`, `desde`, `hasta` (AAAA-MM-DD, hasta 400 días) y `agregacion`: el valor de cada día local.
    La fuente publica en UTC y acá el día es el de Uruguay (UTC-3). Un día incompleto devuelve null,
    nunca un total parcial. La agregación es obligatoria: temperatura se pide con max o min, lluvia con suma."""
    return h.observaciones_inumet(variable, estacion, desde, hasta, agregacion)


@herramienta("Estaciones hidrometeorológicas cercanas (Salto Grande)", EN_RED)
def estaciones_cercanas(
    lat: Optional[float] = None,
    lon: Optional[float] = None,
    cantidad: int = 5,
    localidad: str = "",
    departamento: str = "",
) -> h.EstacionesCercanas:
    """Estaciones de la red de la Comisión Técnica Mixta de Salto Grande (cuenca del río Uruguay, las dos
    orillas) más cercanas a un punto, con las variables que publica cada una y su último dato. Acepta
    `lat`/`lon` o un nombre: `localidad` (o `departamento`, que usa su capital) se resuelve con la capa
    del INE y la respuesta dice en `lugar` qué punto se usó. El nivel de una estación se consulta con
    `nivel_rio`."""
    if (lat is None) != (lon is None) or (lat is None and not (localidad.strip() or departamento.strip())):
        raise ValueError("estaciones_cercanas: van `lat` y `lon` juntos, o `localidad`/`departamento`")
    if localidad.strip() or departamento.strip():
        return h.estaciones_cercanas(lat, lon, cantidad, localidad, departamento)
    return h.estaciones_cercanas(lat, lon, cantidad)


@herramienta("Nivel del río en una estación de Salto Grande", EN_RED)
def nivel_rio(estacion: str = "Salto", desde: str = "", hasta: str = "") -> h.NivelRio:
    """Altura del río (H) en una estación de la Comisión Técnica Mixta de Salto Grande, resumida por día
    (mínimo, media y máximo), con la última lectura y cuánto subió o bajó en el período. Lecturas cada 15
    minutos. `estacion` es el nombre o el id (por defecto Salto); `desde`/`hasta` AAAA-MM-DD, hasta 92 días,
    por defecto los últimos 14. Para encontrar una estación cerca de un lugar, usar estaciones_cercanas. ¿Alto
    o bajo para la época? `nivel_rio_comparado`. Las escalas de Prefectura (INA), `nivel_rio_ina`."""
    return h.nivel_rio(estacion, desde, hasta)


@herramienta("Nivel del río comparado con años anteriores", EN_RED)
def nivel_rio_comparado(estacion: str = "Salto", dias: int = 7, hasta: str = "") -> h.NivelRioComparado:
    """¿El río está alto o bajo para la época? Media de la altura en los últimos `dias` (1 a 31) hasta
    `hasta` (por defecto hoy), comparada con los mismos días de cada año desde 2017, y en qué lugar queda.
    Los años con pocas lecturas se excluyen y se listan. La primera consulta puede tardar. El nivel de un día
    está en `nivel_rio`; las escalas de Prefectura, en `nivel_rio_ina`."""
    return h.nivel_rio_comparado(estacion, dias, hasta)


@herramienta("Nivel y caudal del río Uruguay en las escalas de Prefectura (INA)", EN_RED)
def nivel_rio_ina(
    escala: Literal["Concordia", "Salto Grande Arriba", "Salto Grande Abajo"] = "Concordia",
    variable: Literal["H", "Q"] = "H",
    desde: str = "",
    hasta: str = "",
    agregacion: Literal["", "diaria", "mensual", "anual", "decadal"] = "",
) -> h.NivelRioIna:
    """Altura (H, en metros) o caudal (Q, en m³/s) del río Uruguay en las escalas de Prefectura Naval
    Argentina que publica el sistema de alerta del INA: Concordia (frente a Salto, desde 1931) y Salto
    Grande Arriba y Abajo (la represa). Con H trae los niveles de alerta, evacuación y aguas bajas (m).

    `desde`/`hasta` AAAA-MM-DD, por defecto los últimos 30 días. `agregacion`: diaria, mensual, anual o
    decadal; vacía, diaria hasta 400 días, mensual hasta 30 años y anual más allá. Una respuesta
    demasiado grande se rechaza diciendo cuál pedir. Cada punto trae mínimo y máximo de las lecturas y la
    media de las medias diarias. `cobertura` lista los huecos y los días con dato por período (por mes si
    es diaria); no se rellena nada. La cadencia no es fija y la fuente no declara unidades. `calidad`
    marca lecturas (rango, plano) sin descartarlas; no prueba saltos, que bajo la represa son operación.
    `nota` trae solo las advertencias de la consulta. `dias_de_atraso` es la edad del último dato: el
    caudal de Concordia viene con meses de atraso. Las alturas no son comparables con las de la estación
    Salto de la CTM (nivel_rio, nivel_rio_comparado)."""
    return h.nivel_rio_ina(escala, variable, desde, hasta, agregacion=agregacion)


@herramienta("Avisos meteorológicos vigentes de INUMET", EN_RED)
def avisos_inumet(incluir_vencidos: bool = False) -> h.AvisosInumet:
    """Los avisos meteorológicos que INUMET publica ahora (tormentas, viento, calor, frío), con fecha de
    emisión, vencimiento, si siguen vigentes y el texto. Por defecto trae solo los vigentes; con
    `incluir_vencidos=true` suma los vencidos (con `vigente: false`) para consultar el histórico reciente.
    Sin histórico largo. Una lista vacía es lo que publica el sitio, no una garantía de buen tiempo; no
    reemplaza el aviso oficial."""
    return h.avisos_inumet(incluir_vencidos=incluir_vencidos)


@herramienta("Nivel, caudal y embalses de los ríos de todo el país (DINAGUA)", EN_RED)
def rios_del_pais(
    variable: Literal["nivel", "caudal", "reservas"] = "nivel",
    buscar: str = "",
    lat: Optional[float] = None,
    lon: Optional[float] = None,
    proveedor: str = "",
    cantidad: int = 10,
    dias: int = 0,
) -> h.RiosDelPais:
    """Altura (m) o caudal (m³/s) de más de cien estaciones de ríos de todo el país (Negro, Santa Lucía,
    Cuareim, Tacuarembó, Yí, Uruguay...) y las reservas de agua de OSE, del Observatorio Hidrológico de
    DINAGUA. Pasar `buscar` (parte del lugar, por ejemplo «paso de los toros»; las estaciones no se llaman
    como su río), `lat` y `lon` (las más cercanas) o `proveedor`. Trae unos 6 días: la última lectura con
    su atraso, la variación en 24 horas y el resumen por día; la API no tiene historia. La altura no es comparable
    entre estaciones. Con `variable` reservas solo se filtra por `buscar`. Para el río Uruguay en Salto,
    nivel_rio; para historia larga, nivel_rio_ina. Con `dias` (hasta 400) y `buscar` de una sola estaci\u00f3n,
    la serie acumulada por la captura diaria propia, con `huecos`."""
    return h.rios_del_pais(variable, buscar, lat, lon, proveedor, cantidad, dias)


@herramienta("Ajuste de un alquiler entre dos meses (CRA, IPC, UR o URA)", EN_RED)
def ajuste_alquiler(
    monto: float, desde: str, hasta: str, indice: Literal["cra", "ipc", "ur", "ura"] = "cra"
) -> h.AjusteAlquiler:
    """Cuánto queda un alquiler de `monto` pesos al ajustarlo de `desde` a `hasta` (AAAA-MM) por el `indice`
    del contrato: cra (el coeficiente que IMPO publica para el mes del ajuste; `desde` va doce meses antes),
    ipc (INE, cociente de los dos meses), ur o ura (cociente de sus valores). `hasta` acepta "ultimo" y
    usa el último mes publicado de ese índice, que vuelve en `hasta`. Devuelve factor, monto ajustado,
    los valores usados con su decreto y la fórmula. No elige el índice ni los meses del contrato: aplica los
    que se piden. Un mes sin publicar o con un typo de la fuente se rechaza diciendo cuál; no se estima. Para
    convertir montos entre meses fuera de un contrato de alquiler, `pesos_constantes`."""
    return h.ajuste_alquiler(monto, desde, hasta, indice)


@herramienta("Stock ganadero: vacunos y ovinos por departamento (DIEA)", EN_RED)
def stock_ganadero(departamento: str = "", desde: int = 0, hasta: int = 0) -> h.StockGanadero:
    """Cuántos vacunos y ovinos hay, en miles de cabezas al 30 de junio, por año (2018 a 2025), del país o de un
    `departamento`, según el Anuario 2026 de DIEA-MGAP. Sin `departamento` trae además los 19 departamentos del
    último año pedido. `desde` y `hasta` son años. Son existencias: no es precio, faena ni producción."""
    return h.stock_ganadero(departamento, desde, hasta)


@herramienta("Precio de la tierra: arrendamientos y compraventas por departamento (DIEA)", EN_RED)
def precio_tierra(
    tipo: Literal["arrendamientos", "compraventas"] = "arrendamientos",
    departamento: str = "",
    desde: int = 0,
    hasta: int = 0,
) -> h.PrecioTierra:
    """Precio de la tierra de uso agropecuario por año, de todo el país o de un `departamento`, según DIEA-MGAP
    (operaciones de 10 o más hectáreas inscriptas en la DGR): contratos, hectáreas, monto en USD y precio por
    hectárea (al año en arrendamientos; en compraventas, el de la operación). `desde` y `hasta` son años (por
    defecto, los últimos diez). Montevideo no tiene arrendamientos. Dólares corrientes, no constantes; un año
    sin dato no es cero. El precio es el monto total sobre la superficie total, como lo publica el MGAP."""
    return h.precio_tierra(tipo, departamento, desde, hasta)


@herramienta("Precio de la hacienda gorda por mes (INAC)", EN_RED)
def precio_hacienda(
    categoria: Literal["novillo", "vaca", "vaquillona", "ovinos"] = "novillo", desde: str = "", hasta: str = ""
) -> h.PrecioHacienda:
    """Precio de la hacienda para faena en Uruguay (INAC), promedio de cada mes en USD corrientes por kilo, en
    pie y en 4ta balanza (ovinos, en gancho). Sin fechas, los últimos 12 meses; `desde` y `hasta` son AAAA-MM.
    No hay precio semanal ni de hacienda de reposición."""
    return h.precio_hacienda(categoria, desde, hasta)


@herramienta("Precio de raciones a retirar de planta (Cámara Mercantil)", EN_RED)
def precio_racion(fecha: str = "", producto: str = "") -> h.PrecioRacion:
    """Precio de alimentos balanceados en Uruguay (Cámara Mercantil), en USD corrientes por kilo a retirar
    de planta. Sin `fecha`, la última de la planilla; `producto` filtra por nombre. No es el precio de la
    hacienda ni de los granos. La Cámara no declara licencia."""
    return h.precio_racion(fecha, producto)


@herramienta("Salario mínimo, BPC, BFC o UR vigentes en un mes (BPS)", EN_RED)
def valor_bps(
    indicador: Literal["salario_minimo", "bpc", "bfc", "ur"] = "salario_minimo", mes: str = "", desde: str = ""
) -> h.ValorBps:
    """El valor del `indicador` vigente en `mes` (AAAA-MM, por defecto el actual) según el BPS: salario mínimo
    nacional (desde 1992), BPC (desde 2005), UR (desde 1993) o BFC. `vigente` trae el valor y el mes desde el que
    rige; con `desde` (AAAA-MM) trae además cada cambio entre `desde` y `mes`. Antes de 1993 los valores están en
    N$ (nuevos pesos) y no se convierten. Un mes futuro se rechaza. La UR del BPS y la de IMPO difieren en 8 meses
    y no se decide cuál vale."""
    return h.valor_bps(indicador, mes, desde)


@herramienta("Menú del Observatorio del BPS", EN_RED)
def bps_menu() -> h.MenuBps:
    """El menú del tablero «BPS en Cifras»: 91 nodos con id, padre, orden y nombre (algunos con path).
    Trae días conmemorativos y nodos de prueba, que no se filtran. Los nombres son del sitio, no un
    índice de indicadores: los indicadores se consultan por bloque con `bps_indicador`."""
    return h.bps_menu()


@herramienta("Paneles del Observatorio del BPS", EN_RED)
def bps_paneles() -> h.PanelesBps:
    """Los paneles del tablero «BPS en Cifras» con sus bloques (ids enteros). La mayoría de esos bloques
    no publica datos: `bps_indicador` lo dice con encontrado=false y no inventa filas."""
    return h.bps_paneles()


@herramienta("Indicador del Observatorio del BPS por bloque", EN_RED)
def bps_indicador(bloque: int, pagina: int = 1) -> h.IndicadorBps:
    """El indicador de un bloque del tablero «BPS en Cifras»: nombre, descripción, columnas y filas tal
    como las publica (valores heterogéneos, sin convertir), la fecha de subida del archivo fuente y los
    filtros que ofrece. Una lista vacía no es un error: es un bloque sin datos (medido: 16 de los 118
    bloques de los paneles responden). `pagina` no siempre pagina. No calcula ni agrega: devuelve la
    tabla del tablero."""
    return h.bps_indicador(bloque, pagina)


@herramienta("Vencimientos de la DGI: fecha de un mes para CEDE, NO CEDE o entes", EN_RED)
def vencimientos_dgi(
    mes: str = "", grupo: Literal["entes", "cede", "no_cede"] = "no_cede", ordinal: int = 0
) -> h.VencimientosDgi:
    """Cuándo vence una obligación según el calendario general de la DGI. Con `mes` (AAAA-MM, por defecto el
    actual) y `grupo` (cede, no_cede o entes autónomos) devuelve la fecha del vencimiento de ese mes, los días
    que faltan y la resolución si está prorrogada. Con `ordinal` (1 a 28) devuelve ese ordinal entero: IVA
    mínimo, IRPF, IMESI, enseñanza primaria, etc., con sus tablas y notas. El mes es el del vencimiento, no
    el del período, y la página no dice a qué períodos corresponde cada columna: eso lo fija la norma del
    impuesto. Rangos y cuotas salen como texto. No reemplaza la consulta a la DGI."""
    return h.vencimientos_dgi(mes, grupo, ordinal)


@herramienta("Tasas de interés mensuales de la DGI (mora, facilidades, reducida)", EN_RED)
def tasas_dgi(
    serie: Literal["mora", "facilidades", "reducida"] = "mora", desde: str = "", hasta: str = ""
) -> h.TasasDgi:
    """Las tasas de interés que fija la DGI para el año en curso, mes a mes: recargo por mora (Art. 94),
    facilidades de pago (Art. 33) y la reducida. El valor es un porcentaje mensual tal como lo publica la
    tabla (0,80 es 0,80 %); la reducida es capitalizable cuatrimestralmente. El año entero va publicado por
    adelantado y `desde`/`hasta` (AAAA-MM) recortan el rango. La historia anterior a este año está en los
    .ods de la DGI y no se sirve. No decide qué tasa corresponde a una deuda: eso lo fija la norma."""
    return h.tasas_dgi(serie, desde, hasta)


@herramienta("Calidad del agua potable de OSE por localidad", EN_RED)
def calidad_agua(localidad: str = "", parametro: str = "", desde: str = "", hasta: str = "") -> h.CalidadAgua:
    """Los análisis de laboratorio con que OSE controla el agua potable, por localidad y trimestre,
    desde 2017: coliformes totales y Escherichia coli (presencia o ausencia), pH, turbidez (NTU), color
    verdadero (UC) y olor.

    Sin `localidad`, la lista de localidades con su departamento. Con `localidad`, cada trimestre con la
    cantidad de muestras y, por parámetro, cuántos análisis fueron mediciones y cuántos límites de
    detección (`<5`), con el mínimo y el máximo de las mediciones. `parametro` filtra uno (por ejemplo
    `turbidez`); `desde`/`hasta` son AAAA o AAAA-Tn (por ejemplo 2024-T3). No dice si el agua cumple la
    norma: informa lo que OSE publicó. La primera consulta baja unos 122 MB y tarda."""
    return h.calidad_agua(localidad, parametro, desde, hasta)


@herramienta("Variación real descontando la inflación", EN_RED)
def variacion_real(
    monto_inicial: float,
    mes_inicial: str,
    monto_final: float,
    mes_final: str,
    indice: Literal["UI", "IPC", "IPC_AR", "IPCA_BR"] = "UI",
) -> h.VariacionReal:
    """Cuánto cambió un monto entre dos meses (AAAA-MM) en términos nominales y reales: ventas, precios,
    sueldos o alquileres. `indice`: UI (Unidad Indexada del BCU, por defecto), IPC (INE, la inflación
    oficial), IPC_AR (INDEC) o IPCA_BR (IBGE). Devuelve la variación nominal, la inflación del período, la
    variación real y cuánto valdría el monto inicial en moneda del mes final. Para llevar un monto a pesos
    de otro mes, `pesos_constantes`."""
    return h.variacion_real(monto_inicial, mes_inicial, monto_final, mes_final, indice)


@herramienta("En qué departamento y localidad cae un punto", EN_RED)
def ubicar_punto(lat: float, lon: float) -> h.Ubicacion:
    """Dado un punto (latitud y longitud en grados), en qué departamento y en qué localidad de Uruguay cae,
    según los polígonos oficiales del INE, con la población 2023 de la localidad y la oficial del Censo 2023
    (`poblacion_oficial_2023`, que es la que se cita). Si cae en el campo, la localidad más cercana y a qué
    distancia. Suma la cuenca hidrográfica (DINAGUA) y la dirección más cercana de IDE.uy con su distancia.
    Combinar con geocodificar_direccion para pasar de una dirección a su departamento."""
    return h.ubicar_punto(lat, lon)


@herramienta("Playas, cuencas, áreas protegidas y otras capas geográficas", EN_RED)
def capa_geografica(
    capa: Literal[
        "playas",
        "planos_balnearios",
        "areas_protegidas",
        "cuencas_1",
        "cuencas_2",
        "cuencas_3",
        "cuencas_4",
        "cuencas_5",
        "cursos_navegables",
        "lagunas",
        "asentamientos",
    ],
    nombre: str = "",
    departamento: str = "",
    lat: Optional[float] = None,
    lon: Optional[float] = None,
    cantidad: int = 20,
) -> h.CapaGeografica:
    """Lista lugares de una capa oficial: playas, balnearios (`planos_balnearios`), áreas protegidas, cuencas
    hidrográficas (nivel 1, la más grande, a 5), cursos de agua navegables, lagunas públicas y asentamientos
    irregulares (foto de 2014). Filtra por parte del `nombre` o por `departamento` (playas, balnearios y
    asentamientos). Con `lat` y `lon`, ordena del más cercano al más lejano y dice si el punto está adentro."""
    return h.capa_geografica(capa, nombre, departamento, lat, lon, cantidad)


@herramienta("Lo más cercano a un punto de Montevideo", EN_RED)
def cercania(
    lat: float, lon: float, capa: Literal["cultura"] = "cultura", tipo: Optional[str] = None, cantidad: int = 5
) -> h.Cercania:
    """Los espacios culturales de Montevideo (bibliotecas, museos, teatros, parques) más cercanos a un punto,
    con distancia en línea recta y dirección. `tipo` filtra (Biblioteca, Museo, Teatro, Parque...): sin él,
    casi todo lo cercano son espacios descentralizados. Solo ubicación: no hay agenda ni horarios. Para pasar
    de una dirección a un punto, usar geocodificar_direccion."""
    return h.cercania(lat, lon, capa, tipo, cantidad)


@herramienta("Población y viviendas de una localidad (INE)", EN_RED)
def localidad(nombre: str = "", departamento: str = "", cantidad: int = 20) -> h.Localidades:
    """Población oficial del Censo 2023 (INE) y viviendas de una localidad uruguaya, y la población
    oficial de su departamento. Por nombre (sin importar tildes); si existe en más de un departamento,
    devuelve todas y `departamento` desambigua. Solo con `departamento`, lista sus localidades de mayor
    a menor población (hasta `cantidad`). Sin argumentos, el país: `poblacion_oficial_total`, los 19
    departamentos y las localidades más pobladas."""
    return h.localidad(nombre, departamento, cantidad)


@herramienta("Resultados electorales (Corte Electoral)", EN_RED)
def resultados_electorales(
    eleccion: Literal["nacionales-2024", "balotaje-2024", "departamentales-2025"],
    departamento: str = "",
    por_departamento: bool = False,
) -> h.ResultadoElectoral:
    """Resultados de una elección uruguaya, del país o de un departamento: habilitados, emitidos,
    participación, votos por partido (nacionales y departamentales) y por opción (candidatos del balotaje,
    plebiscitos). Sale de los datos por mesa de la Corte Electoral e incluye los votos observados, que se
    escrutan en mesas especiales sin localidad. Los porcentajes son sobre los votos emitidos.
    Con `por_departamento` (solo sin `departamento`), los 19 totales en la misma llamada: es la tabla del
    país por departamento, y la suma de los 19 cierra con el total del país."""
    return h.resultados_electorales(eleccion, departamento, por_departamento)


@herramienta("Llamados de compras del Estado que todavía reciben ofertas (ARCE)", EN_RED)
def llamados_abiertos(
    texto: str = "",
    inciso: int = 0,
    cierra_antes: str = "",
    cantidad: int = 20,
    organismo: str = "",
    desde: int = 0,
) -> h.LlamadosAbiertos:
    """Licitaciones y compras directas con plazo sin vencer, la que cierra primero adelante. `organismo` es el
    comprador entero («Intendencia de Paysandú», sin tildes da igual); `texto` busca en título y objeto, y
    «Artigas» trae también la Avenida Artigas de otro departamento. `inciso` es el número del organismo (0,
    todos); `cierra_antes` es AAAA-MM-DD. Más de `cantidad`: seguir con `desde` = `siguiente`. Para lo ya
    adjudicado, `compras_estado`."""
    return h.llamados_abiertos(texto, inciso, cierra_antes, cantidad, organismo, desde)


@herramienta("Compras adjudicadas recientes de un organismo (ARCE)", EN_RED)
def adjudicaciones_recientes(
    organismo: str = "",
    inciso: int = 0,
    publicado_desde: str = "",
    publicado_hasta: str = "",
    cantidad: int = 20,
    desde: int = 0,
) -> h.AdjudicacionesRecientes:
    """Compras adjudicadas que ARCE publicó entre dos fechas (AAAA-MM-DD; por defecto, los últimos 30 días),
    de un `organismo` («Intendencia de Maldonado») o `inciso`. Es el año en curso, que `compras_estado` no tiene.
    Trae el `id` de cada una: el monto y el proveedor salen de `adjudicacion`. ARCE corta en 1000 y lo avisa
    `truncada`. Más de `cantidad`: `desde` = `siguiente`."""
    return h.adjudicaciones_recientes(organismo, inciso, publicado_desde, publicado_hasta, cantidad, desde)


@herramienta("Detalle de una compra del Estado por su id (ARCE)", EN_RED)
def adjudicacion(id: str) -> h.DetalleAdjudicacion:
    """Una compra de ARCE por su id (1371708 o i492735, el de la URL de la publicación): estado de la
    resolución, monto total, proveedores participantes e ítems con adjudicatario, cantidad, unidad y precio.
    Avisa cuando un importe puede ser una tarifa (1 HORA, 1 MES) y no el total."""
    return h.adjudicacion(id)


@herramienta("Proyectos del Fondo de Desarrollo del Interior (OPP)", EN_RED)
def proyectos_fdi(departamento: str, anio: int = 0, estado: str = "", buscar: str = "") -> h.ProyectosFdi:
    """Cartera de proyectos del FDI de un departamento en un año (0, el actual; desde 2015): código, nombre,
    categoría, estado, financiamiento, certificado, saldo y el último mes con avance de obra pagado. Filtros:
    `estado` (EJECUCIÓN, SUSPENDIDO, CIERRE, APROBADO) y `buscar` en el nombre. Montevideo no recibe FDI."""
    return h.proyectos_fdi(departamento, anio, estado, buscar)


@herramienta("Debida diligencia por cédula o RUT: PEP, proveedor del Estado y sanciones", EN_RED)
def debida_diligencia(documento: str, razon_social: str = "") -> h.DebidaDiligencia:
    """De una cédula o un RUT (con o sin puntos): si figura en la lista PEP de SENACLAFT (solo cédula), en el
    registro de proveedores del Estado y, si es RUT, en las sanciones de Defensa del Consumidor. Son datos
    personales: consultá solo a las partes de la operación. `figura: null` es «no se sabe» (mirá `motivo`), no «no».
    Casi todas las sanciones traen el RUT ilegible: con `razon_social` (solo con RUT) se listan aparte las que
    coinciden por nombre, que no prueban que sean de ese RUT."""
    return h.debida_diligencia(documento, razon_social)


@herramienta("Compras del Estado (ARCE)", EN_RED)
def compras_estado(
    anio: int, organismo: str = "", buscar: str = "", cantidad: int = 10, modalidad: str = "", rubro: str = ""
) -> h.ComprasEstado:
    """Cuánto adjudicó el Estado uruguayo en un año, en pesos, con los organismos que más compraron y
    los mayores ítems. Filtros: `organismo` («Intendencia de Salto»), `buscar` en los ítems («ambulancia»;
    trae precios unitarios por unidad), `modalidad` («Compra Directa») y `rubro`, el código del catálogo de
    la ARCE (7570 son neumáticos; va por prefijo). 2 de cada 3 adjudicaciones no traen modalidad
    (sin_modalidad) y 1 de cada 7 ítems no trae catálogo, así que `rubro` lo deja afuera y lo dice.
    Monedas a pesos con la cotización del día. Avisa si un ítem domina el total, porque hay registros
    imposibles, y devuelve `total_depurado`, el total sin los registros imposibles (un ítem en pesos que
    vale más de diez veces el resto del año de su comprador) ni las copias que la ARCE publicó con otro
    ocid (`posibles_duplicados`, cada una con el ocid del que es copia). Pesar el 20 % solo avisa.
    `senales` dice qué parte del importe se llevan los 1, 5 y 10 mayores proveedores (sin nombres ni
    documentos) y cuántos procesos no traen modalidad, organismo por organismo (el ranking) y en total;
    `avisos` trae cada aviso con su código y su `ocid`.
    La primera consulta de un año baja ~30 MB y tarda."""
    return h.compras_estado(anio, organismo, buscar, cantidad, modalidad=modalidad, rubro=rubro)


@herramienta("Compras de un proveedor (ARCE)", EN_RED)
def compras_proveedor(
    anio: int, documento: str = "", organismo: str = "", cantidad: int = 10, ocid: str = ""
) -> h.ComprasDeProveedor:
    """Cuánto se le adjudicó a un proveedor en un año, por organismo. Se entra por `documento` (RUT o cédula,
    que ponés vos) o por `ocid` (una adjudicación del archivo): las dos dan los mismos agregados y ninguna
    devuelve el nombre. Con `ocid` sirve para ver si el mismo proveedor aparece en otros organismos. Con
    `organismo`, agrega qué parte del importe de ese organismo es suya (convierte el organismo entero).
    Rechaza con motivo un documento que no figure: no es «no vendió». Si es una persona física, lo que le
    vendió al Estado es un dato personal."""
    return h.compras_proveedor(anio, documento, organismo, cantidad, ocid=ocid)


@herramienta("Asistencia de legisladores (Parlamento)", EN_RED)
def asistencia_parlamentaria(
    camara: Literal["senado", "diputados"],
    legislatura: int = 50,
    nombre: str = "",
    minimo_citaciones: int = 10,
    cantidad: int = 10,
) -> h.AsistenciaParlamentaria:
    """Asistencia a sesiones del Senado o de Diputados en una legislatura (46 a 50, la actual): menor y mayor
    asistencia entre quienes tuvieron al menos `minimo_citaciones` (para no comparar suplentes con dos citaciones),
    y las filas que contienen `nombre`. Avisa de nombres repetidos, que pueden ser homónimos."""
    return h.asistencia_parlamentaria(camara, legislatura, nombre, minimo_citaciones, cantidad)


@herramienta("Pedidos de informes de Diputados y si se contestaron", EN_RED)
def pedidos_de_informes(
    organismo: str = "", presentados_hasta: str = "", tema: str = "", cantidad: int = 20
) -> h.PedidosDeInformes:
    """Pedidos de informes de la Cámara de Diputados a ministerios y organismos (artículo 118 de la
    Constitución), legislatura actual: cuántos se contestaron por organismo y por semestre, sobre los que ya
    cumplieron el plazo legal de 45 días, y cuántos pidió cada partido. `organismo` y `tema` filtran por texto
    (sin tildes) y devuelven los pedidos con el enlace al oficio y a la respuesta. `presentados_hasta`
    (AAAA-MM-DD) compara una misma cohorte: las respuestas llegan tarde, así que los pedidos nuevos siempre
    parecen menos contestados. Leer `nota` antes de comparar."""
    return h.pedidos_de_informes(organismo, presentados_hasta, tema, cantidad)


@herramienta("Leyes promulgadas (Parlamento)", EN_RED)
def leyes(
    buscar: str = "", desde: str = "", hasta: str = "", numero: Optional[int] = None, cantidad: int = 20
) -> h.Leyes:
    """Leyes promulgadas desde 1985: por texto del título (sin importar tildes), por rango de fechas AAAA-MM-DD o
    por número. Devuelve el enlace al texto actualizado en IMPO."""
    return h.leyes(buscar, desde, hasta, numero, cantidad)


@herramienta("Texto oficial de una norma de IMPO por número", EN_RED)
def norma_impo(anio: int, numero: str, tipo: str = "leyes") -> h.NormaImpo:
    """El articulado oficial de una norma del Banco de Datos de IMPO, por tipo (`leyes` por defecto; también
    `constitucion`, `decretos`, `resoluciones`...), año y número: nombre, leyenda, fechas de promulgación y
    publicación, firmantes, la ficha del Diario Oficial y cada artículo con su texto. El Código General del
    Proceso se pide con tipo `codigo-general-proceso`, número `15982`, año `1988`. Es la fuente oficial del
    texto; `leyes` sigue siendo la búsqueda por título, fecha o número y enlaza acá. No resuelve vigencia ni
    reformas: la concordancia puede actualizarse y `leyenda` lo dice."""
    return h.norma_impo(anio, numero, tipo)


@herramienta("Agenda de las comisiones del Parlamento", EN_RED)
def agenda_comisiones(camara: str = "", texto: str = "", desde: str = "", hasta: str = "") -> h.AgendaComisiones:
    """Citaciones de comisiones de senado, diputados o ambas, con las anuladas marcadas; por defecto, de hoy a
    catorce días (hasta 92). `texto` busca en el nombre de la comisión; fechas AAAA-MM-DD."""
    return h.agenda_comisiones(camara, texto, desde, hasta)


@herramienta("Una comisión del Parlamento: cómo participar, qué estudia y qué trató", EN_RED)
def comision_parlamentaria(comision: str, camara: str, texto: str = "", actas: int = 3) -> h.ComisionParlamentaria:
    """De una comisión vigente (código o nombre; `camara` senado o diputados): correo para pedir audiencia, días de
    reunión, próximas citaciones con orden del día, asuntos a estudio y las últimas `actas`. `texto` filtra asuntos
    y actas. A quién recibió está en texto libre: que no aparezca no prueba que no lo haya recibido."""
    return h.comision_parlamentaria(comision, camara, texto, actas)


@herramienta("Proyectos entrados al Parlamento", EN_RED)
def proyectos_parlamento(
    buscar: str = "", legislatura: Optional[int] = None, tipo: str = "", cantidad: int = 20
) -> h.ProyectosParlamento:
    """Proyectos entrados al Parlamento desde 1985 (legislaturas 42 a 50), por texto del título, legislatura o
    tipo («ley», «resolución», «minuta», «declaración»). Un proyecto que aparece en dos legislaturas cuenta una
    vez. La primera búsqueda sin legislatura baja nueve archivos."""
    return h.proyectos_parlamento(buscar, legislatura, tipo, cantidad)


@herramienta("Validar RUT o cédula uruguaya", LOCAL)
def validar_documento(
    tipo: Literal["rut", "ci"], numero: str = "", numeros: Optional[list[str]] = None
) -> h.Validacion:
    """Valida el DV de RUT o CI. Admite puntos, guiones y comas internos; rechaza signo negativo inicial.
    `normalizado`: texto o `null` si no hay dígitos. No consulta DGI. Para muchos, `numeros` (hasta 1000)
    en vez de `numero`: una fila por número en `lista`."""
    if numeros is None:
        return h.validar_documento(numero, tipo)
    return h.validar_documento(numero, tipo, numeros=numeros)


@herramienta("Semana ISO de una fecha", LOCAL)
def semana(fecha: str) -> h.SemanaTyped:
    """Semana ISO 8601 (W1, W2...) de una fecha AAAA-MM-DD, con su lunes y su domingo."""
    return h.semana(fecha)


@herramienta("Qué puedo consultar según mi trabajo", LOCAL, adaptar_piloto=perfiles.sin_documentos)
def que_puedo_consultar(perfil: Literal["escribano", "contador", "periodista", "investigador"]) -> QuePuedoConsultar:
    """Para empezar: las herramientas que le sirven a un perfil y 3 preguntas modelo para copiar.
    `en_remoto` dice si se usa en la URL pública o solo con la instalación local."""
    return perfiles.consultar(perfil, _HERRAMIENTAS_PILOTO)


@herramienta("Feriados de Uruguay y días hábiles", LOCAL)
def feriados(anio: Optional[int] = None, desde: str = "", hasta: str = "", fecha: str = "") -> h.Feriados:
    """Feriados nacionales de Uruguay, sin red: con `anio`, los del año y su tipo (pago o laborable)
    con el día al que se trasladan; con `desde` y `hasta`, los días hábiles del rango con las dos
    definiciones de hábil; `fecha` es atajo para un solo día. También acepta fechas relativas
    (`hoy`, `ayer`) y `ultimo_habil`. Una de las formas, no ninguna."""
    return h.feriados(anio, desde, hasta, fecha)


@herramienta("Bandas y costo de energía de UTE desde el CSV del portal", LOCAL)
def costo_ute(consumo_csv: str, punta_inicio: Literal[17, 18, 19] = 18) -> h.CostoUte:
    """Bandas horarias (punta, llano, valle) y costo de energía de tu consumo de UTE, sin red.
    `consumo_csv` es el CSV que exporta el portal de UTE (Curva de Consumo, período de 1 hora), pegado
    tal cual. Devuelve los kWh por banda y el costo de energía con las tres tarifas residenciales
    (TRS, TRD y TRT: pliego 2026 sin IVA, IVA 22 %, cargo fijo y potencia informados aparte), los 15
    feriados 2026 sin punta y los huecos del archivo. `punta_inicio`: 17, 18 (por omisión, el de UTE)
    o 19. Solo hay edición 2026."""
    return h.costo_ute(consumo_csv, punta_inicio)


@herramienta("Geocodificar una dirección de Uruguay (IDE.uy)", EN_RED)
def geocodificar_direccion(direccion: str, localidad: str = "", departamento: str = "") -> h.Geocodificacion:
    """Coordenadas (lat, lon) de una dirección o esquina de Uruguay con la API oficial de IDE.uy, con la
    calidad del resultado: puerta exacta, puerta aproximada, esquina o centro de calle. Si la API devuelve
    otra calle, el centro de la localidad o una esquina que aparece en varias localidades, no se da
    coordenada. Pasar localidad y departamento mejora mucho el resultado. Esquinas: '18 de Julio y Ejido' o
    'Artigas esq. Solari'."""
    return h.geocodificar_direccion(direccion, localidad, departamento)


@herramienta("Buscar indicadores sociales del MIDES", EN_RED)
def buscar_indicador_social(texto: str, cantidad: int = 20) -> h.IndicadoresEncontrados:
    """Busca entre los ~1.260 indicadores sociales del Observatorio Social del MIDES (pobreza, empleo,
    desempleo, educación, vivienda, salud, ingresos, cuidados, juventud, personas mayores, censos...) por
    palabras, sin tildes. Devuelve los nombres para pasar a indicador_social. Para un departamento,
    incluir la palabra 'departamento' (por ejemplo 'pobreza departamento')."""
    return h.buscar_indicador_social(texto, cantidad)


@herramienta("Un indicador social del MIDES, con su ficha", EN_RED)
def indicador_social(indicador: str, filtro: str = "") -> h.IndicadorSocial:
    """Lee un indicador del Observatorio Social del MIDES (el nombre sale de buscar_indicador_social):
    título, unidad, forma de cálculo, fuente del dato (casi siempre la Encuesta Continua de Hogares del
    INE) y la tabla por dimensión y período, con datos hasta 2023-2024. `filtro` deja solo las filas con
    esos valores de dimensión, separados por coma (por ejemplo 'Salto' o 'Mujeres,Pobre'). Leer los
    `avisos`: filas de total mezcladas, mapas que muestran un solo año (`parcial`), y una ficha que no
    coincide con la tabla."""
    return h.indicador_social(indicador, filtro)


@herramienta("Buscar datasets del catalogo de Uruguay", EN_RED)
def buscar_datasets_catalogo(consulta: str, limite: int = 10, pagina: int = 1) -> h.BusquedaCatalogo:
    """Encuentra fuentes por tema en el catalogo nacional CKAN. Devuelve fichas y licencias, no cifras.
    Los archivos de una ficha los lista recursos_catalogo; las cifras, la herramienta del tema. Para buscar
    archivos sueltos en todo el catálogo, `buscar_recursos`."""
    return h.buscar_datasets_catalogo(consulta, limite, pagina)


@herramienta("Buscar archivos (recursos) del catálogo de Uruguay", EN_RED)
def buscar_recursos(consulta: str, formato: str = "", limite: int = 10, pagina: int = 1) -> h.BuscarRecursos:
    """Busca a nivel de archivo en el catálogo nacional CKAN: nombre del recurso, dataset, formato, año, URL.
    `formato` filtra por extensión (csv, xlsx, pdf...). Para ver el esquema y unas filas sin bajar el archivo,
    usar `vista_previa(dataset)`. Para los archivos vigentes de un dataset ya conocido, `recursos_catalogo`."""
    return h.buscar_recursos(consulta, formato, limite, pagina)


@herramienta("Vista previa de un dataset del catálogo (sin bajar el archivo)", EN_RED)
def vista_previa(dataset: str, filas: int = 5, formato: str = "") -> h.VistaPrevia:
    """Esquema (nombres de columnas) y primeras `filas` de un dataset del catálogo que CKAN cargó en su
    datastore, sin descargar el XLSX/CSV. Si el dataset no tiene ningún recurso en el datastore, lo rechaza y
    dice qué hacer: `recursos_catalogo` lista los archivos; `filas_catalogo` consulta un recurso ya cargado."""
    return h.vista_previa(dataset, filas, formato)


@herramienta("Recursos de un dataset del catálogo de Uruguay", EN_RED)
def recursos_catalogo(dataset: str, formato: str = "") -> h.RecursosCatalogo:
    """Los archivos vigentes (nombre, URL, formato, fecha) de un dataset de catalogodatos.gub.uy, por su
    identificador (por ejemplo `inia-precipitacion-temps-extremas-sg`). Con `formato` (csv, xlsx, xml...)
    deja solo esos: la misma serie suele estar publicada en varios. Para ver el esquema y las primeras filas,
    `vista_previa`."""
    return h.recursos_catalogo(dataset, formato)


@herramienta("Filas de una tabla del catálogo ya cargada en su datastore", EN_RED)
def filas_catalogo(
    recurso: str, limite: int = 100, desde: int = 0, filtros: Optional[dict[str, str]] = None
) -> h.FilasCatalogo:
    """Consulta las filas de un recurso del catálogo que CKAN cargó en su datastore (el id sale de
    recursos_catalogo). Es la copia que el catálogo cargó de un archivo, no el archivo original: puede no
    estar al día. Los valores vuelven como texto, `total` cuenta la fila de encabezado y `filtros` compara
    texto exacto. No todos los recursos están en el datastore: si el recurso no está, el catálogo lo rechaza."""
    return h.filas_catalogo(recurso, limite, desde, filtros)


@herramienta("Que copia de cada fuente se esta usando", LOCAL)
def diagnostico(archivos: bool = False, consultar_version: bool = False) -> h.Diagnostico:
    """Que copia de cada fuente esta cacheada en esta maquina, agrupada por fuente: de cuando es, cuanto
    pesa y hasta que fecha llega el dato cuando el nombre del archivo lo dice (el mes del BCU). En el resto
    `ultimo_dato` va en null con el motivo: la fecha de la copia no es la del dato. Trae la `version` del
    servidor. Sirve para saber si un numero viejo viene de una copia vieja. No sale a la red.
    Con `archivos=true`, la lista de cada archivo; `fuentes` ya dice cuantos tiene cada una.
    Con `consultar_version=true`, le pregunta a PyPI la ultima version publicada (esa consulta sale a la
    red) y deja `version_publicada` y `actualizada`: es la unica forma de saber si esta viejo."""
    return h.diagnostico(remoto=EN_REMOTO, archivos=archivos, consultar_version=consultar_version)


@herramienta("Serie de una cotización o índice (BCU/INE)", EN_RED)
def serie(
    indicador: Literal["USD", "USD_cable", "UI", "UR", "ARS", "BRL", "IPC", "IPC_AR", "IPCA_BR"] = "USD",
    desde: str = "",
    hasta: str = "",
    agregacion: Literal["mensual", "diaria"] = "mensual",
) -> h.Serie:
    """Serie mensual o diaria de una cotización del BCU (USD, USD_cable, UI, UR, ARS, BRL) o de un índice
    de precios (IPC del INE, IPC_AR del INDEC, IPCA_BR del IBGE). `desde`/`hasta` en AAAA-MM (o
    AAAA-MM-DD con agregacion='diaria', solo BCU); sin fechas, últimos 24 meses; con un solo extremo se
    completa con el inicio o el fin de la serie. Devuelve el índice o la cotización, no la variación:
    `pesos_constantes`, `variacion_real`, `cotizacion_mensual` y `ajuste_alquiler` son los atajos."""
    return h.serie(indicador, desde, hasta, agregacion)


TipoCatalogo = Literal["estaciones_ctm", "localidades_ose", "escalas_ina", "categorias_hacienda", "datasets"]


@herramienta("Catálogo de valores canónicos", LOCAL)
def catalogo(tipo: TipoCatalogo = "estaciones_ctm") -> h.Catalogo:
    """Valores canónicos para pasar a otras herramientas: estaciones_ctm (nivel_rio), localidades_ose
    (calidad_agua), escalas_ina (nivel_rio_ina), categorias_hacienda (precio_hacienda) o datasets (las
    fuentes que declara este servidor). Lee la copia local; localidades_ose y estaciones_ctm pueden
    bajar datos la primera vez."""
    return h.catalogo_uy(tipo)


@herramienta("Estado de las fuentes y su frescura", LOCAL)
def estado_fuentes() -> h.EstadoFuentes:
    """Estado de cada fuente sin salir a la red: última descarga, último intento fallido, días de
    atraso de la copia, si hay copia en disco, tamaño, umbral de frescura y si está desactualizada.
    Sirve para saber por qué una respuesta trae `copia_vencida` o para distinguir una fuente caída
    de una que todavía no se pidió en esta máquina. No consulta las fuentes: el último intento
    fallido sale de los errores anotados en la caché."""
    return h.estado_fuentes()


def _registrar_guias(destino: MCPServer) -> None:
    """El flujo que pide documentos y la guía para validarlos quedan en stdio."""
    for nombre, (funcion, titulo) in guias.PROMPTS.items():
        if destino is servidor_piloto and nombre == "escribania":
            continue
        destino.prompt(name=nombre, title=titulo, description=(funcion.__doc__ or "").strip())(funcion)
    for uri, (funcion, titulo, descripcion) in guias.RECURSOS.items():
        if destino is servidor_piloto and uri == "uru://trampas":
            funcion = guias.trampas_piloto
        destino.resource(
            uri,
            name=uri.removeprefix("uru://").replace("/", "-"),
            title=titulo,
            description=descripcion,
            mime_type="text/markdown",
        )(funcion)
    for uri, (funcion, titulo, descripcion) in guias.PLANTILLAS.items():
        destino.resource(
            uri,
            name=uri.removeprefix("uru://").replace("/", "-").replace("{", "").replace("}", ""),
            title=titulo,
            description=descripcion,
            mime_type="text/markdown",
        )(funcion)


_registrar_guias(servidor)
_registrar_guias(servidor_piloto)

INSTRUCCIONES_NUCLEO = INSTRUCCIONES + (
    "\n\nSuperficie `nucleo`: acá se publican solo las herramientas más usadas, y `que_puedo_consultar` dice "
    "qué preguntar según el trabajo. Para cualquier otra, "
    "`buscar_herramientas` dice cuál es y qué argumentos lleva, y `usar_herramienta` la ejecuta con la misma "
    "validación, la misma procedencia y los mismos avisos que si estuviera publicada. `diagnostico` es una "
    'de ellas: `usar_herramienta("diagnostico", {"consultar_version": true})` dice de cuándo es cada copia y '
    "si hay una versión nueva."
)

_MAX_BUSQUEDA = 10


def _modulo_de(nombre: str) -> str:
    """El módulo de una herramienta; las que no están en el catálogo (`--caru`) son de `otros`."""
    return sup.CATALOGO.get(nombre, ("otros", ""))[0]


def _primer_parrafo(texto: str, tope: int = 420) -> str:
    parrafo = " ".join((texto or "").strip().split("\n\n")[0].split())
    return parrafo if len(parrafo) <= tope else parrafo[: tope - 1].rstrip() + "…"


def _ficha(nombre: str) -> str:
    """El texto sobre el que se busca una herramienta: nombre y título (dos veces), palabras clave y lo que hace."""
    herr = servidor._tool_manager.get_tool(nombre)
    titulo = (herr.title if herr else "") or ""
    descripcion = _primer_parrafo(herr.description if herr else "")
    palabras = sup.CATALOGO.get(nombre, ("", ""))[1]
    return f"{nombre} {nombre} {titulo} {titulo} {palabras} {descripcion}"


def _registrar_meta(destino: MCPServer, habilitadas: frozenset[str], visibles: frozenset[str]) -> None:
    """`buscar_herramientas` y `usar_herramienta`: el resto del catálogo sin sumarlo a `tools/list`.

    `usar_herramienta` no reimplementa nada: llama a la herramienta registrada en `servidor`, así que la
    validación de argumentos (los desconocidos se rechazan), la procedencia, el aviso de copia vencida y el
    texto compacto son los mismos que si se la llamara directo.
    """
    fichas = {nombre: _ficha(nombre) for nombre in sorted(habilitadas)}
    modulos = sorted({_modulo_de(n) for n in habilitadas})

    def buscar_herramientas(consulta: str = "", modulo: str = "", cantidad: int = 5) -> dict[str, Any]:
        """Encuentra la herramienta que responde una pregunta, con su descripción y sus argumentos, para llamarla
        con `usar_herramienta`. `consulta` en castellano (por ejemplo «cuánto sale la nafta» o «feriados de
        carnaval»); `modulo` acota a uno. Sin consulta, lista todas por módulo. Sin red."""
        if modulo and modulo not in modulos:
            raise ToolError(f"modulo {modulo!r}: los de esta instancia son {', '.join(modulos)}")
        if not 1 <= cantidad <= _MAX_BUSQUEDA:
            raise ToolError(f"cantidad: de 1 a {_MAX_BUSQUEDA}; llegó {cantidad}")
        alcance = [n for n in fichas if not modulo or _modulo_de(n) == modulo]
        if not consulta.strip():
            por_modulo: dict[str, list[str]] = {}
            for n in alcance:
                por_modulo.setdefault(_modulo_de(n), []).append(n)
            return {"modulos": por_modulo, "total": len(alcance)}
        encontradas = []
        for nombre, puntaje in sup.buscar(consulta, fichas, limite=cantidad, permitidas=alcance):
            herr = servidor._tool_manager.get_tool(nombre)
            encontradas.append(
                {
                    "nombre": nombre,
                    "modulo": _modulo_de(nombre),
                    "titulo": (herr.title if herr else "") or "",
                    "publicada": nombre in visibles,
                    "descripcion": _primer_parrafo(herr.description if herr else ""),
                    "argumentos": _sin_titulos(herr.parameters) if herr else {},
                    "puntaje": puntaje,
                }
            )
        return {
            "consulta": consulta,
            "encontradas": encontradas,
            "nota": "Las no publicadas se llaman con `usar_herramienta(nombre, argumentos)`.",
        }

    async def usar_herramienta(nombre: str, argumentos: Optional[dict[str, Any]] = None, *, ctx: Context) -> Any:
        """Ejecuta una herramienta del catálogo por su nombre y devuelve lo mismo que devolvería publicada: sus
        campos, `fuente`, `bajado`, `procedencia` y avisos. Los argumentos se validan: uno que la herramienta no
        declara es un error. Buscar el nombre y los argumentos con `buscar_herramientas`."""
        if nombre not in habilitadas:
            parecidas = [n for n, _ in sup.buscar(nombre, fichas, limite=3)]
            raise ToolError(
                f"herramienta {nombre!r}: no existe en esta instancia. Parecidas: {parecidas or 'ninguna'}. "
                "Buscarla con buscar_herramientas."
            )
        return await servidor.call_tool(nombre, argumentos or {}, ctx)

    destino.tool(name="buscar_herramientas", title="Buscar una herramienta por lo que se necesita", annotations=LOCAL)(
        buscar_herramientas
    )
    _publicar_esquemas(destino, "buscar_herramientas")
    # Sin esquema de salida: devuelve tal cual el resultado de la herramienta llamada, que ya trae el suyo.
    destino.tool(
        name="usar_herramienta",
        title="Ejecutar una herramienta del catálogo",
        annotations=EN_RED,
        structured_output=False,
    )(usar_herramienta)
    _publicar_esquemas(destino, "usar_herramienta")


def construir_servidor(superficie: str = "completa", modulos: Optional[frozenset[str]] = None) -> MCPServer:
    """Un servidor con la superficie pedida; las herramientas son las mismas que las de `servidor`.

    `completa` publica cada herramienta habilitada. `nucleo` publica las más usadas (`sup.NUCLEO`) y suma
    `buscar_herramientas` y `usar_herramienta` para llegar al resto. `modulos` deja solo esos módulos en las dos.
    """
    if superficie not in sup.SUPERFICIES:
        raise ValueError(f"superficie {superficie!r}: las que hay son {', '.join(sup.SUPERFICIES)}")
    habilitadas = frozenset(n for n in _ENTRADAS if modulos is None or _modulo_de(n) in modulos)
    if superficie == "completa":
        visibles = habilitadas
    else:
        visibles = frozenset(n for n in sup.NUCLEO if n in habilitadas)
    nuevo = MCPServer(
        name="mcp-uruguay",
        version=__version__,
        instructions=INSTRUCCIONES if superficie == "completa" else INSTRUCCIONES_NUCLEO,
    )
    for nombre in _ENTRADAS:
        if nombre in visibles:
            envuelta, opciones = _ENTRADAS[nombre]
            nuevo.tool(**opciones)(envuelta)
            _publicar_esquemas(nuevo, nombre)
    if superficie == "nucleo":
        _registrar_meta(nuevo, habilitadas, visibles)
    _registrar_guias(nuevo)
    return nuevo


def main() -> None:
    """Sin argumentos corre el servidor por stdio. `--precalentar` baja la caché y termina.
    `--remoto` corre streamable-http (M8): ver docs/2026-11-18-plan-http.md antes de usarlo en
    producción."""
    import sys

    # Validar TLS con el almacén de certificados del sistema, no con el que trae Python. En Windows
    # el almacén baja las raíces a demanda y Python solo ve las que ya están: la primera llamada a
    # datos.ose.com.uy (raíz Certum) falló con CERTIFICATE_VERIFY_FAILED en una máquina con red, y
    # pasó después de abrir el sitio una vez con curl (16/11/2026, comentario en el PR #1). Es lo
    # que hace pip. Solo en el proceso del servidor: importar el paquete no cambia nada global.
    # También `--precalentar`, que sale a la red igual.
    import truststore

    truststore.inject_into_ssl()
    if "--snapshot-instalar" in sys.argv[1:]:
        from mcp_uruguay import snapshot

        argumentos = sys.argv[1:]
        indice = argumentos.index("--snapshot-instalar")
        if indice + 1 >= len(argumentos):
            raise SystemExit("--snapshot-instalar necesita la ruta del archivo .tar.gz")
        resultado = snapshot.instalar(argumentos[indice + 1])
        print(
            json.dumps(
                {k: resultado[k] for k in ("archivo", "sha256", "instalados", "saltados", "destino", "verificado")},
                ensure_ascii=False,
            ),
            file=sys.stderr,
        )
        del sys.argv[1 + indice : 1 + indice + 2]
    if os.environ.get("MCP_URUGUAY_SNAPSHOT_URL"):
        from mcp_uruguay import snapshot

        try:
            resultado = snapshot.instalar_desde_url(
                os.environ["MCP_URUGUAY_SNAPSHOT_URL"],
                sha_esperado=os.environ.get("MCP_URUGUAY_SNAPSHOT_SHA256") or None,
            )
        except Exception as e:
            raise SystemExit(f"No se pudo instalar el snapshot de MCP_URUGUAY_SNAPSHOT_URL: {e}") from e
        print(
            json.dumps(
                {k: resultado[k] for k in ("archivo", "sha256", "instalados", "saltados", "destino", "verificado")},
                ensure_ascii=False,
            ),
            file=sys.stderr,
        )
    if "--precalentar-piloto" in sys.argv[1:] or "--precalentar" in sys.argv[1:]:
        import signal
        from contextlib import ExitStack, contextmanager

        from mcp_uruguay.precalentar import precalentar, tareas_piloto
        from mcp_uruguay.precalentar_recuperacion import PrecalentamientoOcupado, recuperar_temporales

        reservando = False
        pendiente = None

        def interrumpir(signum, _frame):
            nonlocal pendiente
            if reservando:
                if pendiente is None:
                    pendiente = signum
                return
            raise SystemExit(128 + signum)

        @contextmanager
        def reserva():
            # No interrumpir entre mkdir y el registro de su limpieza, ni durante el borrado.
            nonlocal reservando, pendiente
            reservando = True
            try:
                yield
            finally:
                reservando = False
                if pendiente is not None:
                    senal, pendiente = pendiente, None
                    interrumpir(senal, None)

        with ExitStack() as restaurar:
            for senal in (signal.SIGTERM, signal.SIGINT):
                anterior = signal.signal(senal, interrumpir)
                restaurar.callback(signal.signal, senal, anterior)
            try:
                with (
                    recuperar_temporales(cache.directorio()) as prefijo,
                    cache.limpiar_temporales_propios(reserva, prefijo=prefijo),
                ):
                    tareas = tareas_piloto() if "--precalentar-piloto" in sys.argv[1:] else None
                    raise SystemExit(precalentar(tareas))
            except PrecalentamientoOcupado as exc:
                print(exc, file=sys.stderr)
                raise SystemExit(1) from None
            except KeyboardInterrupt:
                raise SystemExit(130) from None
    if "--remoto" in sys.argv[1:]:
        global EN_REMOTO
        EN_REMOTO = True
        from mcp_uruguay.remoto import ejecutar_remoto

        ejecutar_remoto(servidor_piloto)
        return
    superficie, modulos = sup.superficie_del_entorno()
    if "--caru" in sys.argv[1:]:
        from mcp_uruguay.caru import registrar

        registrar(herramienta, EN_RED)
    if superficie == "completa" and modulos is None:
        servidor.run()  # lo de siempre: el mismo objeto que importan los tests y la documentación
    else:
        construir_servidor(superficie, modulos).run()


if __name__ == "__main__":
    main()
