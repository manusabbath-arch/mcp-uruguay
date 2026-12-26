---
name: campo-en-salto
description: "Tierra, lluvia y agua en el suelo en Salto. Arrendamiento de la tierra, lluvia y agua en el suelo en Salto, año por año y sin mezclar alcances."
---

# Tierra, lluvia y agua en el suelo en Salto

> Archivo generado por `scripts/generar_skills.py` desde `src/mcp_uruguay/guias.py`. No editar a mano: se regenera y `--check` falla si difiere.

¿Cómo vienen el arrendamiento de la tierra, la lluvia y el agua en el suelo en Salto entre <desde> y <hasta>? Usá años completos y seguí este orden:

1. `precio_tierra` con tipo `arrendamientos`, departamento `Salto`, desde `<desde>` y hasta `<hasta>`. Es el departamento entero, en dólares corrientes por hectárea y por año, solo con operaciones de 10 o más hectáreas: el monto total sobre la superficie total. Un promedio departamental no es la tasación de un campo, y un año que falta no es un cero.
2. `clima` con desde `<desde>`, hasta `<hasta>` y agregación `anio`: la estación de INIA en Salto Grande. Si al año le falta un día, `lluvia_mm` viene null; `dias_con_dato` dice cuánto falta.
3. `observaciones_inumet` con variable `precipitacion`, estación `Salto` y agregación `suma`, una consulta por año (del 1 de enero al 31 de diciembre): acepta hasta 400 días por consulta. Devuelve días: el total del año lo sumás vos, y si hay un día en null no hay total, solo un piso con los días que tienen dato. Decí cuántos días son.
4. `balance_hidrico` con lat `-31.38`, lon `-57.96` y variable `pad`, una consulta por año. Es la salida de un modelo para una celda de unos 30 km, no una medición en un campo: informá la celda y su distancia al punto. La fuente no declara umbrales de sequía, así que no clasifiques ningún mes. Si hace falta el estrés hídrico, repetí con variable `ibh`.

Presentá cada serie con su alcance (departamento, estación o celda) y con su `fuente` y su `bajado`. Las dos estaciones de lluvia no están en el mismo punto ni cortan el día a la misma hora: mostralas por separado y no las promedies. Mostrá el precio y la lluvia juntos sin afirmar que uno explica al otro: pocos años no sostienen esa conclusión. Si una herramienta rechaza, contá el motivo en vez de estimar.

## Trampas de las herramientas que nombra

- `precio_tierra`: solo operaciones de 10 o más hectáreas; el precio es monto total sobre superficie total y en arrendamientos es por año; dólares corrientes; el semestre 999 es sin dato y se suma al año; un año que falta no es cero
- `clima`: el día va de 9 a 9; un vacío es nulo, no cero; la fuente se actualiza cada quincena y un rango más allá del último dato devuelve vacío sin aviso
- `observaciones_inumet`: la fuente publica en UTC y el día es el local (UTC-3); un día incompleto devuelve null; la agregación es obligatoria
- `balance_hidrico`: es la salida de un modelo para una pastura, no una medición en un campo; la fuente no declara umbrales de sequía y no se clasifica; la celda más cercana está a 30 km y el año en curso se publica con el mes a medio cerrar (no se incluye, y la `nota` dice cuál falta)
