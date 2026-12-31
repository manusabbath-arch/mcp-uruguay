# Snapshot precomputado de fuentes pesadas

La primera consulta a OSE (122 MB), INUMET (14,6 MB) o INIA tarda y depende de la red. Un snapshot
empaqueta una copia ya descargada de esas fuentes en un `tar.gz` determinista con sha256 por archivo y
un manifiesto adentro; otra máquina lo instala en la caché sin red y sin volver a bajar lo mismo.

## Construir

```bash
python -m mcp_uruguay.snapshot construir snapshot-pesados.tar.gz
```

- Conjunto por defecto `pesados`: `ose/`, `inia/`, `inumet/`, `inia_grilla/`, `ina/`.
- `--conjunto todo` incluye toda la caché (menos `.nuevo`/temporales y `_fallos.json`).
- `--origen DIR` empaqueta otra carpeta de caché.
- Deja `snapshot-pesados.tar.gz.sha256` al lado, con el sha256 del archivo comprimido.
- El archivo es determinista: los mismos bytes de entrada dan el mismo sha256 (fecha fija dentro del
  manifiesto si se pasa `--fecha`).

## Verificar e instalar

```bash
python -m mcp_uruguay.snapshot verificar snapshot-pesados.tar.gz --sha256 <sha256 publicado>
python -m mcp_uruguay.snapshot instalar snapshot-pesados.tar.gz
```

`instalar` verifica el sha256 del tar.gz y el de cada archivo contra el manifiesto **antes** de escribir;
luego copia a la caché solo los archivos que faltan. Una copia existente no se pisa (puede ser más nueva
que el snapshot); con `--forzar` se reemplaza. `--destino DIR` instala en otra carpeta.

Para que el servidor instale el snapshot al arrancar (stdio o `--remoto`):

```bash
mcp-uruguay --snapshot-instalar snapshot-pesados.tar.gz
```

El manifiesto trae `schema_version` (versión del contrato de herramientas), `snapshot_version`,
`schema_version` del snapshot y la lista `archivos: [{archivo, sha256, bytes}]`. El snapshot no cambia
ninguna lógica de datos: es la misma copia que el servidor habría bajado, con su sha256 verificable.

## Publicación automática

`.github/workflows/snapshot.yml` corre al publicar una Release (o a mano desde Actions con la etiqueta):
precalienta la caché en un runner limpio, construye `snapshot-pesados.tar.gz` y lo adjunta a la Release
junto con su `.sha256`. El precalentado usa `--precalentar --conjunto pesados`: informa todas las fallas,
pero solo una fuente que compone el snapshot hace fallar el paso y frena la subida. Quien instala verifica
con el sha256 publicado:

```bash
python -m mcp_uruguay.snapshot instalar snapshot-pesados.tar.gz --sha256 <sha de la Release>
```

## Instalación al arrancar desde una URL

```bash
MCP_URUGUAY_SNAPSHOT_URL=https://.../snapshot-pesados.tar.gz \
MCP_URUGUAY_SNAPSHOT_SHA256=<sha de la Release> \
mcp-uruguay --remoto
```

Si la URL está definida y la descarga o el sha256 fallan, el arranque se detiene para no servir con una
caché que se cree completa.
