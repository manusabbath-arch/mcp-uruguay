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

`guiado` imita a un cliente que muestra las instrucciones y deja leer recursos; cuánto de eso hace un
cliente real depende de cada uno. Cada intento guarda `recursos_leidos`, y `leer_recurso` cuenta en
`llamadas`. **Los 5 prompts no se evalúan**: los elige el usuario, no el modelo.

Contra `con`, `guiado` mide las dos cosas juntas. Para medir un cambio en las instrucciones o en un
recurso, correr `guiado` antes y después del cambio.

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
   atrasada.
3. **Correr el conjunto reservado al menos tres veces** (`--repeticiones 3`). Una corrida sola tiene ruido.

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

### Cuánto cuesta (estimado, sin medir)

Las 31 herramientas ocupan unos 7.400 tokens y viajan en cada turno. Con `claude-opus-5-5` (US$ 4 por
millón de tokens de entrada y US$ 20 por millón de salida), y antes de descontar la caché de prompts que
el script activa:

- **con el servidor**: unos 4 turnos de unos 11.000 tokens de entrada y unos 3.000 de salida, alrededor
  de **US$ 0,25 por pregunta**;
- **sin el servidor**: alrededor de **US$ 0,05 por pregunta**;
- **las 33 preguntas, en los dos modos**: alrededor de **US$ 10**.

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
El adaptador Ollama ya limita cada operación HTTP a 180 segundos; el nuevo plazo
total también cubre las herramientas, que antes no tenían un límite del comparador.
La cancelación local no garantiza que el servidor remoto interrumpa su trabajo.

Ollama reintenta HTTP 429, HTTP 5xx y conexiones reiniciadas hasta cinco intentos
por petición, con esperas de 5, 15, 45 y 90 segundos. Respeta `Retry-After` (segundos
o fecha HTTP) cuando exige una espera mayor. El plazo de la pregunta también
incluye estas esperas. Si se agotan los intentos, guarda una fila `error_motor`
con el motivo y sigue con la siguiente pregunta; el resumen cuenta estos errores
aparte y los excluye del denominador de aciertos. `reintentos_429` registra las
esperas iniciadas por 429 y `textos_herramientas` conserva las respuestas del servidor.

Cada intento terminado se agrega y sincroniza a disco en un `.jsonl` junto al
JSON final, que conserva su estructura. Para continuar una corrida interrumpida,
repetir sus filtros, modelo y repeticiones agregando `--reanudar RUTA.jsonl`:
omite las combinaciones brazo/pregunta/intento ya guardadas, incluso errores, y
genera el JSON completo junto al parcial. No duplica filas. Rechaza parciales
ilegibles, incompatibles o con intentos duplicados; no descarta líneas dañadas.
La reanudación conserva el gasto estimado de las filas anteriores para el tope.

### Motor Codex (prototipo con suscripción ChatGPT)

Usa el inicio de sesión propio de `codex exec`, sin extraer credenciales ni exigir
una clave API. Requiere una versión que admita `--ignore-user-config`, `--ignore-rules`
y `--ephemeral` (probado con 0.173.0), y un `--modelo` aceptado por la cuenta:

```sh
/tmp/cmp-venv/bin/python evals/comparar.py --motor codex --modelo gpt-5.6-luna \
  --brazo sin --brazo mcp-uruguay --id ipca-brasil-2024 --conjunto todos
```

Solo admite brazos `sin` y `stdio`; inyecta `mcp_servers.brazo.command/args/env`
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
No se encontró una opción para desactivar las herramientas nativas de recursos MCP
en esa versión. Cada fila declara `herramientas_builtin_usadas` (incluidas llamadas
vacías a descubrimiento); `sin` no se debe llamar una línea base pura sin herramientas
si ese campo no está vacío. `errores_herramienta_detalle` conserva los textos de error.

`--repeticiones N` (1 por defecto) repite cada pregunta con el mismo modelo, esfuerzo
y configuración; no se establece una semilla porque este motor no ofrece esa opción.
`acuerdo_por_pregunta` informa la proporción modal de clases y de respuestas finales
exactas por separado. Un acuerdo de clase no implica acuerdo en el valor dado.
`detalle_comportamiento` es un desglose informativo: `aviso_correcto`, `se_abstuvo`
(SIN DATO sin detectar la advertencia requerida), `dio_valor_sin_avisar` o
`sin_respuesta`. No cambia `clase` ni el verificador. Los errores de motor quedan aparte.
Ante un límite de uso Codex/ChatGPT se guarda la fila fallida, se corta la corrida
sin reintentar y se sale con código 3 (`cortado_por_limite_uso: true`).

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
3. Al conjunto `reservado` va más o menos una de cada tres.
4. `tests/test_evals.py` comprueba que esté completa y que las herramientas que nombra existan.
