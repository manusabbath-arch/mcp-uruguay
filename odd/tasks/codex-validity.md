Codex development evaluation validity repair; base f1c3fd9, branch task/M-1206-210030.
Delivery: one local commit, never push. Runner: /tmp/cmp-venv/bin/python -m pytest (offline).

## Specs
S1: "In evals/motor_codex.py make MCP calls of the injected arm server approvable without enabling shell or web"; local CLI/schema evidence; no dangerous bypass flags.
S2: "For the 'sin' arm, disable codex's built-in MCP resource tools if configurable; if not possible, record 'herramientas_builtin_usadas' per row so it is declared, and say so."
S3: "Add a derived, reporting-only field or summary line that separates, on behaviour questions, 'se abstuvo (SIN DATO)' from 'dio un valor sin avisar', WITHOUT changing 'clase' or the verifiers."
S4: "If the harness has an attempts flag (rows carry 'intento'), use it"; report per-question agreement. Existing --repeticiones is available.
S5: "Offline tests, ruff format/check, full offline suite, one commit."
S6: "Re-run the development set with --motor codex --modelo gpt-5.6-luna, arms sin, mcp-uruguay, uruguay-mcp, one foreground command per arm, 3 attempts each if (4) allows, --timeout-pregunta 300, saving under /home/mamba/despacho/results/M-1206-DEV-codex-v2/<arm>. Stop and report if ChatGPT/codex hits a usage limit; no retry loops."
S7: "REPORT per arm: counts of correcta/abstencion/incorrecta/trampa_no_detectada(+split), tool calls, tool errors with verbatim top error texts, tokens, seconds, per-question agreement across attempts, the failed ids with expected vs given, whether sin still used builtin tools, and whether uruguay-mcp now works (and if errors remain, their causes classified: model misuse / server failure / harness). Honest wording: another model and harness, not comparable with Claude."
S8: "Do not touch evaluar.py, preguntas.json or verifiers; do not run the reserved set; do not enable okfn-uruguay; do not read ~/.codex/auth.json."

## Tasks
T1 S1-S5,S8 inline implementation; delegated read-only local config map (evidence budget); pending. Risk: item 2 (narrow per-server tool approval). RED: 3 reporting/limit tests failed as expected.
T2 S1-S5,S8 independent read-only verification after own checks; pending.
T3 S6-S8 inline foreground runs and report; pending. One local commit after checks, no publishing.

## Log
L1: User authorized fixing the Codex validity defects and development-only repeated evaluation with the exact constraints quoted in Specs. Original full request is retained in the conversation; follow all seven numbered tasks.
L2: Initial tree clean at f1c3fd958acfb5403816427c82845d5e532e32b4, identical to task/M-1206-195553. Own isolated worktree confirmed by sesiones.py comprobar. Codex 0.173.0; exec and root help inspected. Existing --repeticiones defaults to 1 and rows contain intento; no new attempts flag needed.
L3: One new regression test file written before this tracking document (process deviation); no source changed yet. Tests reproduce missing behavior split/agreement and failure to stop after subscription usage limit.
