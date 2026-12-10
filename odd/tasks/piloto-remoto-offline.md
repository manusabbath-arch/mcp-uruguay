# Piloto remoto reproducible sin despliegue

Rama `codex/piloto-remoto-offline` · Base `0d46886d960ad49a64702680effc41b0d22dd586`.
Entrega local: `ask-on-risk`; estimación inicial ~320 líneas de implementación y pruebas; runner: `uv` + pytest offline y Docker Compose local.

## Specs

- **S1** — «identificar SHA real y reconciliar ZIP con checkout actual. No asumir que ZIP es main. Ejecutar baseline offline y documentar fallos sin corregir otros frentes.»
- **S2** — «Inspeccionar remoto.py, servidor.py, cache.py, manifiesto, tests y sonda_remota. Reproducir problemas de Host/Origin/XFF en proxy Docker antes de cambiar código.»
- **S3** — «contenedor no-root, dependencias bloqueadas, compose de staging, configuración de proxy de ejemplo sin secretos, límites y rollback.»
- **S4** — «Probar build, stdio, HTTP, catálogo piloto, casos adversariales, restart y carga sintética sin fuentes reales. Entregar diff, SHA, digest, recibos, comandos y resultados, riesgos, configuración propuesta y checklist de autorización.»
- **S5** — «No acceder al VPS, cambiar DNS, ejecutar red real, integrar, push, tag, release ni publicar sin permiso. Si hay cambios ajenos o baseline roto, documentar bloqueo y continuar solo tareas independientes.»

## Tasks

- T1 · S1,S5 · inline · parcial: refs, ZIP y wheel comprobados; suite base en curso.
- T2 · S2,S5 · inline · parcial: contrato loopback comprobado; proxy Docker no ejercitado.
- T3 · S3,S5 · inline · parcial: perfil y runbook implementados; configuración validada, build de imagen pendiente.
- T4 · S4,S5 · inline · en curso: validación independiente; Docker no dispone de las bases verificadas.

## Log

- **L1 (2026-12-09)**: /goal Preparar D1–D4 de MCP Uruguay para un piloto remoto reproducible, sin desplegar. Leer AGENTS.md y docs/sesiones-paralelas.md; comprobar status, worktrees y scripts/sesiones.py; identificar SHA real y reconciliar ZIP con checkout actual. No asumir que ZIP es main. Ejecutar baseline offline y documentar fallos sin corregir otros frentes. Inspeccionar remoto.py, servidor.py, cache.py, manifiesto, tests y sonda_remota. Reproducir problemas de Host/Origin/XFF en proxy Docker antes de cambiar código. Crear solo cambios mínimos y pruebas en worktree propio: contenedor no-root, dependencias bloqueadas, compose de staging, configuración de proxy de ejemplo sin secretos, límites y rollback. Probar build, stdio, HTTP, catálogo piloto, casos adversariales, restart y carga sintética sin fuentes reales. Entregar diff, SHA, digest, recibos, comandos y resultados, riesgos, configuración propuesta y checklist de autorización. No acceder al VPS, cambiar DNS, ejecutar red real, integrar, push, tag, release ni publicar sin permiso. Si hay cambios ajenos o baseline roto, documentar bloqueo y continuar solo tareas independientes.
- **L2 (2026-12-09)**: «si te autorizo», para D1–D4 locales, offline y sin desplegar.
- **L3**: El worktree pasó `scripts/sesiones.py comprobar`. El ZIP coincide con el hash informado. En 7 archivos seleccionados coincide con la etiqueta v0.19.0 y la rama release/0.19.0; coincide en 5/7 con main local; refs/remotes/origin/main es una copia local divergente que declara 0.22.0. No se hizo fetch. El Docker local (29.1.3) no tiene imágenes base Python ni Nginx; no se harán pulls.
- **L4**: RED: la comprobación estática de staging falló porque faltaba `compose.yml`. GREEN: Compose v2.24.0 pudo resolver el modelo; comprobaciones de aislamiento, usuario, red interna, volumen, límites y directivas de proxy correctas. No se ejecutó Nginx.
- **L5**: `uv sync --locked --offline --extra remoto --extra test` instaló MCP 2.3.0, uydatos 0.21.1, Uvicorn 0.54.0 y Starlette 1.7.0. Se construyeron dos wheels idénticos y se instaló uno sin red en un entorno separado. El humo stdio negoció 2025-06-18, listó 33 herramientas y llamó `semana`.
- **L6**: Uvicorn en loopback con fixture: sonda original verde dos veces, cinco herramientas y cobertura 288; 20 `tools/list` simultáneas OK usando ráfaga sintética de 30; dos hashes XML preservados tras reiniciar sin pérdida de caché ni otra descarga simulada. Host no admitido rechazado, Origin HTTP admitido/no admitido verificado y 429 con Retry-After. No se cambiaron los controles de aplicación ni se verificaron red Docker, Nginx, TLS ni Origin HTTPS de producción.
- **L7**: Riesgo ítem 5 (entorno Docker) y 2 (límites/red en proxy). La entrega es staging privado, no una afirmación de seguridad ni aprobación de exposición. Verificar independientemente los requisitos con los insumos existentes y marcar los comandos bloqueados.
- **L8**: Reconciliación completa por ruta y bytes de archivos regulares: ZIP y `git archive v0.19.0` coinciden en 153/153; main local tiene 141 iguales, 12 cambiados y 10 adicionales. `release/0.19.0` tiene 10 divergencias en 153; la coincidencia de siete archivos no identifica ese ref.
- **L9**: La verificación independiente no encontró bloqueantes estáticos. Confirmó que el modelo de Compose rechaza variables de imagen ausentes, que los seis archivos de aplicación/manifiesto/sonda comparados no cambiaron y que siguen pendientes build y pruebas reales de Docker. Se conservó el chequeo estático como `deploy/staging/check_config.py`. Se confirmó localmente el código de salida 15 de Compose sin referencias.
- **L10**: 74 tests focalizados y 2 subtests pasaron. En el sandbox base, `TestClient` quedó esperando en el arranque y se cancelaron las corridas afectadas; dos tests representativos pasaron al repetirlos en un namespace que solo tenía loopback. La suite base completa se repite en un snapshot del SHA exacto, no en una copia con cambios.
- **L11**: El wheel candidato fue reproducible en dos compilaciones offline, SHA-256 `4fcb38cf8fc80f629adcb3d0ffe12087cd537ac95e57bfe0ddd0cd79b0bc87e7` con timestamp de la base. Solo cambiaron METADATA/RECORD respecto al wheel inicial. Dependencias compatibles en entorno separado. Aún no hay ID/digest Docker.
