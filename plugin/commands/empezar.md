---
description: Muestra tres preguntas probadas para empezar con los datos públicos de Uruguay y responde la que elijas
disable-model-invocation: true
---

# Tres preguntas para empezar

Mostrale al usuario estas tres preguntas, con su texto exacto, y ofrecele elegir una:

1. **«¿Cuánto equivalen 1.000 pesos de enero de 2020 en pesos de noviembre de 2026?»**
   Se responde con `pesos_constantes({"2020-01": 1000}, base="2026-11")`.
   Aclarar que el resultado usa la Unidad Indexada y que por IPC sería otro.
2. **«¿Cuánto adjudicó el Estado en guantes en 2025 y a qué precio unitario?»**
   Se responde con `compras_estado(anio=2025, buscar="guantes")`.
   No comparar una caja con una unidad. Avisar antes de llamarla que la primera consulta baja un archivo
   grande y puede tardar más de un minuto.
3. **«¿Cómo viene el río en Salto?»**
   Se responde con `nivel_rio(estacion="Salto")`.
   El servicio no declara la unidad de la altura: no ponerle una.

## Cómo seguir

- Si el usuario ya escribió un número del 1 al 3 acá, respondé esa sin volver a preguntar: «$ARGUMENTS».
- Si no, preguntale cuál quiere con la herramienta de preguntas al usuario si está disponible; si no lo está,
  listalas y esperá su respuesta. No llames a ninguna herramienta del servidor antes de que elija.
- Respondé con la herramienta del servidor `uruguay` que indica la pregunta. Citá `fuente` y `bajado` junto a
  cada cifra, y si la herramienta rechaza, contá el motivo: no lo reemplaces con una estimación.
- Si la herramienta no está disponible, decilo y no respondas de memoria. Las causas habituales son dos: falta
  `uv`, que trae el comando `uvx`, o la opción de módulos del plugin dejó afuera el que hace falta (`moneda`,
  `estado` y `rio`, en ese orden). Se revisan con `/mcp` y `/plugin`.
- Al terminar, ofrecé las otras dos.
