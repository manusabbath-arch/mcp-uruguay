# Contrato de datos · v1.0

Qué son las series de valores que devuelve el servidor remoto, con la misma forma sea cual sea la fuente.

`procedencia` dice de dónde salió la respuesta: la institución, el archivo, su sha256 y cuándo se bajó.
`contrato_datos` dice qué es cada serie de valores: en qué unidad está, a qué período corresponde, si la fuente lo
publica así o lo calculó el servidor, y si es provisorio o definitivo. Lo que no se sabe no se completa:
queda en `faltantes`, con su motivo.

Versión 1.0, del 2026-12-18. Cubre las 23 herramientas del [servidor remoto](docs/remoto.md) y las cinco
locales que también lo devuelven (`cotizacion`, `cotizacion_mensual`, `pesos_constantes`, `variacion_real`
y `validar_documento`). El resto de las herramientas todavía no lo devuelve.

## La forma

```json
"contrato_datos": {
  "version": "1.0",
  "series": [
    {
      "serie": "DLS. USA BILLETE",
      "valores_en": "meses[].promedio",
      "periodos_en": "meses[].mes",
      "periodo": null,
      "unidad": "UYU por USD",
      "unidad_en": null,
      "estado": null,
      "fecha_publicacion": null,
      "url_fuente": null,
      "calculo": "promedio de las cotizaciones diarias que el BCU publicó en el mes (`dias`); ...",
      "faltantes": {
        "estado": "la fuente no publica si el valor es provisorio, definitivo o revisado",
        "fecha_publicacion": "...",
        "url_fuente": "el BCU se consulta por un web service SOAP (POST) ..."
      }
    }
  ]
}
```

Cada serie describe un grupo de valores de la respuesta, y todos los valores del grupo comparten lo que la
serie declara. Las series no copian los valores: dicen dónde están.

| Campo | Qué lleva |
| --- | --- |
| `serie` | Qué se mide, en palabras. |
| `valores_en` | Dónde están los valores dentro de la respuesta (ruta, abajo). |
| `periodos_en` | Dónde está el período de cada valor, en la misma posición; `null` si no hay uno por valor. |
| `periodo` | El período de todos los valores, cuando es uno solo (`desde/hasta`); si no, `null`. |
| `unidad` | La unidad de medida. |
| `unidad_en` | Dónde está la unidad, cuando la trae la respuesta (por ejemplo, un parámetro de OSE por fila). |
| `estado` | `provisorio`, `definitivo` o `revisado`, si la fuente lo dice. |
| `fecha_publicacion` | Cuándo publicó la fuente el dato. Sale de `procedencia[].publicado`. |
| `url_fuente` | La URL que repite la consulta. Sale de `procedencia[].url`. |
| `calculo` | Cómo obtuvo el servidor el valor. `null` quiere decir que la fuente lo publica así. |
| `faltantes` | `{campo: motivo}` de cada campo de los de arriba que quedó sin saber. |

Una respuesta sin valores numéricos (validar un documento, la semana del año, el catálogo, los avisos) trae
`series: []` y `sin_valores` con el motivo. Una serie cuya ruta no encuentra ningún valor que no sea `null`
no se lista.

### Rutas

- `a.b` entra en un objeto.
- `a[]` recorre una lista y `a[2]` toma su elemento 2, contando desde 0.
- `a{}` toma los valores de un diccionario y `a{clave}` sus claves, en el mismo orden. `a{2}` toma su valor
  2, en el orden de la respuesta.
- Los sufijos se encadenan: `a{0}[]` recorre la lista que es el primer valor de `a`.

`meses[].promedio` son los promedios de cada mes; `indice_usado{}` y `indice_usado{clave}` son los valores
del índice y sus meses. Un valor `null` en la respuesta es «sin dato», no cero. La ruta lo conserva en su
posición, así que el valor `i` de `valores_en` corresponde al período `i` de `periodos_en`. Esa
correspondencia no vale para `unidad_en`, que se lee aparte: cuando cambia de fila en fila, la unidad es la
de la fila que contiene el valor.

Cuando una respuesta trae varias magnitudes en la misma lista, hay una serie por magnitud y la ruta la
elige por posición. Por ejemplo, el viento de INUMET trae dirección e intensidad: `series[0].dias[].valor` y
`series[1].dias[].valor`, cada una con su `columna` en el nombre de la serie. Las reservas de DINAGUA usan
`reservas[0].parametros{1}[].valor`, porque los nombres de sus parámetros llevan punto (`H.obs`).

### Lo que la versión 1.0 no describe

El contrato describe las series de valores de cada herramienta, no todos los números de la respuesta. Quedan
sin serie, por ahora, estadísticos y auxiliares que el servidor calcula al lado de los valores:

- `nivel_rio`: `variacion_en_el_periodo` y `caudal_Q_media`.
- `nivel_rio_comparado`: `posicion` y `actual.cobertura`.
- `rios_del_pais`: `minimo`, `maximo` y `variacion_24h` de cada estación.
- `nivel_rio_ina`: los umbrales de `niveles`.
- `clima` en modo tendencia: `error_estandar`.
- `balance_hidrico`: `decadas`.
- Conteos como `lecturas`, `con_valor` o `encontradas`.

Todos son cálculos del servidor. Si hace falta citarlos, la descripción de la herramienta dice cómo se
obtienen.

## Cómo se cita un número

1. El valor y su período, de `valores_en` y `periodos_en` (o `periodo`).
2. La unidad.
3. Si `calculo` no es `null`, que es un cálculo del servidor y cuál.
4. La fuente y la fecha de descarga, de `procedencia`.
5. Lo que está en `faltantes`, si importa para el uso. Por ejemplo, que la fuente no dice si el dato es
   provisorio.

## Qué no cambia

`procedencia` y `criterios` siguen igual. El contrato no cambia ningún campo de las respuestas: agrega
`contrato_datos` al lado.

## Por qué es por serie y no valor por valor

El plan proponía repetir estos campos en cada valor. Hay dos motivos para no hacerlo:

- **La mayoría de los números del remoto los calcula el servidor**: medias diarias de lecturas cada 15 minutos,
  promedios mensuales, conteos de días hábiles. Llamarlos «el valor tal como lo publica la fuente» los
  haría pasar por publicados. `calculo` los marca.
- **Repetir los campos multiplica la respuesta**: `clima` puede traer 400 días con cinco variables. Por serie,
  el bloque pesa un 7 % de una respuesta de `clima` de diez días (3.119 de 42.173 caracteres) y un 23 % de
  una de `cotizacion`. Medido el 2026-12-18.

La decisión es del 2026-12-18. La forma es como la de SDMX, donde los atributos van en la serie y las
observaciones llevan solo período y valor.

## Versiones

- **1.0** (2026-12-18): primera versión. Cubre las 23 herramientas del remoto. El 2026-12-21 suma las cuatro
  del kit del contador (`vencimientos_dgi`, `tasas_dgi`, `valor_bps`, `variacion_real`), sin cambiar la forma. El 2026-12-23
  sale `valor_bps`: el BPS no responde desde el servidor público.

Un cambio que saque o renombre un campo es otra versión mayor. Sumar un campo o una herramienta es una
versión menor. `claim_id`, un identificador verificable de cada valor, está previsto para una versión
posterior.

El código está en `src/mcp_uruguay/contrato_datos.py` y la prueba en `tests/test_contrato_datos.py`, que exige
que cada herramienta del remoto tenga especificación y que cada ruta lleve a valores.

[← Volver al README](README.md)
