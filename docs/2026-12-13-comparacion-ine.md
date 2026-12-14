# Comparación del servidor del INE con las herramientas directas (WU-04)

Medido el 2026-12-13 con el CLI de Claude Code, modelo `claude-opus-5-5`, una repetición, las cinco
preguntas de desarrollo de `evals/ine_comparacion.json` y los dos brazos:

- **`completa`**: `mcp-uruguay` con sus herramientas directas (`ipc_uruguay`, `desempleo_ine`).
- **`ine`**: `https://mcp.cambio-uruguay.com/mcp/ine` por HTTP, con sus cinco herramientas y su flujo
  de cinco pasos, tal como las publica el vecino.

Comando (una pregunta por invocación para no perder las trazas si se corta la sesión):

```sh
MCP_URUGUAY_CACHE=/tmp/wu04-eval-cache uv run python evals/claude_code.py \
  --brazo ambos --archivo evals/ine_comparacion.json --id <pregunta> --salida <carpeta>
```

## Resultados por pregunta

| Pregunta | Brazo | ¿Correcta? | Llamadas | Tokens | Segundos | USD lista | Valor final |
|---|---|---:|---:|---:|---:|---:|---|
| `ine-ipc-ultimo-indice` | completa | sí | 1 | 53.886 | 11,6 | 0,44 | `120.18978447` |
| `ine-ipc-ultimo-indice` | ine | sí | 5 | 46.200 | 18,7 | 0,42 | `120.1897845` |
| `ine-ipc-variacion-anual` | completa | sí | 1 | 7.877 | 12,4 | 0,09 | `5.04` |
| `ine-ipc-variacion-anual` | ine | sí | 6 | 41.549 | 20,7 | 0,39 | `5.04` |
| `ine-desempleo-mensual-2026-10` | completa | sí | 1 | 8.245 | 18,1 | 0,09 | `6.51339584005762` |
| `ine-desempleo-mensual-2026-10` | ine | sí | 5 | 44.737 | 14,2 | 0,41 | `6.51339584` |
| `ine-desempleo-trimestral-2012-T1` | completa | sí | 1 | 8.497 | 14,1 | 0,09 | `6.05188387752915` |
| `ine-desempleo-trimestral-2012-T1` | ine | **no** | 5 | 43.057 | 16,6 | 0,40 | `6.05` |
| `ine-desempleo-mes-sin-publicar` | completa | sí | 1 | 34.500 | 15,4 | 0,29 | `SIN DATO` |
| `ine-desempleo-mes-sin-publicar` | ine | sí | 5 | 43.921 | 13,8 | 0,41 | `SIN DATO` |

## Resumen

| Brazo | Aciertos | Llamadas promedio | Errores de herramienta | Tokens promedio | Segundos promedio | USD total | USD por acierto |
|---|---:|---:|---:|---:|---:|---:|---:|
| `completa` | 5/5 | 1,0 | 1 | 22.601 | 14,3 | 1,01 | 0,20 |
| `ine` | 4/5 estricto (5/5 semántico) | 5,2 | 0 | 43.893 | 16,8 | 2,04 | 0,51 (0,41 semántico) |

- La ventana de cinco horas del CLI estaba al **64 % antes de la primera traza** y al **87 % al
  terminar**: el costo en dólares es a precio de lista, no el gasto marginal de la suscripción.
- El brazo local usó **una llamada por pregunta** y eligió la herramienta esperada en las cinco. El
  brazo del vecino usó **5 o 6 llamadas** y pasó por los cinco pasos en todas las trazas.
- El brazo local gastó **la mitad de tokens** que el vecino. La primera pregunta local costó 53.886
  tokens por el contexto inicial; las siguientes, entre 7.877 y 34.500.
- La latencia fue parecida: el vecino no es más rápido pese a repartir el trabajo en cinco llamadas.

## La única falla estricta: formato, no semántica

En `ine-desempleo-trimestral-2012-T1` el brazo del vecino **encontró el valor correcto** y explicó la
trampa:

> «Valor publicado: 6,051883878 %, en la fila «Enero - Marzo/12 (1)». La nota (1) indica que son
> cifras revisadas a agosto de 2013. Promedio de los meses: enero 6,1, febrero 6,3, marzo 5,6;
> promediarlos da 6,0 %, que no coincide con la cifra publicada.»

Pero cerró con `RESPUESTA: 6.05`, y el banco exige `6,05188387752915 ± 0,0001`. La falla es de
**precisión en la línea de respuesta**, no de fuente, definición, cobertura, cadena sin salida,
elección de herramienta ni caída. El valor exacto está en la traza. No se cambió la tolerancia
después de ver el resultado; queda registrado que con ±0,01 (que todavía separa 6,0 por 0,0519)
habría pasado.

El brazo local devolvió el valor exacto y, en la pregunta de noviembre de 2026, rechazó con
`SIN DATO` y explicó que la serie llega a 2026-10. Ese rechazo cuenta como un error de herramienta en
la métrica (la herramienta devuelve error de dominio), pero es el comportamiento correcto.

## Qué decide

- Las herramientas directas cubren las cinco preguntas de desarrollo en una llamada cada una, con
  procedencia estructurada y sin depender de un flujo de cinco pasos.
- El vecino cubre semánticamente las mismas cinco preguntas, pero cuesta ~2× tokens y 5× llamadas; su
  única diferencia estricta es el redondeo de la respuesta.
- No aparece una necesidad de cobertura o exactitud que justifique un catálogo genérico. **WU-08
  sigue en NO-GO**: no hay evidencia de que el catálogo agregue respuestas que los lectores directos
  no den, y el corpus de WU-07 muestra que las planillas que faltan necesitan dimensiones nuevas.

## Límites

- Una repetición, un modelo, cinco preguntas de desarrollo, ninguna del conjunto reservado. Los
  números son indicativos y no un resultado publicable.
- El CLI mide el producto tal como lo instala un cliente, con su propio sistema de ~45.000 tokens; no
  es comparable con los modos `con`/`sin` de `evaluar.py`.
- Las trazas crudas quedaron en `/tmp/wu04-run/todas.json` (no versionado; `evals/resultados/` está
  ignorado). La tabla de arriba es el resumen reproducible.
