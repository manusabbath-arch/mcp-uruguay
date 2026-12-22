# Borradores para revisar antes de enviar

Estado: NO ENVIADOS. Preparación local; no hay aceptación de Alexandria, permiso de INAC o CTM,
ni compromiso de disponibilidad o despliegue. Completar los campos entre corchetes, verificar el
canal oficial y aprobar el texto y destinatario antes de enviar cada mensaje.

La oferta inicial propuesta es únicamente `calidad_agua`, `clima`, `observaciones_inumet`,
`balance_hidrico` y `precio_tierra`. Las solicitudes a INAC y CTM buscan resolver ampliaciones
posteriores; no afirman que esas fuentes estén autorizadas para redistribución comercial.

## Alexandria — consulta previa a la incorporación

Destinatario: [CANAL OFICIAL DE INCORPORACIÓN DE PROVEEDORES, POR VERIFICAR]
Remitente: [NOMBRE Y CORREO QUE SE AUTORICEN]
Adjuntos o enlaces: [DOCUMENTACIÓN Y OPENAPI COMERCIALES UNA VEZ PUBLICADOS Y VERIFICADOS]
No reemplazar este campo por una URL comercial que todavía no existe.

### Draft in English

Subject: Provider enquiry — five licensed water and agriculture capabilities from Uruguay

Hello Alexandria team,

I maintain mcp-uruguay, an independent project based in Salto, Uruguay. I would like to understand
your provider requirements before submitting an initial water and agriculture offering.

The proposed scope consists of five read-only capabilities:

- Drinking-water quality by town and quarter, from OSE (`calidad_agua`).
- Weather observations and climate summaries for INIA's Salto Grande station (`clima`).
- INUMET station observations aggregated explicitly to the local day, with coverage information (`observaciones_inumet`).
- INIA-GRAS water-balance model outputs for the nearest grid cell: IBH, ANR and PAD (`balance_hidrico`).
- Farmland sale and rental statistics from MGAP-DIEA (`precio_tierra`).

We verified that the exact datasets used by these capabilities declare Uruguay's Open Data Licence,
which permits commercial reuse and redistribution subject to an origin notice. We do not claim
exclusive rights or ownership of these public datasets. Each response preserves source, download
time, provenance and data-quality caveats; missing observations are not represented as zero.
The origin notice identifies the provider, datasets, licence and transformations.

The implementation supports JSON GET endpoints and an OpenAPI 3.1 description, with an explicit
five-capability scope shared with its MCP interface. It is being prepared locally for this offering;
a commercial endpoint and an availability commitment have not been agreed or deployed.
We are not offering sources with unresolved reuse conditions in this initial scope.

Could you clarify the following before we complete an application?

1. Integration: do you accept this JSON GET/OpenAPI model, and what authentication, validation,
   response-size, caching and timeout requirements apply?
2. Commercial terms: how are provider payments, fees or revenue shares calculated and settled?
   Are there exclusivity, retention, sublicensing or termination conditions we should review?
3. Data rights and attribution: what evidence of upstream reuse rights do you require, and how
   can the provider/dataset/licence/transformation notice remain visible to downstream users?
   We can expose it through a JSON document and link it from data responses, but need to confirm
   how your platform preserves and presents it.
4. Operations: what availability, freshness, support and rate-limit expectations apply to a
   provider? Do calls originate from a small set of IPs, and how should retries be handled?

Public project repository: https://github.com/manusabbath-arch/mcp-uruguay
Commercial API documentation and OpenAPI: [INSERT VERIFIED URLS AFTER AUTHORISED PUBLICATION]

Thank you,
[NAME]
[CONTACT EMAIL]

## INAC — solicitud de autorización para una posible ampliación

Destinatario: [CANAL OFICIAL DE INAC, POR VERIFICAR]
Remitente: [NOMBRE Y CORREO QUE SE AUTORICEN]
Referencia: [términos del portal, cláusulas 2 y 4](https://www.inac.uy/innovaportal/v/14571/37/innova.bs/terminos-y-condiciones-de-uso-del-portal-del-instituto-nacional-de-carnes-inac).

### Texto propuesto

Asunto: Consulta y solicitud de autorización escrita para redistribución comercial de precios de hacienda

A quien corresponda en INAC:

Mantengo mcp-uruguay, un proyecto independiente de consulta de datos públicos. Estamos evaluando
una posible ampliación de una API de agua y agro para que agentes y aplicaciones consulten
resultados estructurados. Esa oferta podría distribuirse mediante una plataforma de terceros,
Alexandria de Firecrawl, con acceso pago según las condiciones que eventualmente se acuerden.

El recurso que deseamos consultar es la planilla mensual «Serie de precios de hacienda»,
publicada en la página de precios de INAC:
https://www.inac.uy/innovaportal/v/5541/37/innova.bs/precios

En particular, el recurso utilizado por el lector es:
https://www.inac.uy/innovaportal/file/10953/1/webinac---serie-mensual-precios-de-hacienda.xlsx

La función seleccionaría categorías y períodos y entregaría los valores mensuales y unidades
publicados por INAC en formato JSON, junto con su fuente, fecha de descarga y notas de procedencia.
Podrían realizarse selecciones o resúmenes, que se identificarían como transformaciones del proyecto;
no se presentaría el servicio como oficial ni se utilizarían marcas o logotipos sin autorización.

Leímos la condición de permiso previo expreso por escrito para la distribución y explotación
comercial de contenidos y datos del portal. Por ese motivo, solicitamos confirmar si INAC autoriza:

1. La consulta automatizada y el almacenamiento temporal de copias de esa planilla, para reducir
   solicitudes repetidas al sitio de INAC.
2. La selección y eventual agregación de los valores, con explicación de las transformaciones.
3. La redistribución de resultados mediante una API propia y una plataforma intermediaria,
   incluyendo un modelo comercial de acceso pago.

Si la autorización es posible, agradeceríamos que indiquen su alcance —recursos, períodos y usos—,
la forma de atribución requerida, cualquier restricción de frecuencia, almacenamiento o actualización,
las condiciones de vigencia o revocación y el área facultada para emitir el permiso.
Si el recurso tiene una licencia específica distinta de los términos generales del portal,
agradeceríamos la referencia al texto aplicable y la confirmación de que comprende estos usos.

Los datos de INAC no forman parte del paquete comercial inicial que estamos preparando.
Una incorporación comercial quedará pendiente de aclarar y documentar la autorización correspondiente;
esta consulta no presupone que el permiso haya sido otorgado.

Muchas gracias.
[NOMBRE]
[CORREO DE CONTACTO]

## CTM Salto Grande — condiciones de reutilización del servicio hidrometeorológico

Destinatario: [CANAL OFICIAL DE CTM SALTO GRANDE, POR VERIFICAR]
Remitente: [NOMBRE Y CORREO QUE SE AUTORICEN]
Referencia: https://www.saltogrande.org/datos_hidrologicos.php

### Texto propuesto

Asunto: Consulta sobre reutilización comercial y atribución del servicio hidrometeorológico de Salto Grande

A quien corresponda en la Comisión Técnica Mixta de Salto Grande:

Mantengo mcp-uruguay, un proyecto independiente con base en Salto, Uruguay. Estamos preparando
una API de consulta de datos de agua y agro y queremos documentar correctamente las condiciones
de una posible ampliación con información hidrometeorológica de CTM.

Nos referimos al servicio público SOAP https://www.saltogrande.org/ws.php y a la información de
estaciones, alturas del río y series históricas que entrega. Los usos previstos serían consultar
alturas y resúmenes diarios, comparar períodos equivalentes de distintos años e identificar
estaciones cercanas a un punto. Los resultados conservarían fuente, unidades, fechas y advertencias
de cobertura; se describirían las agregaciones y los cálculos de distancia o comparación realizados.
No se presentaría el producto como un servicio oficial de CTM ni como sustituto de sus avisos.

La eventual distribución sería mediante una API propia y una plataforma intermediaria,
Alexandria de Firecrawl, que podría ofrecer acceso pago. Quisiéramos saber:

1. ¿Existe una licencia o política de reutilización que abarque expresamente este servicio SOAP,
   el catálogo de estaciones y los datos históricos que proporciona?
2. ¿Se permiten la consulta automatizada, el almacenamiento temporal de copias, la agregación y
   la redistribución comercial de los resultados mediante una API de terceros?
3. ¿Qué atribución, referencias al conjunto, condiciones de actualización, límites de consultas
   o restricciones de almacenamiento deben conservarse?
4. ¿Los datos incluyen proveedores externos con condiciones diferentes? En ese caso, ¿qué parte
   puede autorizar CTM y qué permisos adicionales debemos gestionar?
5. Si se requiere una autorización particular, ¿qué área o autoridad puede emitirla y con qué alcance?

Por tratarse de un organismo binacional, no estamos asumiendo que una licencia general de Uruguay
se aplique automáticamente a estos datos. Las funciones de CTM no se incluyen en el paquete
comercial inicial; una ampliación quedará pendiente de aclarar sus condiciones.

Agradecemos una respuesta que podamos conservar como referencia de los usos permitidos y las
obligaciones aplicables.

Muchas gracias.
[NOMBRE]
[CORREO DE CONTACTO]

## Control antes de enviar

- Confirmar destinatario o formulario oficial y completar la identidad del remitente.
- Revisar el alcance técnico, los recursos mencionados y que los campos entre corchetes estén completos.
- Adjuntar o enlazar solo documentación realmente publicada y verificada; no afirmar un despliegue pendiente.
- Autorizar por separado el envío de cada texto y su destino. No aceptar condiciones de un proveedor
  ni comprometer un nivel de servicio sin revisión.
- Guardar la respuesta de cada organismo; una autorización para citar o enlazar una página no prueba
  por sí sola permiso para extracción automatizada, agregación y redistribución comercial.
