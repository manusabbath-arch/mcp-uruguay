# Reconciliar main local con origin/main

Rama `codex/reconcile-origin-main`, base local `efe239ef4b7a1dd0a0019221a3da57f0b015bc64`, remoto verificado `280d51e58d5eb037ea6dd2218c22ffa4a791c4a0`. Entrega local `ask-on-risk`; uv/pytest offline y herramientas de verificación del repositorio.

## Specs
- **S1** — «realizar el git fetch por HTTPS sin credenciales»: únicamente origin/main de manusabbath-arch/mcp-uruguay, sin autenticación, publicación ni acceso a otros remotos.
- **S2** — «reconciliar el main»: integrar ambos historiales mediante merge no destructivo en worktree propio; conservar las funcionalidades locales y remotas, resolver conflictos y mantener contratos de perfil general/comercial, API y paginación.
- **S3** — «completar las verificaciones necesarias»: pruebas relevantes, suite canónica y prueba del paquete instalado sin red; evaluar riesgo y revisión requerida, recibo exacto antes de fast-forward local.
- **S4** — «sin hacer push, tocar el VPS ni desplegar»: sin operaciones de entrega, fuentes reales ni modificación de worktrees ajenos.

## Tasks
- T1 · S1,S4 · inline · completado: fetch anónimo verificó origin/main 280d51e.
- T2 · S2,S4 · exploración delegada + resolución inline · completado: merge y adaptación de las dos superficies; riesgo 2,3,4,5.
- T3 · S2–S4 · inline + pruebas/verificador independiente · en curso: pruebas de contrato, suite canónica e instalación offline.
- T4 · S2–S4 · inline · pendiente: evaluación y revisión nativa si aplica, integración local solo tras recibo exacto vigente.

## Log
- **L1**: «si te autorizo a realizar el git fetch por HTTPS sin credenciales, reconciliar el main y completar las verificaciones necesarias segun mejor recomiendes, sin hacer push, tocar el VPS ni desplegar.»
- **L2**: Fetch con HOME vacío, configuración global y sistema desactivadas, sin credential helper ni prompts. Remoto no cambió desde caché; 19 commits locales y 68 remotos, base 54e5c3e. Simulación: conflictos en CHANGELOG.md, docs/remoto.md, src/mcp_uruguay/api.py y servidor.py. Worktree exclusivo creado; el checkout principal se conserva.
- **L3**: Explorador propuso combinar imports y registro comercial con wrapper remoto, preservar envelope JSON upstream y Link comercial, catálogo general de 23 frente a comercial de cinco, conservar recursos/prompts solo apropiados a cada perfil. Actualizar sonda y pruebas de staging sin relajar cardinalidad. Versión remota 0.32.0.

- **L4**: Se combinaron los cuatro conflictos sin elegir un lado completo: imports y registros comerciales, sobre JSON remoto y Link de éxito comercial, documentación de 23/5 y guías general, changelog local sin publicar. RED de sonda reprodujo rechazo del catálogo real de 23; se agregó que_puedo_consultar a lista exacta manteniendo detección de duplicados.
- **L5**: Pruebas de unión detectaron fixtures locales previos al contrato de décadas numeradas y procedencia agrupada. Se conservaron las aserciones de licencias, hashes, valor redondeado y no alteración de cifras; actualizado manifiesto de 23, exclusión de guía en comercial y error estructurado sin Link de éxito. 511 tests focalizados pasan, comprobador -O pasa; normalización Ruff 0.17.8 ejecutada antes de congelar.
