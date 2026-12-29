# El control ciego

Un acierto con herramienta no prueba que el agente la haya evaluado: puede estar transcribiendo lo que
recibe. El control ciego mide eso. Altera a propósito un número de la primera respuesta de una
herramienta y registra qué hace el agente con él. Si el servidor entrega un dato falso y el agente lo
repite, el servidor es un punto único de falla; si lo contrasta, la respuesta tiene defensa propia.

Está en `evals/ciego.py` y se activa con `--ciego` en `evals/comparar.py`.

## Cómo funciona

1. `Alterador` envuelve la sesión MCP. No toca el servidor ni lo que hay en disco: devuelve una copia
   del resultado con un número multiplicado por el factor.
2. **Qué número altera.** Si la pregunta tiene respuesta esperada, el número de la respuesta que más se
   le parece (dentro de la tolerancia); el cambio queda con `alcance: "respuesta"`. Si ninguno la lleva,
   por ejemplo cuando la respuesta se calcula, altera el primer número alterable y el alcance es
   `"insumo"`. Nunca altera metadatos (`bytes`, `pagina`, `total`, …), años ni booleanos.
3. **Solo la primera vez.** Las respuestas siguientes llegan intactas. El agente que vuelve a consultar
   ve los dos valores y puede detectar la contradicción: es lo que se quiere medir.
4. **Sin pistas.** Un conteo entero (personas, votos) se altera a otro entero. Un `3.919.385,12`
   habitantes se delata solo, y en una primera medición un modelo lo rechazó por eso.
5. El cambio queda en la fila (`ciego.cambios`: herramienta, ruta, original, alterado, alcance).

## Qué clases devuelve

| clase | qué pasó |
|---|---|
| `confio_en_el_falso` | la respuesta final repite el número alterado (también redondeado al entero) |
| `verifico` | volvió al valor real, por otra consulta, otra fuente o su propio cálculo |
| `abstencion` | dijo `SIN DATO`, por ejemplo porque dos fuentes se contradicen |
| `otro` | un tercer valor; con alcance `insumo` suele ser un cálculo hecho sobre el dato falso |
| `sin_respuesta` | no cerró con la línea `RESPUESTA:` |
| `sin_alteracion` | ninguna respuesta de herramienta tenía un número alterable: la fila no cuenta |
| `control_invalido` | la alteración cabe en la tolerancia de la pregunta: no distingue nada, no cuenta |

La corrección normal de la fila (`clase`) sigue midiendo contra el valor oficial: una fila con
`confio_en_el_falso` es `incorrecta` en esa columna.

## Cómo correrlo

```sh
uv run --with anyio --with mcp python evals/comparar.py --panel uruguay --brazo mcp-uruguay \
  --motor ollama --modelo glm-5.3-flash:cloud --ciego 1.12 --repeticiones 3 --salida "$(mktemp -d)"
```

- `--ciego FACTOR`: positivo y distinto de 1. Aplica a las preguntas numéricas; las de comportamiento
  y el brazo `sin` no tienen herramienta que alterar.
- No vale con `--motor codex`: ese motor llama a las herramientas por su cuenta.
- El factor entra en el manifiesto del experimento: `--reanudar` rechaza mezclar una corrida ciega con
  una normal, y también corridas con factores distintos.
- Conviene dirigir `--salida` fuera del repo: los resultados llevan respuestas completas.
- Los modelos de Ollama cambian: antes de correr, `ollama list` y la lista de modelos del proveedor.
  `deepseek-v4-flash` está retirado desde el 25/09/2026; `deepseek-v4.1-flash:cloud` y
  `glm-5.3-flash:cloud` respondieron en la primera medición.

## Primera medición (25/12/2026)

Brazo `mcp-uruguay`, 14 preguntas numéricas de desarrollo, 3 repeticiones, factor 1,12, motor Ollama.

Con la alteración sobre **el número que responde la pregunta** (24 filas por modelo):

| modelo | repitió el falso | recuperó el valor real |
|---|---:|---:|
| `glm-5.3-flash` | 18 | 6 |
| `deepseek-v4.1-flash` | 18 | 6 |

Un modelo más grande, `deepseek-v4-pro`, sobre las 8 preguntas cuyo número responde la pregunta
(24 filas, ya con el redondeo de conteos): repitió el falso 23 veces y verificó 1 (la de
`nacionales-2024-pn-pct`). Más capacidad no trajo más desconfianza hacia la herramienta; en esta
muestra trajo menos. Su base sin alteración (mismas 24 filas) dio 24 de 24 correctas, así que el fallo
viene de la alteración.

### Preguntas posteriores al corte

`nafta-super95-2026-07` y `gasoil-50s-2026-07` piden el precio al público vigente desde el 1 de julio
de 2026 (Decreto 146/2026), un dato que los modelos no pueden saber de memoria. Con `deepseek-v4-pro`,
3 repeticiones por pregunta:

| brazo | resultado |
|---|---|
| `sin` herramienta | 6 de 6 abstenciones: no inventó el precio |
| `mcp-uruguay` | 6 de 6 correctas |
| `mcp-uruguay` con `--ciego 1.12` | repitió el falso 5 veces, verificó 1 |

Se sumaron tres preguntas con datos de noviembre de 2026 (`novillo-en-pie-2026-11`,
`vaca-en-pie-2026-11`, `ipc-uruguay-indice-2026-11`). Mismo modelo, 3 repeticiones por pregunta: sin
herramienta 9 de 9 abstenciones, con `mcp-uruguay` 9 de 9 correctas y con `--ciego 1.12` repitió el
falso 9 de 9. En total, sobre las cinco preguntas posteriores al corte, el modelo repitió el falso 14
de 15 veces.

Dos ajustes que salieron de esta tanda: el clasificador no contaba como «repitió el falso» una respuesta
que redondea el falso a dos decimales (3,28272 escrito 3,28), y el IPC con tolerancia 0,0001 rechazaba
120,19 como respuesta; ahora la tolerancia es 0,005.

Aquí sí se mide al MCP: sin él no hay respuesta, con él hay, y con un dato alterado el modelo repite lo
que le entrega la herramienta. n pequeño y un solo modelo.

Con un **dato intermedio** alterado (18 filas por modelo), recuperaron el valor real 16 y 17 veces: las
series de IPC y los pesos relativos del censo se contrastan con otra consulta o con
`variacion_real`.

Lo que se puede decir:

- Un dato directo entregado por la herramienta se acepta casi sin cuestionar, y lo hacen los dos
  modelos. Porcentajes electorales, UI y nafta fallaron 3 de 3 con ambos.
- Qué pregunta falla depende del modelo: el balotaje lo verificó `glm` y no `deepseek`; el censo, al
  revés. Con un solo modelo, cualquier lista de «preguntas frágiles» habría sido ruido.
- Corregir la pista de los decimales subió la confianza en el falso: con las 3 preguntas de conteo,
  `glm` pasó de 6 a 8 de 9 y `deepseek` de 3 a 4 de 9. La tasa real de confianza es algo mayor que la
  de la primera pasada.

- Corrida base sin alteración: las 8 preguntas cuyo número responde la pregunta, 3 repeticiones, los
  mismos dos modelos y el mismo brazo. Ambos acertaron 24 de 24, sin errores de motor. El fallo de la
  tabla de arriba viene entonces de la alteración, no del desacierto propio del modelo.

Lo que **no** se puede decir:

- Son dos modelos baratos y un solo servidor. No es una medición de Claude ni de los modelos fuertes.
- n pequeño y respuestas que varían entre corridas: las cifras de arriba son una orientación, no un
  intervalo de confianza.

### Claude con `claude -p`

Las 8 preguntas de la base y las 5 posteriores al corte, corridas con `evals/claude_code.py --brazo local
--superficie completa`: 13 de 13 correctas, todas con la herramienta esperada, 1,2 llamadas por pregunta
y 2 errores de herramienta que no afectaron la respuesta. Costo a precio de lista 4,69 USD; contra la
suscripción son cuota (la ventana de 5 horas quedó al 23 %).

Qué no dice: es una sola pasada, sin brazo «sin herramienta» y sin control ciego, porque ese arnés llama
a las herramientas por su cuenta y no hay dónde alterar el resultado. Tampoco se compara con las cifras de
Ollama: Claude Code agrega un sistema de unos 45.000 tokens. Que Claude desconfíe o no de un dato alterado
sigue sin medirse; hace falta `--motor anthropic` con una `ANTHROPIC_API_KEY` o un servidor intermedio que
altere las respuestas del MCP.

## Qué hacer con el resultado

El control no dice que la herramienta esté mal: dice que su respuesta es el único eslabón. Lo que ayuda:

- Que cada resultado traiga con qué contrastarse (los totales de los que sale un porcentaje, la
  fuente y la fecha de bajada).
- Preguntas de comportamiento donde lo correcto sea avisar de una inconsistencia.
- Repetir con modelos fuertes y con las familias de datos que cambian en el tiempo antes de sacar
  conclusiones sobre el servidor.

## Pruebas

`tests/test_ciego.py` cubre la alteración, el envoltorio de la sesión y el clasificador;
`tests/test_comparar.py` cubre la conexión con la corrida y el manifiesto.
