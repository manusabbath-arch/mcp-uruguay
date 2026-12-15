# Estado observado de los datos comerciales

En modo `MCP_URUGUAY_HTTP_PAQUETE=comercial`, `GET /v1/estado-datos.json` y el recurso MCP
`uru://estado-comercial` entregan la misma información. Son metadatos, no una sexta consulta de datos:
las cinco herramientas y sus cuerpos y esquemas de respuesta se conservan. OpenAPI sigue describiendo
las cinco operaciones de datos; los dos recursos de metadatos se documentan aquí y en la nota de origen.

## Qué demuestra

Por función, el documento identifica al proveedor y resume la última respuesta comercial que pasó
la validación y conversión del SDK, sea por MCP o por JSON:

- `periodo_respuesta`: mínimo y máximo de las etiquetas temporales devueltas, con precisión de día,
  mes, trimestre o año. En la tendencia climática puede ser el intervalo declarado por la respuesta.
- `descargas_declaradas`: instantes con zona horaria declarados en `bajado` y `procedencia.descargado`.
  Conserva instantes distintos de varias copias. Son declaraciones de la respuesta, no una auditoría
  independiente del reloj ni de la fecha de publicación.
- `cobertura`: colección resumida, cantidad de registros devueltos y valores nulos de las columnas
  de medición examinadas. Un registro no siempre es un día: puede ser un trimestre, mes o año;
  en INUMET se cuentan registros de cada serie/columna. No es porcentaje de cobertura de la fuente.
- `copia_vencida` y advertencias fijas sobre copia anterior, nulos y alcance limitado. Las notas,
  calidad, unidades y procedencia completas siguen en la respuesta original; el resumen no las sustituye.
- `faltantes`: motivos explícitos cuando no se puede determinar período, cobertura o descarga.

Los ceros son valores, no nulos. En OSE no se deducen muestras ausentes a partir de mínimos/promedios
nulos: pueden corresponder a resultados censurados. Un catálogo de localidades o estaciones no se
hace pasar por una serie temporal. Un intervalo entre dos extremos tampoco prueba continuidad.

## Qué no demuestra

`ultimo_dato_fuente` queda en `null`, con motivo: una respuesta seleccionada no prueba cuál es el
último dato disponible en toda la fuente. Pedir un período histórico puede reemplazar el resumen
anterior; no se presenta como retroceso de publicación. Tampoco se compara la antigüedad contra un
umbral inventado: que una planilla se descargue hoy no vuelve actuales sus datos históricos.

`sin_observaciones` significa que este proceso todavía no observó una respuesta exitosa de esa
función, no que falten datos ni que el proveedor esté caído. `respuesta_observada` tampoco garantiza
que el próximo pedido vaya a funcionar. Un error no sustituye la última evidencia válida y no se
publica su texto. Este documento no es un monitor de disponibilidad ni un SLA.

## Operación y privacidad

La lectura no descarga, no recorre ni interpreta archivos de la caché y no ejecuta las herramientas.
`/health` conserva su función de comprobar el proceso, sin consultas externas.
Solo se conserva un resumen por cada una de las cinco funciones, en memoria del proceso; al
reiniciar queda vacío. Procesos distintos pueden informar estados distintos. No se conservan
argumentos, IP, localidad consultada, coordenadas, filas, valores de medición ni mensajes libres.
El acceso HTTP comparte Host permitido, límite por IP, `no-store` y solo lectura con el resto de
`/v1`. El modo general y el servidor stdio general no incorporan este recurso.
