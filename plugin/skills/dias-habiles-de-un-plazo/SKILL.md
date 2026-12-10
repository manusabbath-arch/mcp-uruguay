---
name: dias-habiles-de-un-plazo
description: "Días hábiles de un rango. Cuántos días hábiles hay en un rango, con las dos definiciones de hábil."
---

# Días hábiles de un rango

> Archivo generado por `scripts/generar_skills.py` desde `src/mcp_uruguay/guias.py`. No editar a mano: se regenera y `--check` falla si difiere.

¿Cuántos días hábiles hay entre <desde> y <hasta>?

1. `feriados` con desde `<desde>` y hasta `<hasta>` (no pases `anio` junto con el rango). Devuelve dos conteos: `sin_ningun_feriado` y `sin_feriados_pagos`. Son definiciones distintas y la diferencia puede ser de una semana entera en Turismo o Carnaval: informá las dos y preguntá cuál aplica si no está claro.
2. Si el plazo se cuenta en semanas, `semana` con cada extremo: el año de la semana ISO puede no ser el del día (el 30 de diciembre de 2024 es de la semana 1 de 2025).

No incluye feriados departamentales, el día del Censo ni los de convenios colectivos. Para un plazo legal o administrativo, la norma que lo fija dice qué días cuentan: esto es un cálculo de calendario, no una interpretación jurídica.

Entregá: (a) el resultado en una tabla o una frase, con su unidad; (b) `fuente` y `bajado` junto a cada número; (c) lo que no se pudo obtener y por qué, con el motivo que dio la herramienta. Un null es «sin dato», nunca cero. Si una herramienta rechaza, contá el motivo: no lo reemplaces con una estimación.

## Trampas de las herramientas que nombra

- `feriados`: el 19/4, el 18/5 y el 12/10 se observan el lunes más cercano; hábil tiene dos definiciones; no incluye el día del Censo ni feriados departamentales
- `semana`: el año de la semana ISO puede no ser el del día
