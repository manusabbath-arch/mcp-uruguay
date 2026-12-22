# Corregir paginación y reforzar el staging

Rama `codex/piloto-remoto-offline`; base de trabajo `9c28da7ac51849a60ab8b51da78532a5d609da0f`, main local `61095100bd16c3d3415e83eabcc0dc4a0e1b12d2`. Entrega `ask-on-risk`; previsión ~230–300 líneas, runner uv/pytest offline y Docker aislado.

## Specs

- **S1** — «corregir el fallo de paginación»: reproducir `tests/test_diligencia.py::test_la_pagina_siguiente_no_pierde_un_llamado_si_otro_vence_en_el_medio` (espera ["3","4"], devuelve ["4"]); identificar y corregir la causa sin cambiar la semántica de páginas ni relajar aserciones.
- **S2** — «aplicar las cuatro recomendaciones»: R1-001/R4-001/R3-002, el comprobador debe fallar ante configuración inválida incluso con Python optimizado.
- **S3** — R3-001, exigir 22 entradas únicas y el conjunto exacto, incluyendo rechazo de duplicados.
- **S4** — R4-002/R2-002, errores CLI de catálogo y cobertura deben distinguirse con un código estable y no divulgar excepciones arbitrarias.
- **S5** — R2-001, documentar y hacer reproducible la siembra offline de un volumen de staging vacío y verificar 288 observaciones sintéticas.
- **S6** — «sin tocar el VPS ni desplegar»: sin fuentes de datos reales, ni integrar en main, push, tags, DNS o publicación.

## Tasks

- T1 · S1,S6 · inline · completado (055439e): corregido el reloj y mtime del fixture; 32 tests de diligencia pasan.
- T2 · S2–S4,S6 · inline · completado (4a4e573): cinco fallos RED reproducidos, comprobación explícita incluso -O, catálogo único y diagnósticos estables; 43 tests focalizados GREEN.
- T3 · S5,S6 · inline · completado (4a4e573): receta y helper offline, guard de red y de volumen vacío, 288 observaciones por Nginx, rechazo de segunda siembra sin cambiar huellas.
- T4 · S1–S6 · inline + verificación independiente · completado (candidato 4a4e573): suite canónica y revisión aprobada, confirmación nativa consumida; evidencias conservadas. Riesgo ítems 2 y 5 (comprobación operativa) y 3 si cambia contrato compartido.

## Log

- **L1**: «si te autorizo a corregir el fallo de paginación y aplicar las cuatro recomendaciones, segun mejor recomiendes, sin tocar el VPS ni desplegar. que estamos logrando y que falta por hacer?»
- **L2**: Candidato previa revisión aprobada 78960e3, cierre documental 9c28da7. Los siete avisos informativos se agrupan en cuatro mejoras. El fallo de paginación ya se reprodujo tanto en main exacto como en candidato con CPython 3.13.15. No cambiar main ni reutilizar la autoridad nativa anterior para el nuevo delta.
- **L3**: Reproducción RED del test histórico (Python 3.13.15): [4] en vez de [3,4]. Causa comprobada: el fixture congelaba cache.ahora al 13/12 y después al 20/12, pero el XML recién escrito tenía mtime del reloj real. La función acota la referencia de la copia con el reloj actual; por tanto, el fixture inventaba una referencia móvil. Se unificó el reloj de cache/TTL/mtime en el test, con dos consultas dentro del TTL alrededor del vencimiento y comprobación de una única descarga. La aserción histórica no se relajó; 32 tests de diligencia GREEN. No cambió lógica de producción.
- **L4**: RED de staging: checker optimizado aceptaba puertos publicados; lista duplicada aceptada, dos errores CLI indistinguibles y sembrador inexistente (5 fallos). GREEN: checks explícitos, lista bruta + conjunto exacto, códigos catalog_mismatch/fixture_coverage_mismatch y errores inesperados sin detalle. Comprobador válida configuración tanto normal como -O. Sembrador sintético rechaza una caché que no está vacía y bloquea sockets en el proceso CLI. 43 tests focalizados pasan; sin cambios de código de aplicación.
- **L5**: Primera evaluación nativa del commit 055439e no clasificó por archivos untracked de la unidad de staging aún en curso; el proveedor no emitió un juicio utilizable. Se volverá a evaluar el slice limpio.
- **L6**: Docker real interno, imagen 0.30.0 fae6de9 ya probada, volumen dedicado vacío. Receta exacta produjo 288 observaciones y sonda 22 herramientas/288; segunda siembra rechazada, dos hashes XML idénticos. Override local comercial solo para catálogo provocó exit 1 y código catalog_mismatch del SDK real. Proyecto detenido, volumen de prueba conservado. No fuentes reales ni VPS.

- **L7**: Candidato exacto 4a4e573: verificador independiente reprodujo el RED de base, confirmó S1–S6 y obtuvo 43 tests focalizados GREEN. Suite canónica aislada: Ruff check/formato pasan; 1617 tests pasan, 27 deseleccionados, 2 subtests pasan en 193,18 s. Recibo emitido para ese HEAD y main 61095100.
- **L8**: Usuario confirmó granted y autorizó uso de su sesión Codex exclusivamente para los cuatro revisores sin VPS ni despliegue. Evaluación high por cambio ejecutable (ítem 2); revisión nativa del candidato 4a4e573 aprobada por las cuatro lentes, sin bloqueantes ni transición de corrección, y confirmación exacta devolvió authority burned. Cuatro avisos no bloqueantes para trabajo posterior: aclarar responsabilidad de seleccionar volumen dedicado; clasificar cobertura malformada; prueba subprocess del guard; creación exclusiva para siembras concurrentes. No reabrir ni alterar el candidato aprobado por estos avisos.
- **L9**: Cierre documental posterior no cambia aplicación, scripts ni tests. El protocolo requiere renovar el recibo para este HEAD documental antes de cualquier integración, que sigue sin autorización.
