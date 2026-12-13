# La evaluación de exactitud

¿El agente acierta más con `mcp-uruguay` que sin él? ¿Y cuándo le toca avisar en vez de dar un número,
avisa? Esto lo mide con preguntas que tienen **respuesta oficial**, y la misma pregunta se corre con el
servidor y sin él.

## Por qué

- Anthropic, en [*Writing effective tools for agents*](https://www.anthropic.com/engineering/writing-tools-for-agents),
  pone la evaluación como la forma más efectiva de mejorar herramientas para agentes. Pide tareas
  realistas con un resultado verificable, un conjunto reservado para no sobreajustar, y medir acierto,
  llamadas, errores y tokens.
- La DINUM, en el balance del MCP de data.gouv.fr, reconoció que «es muy difícil auditar los resultados de
  un servidor MCP» (según Next y Alliancy). Este servidor dice que sus cifras se pueden citar, y esta
  evaluación es la forma de probarlo con un número.

## Qué mide

`preguntas.json` tiene 33 preguntas de tres tipos, que cubren 15 herramientas (22 de desarrollo y 11 reservadas):

| tipo | qué se espera | cómo se verifica |
|---|---|---|
| `numero` | una cifra oficial (votos, población, inflación, la UI) | la última línea `RESPUESTA:` dentro de `esperado ± tolerancia` |
| `texto` | una fecha o un nombre | la línea `RESPUESTA:` contiene `patron` |
| `comportamiento` | **las trampas**: un domingo sin cotización, un `<0,2` que no se promedia, un caudal con meses de atraso, una pobreza con dos metodologías | la respuesta completa menciona lo que tiene que mencionar |

Las preguntas de comportamiento son el diferencial: miden si el agente **rechaza en vez de inventar**,
que es la regla de `uydatos`.

**La respuesta esperada nunca sale de este servidor.** Sale de la publicación oficial, o de prensa que
la cita, y cada pregunta lleva su `url`, la `cita` y el campo `via`. Medir contra lo que devuelve el
propio servidor sería circular.

Hay dos conjuntos. `desarrollo` es el que se mira para mejorar las herramientas. `reservado` **no se
mira** al ajustar: es el número que se publica.

### Qué escrutinio cuenta en las preguntas electorales

Una elección tiene dos cifras y no son la misma: el **escrutinio primario** que se difunde la noche
misma, y el **escrutinio definitivo**, que incluye los votos observados y que la Corte Electoral
publica días después. En el balotaje de 2024: primario, Orsi 1.196.798 (49,84%) y Delgado 1.101.296
(45,87%); definitivo, Orsi 1.212.833 (49,77%) y Delgado 1.119.537 (45,94%), sobre 2.436.780 votos
emitidos.

**El esperado es siempre el escrutinio definitivo**, porque es el resultado final que publica la
Corte y el que reemplaza al primario. Para que la pregunta tenga una sola respuesta, su texto dice
cuál de los dos se pide («según el escrutinio definitivo…, incluidos los votos observados»).

El criterio se fijó el **2026-11-26**, con el dueño del repositorio, **antes** de correr el conjunto
para publicar un número, y se aplicó a los dos conjuntos a la vez para no dejar preguntas ambiguas.
Las cifras se contrastaron contra dos publicaciones independientes que citan la Corte, no contra lo
que devuelve el servidor.

## Los modos

| `--modo` | qué recibe el agente |
|---|---|
| `sin` | solo el modelo |
| `con` | las herramientas del servidor |
| `guiado` | las herramientas, las instrucciones del servidor en el prompt de sistema y `leer_recurso` para sus recursos |
| `nucleo` | como `con`, pero sobre la superficie `nucleo` (12 herramientas más `buscar_herramientas` y `usar_herramienta`) |
| `guiado_nucleo` | como `guiado`, sobre la superficie `nucleo` y con sus propias instrucciones: lo que instala el `.mcpb` |

`guiado` imita a un cliente que muestra las instrucciones y deja leer recursos; cuánto de eso hace un
cliente real depende de cada uno. Cada intento guarda `recursos_leidos`, y `leer_recurso` cuenta en
`llamadas`. **Los 5 prompts no se evalúan**: los elige el usuario, no el modelo.

Contra `con`, `guiado` mide las dos cosas juntas. Para medir un cambio en las instrucciones o en un
recurso, correr `guiado` antes y después del cambio. `nucleo` contra `con` mide el costo de la superficie
chica; la columna de elección cuenta la herramienta que viaja dentro de `usar_herramienta`, no solo la
llamada visible.

## Correrlo con el CLI de Claude Code

Cuando no hay clave de la API pero sí una sesión de Claude Code, `claude_code.py` corre el mismo banco
por el CLI:

```sh
uv run --no-project python evals/claude_code.py --superficie completa,nucleo --conjunto desarrollo
```

Monta el servidor con `--strict-mcp-config`, deja el CLI **sin herramientas propias** (`--tools ""`,
así no puede buscar en la web), le agrega `SISTEMA` con `--append-system-prompt` y lee el
`stream-json`: qué herramienta llamó, la que viaja dentro de `usar_herramienta`, tokens y costo.

**No es comparable con `con`/`sin`**: acá el ciclo lo maneja Claude Code, con su sistema de ~45.000
tokens y su búsqueda nativa de herramientas. Mide cómo responde el servidor tal como lo instala un
cliente real, no cuánto aporta el servidor frente a no tenerlo. Lo que el CLI informa como costo es a
precio de lista; contra la suscripción se gasta cuota, y el script imprime la ventana de cinco horas.

### El brazo del vecino del INE

`--brazo ine` (o `ambos`) monta `https://mcp.cambio-uruguay.com/mcp/ine` por HTTP como **otro
servidor**, con el nombre `ine`, sus instrucciones y sus cinco herramientas tal como las publica. No
se disfraza de superficie de `mcp-uruguay` ni se le inyecta `MCP_URUGUAY_SUPERFICIE`; sus llamadas
llegan como `mcp__ine__<herramienta>` y se guardan con el nombre completo en `nombres_originales`.
La fila del brazo externo no puntúa la elección contra las herramientas locales: el vecino tiene las
suyas y compararlas mediría otra cosa.

```sh
uv run --no-project python evals/claude_code.py --brazo ine --archivo evals/ine_comparacion.json
```

`evals/ine_comparacion.json` es un banco de desarrollo con cinco preguntas: dos del IPC (que el
servidor local ya responde con `ipc_uruguay`) y tres de desempleo (que todavía no tiene herramienta
local). Los valores esperados se leyeron de las celdas del XLSX oficial, guardado en `evals/fuentes/`
con su `sha256`, no de la salida de ninguno de los dos servidores. **Antes de una corrida pagada**:
correr una sola pregunta en los dos brazos, leer los tokens, las llamadas y el costo reales, pronosticar
el resto y pedir aprobación de motor, modelo, repeticiones y tope. No hay gasto automático ni cron.

## Antes de publicar un resultado

1. **Confirmar cada respuesta en la fuente.** Las cifras se buscaron el 2026-11-04 desde una máquina sin
   acceso a los sitios del Estado. Por eso las que vienen de una página dicen `confirmada_en_fuente:
   false`. Las que salen de un cálculo (semana ISO, dígito verificador) o de una regla medida en `uydatos`
   ya están confirmadas. `confirmar.py` baja cada fuente (HTML o PDF) y busca la cifra escrita en
   cualquiera de sus formas (`49,84`, `1.101.296`, `09/07/2020`):

   ```sh
   uv run --with pypdf python evals/confirmar.py            # informa, no toca nada
   uv run --with pypdf python evals/confirmar.py --marcar   # marca las que encontró, con fecha y URL
   ```

   Lo que no encuentra queda para revisar a mano: el script no adivina.
2. **Revisar las preguntas que caducan.** `trampa-caudal-concordia-hoy` depende de que la fuente siga
   atrasada: su ancla muestra que la serie llega al 15/07/2026, así que la fuente ya se puso al día y
   la pregunta de «hoy» ya no aplica. El caso queda marcado con `vigencia: dated` y hay que rehacerlo
   o sacarlo antes de publicar el número.
3. **Correr el conjunto reservado al menos tres veces** (`--repeticiones 3`). Una corrida sola tiene ruido.

## El anclaje a la fuente

`confirmar.py` comprueba la cifra contra la página viva, y eso depende del día: la página cambia, se
cae o bloquea, y el resultado no se puede repetir. El anclaje resuelve lo mismo sin red: cada
documento fuente queda **guardado** en `evals/fuentes/`, con su `sha256` en el caso, y la cita pasa
a ser un texto **literal** de ese documento. El verificador lo busca dentro del archivo guardado y
falla si no está:

```sh
uv run python evals/anclajes.py    # informa; sale con 1 si hay un ancla rota
```

Cada fuente dice en qué estado está:

| estado | qué significa |
|---|---|
| `anclada` | el documento está guardado y su cita literal se comprueba contra él |
| `pendiente` | la fuente existe pero no se pudo bajar (la red, el WAF); se dice por qué |
| `sin_documento` | lo que se espera sale de una regla o de un cálculo, no de un documento |

Un caso con documento guardado tiene que estar anclado a él: el test `tests/test_anclajes.py` lo
comprueba, sin salir a internet. Para agregar un caso: bajar el documento a `evals/fuentes/`, poner
`anclaje.estado`, `anclaje.archivo`, `anclaje.sha256` y `anclaje.literal` (un texto que esté en el
documento), y el test dice si el literal está o no.

Las fuentes se guardan byte a byte como las sirvió el sitio: por eso `evals/fuentes/**` está
marcado `-text` en `.gitattributes`, para que Git no normalice los finales de línea y el `sha256`
siga siendo el del archivo que se bajó.


## Cómo correrla

Necesita una clave de la API de Claude (`ANTHROPIC_API_KEY` o `ant auth login`) y red hacia las
fuentes. **Cada corrida cuesta dinero.**

```sh
# Una pregunta, para ver el costo real antes de correr todo
uv run --with anthropic python evals/evaluar.py --id ipca-brasil-2024 --conjunto todos

# El conjunto de desarrollo, con y sin el servidor
uv run --with anthropic python evals/evaluar.py --modo con,sin --conjunto desarrollo

# El número para publicar
uv run --with anthropic python evals/evaluar.py --modo con,sin --conjunto reservado --repeticiones 3
```

Imprime una tabla (acierto por modo y tipo, llamadas, errores de herramienta y tokens) y guarda cada
intento en `evals/resultados/<fecha>-<modelo>-<conjunto>.json`, con la respuesta completa. Esa carpeta
no se versiona.

El modelo por defecto es `claude-opus-5-5` con esfuerzo `medium` (`--modelo` y `--esfuerzo` lo
cambian). Un `refusal` cuenta como fallo y queda registrado. **No se usa el respaldo automático a otro
modelo** (`fallbacks`), para que el número sea de un solo modelo.

### Cuando la API falla

Cada llamada a la API tiene un plazo (5 minutos) y no se reintenta sola: los reintentos del SDK
repite también el 429 y el 409, que son los que no se arreglan insistiendo, así que los desactiva y
los hace el script, que solo repite un 5xx o una conexión caída. Un 4xx no se repite nunca.

Si la llamada falla, la corrida **no se corta**: la pregunta queda en la tabla como fallida, con el
motivo en `motivo_fin` (`error_429`, `error_500`, `error_timeout`...), y el script sigue con la
siguiente. Antes, una excepción de la API tiraba abajo toda la corrida y se perdían las preguntas que
ya habían salido.

### Cuánto cuesta (estimado, sin medir)

Las 33 herramientas viajan en cada turno. La estimación de unos 7.400 tokens y los costos de abajo
se calcularon para 31 herramientas y quedan pendientes de re-medir. Con `claude-opus-5-5` (US$ 4 por
millón de tokens de entrada y US$ 20 por millón de salida), y antes de descontar la caché de prompts
que el script activa:

- **con el servidor**: unos 4 turnos de unos 11.000 tokens de entrada y unos 3.000 de salida, alrededor
  de **US$ 0,25 por pregunta**;
- **sin el servidor**: alrededor de **US$ 0,05 por pregunta**;
- **las 33 preguntas, en los dos modos**: alrededor de **US$ 10**.

La caché debería bajarlo, porque las herramientas se repiten idénticas. Lo que vale es medirlo: correr
una pregunta con `--id` y mirar los tokens del detalle.

## Agregar una pregunta

1. Debe ser una pregunta que alguien haría de verdad, no una instrucción de qué herramienta usar.
2. La cifra debe salir de la fuente oficial, con `url` y `cita`. Si no hay fuente, la pregunta no entra.
3. La fuente queda **anclada**: se guarda el documento en `evals/fuentes/` y se anota su `sha256` y
   un literal que esté en él (ver «El anclaje a la fuente»).
4. Al conjunto `reservado` va más o menos una de cada tres.
5. `tests/test_evals.py` comprueba que esté completa y que las herramientas que nombra existan.
6. `tests/test_anclajes.py` comprueba que el ancla esté bien, sin salir a internet.
