---
name: ajuste-de-alquiler
description: "Ajustar un alquiler por el índice del contrato. Ajustar un alquiler sin elegir por el inquilino: qué dice el contrato y qué da cada índice."
---

# Ajustar un alquiler por el índice del contrato

> Archivo generado por `scripts/generar_skills.py` desde `src/mcp_uruguay/guias.py`. No editar a mano: se regenera y `--check` falla si difiere.

Un alquiler de <monto> pesos que se ajusta desde <desde> hasta <hasta>. El índice lo fija el contrato, no esta consulta: si todavía no sabés cuál es, preguntá antes de calcular.

1. Preguntá qué dice el contrato: qué índice manda (CRA, IPC, UR o URA), qué mes de ese índice toma (el del ajuste o el anterior) y cada cuántos meses se ajusta. Sin eso, cualquier número es una opción, no la respuesta.
2. Con la respuesta, `ajuste_alquiler` con monto `<monto>`, indice, desde `<desde>` y hasta `<hasta>`. Si el mes del ajuste todavía no está publicado, `hasta` `ultimo` resuelve al último mes que la fuente tiene de ese índice y lo devuelve en `hasta`: decí cuál se usó y que no es el mes pedido. `ultimo` no estima nada, y el CRA sigue exigiendo `desde` doce meses antes.
3. Si el contrato no lo dice —o si quien pregunta quiere ver el abanico—, corré el paso 2 una vez por índice (cra, ipc, ur, ura) y mostralos lado a lado, en una tabla con el factor, el monto ajustado y el mes que cada uno devolvió en `hasta`. Los meses no coinciden: la URA puede ir uno atrás que la UR, y el IPC del INE no es el CRA del IMPO aunque desde 2023 suelan coincidir.
4. Cerrá con dos cosas: que la diferencia entre los resultados es del índice y no del cálculo, y que elegir uno es una decisión del contrato. No promedies índices, no elijas el más alto ni el más bajo, y no compares el monto ajustado con el dólar: el alquiler se ajusta por el índice del contrato.

Citá `fuente` y `bajado` de cada llamada y el decreto de `valor_final` cuando venga.

## Trampas de las herramientas que nombra

- `ajuste_alquiler`: el CRA no siempre es el cociente del IPC (desde 2023-02 sí; antes difiere hasta 0,03); antes de 1993 los valores están en N$; la fuente tiene typos que se rechazan con el mes; el decreto de la URA va corrido un mes; IMPO puede publicar la UR después que el BPS
