# Qué aprender de otros servidores MCP de datos públicos (2026-12-29)

Relevamiento de `eduair94/ine-uruguay-mcp`, doce servidores comparables, la especificación MCP
2026-07-28, el registro oficial y las guías de diseño de herramientas, contrastado con este repo en
`9a0c121` (0.37.0). Lo marcado «no verificado» no se abrió en fuente primaria.

## Conclusión

Casi todo lo que los pares hacen bien ya está acá: anotaciones, salida tipada, `server.json`,
`.mcpb`, instancia remota sin cuenta, superficie `nucleo`, módulos, corrida semanal contra las
fuentes, publicación por OIDC, evals con trampas. En procedencia este servidor va adelante: ninguno
de los relevados publica hora de descarga ni hash. Lo que falta está del lado de distribución,
prueba pública y canal de reporte.

## Qué hace cada uno y qué se tomó

| Repo | Práctica | Acá |
|---|---|---|
| `eduair94/ine-uruguay-mcp` | PR semanal cuando cambia el catálogo de la fuente | Equivalente: `tests.yml` semanal abre un issue |
| `eduair94/ine-uruguay-mcp` | Tabla «Alternativas» fechada | Agregada al README en esta tanda |
| `eduair94/ine-uruguay-mcp` | Planillas ilegibles listadas como pendientes con motivo | Ya es la regla: rechazar con motivo |
| `eduair94/ine-uruguay-mcp`, `es-ine/mcp` | Cinco herramientas en cadena con orden forzado | No se adopta: [medido](2026-12-13-comparacion-ine.md), 5,2 llamadas y el doble de tokens |
| `datagouv/datagouv-mcp` | URL remota al principio y pasos por cliente | Ya estaba; se sumaron Cursor y VS Code |
| `ondata/ckan-mcp-server` | Registro oficial, `manifest.json`, skills | Ya estaba |
| `ondata/ckan-mcp-server` | Registros de llamadas reales como banco de evaluación | No se adopta: la telemetría no guarda argumentos |
| `stefanoamorelli/sec-edgar-mcp` | Evals programadas con resultado visible | Pendiente de decisión (cuesta correr modelo) |
| `github/github-mcp-server`, `lzinga/us-gov-open-data-mcp` | Superficie acotada por defecto | Existe `nucleo`; el valor por defecto sigue siendo `completa` |
| `open-mexico/mcp` | `/llms.txt` y salud en la instancia remota | `/health` existe; `/llms.txt` no |

Lo que el README de `ine-uruguay-mcp` dice de este proyecto («sólo stdio», sin IPC, salarios ni
empleo del INE) quedó viejo: hay instancia remota y lectores de IPC, salarios, construcción,
desempleo y censo.

## Auditoría contra estándares

| Requisito | Origen | Resultado |
|---|---|---|
| Título por herramienta | Directorio de conectores de Claude | Cumple las 72; fijado en `tests/test_servidor.py` |
| Nombre de hasta 64 caracteres, solo `[A-Za-z0-9_.-]` | Directorio de Claude y especificación | Cumple; mismo test |
| `readOnlyHint` en todas | Directorio de Claude | Cumple; ya tenía test |
| Errores con indicación de qué hacer | Guía de Anthropic | Cumple: el sobre de `errores.py` lleva `codigo` y `sugerencia` |
| Descripciones sin instrucciones de comportamiento al modelo | Directorio de Claude | No auditado: requiere leer las 72 con criterio |
| Atestaciones PEP 740 en PyPI | PyPI | Los 84 archivos publicados hasta la 0.36.0 tienen `provenance: null`. `publicar.yml` ya las genera; falta comprobarlo en la próxima publicación |
| Salud de la instancia remota | Práctica de pares | `/health` responde 200 |
| Versión de la instancia remota | — | Corría 0.35.0 con el repo en 0.37.0 |
| Server Card (SEP-2127) | Extensión beta | No hay; opcional |

## Quedan para decidir

- Avisar al autor de `ine-uruguay-mcp` que su tabla está desactualizada.
- Altas en directorios donde no figura: catálogo MCP de Docker, PulseMCP, mcp.so, listas
  «awesome-mcp» y el directorio de conectores de Claude.
- Activar el reporte privado de vulnerabilidades del repo (hoy desactivado) antes de anunciar un
  canal de seguridad.
- Desplegar 0.37.0 en la instancia remota.
- Publicar un resultado con y sin servidor en el README, y M6 con el valor por defecto de la
  superficie: los dos necesitan correr modelo.

## Descartado

- Catálogo genérico del INE y flujo de pasos con estado por sesión (medidos, más caros).
- DCAT, PROV-O, SDMX y Frictionless: sin un consumidor que los pida, no pagan el mantenimiento.

## No verificado

Requisitos de Smithery, PulseMCP y mcp.so; el enlace de instalación de Cursor; que los comandos
`code --add-mcp` del README funcionen en un VS Code real (salen de su documentación, no de una
prueba); el 403 que `ine-uruguay-mcp` atribuye al módulo INE de `Ellweb3/uruguay-mcp`.
