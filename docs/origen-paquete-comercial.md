# Nota de origen del paquete comercial inicial

El paquete reúne datos de OSE, INIA-GRAS, INUMET y MGAP-DIEA bajo la Licencia de Datos Abiertos–Uruguay,
según los metadatos de los conjuntos exactos consultados el 14 de diciembre de 2026.
No es una licencia sobre todo lo que publican esos organismos ni una autorización para usar sus marcas.

## Qué debe recibir quien utiliza los datos

Las notas completas, con proveedor, conjuntos, enlaces de verificación, licencia y transformaciones,
se sirven en `GET /v1/origen.json` cuando `MCP_URUGUAY_HTTP_PAQUETE=comercial`. La misma información
está disponible por MCP mediante `resources/read` de `uru://origen-comercial`.
Las respuestas JSON de datos enlazan ese documento con el encabezado `Link`.

El estado observado de las respuestas se ofrece, sin consultas a fuentes, en
`GET /v1/estado-datos.json` y `uru://estado-comercial`. Distingue período devuelto de descarga declarada;
no prueba el último dato publicado ni la disponibilidad actual. Véase [alcance del estado](estado-datos-comercial.md).

Quien integre o redistribuya resultados debe conservar y presentar esta nota, además de la
`procedencia` de la respuesta, su fecha de descarga, período y advertencias. No debe sustituir la
fecha de descarga por una fecha de publicación ni presentar un modelo como medición de terreno.
Cuando un tercero haga transformaciones adicionales, debe describirlas en su propia nota de origen.

## Proveedores, conjuntos y cambios

| Función | Proveedor | Conjuntos | Transformaciones |
| --- | --- | --- | --- |
| `calidad_agua` | OSE | `calidad-de-agua` | Selección por localidad, parámetro y trimestre; normalización decimal; separación de mediciones y límites de detección |
| `clima` | INIA, Unidad GRAS, estación Salto Grande | `inia-precipitacion-temps-extremas-sg` | Selección temporal, agregaciones, anomalías respecto de la normal y tendencia cuando corresponde |
| `observaciones_inumet` | INUMET | Observaciones de temperatura del aire, precipitación puntual, humedad relativa, dirección e intensidad del viento y presión atmosférica | Día local desde UTC, selección y agregación explícita, con cobertura |
| `balance_hidrico` | INIA, Unidad GRAS | `inia-ibh-por-grilla`, `inia-anr-por-grilla`, `inia-pad-por-grilla` | Selección del centroide más cercano y del año; conserva valores mensuales y por década, sin clasificar sequía |
| `precio_tierra` | MGAP, DIEA | `mgap-serie-precio-de-la-tierra-compraventas`, `mgap-serie-precio-de-la-tierra-arrendamientos` | Selección de tipo, período y departamento cuando existe, sin inventar desgloses |

Los identificadores y enlaces exactos de cada uno de los cinco conjuntos de observaciones de INUMET,
así como del resto de los conjuntos, están en la nota JSON y en `src/mcp_uruguay/comercial.py`, su
fuente única de datos. El año o período efectivamente utilizado debe leerse en la respuesta de la consulta;
esta tabla no afirma una descarga ni una cobertura temporal de una llamada concreta.

## Licencia y obligaciones

[Licencia de Datos Abiertos–Uruguay, versión 0.1](https://www.gub.uy/agencia-gobierno-electronico-sociedad-informacion-conocimiento/sites/agencia-gobierno-electronico-sociedad-informacion-conocimiento/files/documentos/publicaciones/licencia_de_datos_abiertos_0.pdf).

La autorización comprende uso comercial y no comercial, reproducción, distribución, publicación,
adaptación, transformación, combinación e integración en productos y aplicaciones. La nota de origen
exige identificar al proveedor, la licencia, el conjunto utilizado y los cambios realizados.

`dag-uy` (OSE) y `odc-uy` (los demás conjuntos) son identificadores de los catálogos que enlazan ese
texto. La licencia del software mcp-uruguay es MIT y no sustituye las licencias de los datos.
La revisión documental no es un dictamen jurídico ni garantiza que un intermediario conserve la atribución.

## Exclusiones

No se incluyen INAC, CTM, INA, la API de DINAGUA, los avisos de INUMET ni INALE en el paquete comercial
inicial. INAC publica una condición de permiso previo por escrito; en las otras fuentes no se verificó
una autorización expresa para los recursos exactos. No se presenta la incertidumbre como prohibición.

Este documento prepara la atribución: no acredita acuerdos con Alexandria, permisos posteriores,
publicación, disponibilidad de una URL pública ni despliegue. Ver [configuración y límites](api-agua-agro.md).
