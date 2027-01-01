# Servidor remoto (HTTP)

Cómo servirlo desde una máquina propia para varios clientes, con sus variables, su límite de pedidos y las protecciones del proxy.

`GET /health` informa `estado`, `version`, `schema_version` y `revision`. Esta última identifica
el commit del paquete que construyó el flujo de publicación o el que declaró una instalación desde Git.
Si no hay evidencia (por ejemplo, desarrollo local), vale `null`. No identifica la configuración ni
las fuentes disponibles: consultá `tools/list` para comprobar qué se expone. Versiones anteriores
pueden omitir la clave.

**Instancia pública, sin instalar nada:** `https://mcp.cuantocuestauruguay.com/mcp` (Streamable HTTP, sin
cuenta ni clave). En Claude Code: `claude mcp add --transport http uruguay https://mcp.cuantocuestauruguay.com/mcp`;
en Claude, como conector personalizado con esa URL. La instancia publicada puede estar en una versión
anterior: consultá `tools/list` o `/health` para conocer su superficie y su versión. Esta versión del código
prepara las 23 herramientas del modo remoto (abajo); no implica que ya estén desplegadas. El 2026-12-22 la
instancia pública pasó a la 0.32.0 (27 herramientas) y el 2026-12-24 a la 0.34.0 con 26. En esta versión
se retiraron las cuatro herramientas que leen datos del BCU (#134): quedan solo para stdio.
La [API JSON de agua y agro](api-agua-agro.md) usa el mismo
proceso y ofrece `GET /v1/<función>` para el paquete de quince y `GET /v1/openapi.json`.

Qué registra y qué comparte el servidor público: [privacidad del servidor remoto](https://github.com/manusabbath-arch/mcp-uruguay/blob/main/docs/privacidad-servidor-remoto.md).

Para servir a varios clientes desde una máquina propia, en vez de que cada uno corra su copia por stdio:

```sh
uvx --from 'mcp-uruguay[remoto]' mcp-uruguay --remoto
```

Corre el transporte `streamable-http` del SDK de MCP en `http://127.0.0.1:8420/mcp`. Sin autenticación:
los datos son públicos y de solo lectura. Todos los clientes comparten la misma caché, así que el segundo
que pide un dato lo recibe de la copia que bajó el primero.

| Variable | Por defecto | Qué hace |
| --- | --- | --- |
| `MCP_URUGUAY_HTTP_PAQUETE` | `general` | `general`: 23 herramientas MCP y quince consultas JSON. `comercial`: solo las cinco verificadas, con nota de origen; otro valor impide arrancar. Solo afecta HTTP. |
| `MCP_URUGUAY_HTTP_HOST` | `127.0.0.1` | Dirección donde escucha. |
| `MCP_URUGUAY_HTTP_HOSTS_EXTRA` | *(vacío)* | Dominios propios además del `Host`: separados por coma, para cuando el proxy público redirige al proceso. |
| `MCP_URUGUAY_HTTP_PORT` | `8420` | Puerto. |
| `MCP_URUGUAY_RATE_LIMIT_POR_MIN` | `30` | Pedidos HTTP por minuto y por IP. |
| `MCP_URUGUAY_RATE_LIMIT_RAFAGA` | `5` | Pedidos seguidos permitidos antes de empezar a limitar. |
| `MCP_URUGUAY_TELEMETRIA` | `1` | `0` apaga el conteo de uso. |
| `MCP_URUGUAY_TELEMETRIA_DIR` | carpeta `mcp-uruguay-telemetria` al lado de la caché | Dónde se guarda el conteo de uso: nunca dentro de la caché, que `diagnostico` lista en público. |

**Conteo de uso.** Cada llamada a una herramienta suma en un archivo por día (`AAAA-MM-DD.json`, día de
Montevideo): la herramienta, cómo terminó (`ok`, `rechazo`, `fuente` si la fuente no respondió, `interno`) y
la familia del cliente según el `User-Agent` (`claude`, `chatgpt`, `mistral`, `otro`, `sin_dato`). Sin IP,
argumentos ni identificadores: ver la [política de privacidad](privacidad-servidor-remoto.md). Las familias
salen de marcas en el `User-Agent` que no se midieron todavía contra cada cliente real: si casi todo cae en
`otro`, el registro de acceso del proxy (que sí guarda el encabezado, 14 días) dice qué marca agregar. El
resumen de una semana ISO, en JSON:

    uv run python -m mcp_uruguay.telemetria 2026-W51

Un fallo al escribir el conteo queda en el log como aviso y la herramienta responde igual.

Pasado el límite responde **HTTP 429** con `Retry-After` en segundos. El límite cuenta pedidos HTTP, no
llamadas a herramientas: abrir la sesión MCP y listar herramientas también consume. Vive en la memoria de
un solo proceso; con más de un worker o réplica cada uno llevaría su cuenta. Las cubetas por IP se podan
solas (primero las vencidas, después las menos usadas) al llegar a 10.000, y un valor inválido en
cualquiera de estas variables falla al arrancar nombrando la variable y su valor.

**Ponelo detrás de un reverse proxy** (nginx, Caddy, cloudflared) que termine TLS; por eso escucha en
`127.0.0.1`. `X-Forwarded-For` solo se tiene en cuenta cuando el pedido llega desde la propia máquina
(el proxy), y se lee de derecha a izquierda salteando los saltos locales: sirve igual si el proxy
reemplaza el encabezado o le agrega (`$proxy_add_x_forwarded_for`), y lo que mande el cliente queda a
la izquierda sin usarse. Un pedido que llega directo de afuera se limita por su IP real.

El encabezado `Host` también se valida: se aceptan `localhost`, `127.0.0.1`, `[::1]`, el
`MCP_URUGUAY_HTTP_HOST` configurado y los dominios de `MCP_URUGUAY_HTTP_HOSTS_EXTRA`; cualquier otro
responde **HTTP 421** sin gastar el límite de nadie (protección contra DNS rebinding, la misma lista
que se le pasa al SDK para su control en `/mcp`).

En el modo remoto `general` se publican **23 herramientas**: el paquete de quince de agua y agro
(`calidad_agua`, `rios_del_pais`, `nivel_rio`, `nivel_rio_comparado`, `nivel_rio_ina`,
`estaciones_cercanas`, `clima`, `observaciones_inumet`, `avisos_inumet`, `balance_hidrico`,
`precio_tierra`, `remision_leche`, `stock_ganadero`,
`poder_compra_leche` y `precio_industria_lactea`), más las cinco del catálogo, cálculos y alquiler:
`buscar_datasets_catalogo`, `recursos_catalogo`, `feriados`, `semana` y `ajuste_alquiler` (índices de
IMPO e IPC del INE, no del BCU); y el kit del contador: `vencimientos_dgi` y `tasas_dgi` (`valor_bps`
no: el sitio del BPS no acepta conexiones desde el servidor, que está fuera de Uruguay), más
`que_puedo_consultar`, la puerta de entrada por perfil ([guía para conectarse](conectar.md)).
Las herramientas que leen datos del BCU —`cotizacion`, `cotizacion_mensual`, `pesos_constantes` y
`variacion_real`— son solo para stdio: no están en el servidor remoto hasta tener autorización expresa
del BCU (#134). `validar_documento` y el prompt `escribania` también son solo para stdio: no envíes
cédulas ni RUT al servidor remoto, aunque una versión anterior los admita.
El perfil general también expone las guías
mediante recursos, 17 prompts y plantillas.
Se atienden como mucho dos llamadas a la vez, con un turno por
herramienta y la misma
caché para todos los clientes. Las nuevas fuentes no se precalientan automáticamente: la primera
consulta puede tardar. `diagnostico` no está entre ellas; si se publicara, ocultaría la carpeta de la
caché porque mostraría el usuario del sistema (`EN_REMOTO` en `servidor.py`).

El paquete opcional `comercial` no publica las otras herramientas ni pasarelas: tiene solo
`calidad_agua`, `clima`, `observaciones_inumet`, `balance_hidrico` y `precio_tierra`, más los recursos
`uru://origen-comercial` y `uru://estado-comercial`, y sus equivalentes JSON `GET /v1/origen.json` y
`GET /v1/estado-datos.json`. No publica las guías del perfil general. Reutiliza los mismos wrappers saneados y cupos.
Ver [configuración y nota de origen](api-agua-agro.md#paquete-comercial-inicial-opcional).
No modifica la instancia pública por cambiar este documento; requiere un despliegue autorizado.

El diseño (caché compartida, límite de pedidos, `diagnostico`) está en
[`docs/2026-11-18-plan-http.md`](docs/2026-11-18-plan-http.md).

Para integrarlo a un proceso hay una política escrita: [`docs/estabilidad.md`](docs/estabilidad.md)
dice qué cuenta como cambio mayor, cuánto margen tiene un parámetro antes de irse, por qué un
argumento desconocido es un error y cómo se ve la versión desde el cliente.

Para correrlo en un VPS con Docker y Caddy (TLS automático) hay una receta en
[`docs/despliegue-docker.md`](docs/despliegue-docker.md), con los archivos en `deploy/`.

[← Volver al README](../README.md)
