# Auditoría de contratos, argumentos y ejemplos del paquete comercial

Fecha: 2026-12-26. Commit auditado: `a679cc1` (`main`). Solo lectura: este documento no corrige nada.

## Alcance y método

Las cinco funciones del paquete comercial: `calidad_agua`, `clima`, `observaciones_inumet`,
`balance_hidrico` y `precio_tierra`.

- Se leyeron los esquemas de entrada y salida y las descripciones que publica el servidor.
- Se hicieron 73 llamadas reales en proceso (`mcp.Client(servidor)`), 43 exitosas y 30 rechazadas, más
  36 de comprobación. Cubren valores por defecto, límites, formatos, rangos invertidos, períodos fuera
  de cobertura, nombres con y sin tilde y argumentos sueltos.
- Se compararon con `docs/api-agua-agro.md`, `docs/aceptacion-comercial.md`,
  `docs/estado-datos-comercial.md`, `docs/herramientas.md` y `src/mcp_uruguay/contrato.py`.

Lo que no cubre:

- No se probó el transporte HTTP (`/v1`) ni el modo `MCP_URUGUAY_HTTP_PAQUETE=comercial`: los
  hallazgos son del comportamiento de las herramientas, no del envoltorio.
- Es una corrida de un día, en una máquina con otras cargas. Los tiempos son orientativos.
- No se revisaron las otras diez funciones del paquete de agua y agro.

## Hallazgos que conviene corregir antes de ofrecer el paquete

### A1. `balance_hidrico` con `anr` de 2022 falla y culpa al argumento

`{"lat": -31.38, "lon": -57.96, "variable": "anr", "anio": 2022}` devuelve:

> `PARAMETRO_INVALIDO`: inia-anr-por-grilla: 0 recursos con el archivo inia_gras_anr2022.csv (hay
> ['inia_gras_pad2022.csv']): un recurso del catálogo puede apuntar al archivo de otra variable

con la sugerencia "Corregir el argumento indicado en el mensaje. No reintentar igual". El argumento
es válido: el catálogo de la fuente tiene, para ANR 2022, el archivo de otra variable. Se repite en
tres puntos distintos del país. Quien integra no puede corregir nada y el código lo manda a revisar
su pedido.

Relacionado: `pad` de 2022 responde, pero con `celda.id` nulo en los tres puntos probados; 2021 y
2023 traen el identificador. `ibh` de 2022 está bien.

### A2. `clima` con una sola fecha da un motivo equivocado

`{"desde": "2025-01-01"}` y `{"hasta": "2025-01-31"}` devuelven "rango demasiado largo: hasta 400 días
por consulta". La descripción dice "Se pasan las dos fechas o ninguna"; el error no lo dice y sugiere
acortar un rango que no existe.

### A3. `precio_tierra` con solo `hasta` anterior a los últimos diez años

`{"hasta": 2010}` devuelve "entre 2016 y 2010 la fuente no tiene años: va de 2000 a 2025". La fuente
sí tiene 2010 (`{"desde": 2001, "hasta": 2010}` responde diez años). El mensaje muestra un `desde`
de 2016 que nadie pidió. Suposición, sin leer el código: el valor por defecto de `desde` se calcula sin
mirar `hasta` y deja un rango invertido que el mensaje atribuye a la fuente.

## Hallazgos de contrato

### C1. Cuatro o cinco campos de cada respuesta no están en el esquema de salida

Todas las respuestas traen `cita`, `desactualizado`, `edad_horas` y `vigente_hasta`; `clima` y
`calidad_agua` suman `datos_hasta`. Ninguno figura en `outputSchema`, que es de donde se genera
OpenAPI. El contenido estructurado y el texto coinciden; el esquema no prohíbe campos extra, así que
no hay rechazo, pero un integrador que lea solo OpenAPI no sabe que existen.

### C2. Ningún parámetro tiene descripción propia

En las cinco, el esquema de entrada trae tipo, valor por defecto y enumeración, sin `description`.
Formatos y límites están solo en la descripción general de la herramienta. En OpenAPI los parámetros
quedan sin explicación.

### C3. `detalle` no se explica

Las cinco aceptan `detalle` (`completo` o `minimo`). Ninguna descripción lo menciona y
`docs/herramientas.md` solo lista su tipo. Observado: `minimo` devuelve los mismos datos en una
respuesta más corta (en `clima`, de 15.581 a 4.644 caracteres para dos días) y quita campos de
`procedencia`. No se detalló todo lo que recorta.

### C4. Fuera de cobertura, cada función responde distinto

| Pedido fuera de cobertura | Respuesta |
| --- | --- |
| `precio_tierra` 1990 a 1995 | rechazo con el rango de la fuente (2000 a 2025) |
| `balance_hidrico` 1990 o 2027 | rechazo con el motivo |
| `calidad_agua` 2010 a 2012 | rechazo: "no hay análisis de ningún parámetro en ese período" |
| `clima` 1960 a 1965, por año | éxito con seis filas en `null` |
| `clima` enero de 2027, por día | éxito con `dias` vacío |
| `observaciones_inumet` 2015 o 2027 | éxito con `dias` vacío, sin decir desde cuándo hay datos |

Las tres primeras dicen el rango disponible; las otras tres obligan a deducirlo. `clima` informa
`ultimo_dato`, pero no el primero.

### C5. `calidad_agua` ignora argumentos cuando falta `localidad`

`{"parametro": "arsenico"}`, `{"desde": "2024"}` y `{"parametro": "ph"}` devuelven la lista de
localidades sin avisar. Con `localidad`, `arsenico` se rechaza. `docs/api-agua-agro.md` dice que los
argumentos desconocidos se rechazan; estos son conocidos, pero se descartan en silencio.

### C6. `balance_hidrico` responde para puntos fuera de Uruguay

La ciudad de Buenos Aires (`-34.60, -58.38`) devuelve la celda 0, a 29,94 km, sin advertencia. La
descripción dice que la celda es la más cercana y la respuesta trae `distancia_km`, pero nada indica
que el punto pedido está en otro país. Un punto a 93 km se rechazó; no se midió el umbral.

## Hallazgos menores

- **M1.** `observaciones_inumet` acepta `promedio` y `max` para precipitación. La descripción dice
  "lluvia con suma" y el rechazo de `suma` en temperatura dice "Se suma solo precipitacion", pero no
  hay rechazo simétrico.
- **M2.** `clima` acepta fechas `DD/MM/AAAA` (lo revela su propio mensaje de error); la descripción
  solo documenta `AAAA-MM-DD`.
- **M3.** Mensajes con redacción dispar para lo mismo: "días" y "dias"; "el rango está invertido"
  frente a "hasta es anterior a desde".
- **M4.** `docs/aceptacion-comercial.md` muestra una sola de las cinco entradas del manifiesto de
  casos. No hay un manifiesto de ejemplo versionado para las cinco.
- **M5.** Tiempos observados con la copia ya descargada: `calidad_agua` entre 19 y 47 segundos por
  consulta con `localidad`; `observaciones_inumet` entre 3 y 32. Las otras tres, en torno a un
  segundo o menos salvo la primera llamada. Corresponde a la línea base de rendimiento, que es otra tarea.

## Lo que se comprobó y está bien

- Las licencias de `contrato.py` coinciden con la tabla de `docs/api-agua-agro.md` y con la
  `procedencia` de las respuestas: `dag-uy` en OSE y `odc-uy` en las otras cuatro.
- El límite de 400 días de `clima` y `observaciones_inumet` es exacto e inclusivo, y está en las dos
  descripciones.
- Los nombres se resuelven sin exigir forma exacta: `salto`, `SALTO` y `Salto G3`; `Melilla`;
  `Paysandu` y `San Jose` sin tilde. La respuesta devuelve el nombre canónico.
- Un nombre inválido se rechaza listando los válidos (estaciones, departamentos, parámetros) o los
  parecidos (localidades).
- Rangos invertidos, trimestre `T5`, mes 13, coordenadas imposibles y latitud y longitud cruzadas se
  rechazan con motivo.
- `balance_hidrico` sin `anio` devuelve el último año cerrado, y el año en curso solo con sus meses
  cerrados, como dice la descripción.
- `precio_tierra` sin argumentos devuelve los últimos diez años; Montevideo se rechaza en
  arrendamientos con el motivo que anticipa la descripción.
- El contenido estructurado y el texto de cada respuesta son idénticos.

## Evidencia

Las llamadas y sus respuestas resumidas se guardaron fuera del repositorio durante la auditoría. Cada
hallazgo cita los argumentos exactos para repetirlo con `scripts/sonda.py` o en proceso.
