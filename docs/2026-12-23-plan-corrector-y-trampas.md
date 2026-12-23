# Plan: corrector en los dos sentidos y trampas nuevas

Diseño: `docs/2026-12-23-diseno-corrector-y-trampas.md` (aprobado el 2026-12-23). Tests: `uv run --frozen --extra test pytest -q <archivo>`.

## Qué se confirmó en la fuente (2026-12-23)

Entran ocho de las diez. Desarrollo: `debida_diligencia`, `geocodificar_direccion`, `ajuste_alquiler`, `feriados`,
`validar_documento`. Reservado: `valor_bps`, `precio_hacienda`, `ventas_combustible`.

No entran:

- `adjudicacion`: la fuente contradice la regla declarada. En la compra 1352439, 24 MENSUAL × 41.976 + 60 HORA × 2.072,
  con 22 % de IVA, da 1.380.727,68, que es el `monto_total` publicado: ahí el monto es el total y no una tarifa. El
  aviso de la herramienta mira solo la unidad. Es un defecto del servidor, fuera de este cambio.
- `vencimientos_dgi`: la página no dice a qué período corresponde cada mes, y no se encontró un documento que lo diga.

## Tareas

- [x] **T1. Corrector.** `evals/evaluar.py`: `verificar` aplica `no_debe_afirmar` después de `debe_mencionar`; motivos
  «no menciona: …» y «afirma lo que no debe: …». `evaluar.prohibidas(pregunta, texto) -> list[str]` da los hallados.
  `evals/comparar.py`: `detalle_comportamiento` la usa; si avisó pero afirmó lo prohibido devuelve
  `afirmo_lo_prohibido`. Una pregunta sin los campos nuevos se corrige igual que antes.
  Tests en `tests/test_evals.py` y `tests/test_comparar.py`.
- [x] **T2. Trampas de desarrollo existentes.** Patrones más estrictos y `ejemplos` en las cuatro. Test: cada `bien`
  aprueba, cada `mal` falla, y hay al menos dos de cada uno en toda trampa que declare `ejemplos` o sea de desarrollo.
- [x] **T3. Ocho trampas nuevas** en `evals/preguntas.json` (`version: 2`), con fuente, anclaje y ejemplos.
- [x] **T4. Documentación.** `evals/README.md` (campos, cantidades, no comparabilidad) y `CHANGELOG.md`.
- [ ] **T5. Cierre.** `sesiones.py verificar` sobre el commit final.
