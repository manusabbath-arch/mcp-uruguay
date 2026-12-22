# compras_estado: duplicates, split awards and impossible records (plan C1-C3)
Objective: stop `compras_estado` from inflating totals (stage 1 of the 2026-12-21 plan, compras part); branch agente/duplicados-compras, baseline 280d51e.
Delivery: ask-on-risk; no push, tag, release or installation change. Runner: uv run --extra test pytest. Forecast: ~400-600 authored changed lines across three tasks. M1 (river thresholds) is a separate feature.

## Specs
S1 (C1). "Compras publicadas dos veces se suman dos veces". Fix as written in the plan: "Huella = comprador + proveedor + fecha de adjudicación + ítems. Devolver `posibles_duplicados` con ocid y monto, y excluirlos de `total_depurado` sin borrarlos". Fingerprint as defined in dups.py: active awards only; key (buyer.name, supplier id, first 10 chars of award date, sorted tuple of (classification, quantity, unit price, currency)); duplicated amount = (ocids - 1) x UYU sum. `total_pesos` keeps counting them; only `total_depurado` drops the extra copies. "Riesgo principal de C1: algunas repeticiones pueden ser compras legítimas (el CETP tiene 8 copias idénticas de $895 mil). Por eso se propone marcar y excluir solo del total depurado, nunca borrar".
S2 (C2). "Adjudicación repartida entre dos proveedores cuenta como dos ítems" — "Agrupar por ocid e ítem antes de `mayores_items` y del umbral del 20%". Reference: "Acceso a Belén (1209547): dos filas de 0,5 al 13,5% cada una; el aviso de concentración no salta" — expected "Un ítem al 27% del total de Salto 2025, con dos proveedores".
S3 (C3). "Registros imposibles dominan el total nacional" — "Detector por comprador y catálogo, no solo por porcentaje del total; marcar y excluir en `total_depurado` a nivel nacional". Cases: 1154329 (UTE, 2024) and 1210976 (UTE, 2025) "Marcado y fuera de `total_depurado` nacional".
S4 (acceptance, from the plan's test cases). Duplicate pairs collapse to one purchase each: 1289863/1289877 ($41,2 M), 1253629/1253698 ($9,4 M), 1240244/1281478 ($105,1 M), 1100357/1149658 ($91,2 M, 2024). "Total Salto 2025 depurado | Intendencia de Salto | $297,0 M en lugar de $347,6 M". Assumption: $297,0 M is the S1+S3 result; checked against the real file once both exist.
S5 (user decision, L8). "Sí, ese criterio": the share-of-total rule only warns; `total_depurado` excludes only C1 extra copies and C3 impossible records. The 20% rule stops excluding (changes the meaning of a consumed field: document in `nota`, tool description and CHANGELOG). C3 lands before C2; the $297,0 M check runs after C1+C3+C2.

## Tasks
T1 | S1, S4 duplicate cases | inline (no writer trigger) | done | Risk: item 3 (new output fields; total_depurado now also drops copies) | RED: 7 KeyError; GREEN: 168 passed on 3.10 (compras, budget, surface, portada)
T2 | S3, S5, S4 UTE cases | inline | pending
T3 | S2, S4 Belén case and Salto total | inline | pending

## Log
L1. User request (2026-12-22): attached "MCP Uruguay plan de mejoras y correcciones1.md", "podemos trabajar en base a esto?"; then sent dups.py and top.py: "Usá este `dups.py` y no el que te mandé ayer."
L2. Reproduced on the MCP cache ZIPs (sha256 159cefb3… 2024, 7c0b8ed9… 2025, same as the plan): 2025 1.463 groups / 1.918 extra ocids / 436.513.316 UYU, Salto 50.605.464; 2024 3.421 / 5.850 / 704.829.444. top.py: 1210976 = 52,6% (2025), 1154329 = 77,0% (2024).
L3. Same fingerprint over `uydatos.compras.iterar_adjudicaciones` records (supplier from suppliers[0].id, award-tagged releases only, missing quantity = 1): identical groups, extra ocids and amounts (2024 differs by 1 peso of rounding). So T1 can work on the records the MCP already reads.
L4. Not in the plan, open: within one ocid, top.py 2024 shows repeated items (i410825 OSE "Rubros Globales 2025" twice, 763 M each; i442747 ANCAP 2025 and 2026 "Fletes y Peajes", 959,6 M each). The C1 fingerprint does not see them. Decide after T1 whether they are copies or multi-year awards.
L5. Disk C: had <1 GB free; ZIPs are read in place, never extracted.
L7. Side-agent note (2026-12-22): merging Belén (C2) would trip the 20% dominance rule and break the $297,0 M criterion. Verified: UMBRAL_AVISO_PCT 20, MINIMO_ITEMS_AVISO 20; Intendencia de Salto 2025 has 89 UYU items (rule applies), Belén 1209547 = 2 x 46.907.409,84 = 28,1% of the UYU total. Proposed: share-of-total only warns; exclusion from total_depurado only for C1 copies and C3 impossible records; C3 before C2. Awaiting user decision.
L6. Engram mirror odd/compras-duplicados/tasks: pending (auto mode could not review mem_save because a hook rewrites its input).
L8. User (2026-12-22): "Sí, ese criterio". Recorded as S5; tasks reordered (C3 before C2).
L9. T1 on real cache: Salto 2025 total_pesos 347.751.182, total_depurado 297.145.719, two copies (1289877 of 1289863, 1253698 of 1253629): S4 Salto criterion met by C1 alone ($297,1 M vs plan's $297,0 M; plan's 347,6 vs 347,8 likely BCU rounding). Marked awards 1.918 (2025) / 5.850 (2024), equal to dups.py; listed copies 1.779 / 5.404 because the list is per ocid and 31 / 115 copies have no currency. National dup importe in pesos (USD converted): 493,3 M (2025), 1.549,9 M (2024). Fingerprint pass 2,06 s once per loaded year, then memoized.
L10. Budget caps raised and recorded: definitions 62.483 (+111), tools/list 179.567 (+690), nucleo 38.966 in 3.10 (38.934 in 3.13). docs/superficie.md and README updated. Python write_text produced CRLF on Windows; restored LF before commit.
L11. Open for T2: `senales` concentration still counts duplicate copies (out of C1 scope as written).
