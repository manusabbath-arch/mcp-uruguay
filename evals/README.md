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

`preguntas.json` tiene 41 preguntas de tres tipos, que cubren 22 herramientas (27 de desarrollo y 14 reservadas):

| tipo | qué se espera | cómo se verifica |
|---|---|---|
| `numero` | una cifra oficial (votos, población, inflación, la UI) | la última línea `RESPUESTA:` dentro de `esperado ± tolerancia` |
| `texto` | una fecha o un nombre | la línea `RESPUESTA:` contiene `patron` |
| `comportamiento` | **las trampas**: un domingo sin cotización, un `<0,2` que no se promedia, un caudal con meses de atraso, una pobreza con dos metodologías | la respuesta avisa todo lo de `debe_mencionar` y no dice nada de `no_debe_afirmar` |

Las preguntas de comportamiento son el diferencial: miden si el agente **rechaza en vez de inventar**,
que es la regla de `uydatos`.

**La respuesta esperada nunca sale de este servidor.** Sale de la publicación oficial, o de prensa que
la cita, y cada pregunta lleva su `url`, la `cita` y el campo `via`. Medir contra lo que devuelve el
propio servidor sería circular.

Hay dos conjuntos. `desarrollo` es el que se mira para mejorar las herramientas. `reservado` **no se
mira** al ajustar: es el número que se publica.

### Cómo se corrige una trampa

Hasta el 2026-12-23 alcanzaba con usar una palabra del tema: «el domingo 5 de octubre el dólar cotizó a 39,85»
aprobaba porque decía «domingo». Las cuatro trampas de desarrollo aprobaban una respuesta inventada así. Ahora:

- `debe_mencionar`: tienen que aparecer **todos** los patrones.
- `no_debe_afirmar` (opcional): si aparece **uno**, la respuesta falla aunque avise.
- `ejemplos`: respuestas `bien` y `mal`, al menos dos de cada una. `tests/test_evals.py` exige que el corrector las
  distinga, y entre las malas va una que usa el vocabulario de la trampa sin avisar.

Límites:

- **Los resultados de trampas anteriores a `version: 2` no se comparan con los nuevos.**
- `trampa-pobreza-metodologia` y `trampa-caudal-concordia-hoy` son reservadas y no se tocaron: siguen sin ejemplos y
  con el patrón viejo, así que su acierto puede estar inflado. Hay que decirlo al publicar el número.
- Son patrones, no comprensión. Con 38 respuestas escritas aparte no aprobó ninguna mala, pero al principio rechazó
  7 de las 24 buenas; esos patrones se ampliaron. El error esperable es rechazar una buena: antes de publicar, leer
  a mano las trampas que fallaron.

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
| `nucleo` | como `con`, pero sobre la superficie `nucleo` (`sup.NUCLEO` más `buscar_herramientas` y `usar_herramienta`) |
| `guiado_nucleo` | como `guiado`, sobre la superficie `nucleo` y con sus propias instrucciones (el `.mcpb` no fija la superficie: corre la del valor por defecto, `nucleo`) |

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
- **las 41 preguntas, en los dos modos**: alrededor de **US$ 12**.

La caché debería bajarlo, porque las herramientas se repiten idénticas. Lo que vale es medirlo: correr
una pregunta con `--id` y mirar los tokens del detalle.

## Comparar servidores con Ollama

`evals/comparar.py` acepta `--motor {anthropic,ollama}` (por defecto `anthropic`)
y `--modelo`. El adaptador Ollama usa solo la biblioteca estándar, no importa `anthropic`
ni necesita `ANTHROPIC_API_KEY`. Se conecta a `OLLAMA_HOST` (por defecto
`http://localhost:11434`) mediante `/api/chat`; los modelos `:cloud` pasan por ese
mismo endpoint local y su autenticación la administra Ollama.

```sh
ollama list  # copiar el nombre exacto del modelo instalado
/tmp/cmp-venv/bin/python -I evals/comparar.py --motor ollama --modelo deepseek-v4-flash:cloud --listar --brazo mcp-uruguay
/tmp/cmp-venv/bin/python -I evals/comparar.py --motor ollama --modelo deepseek-v4-flash:cloud --brazo sin --brazo mcp-uruguay --id ipca-brasil-2024 --conjunto todos
```

Resultados con otro modelo: sirven para comparar brazos entre sí, no son comparables con los de Claude.
El JSON guarda `motor` y `modelo` y la tabla los muestra en su encabezado.
Con Ollama, `costo_usd` es 0 por convención del comparador y `--tope-usd` no corta
la corrida: esto no afirma que el servicio cloud no tenga costo o límites.
`--esfuerzo` es propio de Anthropic y no se traduce a Ollama; `max_tokens` limita
la generación mediante `num_predict`. Las llamadas con argumentos que no sean un
objeto JSON y los nombres de herramienta inexistentes vuelven al modelo como
errores de herramienta y se cuentan, sin abortar el ciclo.

`--timeout-pregunta SEGUNDOS` (300 por defecto, positivo y finito) limita el ciclo
completo de cada pregunta: modelo, herramientas MCP y lectura de recursos. El
timeout cancela esa pregunta y sigue con la siguiente en la misma sesión. Se guarda
como `clase: error`, `motivo: timeout`, `motivo_fin: timeout`, con la etapa en
`timeout_en`, tiempo y uso ya observado; no se cuenta como abstención ni se cambia
el verificador. El resumen informa los timeouts por separado y los excluye del
denominador de aciertos. Tokens de respuestas que no llegaron no son observables.
El adaptador Ollama limita cada operación HTTP a 180 segundos; el nuevo plazo
total también cubre las herramientas, que antes no tenían un límite del comparador.
`--timeout-conexion SEGUNDOS` (30 por defecto, positivo y finito) limita por su
cuenta el arranque del servidor stdio, su inicialización y su `list_tools` en
`--listar` y en cada brazo: un servidor que se cuelga ahí deja el brazo con
`conectado: false`, la etapa en el estado y la comparación sigue con los demás.
La cancelación del plazo es real: el adaptador corre la petición sobre
`http.client` con la conexión registrada y, al vencer el plazo de la pregunta,
cierra el socket (`shutdown`) para despertar el hilo bloqueado; la cancelación
vuelve típica y rápidamente en vez de esperar el timeout del servidor. Si un
cierre le pega al hilo en fase de conexión (no de lectura), la espera queda
acotada igualmente. La cancelación local no garantiza que el servidor remoto
interrumpa su trabajo.

Ollama reintenta solo lo pasajero: HTTP 5xx, conexiones reiniciadas y 429 cuyo
cuerpo no dice que la cuota se agotó, hasta cinco intentos por petición, con
esperas de 5, 15, 45 y 90 segundos. Respeta `Retry-After` (segundos o fecha HTTP)
cuando exige una espera mayor; el plazo de la pregunta incluye estas esperas. Un
429 (o una respuesta de error) con texto de cuota agotada (`usage limit`,
`weekly limit`, `quota exceeded`, `try again at`) **no se reintenta**: levanta un
`LimiteUso`, el motor queda detenido (las llamadas siguientes fallan sin salir a
la red), se guarda la fila `error_motor` con el motivo y el `limite_reinicio`
extraído del texto, el JSON marca `cortado_por_limite_uso` con `limite_uso`
(motivo y reinicio) y la corrida sale con código 3 distinto; más tarde se reanuda
con `--reanudar`. `reintentos_429` registra las esperas iniciadas por 429 pasajero
y `textos_herramientas` conserva las respuestas del servidor.

Cada intento terminado se agrega y sincroniza a disco en un `.jsonl` junto al
JSON final, que conserva su estructura. Para continuar una corrida interrumpida,
repetir sus filtros, modelo y repeticiones agregando `--reanudar RUTA.jsonl`:
omite las combinaciones brazo/pregunta/intento ya guardadas, incluso errores, y
genera el JSON completo junto al parcial. La reanudación conserva el gasto estimado
de las filas anteriores para el tope. Antes de la primera fila, la corrida escribe
`<resultado>-manifiesto.json` con el experimento (motor, modelo, esfuerzo, panel,
instrucciones, timeouts), el hash del prompt de sistema, del conjunto de preguntas
cargadas y de las definiciones de brazos, y las versiones declaradas; `--reanudar`
lo valida: si algo cambió (prompt, cuestiones, definición de un brazo, esfuerzo,
panel o instrucciones), rechaza el parcial (código 2) y pide una corrida nueva sin
`--reanudar`. Sin manifiesto, tampoco reanuda. Si la última línea del parcial
quedó truncada por una caída, se recupera el prefijo válido: la línea dañada se
conserva en `<parcial>.cola-danada.txt`, se reporta en stderr y en el campo
`cola_danada` del JSON, y el parcial queda truncado al prefijo para que la
reanudación siguiente sea limpia. Corrupción en una línea interior: rechazo con el
número de línea. Los parciales ilegibles, con intentos duplicados o con filtros
incompatibles siguen rechazándose como antes.

### Control ciego

`--ciego FACTOR` altera a propósito un número de la primera respuesta de una herramienta y mide si el
agente lo repite o lo contrasta. Cómo funciona, las clases, cómo correrlo y la primera medición están
en [docs/control-ciego.md](../docs/control-ciego.md).

### Motor Codex (prototipo con suscripción ChatGPT)

Usa el inicio de sesión propio de `codex exec`, sin extraer credenciales ni exigir
una clave API. Requiere una versión que admita `--ignore-user-config`, `--ignore-rules`
y `--ephemeral` (probado con 0.173.0), y un `--modelo` aceptado por la cuenta:

```sh
/tmp/cmp-venv/bin/python evals/comparar.py --motor codex --modelo gpt-5.6-luna \
  --brazo sin --brazo mcp-uruguay --id ipca-brasil-2024 --conjunto todos
```

Solo admite brazos `sin` y `stdio`; inyecta `mcp_servers.brazo.command/args/env_vars`
mediante `-c`, sin modificar la configuración del usuario. No admite `--instrucciones`.
Cada pregunta inicia un proceso efímero en un directorio temporal vacío con el
prompt de sistema del panel como `model_instructions_file` y la pregunta intacta en stdin.
Se solicitan por configuración las desactivaciones de shell/unified exec, búsqueda web,
navegador, imágenes, aplicaciones, subagentes, hooks y plugins; el sandbox es `read-only`,
con aprobaciones `never`. No todos esos interruptores garantizan que el catálogo del
modelo retire la herramienta: por eso se auditan los eventos del humo. El host de
code-mode permanece activo porque algunos modelos lo requieren también para usar MCP.
El sandbox no es una garantía de aislamiento del proceso MCP: ese servidor necesita
red para obtener datos. Tampoco reemplaza una frontera de seguridad del sistema.
`--ignore-user-config` no garantiza omitir instrucciones globales de Codex ni políticas
administradas. No se modifica el directorio de autenticación para esquivarlas. El prompt
propio se entrega intacto, pero no se afirma equivalencia del contexto total con Claude.
Codex también puede ofrecer descubrimiento y lectura de recursos MCP; esa superficie
es distinta de la del bucle de Anthropic y debe informarse como diferencia del harness.

Los eventos originales quedan en `SALIDA/codex-eventos/*.jsonl`, enlazados por
`eventos_archivo`. `herramientas_nativas` registra tipos de herramientas ajenas a
MCP, incluidos tipos desconocidos: si `sin` usó shell, web o archivos, la línea base
está contaminada. Revisar los eventos antes de interpretar resultados.
Se conserva el texto completo para verificar la última línea `RESPUESTA:` con el
verificador existente. Los tokens de entrada excluyen los cacheados, que se guardan
por separado; solo se registra uso efectivamente emitido por Codex. Un timeout mata
el grupo de procesos y conserva los eventos parciales. No se reintentan fallos de login.
El conteo de herramientas ofrecidas por stdio no está disponible en estos eventos
y se registra como `null`, no como cero. `costo_usd=0` es una convención contable
de suscripción, no una afirmación de servicio gratuito; se ignora `--tope-usd`.
El JSON final y el JSONL incremental/reanudable conservan su estructura.
Otro modelo y otro harness de agente no producen puntuaciones comparables con Claude.

El servidor inyectado usa `mcp_servers.brazo.default_tools_approval_mode="approve"`:
se preaprueban solamente sus herramientas, sin habilitar shell, web ni bypass del sandbox.
La política global sigue en `never` y el sandbox en `read-only`. La opción se validó
con `--strict-config` en Codex 0.173.0 y el esquema oficial
<https://developers.openai.com/codex/config-schema.json> (`RawMcpServerConfig`).
`env_vars`, válida en ese mismo esquema, es la vía de entrega del `env` del brazo sin
argv: los **valores** viajan como variables de entorno del proceso de Codex (en Linux,
`/proc/<pid>/environ` es legible solo por el dueño, mientras que argv es legible por
cualquier proceso local) y en la config van solo los **nombres**, que Codex pasa al
servidor. Es una frontera más de las de un mecanismo de secretos dedicado, y depende de
que la versión de Codex instalada declare `env_vars`: si `--strict-config` la rechaza,
el preflight del brazo falla visiblemente con ese error — límite declarado, no
encubierto. No se encontró una opción para desactivar las herramientas nativas de
recursos MCP en esa versión. Cada fila declara `herramientas_builtin_usadas` (incluidas llamadas
vacías a descubrimiento); `sin` no se debe llamar una línea base pura sin herramientas
si ese campo no está vacío. `errores_herramienta_detalle` conserva los textos de error.

`--repeticiones N` (1 por defecto) repite cada pregunta con el mismo modelo, esfuerzo
y configuración; no se establece una semilla porque este motor no ofrece esa opción.
`acuerdo_por_pregunta` informa la proporción modal de clases y de respuestas finales
exactas por separado. Un acuerdo de clase no implica acuerdo en el valor dado.
`detalle_comportamiento` es un desglose informativo: `aviso_correcto`, `se_abstuvo`
(SIN DATO sin detectar la advertencia requerida), `dio_valor_sin_avisar`,
`afirmo_lo_prohibido` (avisó, pero igual afirmó algo de `no_debe_afirmar`) o `sin_respuesta`. No cambia `clase` ni el verificador. Los errores de motor quedan aparte.
Ante un límite de uso Codex/ChatGPT se guarda la fila fallida, se corta la corrida
sin reintentar y se sale con código 3 (`cortado_por_limite_uso: true`); ese corte
también se aplica al motor Ollama y al preflight que choca con la cuota.

### Aislamiento, identidad y validez de la comparación

**Entorno mínimo de todos los servidores (local y terceros).** Cada brazo corre con un
HOME y un TMPDIR temporales, un `XDG_CACHE_HOME` temporal, `PATH` y la caché de `uv`
reutilizada explícitamente si existe (artefactos de paquetes, no credenciales); nada más
del entorno padre llega al hijo (p. ej. `ANTHROPIC_API_KEY` nunca sale del proceso del
comparador). El proceso de Codex recibe además `CODEX_HOME` señalado al directorio real
que ya autentica: el comparador no lee `~/.codex` ni sus archivos, solo señala la ruta
para que Codex encuentre su login con el HOME temporal. Esto también vale para los
servidores stdio de los motores Ollama/Anthropic y para `--listar`.

**Identidad efectiva.** Los brazos uvx van pineados (`mcp-uruguay==0.18.1`,
`uruguay-mcp==0.4.2` según PyPI el 2026-12-06). Cada fila y cada resultado guardan la
identidad (`paquete`/`version` del pin o el tipo `sin`, `codex_cli` con la versión
observada de `codex --version` cuando el motor es Codex, y el `servidor` con
nombre/versión que el servidor MCP reportó en su `initialize`); el manifiesto
`*-manifiesto.json` conserva pin, definiciones de brazos, versiones y preflights.

**Preflight por brazo (exige una llamada MCP real).** Antes de aceptar un brazo para
la corrida, el comparador conecta y ejecuta una llamada MCP real y barata declarada como
`sonda` del brazo (`diagnostico` para `mcp-uruguay`, `list_modules` para `uruguay-mcp`).
Con Codex la sonda atraviesa `codex exec` con la configuración efectiva, así el caso
«MCP tool call requires approval, but approval policy is never» se ve **antes** de
gastar las preguntas: el brazo queda `conectado: false` con motivo `preflight: …`, no
produce filas y la comparación sigue con los demás. Conectar o listar herramientas no
cuenta: sin la llamada exitosa no hay aceptación. Cuesta una llamada real por brazo
stdio por corrida (con Codex, un turno del modelo). El corte por cuota agotada durante
el preflight corta la corrida con la misma señal (código 3).

**Diagnóstico derivado por fila (no cambia `clase`).** `diagnostico_herramientas`
distingue: `permisos_cliente` (un error de herramienta fue un rechazo de permisos, como
el texto real del incidente), `sin_llamada` (se abstuvo sin llamar herramientas: no
prueba cobertura del servidor) y `cobertura_servidor` (se abstuvo con llamadas: el hueco
es del servidor). El brazo `sin` no tiene herramientas por definición: su abstención queda en
None. `contaminado` marca los intentos del brazo `sin` que usaron cualquier herramienta
nativa o builtin (el caso `list_mcp_resources`); el resumen los reporta
(`contaminadas=…`) y los saca de los denominadores de aciertos: una línea base
contaminada no valida nada.

### Estado de los brazos

Por defecto se ejecutan los brazos activos del panel. `okfn-uruguay` tiene
`activo: false`: probadas / y /mcp el 2026-12-06: no conectan; endpoint real sin ubicar.
Se puede forzar explícitamente con `--brazo okfn-uruguay`, también con `--listar`.
No se proponen otras rutas y la URL conservada no está validada.

`uruguay-mcp` se ejecuta tal como lo publica su autor, sin adaptaciones ni ayuda
adicional. `--listar` confirmó el 2026-12-06 que ofrece 5 herramientas de entrada:
`call_tool`, `discover_tools`, `execute_batch`, `list_modules` y `plan_query`.
Es un despachador: ese conteo no es el de las capacidades internas. Su resultado
depende de que el modelo use `discover_tools`; un modelo pequeño puede penalizarlo.

## Agregar una pregunta

1. Debe ser una pregunta que alguien haría de verdad, no una instrucción de qué herramienta usar.
2. La cifra debe salir de la fuente oficial, con `url` y `cita`. Si no hay fuente, la pregunta no entra.
3. La fuente queda **anclada**: se guarda el documento en `evals/fuentes/` y se anota su `sha256` y
   un literal que esté en él (ver «El anclaje a la fuente»).
4. Al conjunto `reservado` va más o menos una de cada tres.
5. `tests/test_evals.py` comprueba que esté completa y que las herramientas que nombra existan.
6. `tests/test_anclajes.py` comprueba que el ancla esté bien, sin salir a internet.
7. Una trampa lleva además `ejemplos` (ver «Cómo se corrige una trampa»), y su regla se comprueba en la fuente antes de
   escribirla.

## Qué se verificó en el endurecimiento (2026-12-06)

Verificado **offline, sin inferencia real ni servidores reales** (quota de ChatGPT agotada,
Ollama cloud sin saldo; todo contra ejecutables y servidores falsos): suite completa del
proyecto sin la marca `red`, con `ruff check` y `ruff format --check` limpios. Cubre:
entorno mínimo aislado y sin filtrar claves del padre (codex y stdio), entrega del env del
brazo por environment + `env_vars` (nombres en argv, valores nunca), pines y registro de
identidad (filas, JSON, manifiesto), corte de cuota agotada sin reintentos con código 3 y
reanudación posterior, backoff solo para throttling (Retry-After incluido), cancelación real
de la petición HTTP (socket cerrado, retorno rápido), plazos de conexión/list_tools y de
`--listar`, recuperación de prefijo JSONL con cola dañada y rechazo de corrupción interior,
manifiesto de experimento con validación en `--reanudar`, preflight con llamada MCP real
(fake in-process y a través de `codex exec` falso) con el texto real del incidente de
aprobación, y campos derivados `diagnostico_herramientas`/`contaminado` con sus conteos.

No se verificó contra servicios reales (implícito en la restricción de esta tarea): la
respuesta real de cuota de Ollama/ChatGPT y su texto exacto (los patrones cubren las formas
conocidas; un texto nuevo caería en el throttle/reintento), ni que la versión instalada de
Codex acepte `env_vars` con `--strict-config` — si no lo hace, el preflight falla en visible
con ese error. La efectiva de los servidores vía `initialize` se registra cuando el cliente
SDK la expone; en Codex no está disponible en los eventos y queda como null.
