# Procedencia: de dónde salió cada cifra

Qué trae cada bloque de `procedencia`, qué significa un `null` y por qué el sha256 permite verificar el número contra los bytes y no contra la palabra del servidor.

Cada respuesta trae dos campos para citar el dato:

- `fuente`: quién lo publica.
- `bajado`: cuándo se obtuvo la copia que se usó, en hora de Uruguay con su desplazamiento (`-03:00`).

Si para responder hubo que usar una copia que ya debía refrescarse y la fuente no respondió, la respuesta
trae además `copia_vencida: true` y un `aviso`: el dato puede estar desactualizado.

Y **todas** las herramientas agregan `procedencia`, una lista de bloques con la misma forma:

- `fuente`: la institución que publica el dato.
- `url`: una URL que permite repetir la consulta.
- `periodo`: el período que cubre el dato devuelto (`2026-01/2026-03`; un solo valor si es uno).
- `publicado`: cuándo lo publicó la fuente.
- `descargado`: cuándo se descargó la copia o se hizo la consulta en vivo; con varios archivos, la última descarga.
- `bajado`: sello de la copia local. En detalle completo, si falta o no hay una copia única,
  vale `null` con motivo en `faltantes`. En un manifiesto, consultá `archivos[].bajado`.
  Descargar hoy una serie de 2020 no cambia su `periodo` ni su fecha de publicación.
- `licencia`: la licencia que declara la fuente.
- `faltantes`: `{campo: motivo}` de cada campo que quedó en `null`.

Lo que no se conoce es `null` y su motivo está en `faltantes`: nunca una cadena vacía, nunca una URL o una
licencia supuesta. Si intervienen varias fuentes, hay bloques de cada una. Cuando la herramienta leyó
copias del disco, cada copia es un bloque que además trae su `archivo` (relativo a la caché), `sha256`,
`bajado` y `bytes`: con eso el número se verifica contra los bytes exactos que leyó el servidor, sin tener
que creerle. Una consulta en vivo o un cálculo local trae un solo bloque, sin esos cuatro campos.

```json
"procedencia": [
  {
    "fuente": "Banco Central del Uruguay (BCU), cotizaciones",
    "url": null,
    "periodo": "2026-10-02",
    "publicado": null,
    "descargado": "2026-10-09T20:45-03:00",
    "licencia": null,
    "faltantes": {
      "url": "el BCU se consulta por un web service SOAP (POST) en cotizaciones.bcu.gub.uy; no hay URL GET que repita la consulta",
      "publicado": "la fuente no informa su fecha de publicación en lo que este servidor lee",
      "licencia": "la fuente no declara una licencia en lo que este servidor lee; no se supone ninguna"
    },
    "archivo": "bcu/2225_2026-10.xml", "sha256": "9f2c…", "bajado": "2026-10-09T20:45-03:00", "bytes": 41233
  }
]
```

`descargado` y `bajado` valen lo mismo en un bloque con copia. Las licencias que se declaran son las que
el catálogo informa de cada dataset (medidas el 2026-12-09): «Licencia de DAG de Uruguay» en los datasets de
catalogodatos.gub.uy y «Licencia de Datos Abiertos - Uruguay» en el de OSE. El resto de las fuentes no
declara una en lo que el servidor lee, y se informa así.

```json
{
  "moneda": "USD",
  "fecha_pedida": "2026-10-04",
  "fecha_cotizacion": "2026-10-02",
  "valor_en_pesos": 40.342,
  "nota": "Se usó la cotización del 2026-10-02, último día publicado antes del 2026-10-04. ...",
  "fuente": "Banco Central del Uruguay, web service de cotizaciones (cotizaciones.bcu.gub.uy)",
  "bajado": "2026-10-09T20:45-03:00"
}
```

[← Volver al README](../README.md)
