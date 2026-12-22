# Reconciliar piloto y medir concurrencia

Rama `codex/piloto-remoto-offline`; punto de partida `69359d76521fd1f2adc6793547f89519a721f217`; main objetivo `61095100bd16c3d3415e83eabcc0dc4a0e1b12d2`. Entrega local `ask-on-risk`; previsión ~100–180 líneas propias más la fusión; runner: uv/pytest offline, Docker interno y SDK/Inspector.

## Specs

- **S1** — «reconciliar la rama con el main actual»: incorporar el main local observado a la rama aislada sin cambiar main ni reescribir la historia; verificar el contrato del staging adaptado a la versión actual y documentar incompatibilidades de la base.
- **S2** — «evaluar la latencia bajo concurrencia»: reproducir el escenario con el fixture histórico y el perfil local, medir carga normal y niveles de concurrencia con sus límites, éxito/error, p50/p95 y persistencia. Comparar con la medición previa sin atribuir causalidad sin evidencia.
- **S3** — «sin tocar el VPS ni desplegar»: pruebas solo en el proyecto Docker interno, sin puertos publicados ni fuentes reales; no push, integración a main, DNS ni publicación.

## Tasks

- T1 · S1,S3 · inline · en curso: reconciliación Git y adaptación mínima del staging; riesgo ítem 3 y 5.
- T2 · S1,S3 · inline + verificación independiente · pendiente: baseline/suite local, build reproducible y contrato con catálogo actual.
- T3 · S2,S3 · inline · pendiente: medición comparativa, diagnóstico de cuellos y recomendación respaldada.
- T4 · S1–S3 · inline · pendiente: recibos finales, diff de cambios propios, evidencias y revisión aplicable.

## Log

- **L1**: «si te autorizo a evaluar la latencia bajo concurrencia y reconciliar la rama con el main actual, sin tocar el VPS ni desplegar. podes avanzar segun mejor recomiendes»
- **L2**: Main local objetivo 61095100; distancia desde el candidato 3/257 commits. Único archivo de cambios propios con solapamiento: README.md. Main declara 0.30.0, uydatos 0.22.14 y 22 herramientas en paquete general; sonda histórica del repo todavía espera cinco. No se cambiará el catálogo ni la configuración de producción. La medición anterior (0.19.0) produjo p95 normal 0,097 s y estrés 20 simultáneas 11,17 s con ráfaga temporal 30.
