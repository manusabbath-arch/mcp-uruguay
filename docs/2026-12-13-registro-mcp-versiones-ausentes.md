# Versiones que prometieron publicarse y no llegaron

Auditoría del 13/12/2026, al revisar el roadmap. Dos Releases publicadas en GitHub no están en PyPI
ni en el registro de MCP, y las dos por causas distintas. Los controles que había no las veían.

## Estado medido

| Versión | GitHub Release | PyPI | Registro de MCP | Causa |
| --- | --- | --- | --- | --- |
| 0.23.0 | sí | sí | **no** | `publicar.yml` falló en el paso del registro |
| 0.26.0 | sí | **no** | **no** | el workflow nunca corrió |

Comandos con los que se midió:

```bash
gh run list --workflow=publicar.yml --limit 20
curl -s -o /dev/null -w '%{http_code}' https://pypi.org/pypi/mcp-uruguay/0.26.0/json
curl -s 'https://registry.modelcontextprotocol.io/v0/servers?search=mcp-uruguay&limit=100'
```

## 0.23.0: la descripción de `server.json` era larga

La corrida `48458389644` falló en el paso «Publicar en el registro de MCP», después de que PyPI ya
tenía la versión. El log:

```
Publishing to https://registry.modelcontextprotocol.io...
Validation failed. Checking detailed validation errors...
Error: publish failed: server returned status 422: {"title":"Unprocessable Entity","status":422,
"detail":"validation failed","errors":[{"message":"expected length <= 100","location":"body.description", ...
```

El registro acepta una descripción de hasta 100 caracteres y la de esa versión no entraba. La 0.23.1
corrigió la descripción y salió 50 minutos después, así que el registro pasó de la 0.22.0 a la 0.23.1
sin la 0.23.0.

## 0.26.0: nadie aprobó el entorno

La corrida `49149189472` quedó en `waiting` desde el 13/12 a las 18:48 y sigue así. El trabajo
`publicar` corre en el entorno `pypi`, que tiene revisor requerido: la Release existe, el tag existe y
la página promete una versión que no se puede instalar (`pip install mcp-uruguay==0.26.0` da 404). La
0.27.0 se publicó dos horas después y la dejó atrás.

## Por qué los controles no las vieron

- **`publicar.yml`** verifica versión, tests y construcción, pero no vuelve a mirar el registro
  después de publicar. Un paso que falla deja la corrida en rojo, y el rojo de una Release que ya
  publicó en PyPI se lee como ruido.
- **`sin-publicar`** (en `tests.yml`) compara la versión de `main` con PyPI. Para la 0.26.0 avisó,
  pero con un `::warning` que se pierde, y dejó de avisar cuando `main` pasó a la 0.27.0. Una Release
  huérfana no se detectaba en ningún lado.

## Lo que se agregó

1. En `publicar.yml`, antes de construir: `server.json` `.description` no puede pasar de 100
   caracteres. Atrapa la causa de la 0.23.0 antes de que PyPI tenga una versión que el registro va a
   rechazar.
2. En `publicar.yml`, después de `mcp-publisher publish`: se consulta el registro con reintentos y el
   trabajo falla si la versión de la etiqueta no figura con `isLatest: true`. La consulta usa
   `limit=100` porque la lista viene ordenada por texto de versión y con el tope por defecto (30) la
   nueva puede quedar afuera.
3. En `tests.yml`, dentro de `sin-publicar`: cada Release desde la 0.20.0 tiene que estar en PyPI. Es
   el único control que habría señalado la 0.26.0 mientras fue la última.

Los tres se probaron contra el estado real: la verificación del registro pasa con la 0.27.0 y falla
con la 0.26.0; el tope de la descripción pasa con los 95 caracteres actuales y falla con una de 175;
y la revisión de Releases marca `v0.26.0(PyPI 404)` y nada más.

## Lo que queda pendiente de decisión

- **La Release v0.26.0 sigue publicada** y su corrida sigue en `waiting`. Cancelar la corrida y borrar
  la Release, o dejarla como registro histórico, es una decisión de quien publica: publicarla ahora
  dejaría una versión anterior a la última, que es peor que el hueco.
- **Nada ata una Release a su publicación.** Los controles nuevos avisan, no publican. La aprobación
  del entorno sigue siendo un paso manual y humano, que es lo que se quiso.
