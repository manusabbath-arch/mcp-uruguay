# Publicar v0.35.0

Rama `release-0.35.0`, base `23f8ef6`. Entrega: versión, PR, CI, Release oficial. El despliegue no está incluido.

## Specs
- **S1**: sincronizar la versión en pyproject, lock, server.json, manifest y plugin; fechar las notas del CHANGELOG.
- **S2**: controles oficiales: tests, lint, build, twine, paquete instalado, CI del commit exacto, `scripts/publicar.sh`.
- **S3**: Release en GitHub y verificación de PyPI y del registro MCP, respetando la aprobación del environment `pypi`.
- **S4**: no tocar el VPS ni desplegar.

## Tasks
- T1 · S1 · inline: versión y notas. Riesgo: ítem 5 (release).
- T2 · S2 · inline: verificación, PR y CI.
- T3 · S3 · inline: publicación y comprobación.

## Log
- **L1** (2026-12-25): «avancemos segun mejor recomiendes», sobre la recomendación de mergear #98 y #101 y después publicar y desplegar.
- **L2**: #98 (`2ea9888`) y #101 (`23f8ef6`) mergeados con CI verde.
