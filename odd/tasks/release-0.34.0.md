# Preparar y publicar v0.34.0

Rama `codex/release-0.34.0`; base local y remota verificada `0843b1d3e4858eec2f51ab35fc668155add1c7f0`. Entrega: release oficial del repositorio, uv/pytest y CI. No despliegue VPS.

## Specs
- **S1** — «preparar y publicar la release v0.34.0»: sincronizar versión semántica en pyproject, lock, server.json, manifest MCPB y plugin; mover notas no publicadas al changelog de la versión. No reutilizar tags.
- **S2** — «siguiendo los controles oficiales»: comprobar ausencia de etiqueta, lint, formato, tests, manifiesto y paquete instalado; recibo local, integración y push no forzado de main; CI exacto; puerta oficial scripts/publicar.sh.
- **S3** — «en GitHub, PyPI y el registro MCP»: crear release canónica y verificar workflows/registro; preservar aprobación humana requerida del environment pypi; no inventar resultados de publicación.
- **S4** — Sin tocar trabajo ajeno, VPS ni desplegar; no desactivar controles, no usar credenciales fuera del alcance explícito. El workflow de release incluye snapshot oficial; no ejecutar deploy-vitrina ni instalaciones remotas.

## Tasks
- T1 · S1,S4 · inline · completado: sincronizar versión y notas, riesgo 5 (release).
- T2 · S1–S4 · inline + verificación independiente · en curso: tests, recibo, revisión aplicable y paquete.
- T3 · S2,S4 · inline · pendiente: integración oficial, push normal y CI.
- T4 · S3,S4 · inline · pendiente: puerta oficial, release y verificación de publicación.

## Log
- **L1**: «si te autorizo a preparar y publicar la release v0.34.0 en GitHub, PyPI y el registro MCP, siguiendo los controles oficiales y segun mejor recomiendes»
- **L2**: GitHub y main local coinciden en 0843b1d; última Release v0.33.0, v0.34.0 no existe (GitHub 404). CI del push anterior verde en cinco matrices. Versionado previo usa seis archivos, generación de manifiesto y lock exacto. Publicar Release activa workflows PyPI/registro OIDC con aprobación humana y snapshot; no se tocará VPS.

- **L3**: Versiones sincronizadas a 0.34.0 en pyproject/server/manifest/plugin/lock. Generador manifiesto oficial ejecutado; changelog fechado en Uruguay 2026-12-23. 21 tests versionado/manifiesto/plugin/portada pasan. uv local reformateó la revisión del lock a una anterior; se preservó formato upstream y cambió únicamente la versión propia, verificado mediante uv lock --check y sync --locked offline. Sin cambios de dependencias.
