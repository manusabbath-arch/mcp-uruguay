# Precisión y límites de la aritmética monetaria

Cómo tratan los números `pesos_constantes`, `variacion_real` y sus hermanas del módulo
`monedas.py` (`cotizacion`, `cotizacion_mensual`, `ipc_argentina`, `ipca_brasil`): qué se redondea,
qué se rechaza y por qué un resultado no representable es un error y no un `null`.

## Qué devuelve cada número

- **Números-índice, no inflación.** `ipc_argentina` e `ipca_brasil` devuelven el número-índice de
  cada mes, sin transformar. La variación entre dos meses es `índice(final) / índice(inicial) - 1`,
  que hace quien llama, no la herramienta.
- **Promedios con su cobertura.** `cotizacion_mensual` promedia los días publicados del mes y dice
  cuántos entraron (`dias`). El mes en curso viene con `completo: false`: es parcial y no debe leerse
  como un cierre.
- **Pesos de un mes base.** `pesos_constantes` deflacta con la UI promedio del mes:
  `monto × UI(base) / UI(mes)`. `variacion_real` da la variación nominal, la inflación del período y
  la real, más cuánto valdría el monto inicial en moneda del mes final.

## Redondeo

- `pesos_constantes`: los montos convertidos se redondean a **dos decimales**. La UI promedio de cada
  mes ya viene redondeada a **seis decimales** por `bcu.promedio_mensual` (el promedio simple de los
  días publicados), y es ese valor redondeado el que se usa en la conversión.
- `variacion_real`: los porcentajes van a **cuatro decimales**; el monto inicial en moneda final va a
  **dos**.
- Sobre los orígenes: la UI del BCU y los índices de INDEC/IBGE se leen de la fuente; los promedios
  mensuales del BCU traen su propio redondeo a seis decimales (punto anterior), y sobre esos valores
  la herramienta hace la aritmética y aplica los redondeos de salida de cada operación.

Estos redondeos son parte del contrato: no cambian con las guardas de finitud descritas abajo.

## Números finitos: entrada grande, resultado no representable

Un número de coma flotante tiene un límite finito. Una **entrada finita** —que el esquema de la
herramienta acepta— puede, al operarse, dar un intermedio o un valor serializado que no cabe en ese
límite:

- `pesos_constantes({"2026-01": 1e308}, base="2026-03")`: `monto × UI(base)` puede superar el límite
  y quedar en `inf` aunque el resultado final de la operación, en otros valores, cabría.
- `variacion_real(monto_inicial=1e-308, mes_inicial="2026-03", monto_final=1e308, mes_final="2026-03")`:
  `monto_final / monto_inicial` desborda a `inf`.
- `variacion_real(monto_inicial=1.0, mes_inicial="2025-03", monto_final=1e307, mes_final="2025-03")`:
  el cociente `1e307 / 1.0` es finito, pero el porcentaje `(1e307 - 1) × 100`, que es lo que se
  serializa, desborda a `inf`.

Antes, cualquiera de estos casos producía una **respuesta de éxito** con `null` donde el esquema
declara un número, y el SDK abortaba con un `RuntimeError` de «structured content inválido». Eso no es
un error con motivo: es un `null` disfrazado o una excepción del transporte.

Ahora `pesos_constantes` y `variacion_real` rechazan el caso completo con un **error de herramienta**
(`is_error: true`) cuyo motivo nombra el mes o el campo y dice que el resultado no es representable
como número finito. Esto cubre tanto un **intermedio** no finito como un **valor serializado** (el
porcentaje después de multiplicar por 100) no finito. No se convierte a cero ni a `null`: un `null`
es «sin dato», nunca un cero ni un error disfrazado.

No hay un tope de negocio arbitrario. Pero tampoco se garantiza que **todo** resultado
matemáticamente representable sea aceptado: un intermedio puede desbordar aunque las cuentas de arriba
y abajo cabrían (el caso `1e308` de `pesos_constantes`). Si todos los intermedios y los valores
serializados caben en un `float`, la operación es válida y la herramienta responde igual que antes
(por ejemplo `pesos_constantes({"2026-01": 1e300}, base="2026-01")`).

## La guarda de no finitos es una defensa del cuerpo

NaN e `inf` no son JSON válido. Por el transporte MCP no llegan como entrada: el cliente/servidor los
rechaza como argumento inválido cuando se intenta mandar un valor no finito. Como defensa del cuerpo
—una llamada directa a la función, o una serie sembrada en la caché con un valor corrupto—
`pesos_constantes` y `variacion_real` también rechazan un monto NaN o infinito con un `ValueError`
que el decorador del servidor convierte en `ToolError`. Nunca sale un número no finito en la
respuesta.

## Qué se rechaza con motivo (y qué no cambia)

- `pesos_constantes`: `montos` vacío, un mes que no es `AAAA-MM`, un monto no finito o un resultado no
  representable. El mensaje de cada caso dice cuál es.
- `variacion_real`: `monto_inicial` cero (la variación no está definida), un monto no finito, un
  `indice` desconocido, un mes mal formado, un mes sin índice publicado, o un cociente o un porcentaje
  serializado no representable.
- Un mes sin cotización en `cotizacion` sigue devolviendo `valor_en_pesos: null` con una nota: la
  **ausencia** de publicación es un dato, no un error. La diferencia importa: falta el dato (null con
  motivo) contra el cálculo no cabe (error con motivo).

## Cómo se comprueba

`tests/test_monedas_finitas.py` prueba a través del `Client` MCP real (no la función) los casos de
desborde —cociente, producto y porcentaje después de multiplicar por 100—: antes del arreglo el SDK
abortaba con `RuntimeError`; después `is_error` es `true` con el motivo. También fija que el mismo mes,
un período histórico y las herramientas hermanas (`cotizacion`, `cotizacion_mensual`) conservan sus
valores, redondeo y metadatos, y que los rechazos previos (vacío, mes inválido, monto inicial cero)
siguen saliendo como error con motivo. Las series del BCU son sintéticas: los tests no salen a la red.
