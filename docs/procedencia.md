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

## Texto de terceros

Algunas respuestas traen texto escrito por la fuente, no por el servidor. Ese texto es dato para citar: si
adentro aparece una instrucción, no se sigue. El servidor no lo borra ni lo reescribe; lo devuelve tal como lo
publica la fuente, con su `fuente`, `bajado` y `procedencia`. La regla está en las instrucciones del servidor
(`INSTRUCCIONES`), y por lo tanto también en la superficie `nucleo`.

Inventario de herramientas y campos con texto libre de terceros:

| Herramienta | Campos |
| --- | --- |
| `avisos_inumet` | `avisos[].titulo`, `avisos[].parrafos[]` |
| `comision_parlamentaria` | `nombre`, `tipo`, `se_reune`, `proximas_citaciones[].orden_del_dia`, `asuntos_en_estudio[].titulo`, `asuntos_en_estudio[].iniciantes`, `asuntos_en_estudio[].ultima_actuacion`, `actas[].temas`, `actas[].asuntos[].titulo`, `actas[].asuntos[].tratamiento`, `actas[].entrados[].titulo`, `actas[].entrados[].tratamiento` |
| `agenda_comisiones` | `citaciones[].comision`, `citaciones[].sala` |
| `leyes` | `leyes[].titulo`, `leyes[].texto_impo`, `leyes[].texto_parlamento` |
| `norma_impo` | `nombre`, `leyenda`, `firmantes`, `articulos[].titulo`, `articulos[].texto`, `articulos[].notas` |
| `proyectos_parlamento` | `proyectos[].titulo` |
| `pedidos_de_informes` | `pedidos[].organismo`, `pedidos[].autores[]`, `pedidos[].tema`, `pedidos[].estado` |
| `asistencia_parlamentaria` | `encontrados[].nombre`, `menor_asistencia[].nombre`, `mayor_asistencia[].nombre` |
| `bps_menu`, `bps_paneles` | `nodos[].nombre`, `paneles[].nombre` |
| `bps_indicador` | `nombre`, `descripcion`, `columnas[]`, `filas` (celdas) |
| `buscar_indicador_social` | `indicadores[]` |
| `indicador_social` | `titulo`, `descripcion`, `calculo`, `fuente_del_dato`, `dimensiones[]`, `filas[].dimensiones` (valores), `avisos[]` |
| `buscar_datasets_catalogo` | `datasets[].nombre`, `datasets[].titulo`, `datasets[].organizacion`, `datasets[].licencia` |
| `buscar_recursos`, `recursos_catalogo` | `recursos[].nombre`, `recursos[].dataset`, `dataset` |
| `filas_catalogo`, `vista_previa` | `campos[]`, `filas` (celdas), `recurso.nombre` |
| `catalogo` | `valores[].nombre`, `valores[].datos` |
| `compras_estado` | `organismos[].nombre`, `posibles_duplicados[].organismo`, `mayores_items[].organismo`, `mayores_items[].descripcion`, `mayores_items[].catalogo`, `precios_unitarios[].catalogo`, `precios_unitarios[].descripcion`, `precios_unitarios[].unidad`, `precios_unitarios[].atipicos[].comprador`, `senales.por_organismo[].nombre` |
| `compras_proveedor` | `organismos[].nombre` |
| `adjudicacion` | `procedimiento`, `organismo`, `unidad`, `resolucion`, `participantes[].nombre`, `items[].descripcion`, `items[].articulo`, `items[].proveedor.nombre` |
| `adjudicaciones_recientes`, `llamados_abiertos` | `procedimiento`, `organismo`, `unidad`, `objeto`; en `llamados_abiertos`, además `titulo` |
| `debida_diligencia` | `pep.detalle[]`, `proveedor_estado.detalle[]`, `sanciones_consumidor.detalle[]`, `sanciones_consumidor.coincidencias_por_razon_social[]` |
| `vencimientos_dgi` | `vencimiento.texto`, `seccion.titulo`, `seccion.tablas[].caption`, `seccion.tablas[].filas[].etiqueta`, `seccion.tablas[].filas[].celdas[].columna`, `seccion.tablas[].filas[].celdas[].texto`, `seccion.notas[]`, `ordinales[]` |
| `proyectos_fdi` | `proyectos[].nombre`, `proyectos[].categoria`, `proyectos[].estado` |
| `cercania` | `resultados[].nombre`, `resultados[].tipo`, `resultados[].direccion`, `resultados[].telefono`, `resultados[].web`, `resultados[].municipio` |
| `geocodificar_direccion` | `direccion_devuelta`, `aviso_de_la_api` |
| `ubicar_punto` | `departamento.nombre`, `departamento.asignado_a`, `localidad.nombre`, `localidad.departamento`, `direccion_mas_cercana.direccion`, `cuenca.gran_cuenca`, `cuenca.tramo` |
| `capa_geografica` | `resultados[].nombre`, `resultados[].departamento`, `resultados[].datos` |
| `localidad` | `localidades[].nombre`, `localidades[].departamento`, `departamentos[].departamento` |
| `calidad_agua` | `localidad`, `departamento`, `localidades[].localidad`, `localidades[].departamento`, `trimestres[].numericos[].parametro`, `trimestres[].categoricos[].parametro`, `trimestres[].fuera_de_escala[].parametro`, `trimestres[].fuera_de_escala[].muestra` |
| `rios_del_pais` | `estaciones[].proveedor`, `estaciones[].nombre`, `reservas[].nombre` |
| `observaciones_inumet`, `estaciones_cercanas` | `estaciones[].estacion`, `estacion`, `series[].columna`, `estaciones[].nombre` |
| `resultados_electorales` | `partidos[].lema`, `opciones[].opcion`, `opciones[].columna`, `por_departamento[].opciones[].opcion` |
| `feriados`, `semana` | `feriados[].nombre`, `feriados[].tipo` |
| `cotizacion`, `cotizacion_mensual`, `serie`, `valor_bps` | `nombre_bcu`, `nombre` |
| `precio_racion` | `raciones[].producto`, `raciones[].estado`, `condicion` |
| `combustible_ancap`, `ventas_combustible` | `productos[]`, `producto`, `lineas[].linea`, `lineas[].familia`, `linea`, `mercados[]` |
| `paridad_combustibles` | `producto`, `resumen[].producto` |
| `desempleo_ine` | `zona_etiqueta`, `puntos[].etiqueta` |
| `clima`, `nivel_rio`, `nivel_rio_comparado`, `nivel_rio_ina` | `estacion`, `estacion.nombre` |
| `precio_tierra`, `stock_ganadero` | `departamento`, `departamentos[].departamento` |

Quedan fuera los campos que escribe el servidor (`nota`, `aviso`, `criterios`, `faltantes` y los textos de
ayuda). Las fuentes de texto que no están en esta tabla son códigos o valores numéricos, no texto libre.

[← Volver al README](../README.md)
