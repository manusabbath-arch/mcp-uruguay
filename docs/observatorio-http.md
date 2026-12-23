# Beta HTTP del Observatorio de Salto

> **Nota histórica (2026-12-22):** esta guía registra el piloto HTTP del Observatorio de Salto con
> `mcp-uruguay 0.27.0` y 22 herramientas. La instancia pública actual corre la 0.32.0 y publica 27
> herramientas; las cifras de este documento son de la medición del 13/12/2026. Ver
> [el servidor remoto](remoto.md) y `/health`.

Al 13/12/2026 el piloto publicaba 22 herramientas (hoy la instancia pública publica 27): el paquete de
agua y agro (`sup.AGUA_AGRO`, trece), el recorrido de
descubrimiento del catálogo, tres cálculos locales —`validar_documento`, `feriados`, `semana`— y cuatro
de cotizaciones e índices —`cotizacion`, `cotizacion_mensual`, `pesos_constantes`, `ajuste_alquiler`—.
El servidor HTTP escucha en loopback. Una instalación local normal sigue usando stdio.

## Qué cuesta cada una con la caché vacía

Medido el 2026-12-13 con `mcp-uruguay 0.27.0` y una caché nueva por herramienta. Lo que sale a la red
queda en la caché del servidor: la segunda consulta no descarga.

| Herramienta | Fría | Caché | Fuente |
| --- | --- | --- | --- |
| `semana` | 14 ms | 0 KB | cálculo local |
| `feriados` | 23 ms | 0 KB | tabla local |
| `validar_documento` | 118 ms | 0 KB | cálculo local |
| `cotizacion` | 149 ms | 3,9 KB | BCU |
| `ajuste_alquiler` | 189 ms | 258 KB | IMPO y, con `indice=ipc`, INE |
| `pesos_constantes` | 299 ms | 23 KB | BCU |
| `cotizacion_mensual` | 391 ms | 20 KB | BCU |

Las 22 de aquel catálogo sumaban 53.891 caracteres en `tools/list`, que viaja en cada sesión: cuatro veces y media lo que
sumaban las doce de la 0.27.0. `pesos_constantes` y
`cotizacion_mensual` piden un rango que el cliente elige: con muchos meses, la primera consulta
descarga un archivo por mes. El límite de dos llamadas simultáneas y el de pedidos por IP acotan el
daño, pero no el trabajo de una sola llamada.

## Arranque y verificación

```powershell
uv run --extra remoto mcp-uruguay --precalentar-piloto
uv run --extra remoto mcp-uruguay --remoto
```

Con el proceso activo, conectar el cliente a `http://127.0.0.1:8420/mcp` o ejecutar `uv run python scripts/sonda_remota.py http://127.0.0.1:8420/mcp`. La sonda verifica el catálogo y la cobertura de un rango histórico de Salto. `GET /health` comprueba que el proceso contesta. Mantener ambas comprobaciones porque una fuente puede estar caída con el proceso disponible.

Para la beta por invitación, poner el proceso detrás de un proxy TLS con acceso restringido. Conservar un directorio de caché persistente y ejecutar el precalentamiento con esa misma ruta. El proxy debe reemplazar `Host` por la dirección de loopback con puerto y reemplazar `X-Forwarded-For` por la IP del cliente observada por el proxy de confianza. Configurar el monitor con acceso al mismo endpoint y ejecutar la sonda diariamente. La aplicación registra estado HTTP y duración. Medir memoria del proceso y crecimiento de la caché desde el entorno de despliegue.

Los valores iniciales son 30 solicitudes por IP por minuto, ráfaga de cinco y dos consultas simultáneas. La instancia pública los sube por variables de entorno —300 por minuto y ráfaga de 60— porque los pedidos de los clientes de Claude llegan desde pocas IP compartidas y con cinco seguidos una sola sesión ya recibía 429. Las consultas a una misma herramienta se serializan para reutilizar la caché tras un refresco. El límite HTTP devuelve 429 y `Retry-After`. El puerto y el límite admiten ajustes mediante `MCP_URUGUAY_HTTP_PORT`, `MCP_URUGUAY_RATE_LIMIT_POR_MIN` y `MCP_URUGUAY_RATE_LIMIT_RAFAGA`.

## Medición por stdio

Con el wheel del commit de búsqueda CKAN, el precalentamiento de INIA y OSE tardó 96 s en una caché vacía. Después se hicieron 20 llamadas por herramienta para las consultas del piloto. El p95 por rango más cercano fue 0,68 s para clima, 0,33 s para río y 7,33 s para OSE. El río llenó su caché en la primera llamada, que tardó 0,97 s.
