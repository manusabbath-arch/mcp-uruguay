# La serie del BCU y el mes en curso: el corte en «hoy»

Qué garantiza cada respuesta que arma un promedio o un índice con la serie diaria del BCU —
`cotizacion_mensual`, `pesos_constantes` y `variacion_real`, todas por la vía de `cache.bcu_serie`.

## El problema

El BCU publica sus cotizaciones con anticipación, así que la copia en disco del mes en curso puede
traer fechas posteriores a hoy. `bcu_serie` recortaba **la descarga** en «hoy» pero devolvía **todas**
las filas que lograba parsear del mes. Con eso, el promedio de octubre del 9 se armaba con 31 fechas
en lugar de las 9 que van hasta ese día: el número que recibía quien preguntaba no era el de «hasta
hoy».

## Lo que hace ahora

`bcu_serie(moneda, desde, hasta, hoy=...)` devuelve exactamente las fechas del rango pedido,
**inclusive en los dos extremos y recortadas en «hoy»** (el `hasta` efectivo es `min(hasta, hoy)`):

- Cada mes entra al rango, se lee entero, y el resultado se filtra a las fechas `desde <= fecha <= hasta`.
- El recorte es **del resultado, no de la copia**. El archivo del mes en curso se guarda y se lee
  completo: el recorte no trunca el archivo ni dispara una nueva descarga. Una consulta que pida una
  parte del mes ya cubierta sirve la misma copia. (Que la copia se vuelva a bajar en otra consulta
  depende de su propia vigencia —el refresco de tres horas del mes en curso, o un mes que se cerró—,
  no del recorte.)
- Un rango que cubre un mes cerrado completo no cambia: se sirven todas sus fechas.
- Una consulta de un subconjunto explícito de fechas de un mes (por ejemplo, un `desde`/`hasta`
  interno) devuelve solo las fechas pedidas.
- Un mes en curso que todavía no publicó nada (el 1.º de enero) sigue aportando cero días, no un error.

## Lo que no cambia

- La consulta diaria (`cotizacion`) de un día ya publicado: el día está en la serie, el corte no lo
  toca, mismo número y misma nota.
- Los promedios, variaciones y conversiones de meses cerrados: misma entrada, misma salida.
- El esquema de entrada y de salida de las herramientas y la procedencia: el corte no agrega campos;
  cada copia sigue citando su `sha256` y su fecha de bajada, que respaldan el archivo entero.
- El redondeo documentado: el promedio mensual se redondea a 6 decimales (lo hace el lector de
  `uydatos`), la conversión a pesos a 2 y los porcentajes a 4.

## Cómo se prueba

`tests/test_cache_bcu_cutoff.py` publica XML del BCU con fechas conocidas **antes** de pedir la serie,
fija el reloj en una fecha de Uruguay (sin tocar la zona de la máquina) y corre contra una caché
temporal: sin red y sin la caché de quien ejecuta. Cubre el corte de la serie, las tres herramientas y
el mismo resultado por el cliente MCP (`mcp.Client`). Los casos de un mes cerrado y de la consulta
diaria de un día publicado fijan que lo histórico no se mueve; la copia en disco se verifica por sus
bytes y su mtime, que el corte no altera.
