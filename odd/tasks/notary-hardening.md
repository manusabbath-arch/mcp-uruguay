# Notary workflow hardening
Delivery baseline: `8f3a820` (remote 0.22.0); original verified implementation: `c6f229e`, based on `1547a07`.
Delivery: three review branches, feature-branch-chain; no PR, main push, release or installation change. Runner: `uv run --frozen --extra test pytest`.

## Specs

S1. "podes continuar segun mejor recomiendes": fix the two reproduced audit failures. Limit the current-month UI series to the requested dates through today; officially prepublished values must not enter a through-today mean. Reject non-finite input or unrepresentable monetary results with a valid MCP tool error rather than a success response containing null numeric fields. Preserve historical results, existing input/output schemas and documented rounding. Acceptance: deterministic RED before each fix, then GREEN through the public MCP interface, with unchanged ordinary sibling operations.

S2. "avanza en profundidad": add regression coverage, preserve meaningful annual holiday provenance and document the established notary limitations: monthly versus daily UI, rounding, address ambiguity, nonjudicial calendars, coverage of laws and limits of arithmetic document validation. Do not change identifier normalization, invent judicial rules, require new geocoder arguments, or remove useful local stdio diagnostics. Acceptance: annual holiday period reflects the requested year; supported existing provenance and tool-definition budget tests pass; examples do not claim registry or legal verification.

S3. "si es necesario hacer commit y push podes hacerlo"; "podes avanzar segun mejor recomiendes te doy el ok para la autenticacion https de git": publish three chained review branches to `https://github.com/manusabbath-arch/mcp-uruguay.git` using the configured HTTPS Git authentication. Preserve existing verified commits and all other sessions. Adapt the delivery to remote baseline 8f3a820 in a new owned worktree rather than forcing or rewriting existing history. Include tests and docs in each unit; verify the new combined candidate and installed wheel, then atomically push only explicitly named branches and read back their exact SHAs. Do not change remote main, open PRs, create tags/releases, or change the user's MCP installation.

## Tasks

T1 | S1 | delegated, original implementation completed | commit: 39f5907 | cutoff unit; Risk: item 3 (shared BCU series).
T2 | S1 | delegated, original implementation completed | commit: 2f85716 | finite numeric unit; Risk: item 3 (monetary contract).
T3 | S2 | inline, original implementation completed | commit: fad2424 | holiday provenance and docs; Risk: item 3 (provenance contract).
T4 | S1-S3 | original local checks completed | commit: c6f229e | independently reviewed at 69d6d62; final code unchanged, integrated locally, not pushed.
T5 | S1-S3 | inline + independent verifier | checking | port the same three behavior units to 8f3a820, verify each review boundary and combined wheel, publish three named branches and read back SHAs. No source writer delegation needed: existing fixes are understood; no new feature is added.

## Log

L1. Original implementation request, verbatim: "podes continuar segun mejor recomiendes, si es necesario hacer commit y push podes hacerlo, avanza en profundidad"
L2. Historical evidence is preserved in the original task document at c6f229e and its Engram history: baseline 633 tests; original fixed state 670 tests, 23 deselected, 2 subtests; lint/format and installed-wheel stdio passed; independent review at 69d6d62 had no blockers. Original commits remain untouched. The cutoff fix does not add schema fields or change raw cached XML; monetary guards include final percentage multiplication. No reserved evaluation questions may be read or changed.
L3. HTTPS/delivery approval, verbatim: "podes avanzar segun mejor recomiendes te doy el ok para la autenticacion https de git"
L4. Read-only preflight found remote main 8f3a820 does not contain c6f229e and advanced independently to 0.22.0. merge-tree reported conflicts in monedas.py, README and CHANGELOG. Another session advanced local main independently too; no shared checkout, unrelated worktree, remote main or existing commit will be modified. HTTPS ls-remote/fetch succeeded without printing credentials.
L5. Created owned worktree/branch review/notary-finite from origin/main 8f3a820; comprobar passed in that worktree. New baseline: uydatos 0.22.0; 868 passed, 23 deselected, 2 subtests. Review slices will be finite guards, UI cutoff, then provenance/guidance/task evidence. Intended parent chain: 8f3a820 -> review/notary-finite -> review/notary-ui-cutoff -> review/notary-guidance. Each branch push must be non-forced; a conflicting pre-existing remote ref blocks publication rather than being replaced.
L6. Ported numeric guards without overwriting the new _ui_promedio optimization, negative-amount validation, date ordering or new upstream features. RED on 0.22.0: 7 failed, 10 passed; GREEN plus neighbors: 91 passed. Slice review/notary-finite: 1bec498, 375 added/5 removed (380 authored lines).
L7. Cutoff port RED: 9 failed, 7 passed; GREEN plus neighbors: 87 passed, 2 subtests. Slice review/notary-ui-cutoff: 50c590f, 287 added/1 removed (288 authored lines). The original provenance schema and cache recorder are unchanged.
L8. Annual holiday port RED: 1 failed, 3 passed. Combined new regressions plus provenance: 131 passed. Lint/format: passed, 76 files. Existing 0.22.0 README/CHANGELOG content remains intact; only notary guidance and unreleased corrections are added. Source files and package dependency/version declarations are not replaced with their old-branch copies.
