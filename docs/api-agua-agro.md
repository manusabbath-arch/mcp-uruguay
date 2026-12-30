# API JSON de agua y agro

Esta versión prepara quince consultas HTTP de solo lectura para integradores que no usan MCP.
No acredita un despliegue: la URL pública solo estará disponible después de publicar y desplegar
esta versión con autorización. La postulación a Alexandria tampoco se envía automáticamente.

## Probar localmente

Instalar el extra `remoto` y arrancar el mismo proceso que sirve MCP:

```sh
uv run --extra remoto mcp-uruguay --remoto
curl --fail http://127.0.0.1:8420/v1/openapi.json
curl --fail 'http://127.0.0.1:8420/v1/nivel_rio?estacion=Salto'
curl --fail 'http://127.0.0.1:8420/v1/estaciones_cercanas?lat=-31.39&lon=-57.96&cantidad=3'
```

El primer pedido de datos puede salir a la fuente y tardar. OpenAPI no consulta fuentes.
Para llenar la caché antes de atender consultas, `uv run mcp-uruguay --precalentar-piloto`
procesa primero los archivos de calidad de agua de OSE. Ejecutar el comando con la misma
configuración de `MCP_URUGUAY_CACHE` que el servidor; no es un calentamiento automático al arrancar.

`GET /v1/openapi.json` (OpenAPI 3.1) se genera desde los esquemas de entrada y salida MCP, con los valores
predeterminados, parámetros obligatorios y enumeraciones. Las descripciones en inglés y los ejemplos
de parámetros pertenecen solo a la capa HTTP; no modifican el catálogo MCP en español.
`servers` anuncia `https://mcp.cuantocuestauruguay.com` por defecto. Para un despliegue alternativo,
declarar su URL base absoluta en `MCP_URUGUAY_API_URL` (por ejemplo `http://127.0.0.1:8420` para
probar con un cliente OpenAPI local). Esta opción solo documenta la URL; no cambia el bind ni los Hosts
permitidos.

Los ejemplos de cada parámetro no siempre van juntos. En `estaciones_cercanas`, usar `lat` y `lon`
o `localidad` y/o `departamento`. En `rios_del_pais`, se pueden probar por separado las coordenadas,
el nombre de estación y el proveedor. En `observaciones_inumet`, combinar los ejemplos de
`variable`, `estacion`, `desde`, `hasta` y `agregacion` para pedir la serie diaria.

La respuesta de cada consulta es el objeto
JSON de `structuredContent` de MCP, sin el envoltorio JSON-RPC: conserva `fuente`, `bajado`,
`procedencia`, los nulos y las advertencias de copia vencida. No se recalculan cifras en el transporte.

## Atribución estándar en HTTP general

En modo general, toda respuesta 200 de `/v1` agrega en el nivel superior estos campos derivados; no reemplazan `fuente`,
`bajado` ni `procedencia` y el contrato MCP no cambia. Se refieren a la **fuente principal**, definida
como la primera entrada de `procedencia`; las demás fuentes y sus fechas siguen en la lista completa.

| Campo | Origen en la respuesta | Si falta o no está verificado |
| --- | --- | --- |
| `attribution` | `procedencia[0].fuente`; si no hay bloque, `fuente` | `null`; nunca se infiere otro titular |
| `licence_url` | Enlace oficial de `dag-uy` u `odc-uy` solo si `procedencia[0].licencia` coincide con una licencia verificada | `null`; no se publica una licencia para datos «No verificada» |
| `source_url` | `procedencia[0].url` | `null` si no hay URL o si el manifiesto reúne archivos de URLs distintas |
| `observed_at_ms` | `bajado` de la respuesta convertido a milisegundos Unix | `null` si falta `bajado` o no tiene zona horaria |

Ejemplo: para OSE, `attribution` es «OSE, calidad de agua, datos abiertos de OSE», `licence_url`
apunta a la Licencia de Datos Abiertos – Uruguay y `observed_at_ms` coincide con `bajado`. El campo
`source_url` puede ser `null` cuando la respuesta combina varios archivos descargados de URLs distintas.
En el paquete comercial, el cuerpo y su esquema quedan intactos; la nota de origen se entrega en
`/v1/origen.json` y se enlaza mediante el encabezado `Link`, según el contrato comercial del proyecto.

## Ejemplos de respuesta grabados

OpenAPI publica `example` en la respuesta 200 para las operaciones con una respuesta real versionada en
`src/mcp_uruguay/ejemplos_v1/<nombre>.json`. Cada ejemplo conserva `bajado`, `procedencia`, nulos, notas
y campos de atribución del modo general; no se recorta ni se corrige. En modo comercial, OpenAPI retira
esos cuatro campos del ejemplo junto con el esquema sin modificar el cuerpo de la respuesta real. Un test valida cada archivo contra el esquema HTTP y exige
que el mismo objeto aparezca en `openapi.json`. Al momento hay un ejemplo: `calidad_agua` (Salto,
turbidez, 2025-T1 a 2025-T4), grabado el 2026-12-21 UTC.

Para regrabar uno con el servidor local levantado y acceso a la fuente:

```sh
python scripts/ejemplos_v1.py calidad_agua --base http://127.0.0.1:8420
python -m pytest -q tests/test_api_json.py
```

El script arma la consulta con los `example` de OpenAPI. Si los ejemplos de una operación combinan
parámetros excluyentes, indicar cuáles quitar (`--quitar localidad`) o reemplazar
(`--parametro localidad=Salto`). Si la fuente no devuelve HTTP 200 con `bajado`, no escribe el archivo.

Las rutas son `GET /v1/<nombre>` para los quince nombres de la tabla. Los parámetros van en la query,
con los mismos nombres que MCP. Los números deben ser finitos y los enteros no aceptan decimales.
Los argumentos desconocidos o repetidos se rechazan: no se ignoran ni se elige silenciosamente uno.
Un parámetro omitido conserva el valor predeterminado de MCP; una cadena vacía sigue siendo una
cadena vacía, no `null`. Los límites de fechas, cobertura y tamaño siguen siendo los de cada lector.
La descripción completa de cada herramienta está en [herramientas](herramientas.md).

## Paquete comercial inicial (opcional)

Para preparar una instancia separada que solo ofrezca las cinco funciones con licencia verificada:

```sh
MCP_URUGUAY_HTTP_PAQUETE=comercial uv run --extra remoto mcp-uruguay --remoto
curl --fail http://127.0.0.1:8420/v1/openapi.json
curl --fail http://127.0.0.1:8420/v1/origen.json
```

`comercial` limita tanto `/mcp` como los datos de `/v1` a `calidad_agua`, `clima`,
`observaciones_inumet`, `balance_hidrico` y `precio_tierra`. El OpenAPI solo publica esas cinco
operaciones de datos. Las demás herramientas, el catálogo y las pasarelas de ejecución no están
registrados: no se puede llegar a INAC, CTM ni a otras fuentes pendientes por otro nombre.
El nombre del paquete no agrega cobro, autenticación ni exclusividad sobre los datos.

Sin la variable, o con `MCP_URUGUAY_HTTP_PAQUETE=general`, se mantiene el modo general de
27 herramientas MCP y quince operaciones JSON. Un valor distinto falla al arrancar, sin volver
silenciosamente al modo general. La variable se aplica solo al modo HTTP; no cambia stdio.
No cambia los límites de pedidos ni las protecciones de Host, caché, turnos y concurrencia.

La nota de origen completa está en `GET /v1/origen.json` y en el recurso MCP
`uru://origen-comercial`. Cada respuesta de datos JSON del paquete comercial agrega el encabezado
`Link: </v1/origen.json>; rel="describedby"`, sin modificar el cuerpo ni el esquema de salida.
El cliente debe conservar y presentar la atribución, la referencia a los conjuntos y la licencia,
y las transformaciones al redistribuir los resultados. Ver [nota de origen](origen-paquete-comercial.md).
Un endpoint accesible no garantiza que un intermediario conserve la atribución: ese punto debe
acordarse con Alexandria antes de publicar la oferta.

Esta configuración está preparada localmente: no cambia la instancia desplegada ni envía la
postulación. Las condiciones de INAC exigen permiso previo para su reutilización comercial; no se
incluye `precio_hacienda`. Las otras fuentes pendientes tampoco se ofrecen en este paquete.

## Origen, transformación y licencia

Esta tabla identifica al organismo y el conjunto, y resume las transformaciones del servidor.
La evidencia concreta de cada respuesta está en `procedencia`: URL cuando se conoce, período,
fecha de descarga, licencia declarada y motivos de campos faltantes. Una fecha de descarga no es
la fecha de publicación. Los algoritmos, conversiones y límites están en las descripciones de
OpenAPI y en los lectores de `uydatos`; no se rellenan mediciones faltantes con cero.

| Función | Organismo y conjunto | Transformación principal | Licencia registrada en el contrato |
| --- | --- | --- | --- |
| `calidad_agua` | OSE, calidad de agua potable | Selección por localidad y trimestre; separa mediciones y límites de detección | dag-uy |
| `rios_del_pais` | DINAGUA, Observatorio Hidrológico | Reúne fragmentos de estaciones; trata centinelas como sin dato; variación en 24 h | No verificada |
| `nivel_rio` | CTM Salto Grande, web service hidrometeorológico | Agregación diaria de altura y última lectura | No verificada |
| `nivel_rio_comparado` | CTM Salto Grande, serie histórica | Compara medias estacionales; excluye años insuficientes | No verificada |
| `nivel_rio_ina` | INA Argentina, sistema de alerta, escalas de Prefectura | Agregación y cobertura; conserva advertencias y atraso | No verificada |
| `estaciones_cercanas` | CTM Salto Grande, estaciones de la cuenca | Distancia y selección de las estaciones cercanas | No verificada |
| `clima` | INIA-GRAS, estación Salto Grande | Agregación de lluvia y temperatura, normal y anomalías | odc-uy |
| `observaciones_inumet` | INUMET, observaciones meteorológicas del catálogo | De UTC a día local; agregación explícita y cobertura | odc-uy |
| `avisos_inumet` | INUMET, avisos vigentes del sitio web | Normalización de texto y vigencia; no prueba ausencia de riesgo | No verificada |
| `balance_hidrico` | INIA-GRAS, grilla mensual IBH, ANR y PAD | Selección de celda de unos 30 km; no clasifica sequía | odc-uy |
| `precio_tierra` | MGAP-DIEA, Precio de la tierra | Selección de compraventas o arrendamientos y cobertura disponible | odc-uy |
| `remision_leche` | INALE, planilla de remisión y composición | Selección mensual; conserva estimaciones y fracciones | No verificada |
| `stock_ganadero` | MGAP-DIEA, Anuario Estadístico Agropecuario 2026, existencias | Suma nacional desde los departamentos; miles de cabezas | No declarada |
| `poder_compra_leche` | INALE, planilla de poder de compra | Selección mensual; números índice | No declarada |
| `precio_industria_lactea` | INALE, planilla de precios de la industria | Selección mensual; precio industrial, no al productor | No declarada |

`odc-uy` y `dag-uy` son los identificadores leídos por el proyecto en los catálogos de las fuentes,
no licencias de este código (que es MIT). El contrato vive en `src/mcp_uruguay/contrato.py`.
[Texto de la Licencia de Datos Abiertos de Uruguay](https://www.gub.uy/agencia-gobierno-electronico-sociedad-informacion-conocimiento/sites/agencia-gobierno-electronico-sociedad-informacion-conocimiento/files/documentos/publicaciones/licencia_de_datos_abiertos_0.pdf).

No se supone que una fuente pública tenga permiso comercial, ni se aplica una licencia uruguaya a
una fuente argentina o binacional. Antes de ofrecer comercialmente el paquete completo, verificar
las condiciones vigentes de cada fuente marcada «No verificada» y las obligaciones de atribución.
Esta nota de origen no sustituye ese control ni afirma que la procedencia por sí sola cubra toda
obligación legal.

## Errores y protección del servicio

| HTTP | Significado |
| --- | --- |
| 200 | JSON de la herramienta, con su procedencia |
| 400 | Query inválida o rechazo esperado del lector o la fuente; `mensaje` conserva el motivo saneado |
| 404 | Función fuera del paquete; por ejemplo `diagnostico` o `semana` |
| 405 | Método distinto de GET; `/mcp` sigue aceptando solo POST |
| 421 | Host no permitido |
| 429 | Límite por IP; respetar `Retry-After` (segundos) |
| 500 | Error interno, sin publicar detalles del servidor |

Los errores de consulta usan `{"error": "codigo", "mensaje": "motivo"}`. Un 400 no es siempre un
argumento mal escrito: el wrapper MCP conserva también los rechazos esperados de la fuente. Leer
el motivo, no reintentar en bucle ni interpretar el error como cero mediciones. Una respuesta exitosa
puede traer `copia_vencida` y su aviso, como por MCP.

La API comparte con `/mcp` el limitador por IP (30 pedidos/minuto, ráfaga 5 por defecto), el turno
por herramienta, el cupo de dos llamadas simultáneas y la caché. Consultar OpenAPI también consume
un pedido. `/health` queda exento. No se elevan los límites para Alexandria sin conocer su patrón
de llamadas y condiciones; las variables existentes permiten ajustarlos al desplegar.

Las respuestas propias de `/v1` llevan `Cache-Control: no-store`: un proxy no debe ocultar la
actualidad de `bajado` ni las advertencias. Los errores de método o middleware conservan los
encabezados del transporte existente. No se agrega autenticación ni se aceptan proxies externos
como confiables. Ver [modo remoto](remoto.md) para Host, TLS y `X-Forwarded-For`.
