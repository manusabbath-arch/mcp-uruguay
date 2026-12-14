# Fix the data pitfalls found on 2026-12-14

Branches: `agente/trampas` (mcp-uruguay), `agente/geocodificar-calle` (uy-datos-abiertos). Delivery: ask-on-risk; no push or release without the user's decision. Tests: `uv run --frozen --extra test pytest -q <file>`, `uvx ruff check`, `uvx ruff format --check`.

## Specs

Issues: uy-datos-abiertos#61 and mcp-uruguay#61-#65. The issue text is the detailed statement (`gh issue view <n>`). A response must never read as complete or current when it is not; a reader rejects instead of fixing; a null is never zero.

- S1 (uydatos#61): `ideuy.geocodificar("Avenida 18 de Julio 1360", localidad="Salto")` must not return `JULIO DELGADO 1360 SALTO` as `puerta_exacta` without warning; without `localidad`, an address present in several cities must say so.
- S2 (#61): ranges beyond published data declare their coverage, as `ipc_uruguay` does: `ipc_argentina`, `ipca_brasil`, `desempleo_ine`, `cotizacion_mensual`, `observaciones_inumet`.
- S3 (#62): `ventas_combustible` `faltan` excludes months cut by the requested range; `rios_del_pais` `conflictos`/`sin_dato` count the returned stations; `comision_parlamentaria` totals are not ambiguous and the 30 cap is declared; `nivel_rio` `variacion_en_el_periodo` does not compare against an incomplete day without saying so.
- S4 (#63): stale data says how far it reaches: `combustible_ancap` (last month with price), sanctions (`copia_del` coverage), `bps_indicador` (`fecha_upload`), `observaciones_inumet` (last datum), `compras_estado` (year is the publication year).
- S5 (#64): `debida_diligencia` includes the sanction type, so an "Apercibimiento" does not read as a 0 UR fine.
- S6 (#65): guides and labels: UI is published on weekends; `ipc_uruguay` sheet starts 1937-07; `ajuste_alquiler` UR may lag `valor_bps`; `avisos_inumet` expired warnings are not counted as active; `resultados_electorales` explains raw `opciones` and empty `partidos`.

## Tasks

- T1 — S1, S5 reader part — delegated, finished inline — done (uydatos 8b05404)
- T2 — `rio_y_clima.py`, `ambiente.py`: S2/S3/S4/S6 parts — delegated, done inline — done
- T3 — `monedas.py`, `ine.py`, `combustibles.py`, `bps.py`: S2/S3/S4 parts — delegated, done inline — done
- T4 — `diligencia.py`, `comisiones.py`, `estado.py`, `territorio.py` or the electoral tool: S3/S4/S5/S6 parts — delegated, done inline — done
- T5 — `guias.py`, generated docs and skills, CHANGELOG: S6 and TRAMPAS lines — inline — done

## Log

- L1 (2026-12-14): "avanza con todos las fallas, abriendo issues y corrigiendo"
- Route: four parallel writers, disjoint files, each unit several files or 100+ lines.
- Issues opened: mcp-uruguay #61-#65, uy-datos-abiertos#61.
- Another session is editing the README files and `tests/test_docs.py` in the main checkouts: not ours, untouched.
- All four writers stopped on the model provider's session usage limit; the parent did the work inline.
- RED: 15 failing tests before the change. GREEN: 1494 passed (mcp-uruguay), 1289 passed (uydatos).
- S3 partial: `rios_del_pais` counters and `ventas_combustible` `faltan` are explained in `nota`, not changed (the reader has no per-station conflict count; an existing test pins `faltan`).
- Known limit: "Herrera y Obes" is still read as a corner.
