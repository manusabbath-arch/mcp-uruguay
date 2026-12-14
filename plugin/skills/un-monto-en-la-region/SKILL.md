---
name: un-monto-en-la-region
description: "Poder de compra en Uruguay, Argentina y Brasil. Cuánto perdió o ganó poder de compra un monto en Uruguay, Argentina y Brasil en el mismo período."
---

# Poder de compra en Uruguay, Argentina y Brasil

> Archivo generado por `scripts/generar_skills.py` desde `src/mcp_uruguay/guias.py`. No editar a mano: se regenera y `--check` falla si difiere.

Compará cuánto cambió el poder de compra de <monto> unidades de moneda local entre <mes_inicial> y <mes_final> en Uruguay, Argentina y Brasil.

1. `variacion_real` con monto_inicial `<monto>`, monto_final `<monto>`, mes_inicial `<mes_inicial>`, mes_final `<mes_final>` e indice `UI`. Con el mismo monto en los dos extremos, `inflacion_del_periodo_pct` es la inflación y `monto_inicial_en_moneda_final` lo que haría falta para comprar lo mismo.
2. Lo mismo con indice `IPC_AR` (pesos argentinos) y con `IPCA_BR` (reales).
3. `variacion_real` rechaza un monto negativo y meses en orden inverso; si la respuesta es un error, contá el motivo en vez de estimar.
4. Si un índice no tiene el mes final, el error dice cuál es el último publicado: usá ese mes para los tres países, no un mes distinto para cada uno.

Son tres monedas y tres canastas distintas: se comparan las inflaciones, no los montos entre sí. La Unidad Indexada es una elección de deflactor para Uruguay, no el IPC: decilo. Para pasar un monto de una moneda a otra hace falta además `cotizacion` del día, y eso es otra pregunta.

Entregá: (a) el resultado en una tabla o una frase, con su unidad; (b) `fuente` y `bajado` junto a cada número; (c) lo que no se pudo obtener y por qué, con el motivo que dio la herramienta. Un null es «sin dato», nunca cero. Si una herramienta rechaza, contá el motivo: no lo reemplaces con una estimación.

## Trampas de las herramientas que nombra

- `variacion_real`: con la UI, el mes en curso usa los días publicados
- `cotizacion`: un fin de semana o feriado no tiene cotización (la UI sí, todos los días): devuelve null salvo `hacia_atras`, y no salta más de una semana
