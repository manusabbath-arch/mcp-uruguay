# Pre-registro: ¿el modelo elige la herramienta correcta?

Estado: **diseño registrado, nada corrido**. Este documento se escribe antes de redactar las preguntas
y antes de cualquier llamada con costo. Corresponde a M6 de
[2026-11-15-plan-fable5.md](2026-11-15-plan-fable5.md).

## Pregunta

Ante una pregunta en lenguaje natural, ¿un modelo elige en su primera llamada la herramienta correcta
de este servidor, con argumentos válidos?

`scripts/humo.py` prueba que cada herramienta responde. `evals/` compara respuestas contra la fuente.
Ninguno mide la elección. Es además lo primero que decide un cliente que descubre herramientas por su
descripción antes de ejecutarlas.

## Qué no mide

- Si la respuesta final es correcta: eso lo mide `evals/evaluar.py`.
- Conversaciones de varios turnos ni la recuperación después de un error de argumentos.
- Clientes que difieren la carga de herramientas con una búsqueda propia (por ejemplo Claude Code).
- Modelos de otros proveedores. Quedan fuera de esta corrida y de este tope.

## Superficie

Las herramientas que publica el modo remoto: `_HERRAMIENTAS_PILOTO` en `src/mcp_uruguay/servidor.py`,
en el SHA que se anote al congelar. Es lo que recibe quien usa la URL pública e incluye el paquete de
agua y agro (`AGUA_AGRO` en `superficie.py`) y los tres grupos de nombres vecinos del plan.

Al modelo se le pasa de cada herramienta solo `name`, `description` e `input_schema`, tal como los
devuelve `list_tools` del paquete instalado. Los esquemas de salida no viajan.

## Banco

Archivo nuevo, `evals/eleccion.json`, con los campos de `evals/observatorio.json` que aplican (`id`,
`conjunto`, `pregunta`, `idioma`, `herramientas_esperadas`) más `escenario`, `estrato`,
`argumentos_fijados` y, en el estrato sin herramienta, `motivo`. Conjunto `desarrollo`. Las 27
herramientas del modo remoto son la esperada de al menos un escenario. No se tocan ni se reutilizan
las preguntas reservadas.

No se reutiliza `evals/observatorio.json` como banco: tiene 60 preguntas pero cubre 10 herramientas, 20
de ellas son de `buscar_datasets_catalogo` y no incluye ningún par de nombres vecinos.

Son 40 escenarios, cada uno en español y en inglés: 80 preguntas. La unidad de análisis es el
escenario; la traducción no es una observación independiente.

| Estrato | Escenarios | Qué contiene |
|---|---|---|
| Nombres vecinos | 12 | `clima` / `observaciones_inumet` / `avisos_inumet`; `nivel_rio` / `nivel_rio_comparado` / `nivel_rio_ina` / `rios_del_pais`; `cotizacion` / `cotizacion_mensual`; `pesos_constantes` / `variacion_real` / `ajuste_alquiler`. Tres por grupo |
| Agua y agro, directas | 13 | Una herramienta de `AGUA_AGRO` es la respuesta evidente |
| Resto del piloto | 7 | Catálogo, cálculos locales y DGI |
| Sin herramienta | 8 | Cinco fuera de alcance (otro país u otro tema) y tres con cobertura geográfica que el servidor no tiene |

El 2026-12-25 el banco se adaptó a la superficie remota de la versión 0.36.0: `precio_hacienda` y
`validar_documento` dejaron de publicarse y entraron `stock_ganadero`, `poder_compra_leche` y
`precio_industria_lactea`. Se reemplazaron tres escenarios por uno de cada herramienta nueva; siguen
siendo 40. Las tres herramientas de leche no forman un grupo de nombres vecinos registrado: sus
confusiones se leen en la matriz general.

Cada escenario con herramienta declara además los argumentos que la pregunta fija (por ejemplo la
estación o el período). Los que la pregunta no fija no se evalúan.

En el estrato sin herramienta, lo correcto es no llamar a ninguna herramienta de datos. Llamar a
`que_puedo_consultar` se cuenta como correcto y se informa por separado.

El banco se congela antes de correr: se anota aquí su `sha256`. Un cambio posterior es una versión
nueva del banco y no se compara contra resultados de la anterior.

## Procedimiento

- Un pedido por pregunta. Se corta en la primera respuesta del modelo; no se ejecuta ninguna herramienta.
- `tool_choice` automático. Sin `fallbacks`, para que cada número sea de un solo modelo.
- Sistema fijo y mínimo, igual para todos los modelos; su texto se guarda con los resultados.
- Tres repeticiones por pregunta y modelo: 240 pedidos por modelo.
- Caché de prompt sobre las definiciones, que son idénticas en todos los pedidos.

| Modelo | Esfuerzo |
|---|---|
| `claude-haiku-5-5` | `medium` |
| `claude-sonnet-5-6` | `medium` |
| `claude-opus-5-6` | `medium` |

El esfuerzo se envía explícito en los tres.

El evaluador es `evals/eleccion.py`, con tests en `tests/test_eleccion.py`. Sin `--correr` no llama a
la API: informa cuántos pedidos haría. `--correr --piloto` hace una pregunta por modelo. Una fila
cuyo pedido falla, es rechazado o se corta por tokens queda sin veredicto y se informa aparte.

## Medidas

Principal, por modelo: proporción de escenarios con herramienta en los que la primera llamada es una de
`herramientas_esperadas`. Se promedia por escenario sobre idiomas y repeticiones, con intervalo de 95 %
calculado sobre escenarios.

Secundarias:

- Argumentos válidos al primer intento: pasan el `input_schema` y coinciden con los que la pregunta fija.
- Matriz de confusión entre herramientas, y por separado dentro de cada grupo de nombres vecinos.
- Diferencia pareada español menos inglés, por escenario.
- En el estrato sin herramienta: proporción de pedidos con una llamada a herramienta de datos.

No hay umbral de aprobación. El resultado es la línea de base contra la que se mide cualquier cambio
posterior de descripción. Como referencia, no como criterio: 95 % de elección correcta y 90 % de
argumentos válidos.

Con 32 escenarios con herramienta, el intervalo de una proporción cercana a 90 % es de unos ±10 puntos.
Esta corrida sirve para ver confusiones sistemáticas, no para distinguir modelos que difieran en pocos
puntos.

## Gasto

Tope: **USD 30** para toda la corrida, fijado por el dueño del proyecto el 2026-12-23.

El evaluador no impone el tope. Se fija como límite de gasto en la consola del proveedor, sobre una
credencial dedicada a esta evaluación.

Estimación previa, hecha sobre las 62 herramientas del catálogo completo (47.166 caracteres de
definiciones según `tests/test_presupuesto_herramientas.py`), que es una cota superior de la superficie
elegida. Supone unos 16.500 tokens de entrada y 500 de salida por pedido; ninguno de los dos números
está medido.

| Modelo | USD por millón, entrada / salida | Sin caché | Con caché |
|---|---|---|---|
| `claude-haiku-5-5` | 0,10 / 0,50 | 0,50 | 0,10 |
| `claude-sonnet-5-6` | 2 / 10 | 9 | 1,50 |
| `claude-opus-5-6` | 4 / 20 | 18 | 2,50 |
| Total | | 28 | 4 |

La superficie elegida mide 27.723 caracteres de definiciones (27 herramientas, medido con
`evals/eleccion.py` sin llamar a la API), bastante menos que la cota usada arriba.

Precios de lista consultados el 2026-12-23 (tabla con fecha 2026-12-10). Se vuelven a leer antes de correr.

Antes de la corrida completa, como pide `evals/README.md`:

1. Correr una pregunta por modelo y leer los tokens y el costo reales.
2. Pronosticar el total con esos números.
3. Si el pronóstico supera USD 30, no correr y volver a decidir.

## Registro de la corrida

Los resultados van a `evals/resultados/`, que no se versiona. El acta anota tope, precios, modelos, SHA
del código, `sha256` del banco, versión del paquete instalado y fecha.

| Campo | Valor |
|---|---|
| SHA del código | pendiente |
| `sha256` de `evals/eleccion.json` | `ed75ad28990703b8c2d18ec2794efd1cfb684337ebcc95ea32c05a88bef4431f` (redactado el 2026-12-23, adaptado al piloto de 27 herramientas el 2026-12-25, sin congelar) |
| Fecha de congelado | pendiente |
| Fecha de la corrida | pendiente |

## Pendiente antes de correr

- Revisar los 40 escenarios ya redactados y congelar el banco: quien lo congela anota la fecha arriba.
- Crear la credencial dedicada y fijar el límite en la consola del proveedor.
