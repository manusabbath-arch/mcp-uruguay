# Fase 1 · Onboarding y contrato de datos

Objective: the code-side items of Phase 1 of the "madurez técnica a primeros usuarios" plan (plan file lives outside the repo, in the owner's Downloads).
Branch: `agente/fase1-onboarding` (worktree `../mcp-uruguay-worktrees/fase1-onboarding`). Delivery: `exception-ok` — integrated locally with `scripts/sesiones.py integrar`, no PR; push is the owner's decision.
Test runner: `uv run --with pytest --with-editable . pytest` (network tests excluded by default).

## Specs

- S1. Onboarding guide. Plan text: "Guía “Conectá mcp-uruguay” con capturas para Claude (web y Desktop), ChatGPT y Mistral. Para cada cliente: plan necesario, pasos, fricciones conocidas (en ChatGPT, plan pago y modo desarrollador) y 3 preguntas de prueba." Screenshots must be taken by the owner (assumption: the agent cannot sign in to those clients); the guide marks where each one goes.
- S2. New tool. Plan text: "Herramienta `que_puedo_consultar(perfil)` con los perfiles escribano, contador, periodista e investigador: devuelve las herramientas y 3 preguntas modelo para cada uno." Assumption: it is published in the remote instance too ("Un solo camino de entrada para no técnicos: la URL remota"), and lists only tools that the server answering the call actually exposes.
- S3. Profile pages. Plan text: "Dos páginas por perfil (escribano y contador) con 5 tareas reales resueltas paso a paso, y lo que el servidor no hace."
- S4. Hallway test. Plan text: "Prueba de pasillo: una persona no técnica conecta el servidor sin ayuda mientras la mirás. Anotar dónde se traba." Owner's task; out of the agent's reach.
- S5. Per-observation contract. Plan text: "Agregar los campos a las 22 herramientas del remoto; los que la fuente no informa van a `faltantes`, como ya hace el bloque de procedencia." Fields: `periodo`, `valor` ("El número tal como lo publica la fuente"), `unidad`, `estado` ("Provisorio, definitivo o revisado"), `fecha_publicacion`, `url_fuente`, `claim_id` ("(Fase 3)", not in this phase).
- S6. Plan text: "Documentar el contrato en `CONTRATO.md` y versionarlo (v1.0), como hace bcb-br-mcp con su bloque de proveniencia."
- Gate (plan): "la prueba de pasillo sale en menos de 10 minutos y las 22 herramientas devuelven el contrato completo."

## Tasks

| ID | Specs | Route | Status | Commit |
|---|---|---|---|---|
| T1 | S2 | inline | done (tests/test_perfiles.py RED by ImportError, then 13 green) | 8d243f1 |
| T2 | S5, S6 | inline | done (tests/test_contrato_datos.py RED by ImportError, then 30 green; real-source probe of 22 tools) | 3aa5d66 |
| T3 | S1, S3 | delegated (parallel unit, disjoint docs surface) | done; screenshots pending (T4) | 7dd6b0d |
| T4 | S4, S1 screenshots | owner | pending | |

## Log

- L1 (2026-12-18, user): "me gustaria que trabajes en los puntos del plan que no estan hechos, entiendo que la fase 1 aun esta pendiente, 0 y 2 entiendo que se hicieron"
- L2: Phase 0 and the criteria part of Phase 2 are done in local main (memory note); what remains of them is the owner's (push, Release, deploy, UptimeRobot, OKFN mail, pilots). Phase 3 (claim_id, benchmark) is out of scope for this request.
- L3: Design for S5: a new response key `observaciones`, a list of `{periodo, valor, unidad, estado, fecha_publicacion, url_fuente, faltantes}`, attached in `servidor._con_procedencia` from a per-tool spec in `src/mcp_uruguay/observaciones.py` (same pattern as `contrato.ESPECIFICACIONES`). `valor` only carries numbers the source publishes; values the server computes (pesos constantes, adjusted rent) are not observations. Tools without published numbers (validar_documento, feriados, semana, catalog search) return an empty list with the reason in a top-level note of the spec. Published in the output schema only for remote tools.
- L4: Mapping the 22 remote shapes showed most values are server aggregates (daily means, monthly averages, counts), not numbers "tal como lo publica la fuente", and some responses carry hundreds of values (clima up to 400 days x 3 variables). Copying each value with its 6 fields would multiply response size. Proposed alternative: series-level descriptors (SDMX-style attributes) that point to where values live (`valores_en: "meses[].promedio"`, `periodos_en: "meses[].mes"`) plus unidad, estado, fecha_publicacion, url_fuente, `calculo` (how a derived value was obtained) and faltantes. Asked the owner to choose (architecture of a versioned public contract).
- L5: Full suite after T1: 6 failures, all count/manifest drift from the new tool; fixed and the 8 affected files re-run green (304 passed). Docs worker: tests/test_docs.py failed only for the same drift; four questions used future dates (2027) and were moved to past dates by the parent.
- L6 (2026-12-18, user): "Por serie"
- L7: T2 implemented as `contrato_datos` {version 1.0, series[], sin_valores?} in src/mcp_uruguay/contrato_datos.py, wired in servidor._con_procedencia, declared in cache.Procedencia, published only for the 23 remote tools. Real-source probe: every series path resolved to values on live data (recursos_catalogo not called; it has no series). Payload: clima 10 days 3.119/42.173 chars (7%), cotizacion 23%, remision_leche 43% (four series repeat the same faltantes). tools/list +874, nucleo +234. Lint fix for a long line committed in 8d243f1 went in 465d0c3.
