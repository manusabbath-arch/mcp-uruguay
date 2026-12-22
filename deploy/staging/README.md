# Staging offline del piloto MCP

Este perfil no publica puertos, no usa TLS ni credenciales, y no es una configuración de producción. El proxy comparte el espacio de red con la aplicación para que Uvicorn escuche exclusivamente en loopback. No se cambia el transporte stdio ni el catálogo remoto. El perfil fija el paquete HTTP `general` para esta versión (23 herramientas MCP); no utiliza el paquete comercial ni expone la API JSON del servidor.

## 1. Preparar imágenes y artefactos locales

Usar imágenes Linux de Python 3.13 con `venv` y de Nginx con `/usr/sbin/nginx`, previamente aprobadas y cargadas para la plataforma de prueba. Registrar sus digests de origen, IDs locales y plataforma. Si falta una imagen o un wheel, **detener el paso**: no descargar nada en esta prueba. El wheelhouse debe contener wheels compatibles con el Python, la arquitectura y la libc de la imagen, no sdists.

Desde la raíz del worktree, en una sesión que apunte al daemon local:

```sh
set -eu
unset DOCKER_CONTEXT DOCKER_TLS_VERIFY DOCKER_CERT_PATH
export DOCKER_HOST=unix:///var/run/docker.sock UV_PYTHON_DOWNLOADS=never
# PILOT_PYTHON_IMAGE, PILOT_PROXY_IMAGE: referencias locales verificadas e inmutables.
# PILOT_APP_IMAGE: referencia local exclusiva para este candidato.
# WHEELHOUSE: directorio local aprobado con los wheels de las dependencias.
: "${PILOT_PYTHON_IMAGE:?}" "${PILOT_PROXY_IMAGE:?}" "${PILOT_APP_IMAGE:?}" "${WHEELHOUSE:?}"
docker image inspect "$PILOT_PYTHON_IMAGE" "$PILOT_PROXY_IMAGE" \
  --format '{{.Id}} {{.Os}}/{{.Architecture}} {{json .RepoDigests}}'

context=$(mktemp -d)
artifacts=$(mktemp -d)
mkdir "$context/wheels" "$context/app"
uv export --locked --offline --no-dev --extra remoto --no-emit-project --no-header \
  -o "$context/requirements.txt"
SOURCE_DATE_EPOCH="$(git show -s --format=%ct HEAD)" \
  uv build --offline --wheel --out-dir "$artifacts"
cp "$WHEELHOUSE"/*.whl "$context/wheels/"
cp "$artifacts"/mcp_uruguay-*.whl "$context/app/"
(cd "$context" && sha256sum app/mcp_uruguay-*.whl > wheel.SHA256)
# El builder local no debe consultar un registry. Si no admite este modo, no continuar.
DOCKER_BUILDKIT=0 docker build --pull=false --network=none \
  --build-arg PILOT_PYTHON_IMAGE="$PILOT_PYTHON_IMAGE" \
  --iidfile "$artifacts/image.id" -t "$PILOT_APP_IMAGE" \
  -f deploy/staging/Dockerfile "$context"
docker image inspect "$PILOT_APP_IMAGE" --format '{{.Id}} {{.Os}}/{{.Architecture}}'
```

El Dockerfile instala dependencias con hashes de `uv.lock`, verifica el wheel de la aplicación y no incluye el wheelhouse en la imagen final. Guardar SHA Git, versión de `uv` y del backend de build, hashes de requisitos y wheel, IDs de ambas bases y de la imagen resultante. El ID local no demuestra que exista un digest publicado. Eliminar solo los dos directorios temporales propios tras conservar los recibos. No montar el socket de Docker en ningún contenedor.

## 2. Validar staging

Ejecutar `python deploy/staging/check_config.py` para verificar la configuración sin daemon ni imágenes. Esta prueba no ejecuta Nginx. Sus comprobaciones siguen activas con `python -O`; un fallo termina con código distinto de cero y no imprime éxito.

Usar un nombre de proyecto exclusivo. No agregar `ports` ni conectar el perfil offline a otra red. `docker compose` puede sustituirse por el binario standalone `docker-compose` v2.

```sh
export PILOT_PROXY_IMAGE PILOT_APP_IMAGE
pilot() { docker compose -p mcp-uruguay-pilot-offline -f deploy/staging/compose.yml "$@"; }
pilot config --quiet
pilot up -d --pull never --no-build --wait
pilot exec -T app /opt/mcp-uruguay/bin/python -c \
  "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8080/health', timeout=3).read().decode())"
```

| Comprobación | Evidencia requerida |
| --- | --- |
| Identidad, acceso y recursos | UID/GID 10001 en ambos procesos; ni proxy ni aplicación tienen puertos publicados. Confirmar red interna, filesystem de solo lectura, caché escribible y límites de CPU, RAM y PIDs. |
| Protocolo vía proxy | En `http://127.0.0.1:8080/mcp`, negociar la sesión y listar exactamente las 23 herramientas del paquete general con la sonda de staging. Desde la raíz, `pilot exec -T app /opt/mcp-uruguay/bin/python - < deploy/staging/sonda.py` lista sin consultar fuentes. Agregar `--fixture` después de `python -` únicamente con el histórico sintético previamente sembrado. `/health` no valida MCP. |
| Controles de transporte | Confirmar los resultados de Host y Origin permitidos/denegados y la política de encabezados del proxy. Preservar `Accept`, `Content-Type`, la versión MCP y `Retry-After`. El proxy reemplaza XFF; no confiar en la IP de usuario detrás de un salto no verificado. |
| Sobrecarga | Medir latencia de fixture, límite concurrente, 429 y `Retry-After`. El límite cuenta solicitudes HTTP, no herramientas invocadas. Los resultados desde loopback no representan usuarios distintos. |
| Persistencia y corte | Registrar una huella de archivo de prueba en el volumen, reiniciar `app` y verificar que coincide. Si se recrea `proxy`, recrear también `app`: comparten red. Nunca rellenar la caché desde red real en staging. |

### Sembrar el fixture sin red

Usar un proyecto de staging exclusivo con un volumen **vacío** (solo puede contener `.keep` generado por la imagen). Con el perfil anterior ya iniciado, desde la raíz del repositorio:

```sh
pilot exec -T app /opt/mcp-uruguay/bin/python -c \
  "import sys; from pathlib import Path; Path('/tmp/estaciones.xml').write_bytes(sys.stdin.buffer.read())" \
  < tests/fixtures/salto_grande_estaciones_recorte.xml
pilot exec -T app /opt/mcp-uruguay/bin/python - /tmp/estaciones.xml \
  < deploy/staging/sembrar_fixture.py
pilot exec -T app /opt/mcp-uruguay/bin/python - --fixture < deploy/staging/sonda.py
```

El sembrador usa el XML local de estaciones y genera 288 lecturas **sintéticas** de altura de río del 1 al 3 de septiembre de 2026 (cada 15 minutos). Se niega a sobrescribir una caché no vacía, funciona únicamente en el perfil de staging local y bloquea sockets durante la siembra. La salida esperada del sembrador es `estado: ok` y `con_H: 288`; la sonda debe devolver además `herramientas: 23`. Ante un error, conservar el volumen para diagnóstico y elegir otro proyecto de prueba; no importar ni purgar cachés de producción.

Si la sonda falla, `codigo: catalog_mismatch` identifica un catálogo incorrecto o con duplicados y `codigo: fixture_coverage_mismatch` identifica una cobertura de fixture incorrecta. No devuelve texto arbitrario de excepciones.

La sonda histórica `scripts/sonda_remota.py` espera cinco herramientas de una versión anterior; no acredita el catálogo general de esta revisión. La sonda de staging no sustituye la verificación de otros perfiles.

No usar este proxy para tráfico público: el ejemplo escucha solo en el espacio de red compartido y no termina TLS. El techo de 256 KiB aplica al **cuerpo de la solicitud**, no a la respuesta. Los límites de memoria, concurrencia y tiempos son valores iniciales, no un SLA. La compatibilidad HTTPS de Origin, DNS, firewall, acceso exterior y autenticación no se demuestran con este perfil.

## 3. Detener y volver a la imagen anterior

Guardar antes las referencias verificadas del proxy y la aplicación anterior junto con sus IDs. Para cortar staging, ejecutar `pilot down` **sin** `-v`. Para restaurar, elegir ambas referencias anteriores, comprobar sus IDs y ejecutar `pilot up -d --pull never --no-build --wait` sobre el mismo proyecto. Usar la misma red y volumen; repetir las sondas. No borrar volúmenes, importar caché de producción ni restaurar una imagen cuya compatibilidad con la caché no se haya probado.

Antes de aprobar una exposición real:

- [ ] Build offline, sonda a través del proxy, consumo con cliente real y rollback comprobados; registrar los digests y los fallos pendientes.
- [ ] Manu aprueba por separado destino, operación y credencial del inventario. Confirmar topología, capacidad, TLS, Host/Origin, identidad cliente y trazabilidad IP.
- [ ] Manu aprueba por separado exposición y autenticación, cambios de DNS/firewall/proxy y gasto. Mantener el dominio raíz, servicios actuales y stdio intactos.
