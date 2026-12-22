---
name: el-rio-en-perspectiva
description: "El río Uruguay por año o por década. El río Uruguay en Concordia por año o por década, leyendo la cobertura antes de comparar."
---

# El río Uruguay por año o por década

> Archivo generado por `scripts/generar_skills.py` desde `src/mcp_uruguay/guias.py`. No editar a mano: se regenera y `--check` falla si difiere.

¿Cómo cambió el río Uruguay en Concordia desde <desde_anio>?

1. `nivel_rio_ina` con escala `Concordia`, variable `<variable>`, desde `<desde_anio>-01-01`, hasta hoy y agregacion `decadal` (o `anual` para más detalle). No pidas `diaria` ni `mensual` para rangos de décadas: la respuesta se rechaza por tamaño y el error dice cuál pedir.
2. Antes de comparar períodos leé `cobertura`: `dias_por_periodo` dice cuántos días con dato tiene cada uno y `huecos` lista los vacíos. Un período con `pocos_dias` no se compara con los demás.
3. Los períodos que el rango corta, y el que está en curso, vienen con `completo: false`: decilo al lado de la cifra y no los compares como si estuvieran completos. La década en curso tiene menos años que las otras.
4. La media de cada período es la media de las medias diarias. `min` y `max` son de lecturas sueltas, no de promedios: no los compares con la media.
5. Con variable `Q` no vienen umbrales de alerta, que son alturas. Para saber si el río está cerca de la alerta, pedí variable `H` en un rango corto.

La escala de Concordia es de Prefectura Naval Argentina y no es la estación Salto de la CTM: sus alturas no son comparables con las de `nivel_rio`. No atribuyas un cambio entre décadas a una causa (represa, clima) si el dato no lo muestra: describí el cambio y marcá que la causa es una hipótesis.

Entregá: (a) el resultado en una tabla o una frase, con su unidad; (b) `fuente` y `bajado` junto a cada número; (c) lo que no se pudo obtener y por qué, con el motivo que dio la herramienta. Un null es «sin dato», nunca cero. Si una herramienta rechaza, contá el motivo: no lo reemplaces con una estimación.

## Trampas de las herramientas que nombra

- `nivel_rio_ina`: el id es de serie y no de estación (hay una 'Concordia' de Brasil); `dias_de_atraso: 0` solo garantiza para alturas (H), para caudales (Q) el dato viene con meses de atraso; el dato del día se carga por la tarde: mirar `dias_de_atraso`; un período que el rango corta viene con `completo: false`
- `nivel_rio`: declara la cobertura; una estación sin lecturas no es un cero
