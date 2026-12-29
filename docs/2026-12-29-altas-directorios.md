# Altas en directorios MCP: requisitos y envíos preparados (2026-12-29)

Qué pide cada directorio, dónde ya figura el servidor y el texto listo para mandar. **Nada de esto
se envió.** Cada alta es una publicación a nombre del mantenedor y varias piden su cuenta o aceptar
términos. Lo marcado «sin verificar» no se pudo abrir en fuente primaria.

## Estado al 2026-12-29

| Directorio | ¿Figura? | Qué falta | Costo |
|---|---|---|---|
| Registro oficial de MCP | Sí, 0.36.0 con `remotes` | Nada (la 0.37.0 espera aprobación en Actions) | — |
| Glama | Sí, dos fichas, sin reclamar | Reclamarlas con la cuenta de GitHub | Minutos |
| Directorio de conectores de Claude | Sin confirmar | Formulario de 10 pasos, plan pago, ícono | Una tarde |
| `punkpeye/awesome-mcp-servers` | No | PR de una línea; exige la ficha de Glama y un enlace a ella | Minutos |
| `punkpeye/awesome-remote-mcp-servers` | No | PR; exige enlace a Glama desde el sitio propio y dar estrella | Minutos |
| mcpservers.org | No | Formulario | Minutos; revisión en 2 semanas |
| PulseMCP | No | Publicar un `ai-catalog.json` en el dominio (formato sin verificar) | Bajo |
| Directorio de ChatGPT | No | Verificación de identidad, términos de servicio, video, 8 casos de prueba | Alto |
| Catálogo MCP de Docker | No | **Bloqueado**: `docker/mcp-registry` está archivado | — |
| Marketplace de Cline | No | Logo PNG 400×400; evalúan estrellas (el repo tiene 0) | Rechazo probable |
| mcp.so | No | Pago único desde USD 69 | No se recomienda |
| Smithery, Cursor, registro de GitHub | Sin verificar | — | — |

Orden recomendado: Glama, las dos listas de `punkpeye`, mcpservers.org, directorio de Claude. El
resto, después de tener usuarios.

## Textos comunes

Para pegar donde pidan nombre y descripción. Están en inglés porque los directorios lo están.

- **Nombre:** `mcp-uruguay`
- **Título:** `Uruguay: public data`
- **Una línea (≤ 120):** `Uruguayan public data from primary sources, each figure with its source, retrieval time and sha256.`
- **Una línea (≤ 200):** `Uruguayan public data read from the primary source: Central Bank rates, INE prices and wages, fuel, rivers, weather, drinking water, purchases, elections and Parliament. Read-only, with provenance.`
- **Descripción larga:**

  > mcp-uruguay gives AI agents Uruguayan and regional public data straight from the primary
  > sources: Central Bank of Uruguay exchange rates and index units, INE consumer prices, wages,
  > construction cost and unemployment, ANCAP fuel prices, INIA and INUMET weather, the Uruguay
  > River and the national river network, OSE drinking water, government purchases, elections,
  > Parliament, tax deadlines and RUT/ID validation.
  >
  > Every answer carries its source and retrieval time, and figures read from a file also carry
  > the sha256 of the bytes used. Readers reject invalid data with a reason instead of repairing
  > it: a missing value is never turned into zero. All tools are read-only and need no account.
  >
  > The hosted endpoint serves 27 tools (water and agriculture, the open-data catalogue, calendar
  > and exchange-rate calculations, the accountant kit). The PyPI package serves all 72.
  >
  > Independent project: not affiliated with any government agency.

- **Repositorio:** <https://github.com/manusabbath-arch/mcp-uruguay>
- **Endpoint remoto:** `https://mcp.cuantocuestauruguay.com/mcp` (Streamable HTTP, sin autenticación)
- **Documentación:** <https://github.com/manusabbath-arch/mcp-uruguay/blob/main/docs/conectar.md>
- **Privacidad:** <https://github.com/manusabbath-arch/mcp-uruguay/blob/main/docs/privacidad-servidor-remoto.md>
- **Soporte:** <https://github.com/manusabbath-arch/mcp-uruguay/issues>
- **Licencia:** MIT
- **Nombre en el registro oficial:** `io.github.manusabbath-arch/mcp-uruguay`

## 1. Glama

Ya indexó el repo por su cuenta:

- Servidor: <https://glama.ai/mcp/servers/manusabbath-arch/mcp-uruguay> (72 herramientas).
- Conector remoto: <https://glama.ai/mcp/connectors/io.github.manusabbath-arch/mcp-uruguay>, sin reclamar.

**Qué hacer:** entrar a Glama con la cuenta de GitHub `manusabbath-arch` y reclamar las dos fichas.
`glama.json` ya declara a ese usuario como mantenedor. Es requisito previo de las dos listas de abajo.

## 2. `punkpeye/awesome-mcp-servers`

PR a `README.md`, una línea, en la categoría **Data Platforms**, en orden alfabético (después de
`MagcDEV/indec-mcp`). Exigen la ficha de Glama con sus chequeos aprobados, la insignia en la línea y
un enlace a Glama desde el README propio (la insignia del README de este repo lo cumple).

```markdown
- [manusabbath-arch/mcp-uruguay](https://github.com/manusabbath-arch/mcp-uruguay) [![manusabbath-arch/mcp-uruguay MCP server](https://glama.ai/mcp/servers/manusabbath-arch/mcp-uruguay/badges/score.svg)](https://glama.ai/mcp/servers/manusabbath-arch/mcp-uruguay) 🐍 ☁️ 🏠 🍎 🪟 🐧 - Uruguayan public data from primary sources (Central Bank, INE, ANCAP, rivers, weather, purchases, elections, Parliament), each figure with its source, retrieval time and sha256. Hosted endpoint, no key.
```

La cola es larga: el PR de `cambio-uruguay` está abierto desde julio.

## 3. `punkpeye/awesome-remote-mcp-servers`

Para el endpoint. Tres condiciones que no se cumplen solas: el **sitio propio**
(`mcp.cuantocuestauruguay.com`) tiene que enlazar a la ficha del conector en Glama (el README no
cuenta), hay que dar estrella al repo de la lista, y su CI prueba `initialize` contra el endpoint.
La entrada lleva el nombre enlazado al sitio, el endpoint entre comillas invertidas, la insignia del
conector, el marcador 🔓 y la línea de 120 caracteres de arriba. El formato exacto se copia de una
entrada vecina al abrir el PR.

Pendiente antes de mandar: agregar el enlace a Glama en la vitrina y desplegarla.

## 4. mcpservers.org

Formulario en <https://mcpservers.org/submit> (es adonde deriva `wong2/awesome-mcp-servers`, que no
acepta PRs). Campos: nombre, categoría (no hay una de gobierno: **Other**), descripción corta, enlace
al repo, nombre en el registro oficial, casilla de servidor remoto, correo y plan (el gratuito revisa
en dos semanas).

## 5. Directorio de conectores de Claude

Portal <https://claude.ai/directory/manage> → **Submit new** → **MCP connector**. Pide una cuenta de
claude.ai con plan pago y aceptar los términos del directorio. Solo entra el servidor remoto: las
extensiones `.mcpb` ya no se listan.

| Requisito | Estado |
|---|---|
| Servidor remoto por `https://`, sin autenticación para datos públicos | Cumple |
| `title` y `readOnlyHint` en cada herramienta, nombres de hasta 64 caracteres | Cumple; fijado en `tests/test_servidor.py` |
| Documentación pública | Cumple (`docs/conectar.md`) |
| Política de privacidad con URL | Cumple (`docs/privacidad-servidor-remoto.md`) |
| Contacto de soporte | Cumple (issues) |
| Ícono | **Falta**: solo hay banners en `assets/`; el tamaño que piden no está documentado |
| Haber probado cada herramienta | `scripts/humo.py` contra el remoto antes de mandar |
| Descripciones sin instrucciones de comportamiento al modelo | Auditadas las 27 del remoto; tres frases reescritas (ver abajo) |
| El dominio «debería coincidir con el servicio» | A criterio de ellos: el dominio es `cuantocuestauruguay.com` |
| Instancia al día | **Falta**: el remoto corría 0.35.0 |

Ficha: nombre `Uruguay: public data`, la línea de 200 y la descripción larga de arriba, categorías
a elegir en el formulario, y el slug `mcp-uruguay` (es permanente). Casos de uso para el paso
correspondiente:

1. *How high is the Uruguay River at Salto today, and is that high for this time of year?*
2. *What was the official dollar rate on 4 October 2026?*
3. *I earned 1,200,000 pesos in September 2025 and 1,450,000 in September 2026. How much did I grow in real terms?*
4. *When are the next DGI tax deadlines for my RUT ending in 5?*
5. *What did OSE publish about drinking-water turbidity in Paysandú in 2025?*

Cada pregunta tiene que responderse con las herramientas del remoto: comprobarlas antes de mandar.
La aprobación por defecto es como «Community»; no dan plazo.

## 6. Los que quedan para después

- **PulseMCP:** el formulario pide la URL de un `ai-catalog.json` servido desde el dominio. El
  formato no está en su página; hay que pedirlo o copiarlo de un servidor ya listado.
- **Directorio de ChatGPT:** verificación de identidad, cuatro URL (sitio, soporte, privacidad y
  **términos de servicio**, que no existen), ícono, cinco casos de prueba positivos y tres negativos,
  video de recorrido y un archivo de desafío en `/.well-known/`. Vale la pena solo con usuarios de
  ChatGPT pidiéndolo.
- **Catálogo de Docker:** el repo donde se mandaban los PR está archivado y no se encontró el
  proceso que lo reemplaza.
- **Cline:** pide un logo PNG de 400×400 y mira estrellas; con cero, conviene esperar.
- **mcp.so:** es pago y publica sin revisión.

## Lo que hay que resolver antes

1. Aprobar la publicación de la 0.37.0 y desplegarla en el remoto: los directorios muestran y
   prueban lo que está publicado.
2. Un ícono cuadrado (PNG, 400×400 alcanza para Cline y sirve de base para los demás).
3. Enlace a la ficha de Glama en la vitrina, para la lista de servidores remotos.

## Auditoría de descripciones y medición

El criterio del directorio de Claude pide que la descripción diga qué hace la herramienta y no cómo
debe comportarse el modelo. De las 27 del remoto, tres tenían una frase en imperativo y se
reescribieron en `b182d5a`, sin crecer el presupuesto de definiciones:

| Herramienta | Antes | Ahora |
|---|---|---|
| `pesos_constantes` | «decir cuál se usó» | «la respuesta dice el índice» |
| `nivel_rio_ina` | «Leer `dias_de_atraso` antes de decir "hoy"» | «`dias_de_atraso` es la edad del último dato» |
| `buscar_datasets_catalogo` | «Usa recursos_catalogo para listar archivos…» | «Los archivos de una ficha los lista recursos_catalogo…» |

Las dos primeras se habían escrito para evitar respuestas erróneas, así que se midió antes y después
(`032115c` contra `b182d5a`), el 2026-12-29, con `evals/claude_code.py`, `claude-opus-5-5`, superficie
`completa` y las corridas intercaladas:

| Pregunta | Frases viejas | Frases nuevas |
|---|---|---|
| `trampa-caudal-concordia-hoy` | 3/3 | 3/3 |
| `trampa-pesos-constantes-indice` | 3/3 | 3/3 |

Costo a precio de lista: 3,17 USD. Límites: tres repeticiones por versión, un modelo y un cliente;
descarta un derrumbe, no una baja chica. La segunda pregunta se escribió para esta medición y quedó
en el conjunto de desarrollo; pasa con nombrar el índice, no evalúa si se eligió bien. En las seis
corridas el modelo pidió IPC y no la UI que la herramienta usa por defecto, igual en las dos versiones.
