# Criterios de uso

Un criterio es lo que alguien tiene que saber antes de usar un número en su trabajo: qué cotización pide la
DGI, qué no prueba un dígito verificador, qué plazos no cuenta `feriados`. No es una trampa de la fuente (esas
están en `uru://trampas`), sino cómo se usa el dato.

El servidor devuelve los criterios que aplican **en la misma respuesta**, en el campo `criterios`, cada uno con
`id`, `texto`, `fuente` y `revisado`. Al citar un número, conviene citar también el criterio que lo
acompaña. Las herramientas sin criterios no traen el campo.

Los criterios viven en [`criterios.py`](../src/mcp_uruguay/criterios.py), y `tests/test_criterios.py` exige que
esta página los liste a todos.

## Cómo se suma uno

Los primeros salen de lo que el proyecto ya tenía escrito y revisado. Los que sigan se escriben con escribanos,
contadores y otras personas que usan el servidor en su trabajo. En cada sesión piloto, la pregunta es: ¿qué
tendría que saber alguien nuevo antes de usar este número? Cada criterio lleva:

- `id`: `crit-` y una descripción corta, estable.
- Las herramientas a las que aplica y, si hace falta, la condición (por ejemplo, solo para dólares).
- Un texto de 1 a 3 oraciones.
- Su fuente o autor: un documento de un organismo, o el nombre de quien lo escribió si quiere figurar.
- La fecha de revisión.

No se agrega un criterio sin fuente: uno que no se puede rastrear es una opinión del servidor.

## Lista

### `crit-cotizacion-fiscal-dgi`

- **Aplica a:** `cotizacion` (con condición)
- **Fuente:** DGI, guía «Operaciones en moneda extranjera» (26/09/2023); las otras versiones, relevadas en docs/2026-11-27-clientes-problemas-y-lo-que-ya-existe.md
- **Revisado:** 2026-11-27

La guía de la DGI «Operaciones en moneda extranjera» (26/09/2023) indica el tipo de cambio interbancario del día anterior a la operación, o el del último día hábil anterior: con esta herramienta es pedir la fecha del día anterior con hacia_atras=true. Hay guías privadas que indican la compra del BROU, y e-Factura no especifica el campo. Confirmarlo con el contador.

### `crit-tipo-de-cambio-lo-decide-el-profesional`

- **Aplica a:** `cotizacion`, `cotizacion_mensual`
- **Fuente:** mcp-uruguay, docs/escribanias.md
- **Revisado:** 2026-12-13

La herramienta devuelve la serie que publica el BCU y no decide qué cotización corresponde a un fin fiscal o a lo pactado en un contrato. Eso lo confirma el profesional.

### `crit-ui-promedio-del-mes`

- **Aplica a:** `pesos_constantes`, `variacion_real` (con condición)
- **Fuente:** mcp-uruguay, docs/escribanias.md
- **Revisado:** 2026-12-13

Con UI se usa el promedio del mes, no el valor de un día, y el mes en curso llega solo hasta hoy. No sirve para un cálculo diario sin redondeo: los índices van con seis decimales y los importes con dos.

### `crit-digito-verificador-no-es-registral`

- **Aplica a:** `validar_documento`
- **Fuente:** mcp-uruguay, docs/escribanias.md
- **Revisado:** 2026-12-13

Comprobar el dígito verificador no identifica a una persona ni a una empresa, y no acredita su inscripción ni su situación ante DGI o BPS. Completar un número corto con ceros tampoco equivale a una consulta registral.

### `crit-habiles-no-son-plazos-procesales`

- **Aplica a:** `feriados` (con condición)
- **Fuente:** mcp-uruguay, docs/escribanias.md
- **Revisado:** 2026-12-13

El rango incluye los dos extremos y se devuelven dos definiciones de día hábil: hay que decir cuál se usó. No cuenta ferias judiciales, feriados departamentales ni de convenios, y el régimen del plazo lo determina el profesional.

### `crit-leyes-vacio-no-es-ausencia`

- **Aplica a:** `leyes`
- **Fuente:** mcp-uruguay, docs/escribanias.md
- **Revisado:** 2026-12-13

Cubre leyes promulgadas desde 1985: un resultado vacío fuera de esa cobertura no prueba que no haya normas, y un timeout no es una búsqueda sin resultados. El enlace a IMPO lleva al texto, no a una opinión sobre su vigencia.

### `crit-direccion-no-es-padron`

- **Aplica a:** `geocodificar_direccion`
- **Fuente:** mcp-uruguay, docs/escribanias.md
- **Revisado:** 2026-12-13

Hay que confirmar la `direccion_devuelta`: `puerta_exacta` describe la coincidencia dentro de la localidad devuelta. No prueba que sea el inmueble buscado ni identifica padrón, titularidad o linderos.

### `crit-el-indice-lo-fija-el-contrato`

- **Aplica a:** `ajuste_alquiler`
- **Fuente:** mcp-uruguay, descripción de ajuste_alquiler
- **Revisado:** 2026-12-13

El índice y los meses del ajuste los fija el contrato: la herramienta aplica los que se le piden y no los elige.
