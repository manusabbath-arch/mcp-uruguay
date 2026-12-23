# Informes de Salto Chico por MCP local

> **Nota histórica (2026-12-22):** documento de la prueba del lector CARU con el piloto HTTP de 22
> herramientas. Se conserva como registro; el estado vigente está en
> [las herramientas](herramientas.md) y [el servidor remoto](remoto.md).

La opción `--caru` agrega `muestreos_salto_chico` al catálogo stdio. Acepta la semana del informe `2023-02-27` o `2025-02-03`. Devuelve observaciones históricas, fecha y unidad de muestreo, censura y procedencia del PDF. Ambos informes corresponden a Salto Chico. Los campos de la tabla cubren el monitoreo recreativo. Una decisión de habilitación requiere su propia fuente.

Para la prueba se necesitan el wheel de MCP Uruguay, un wheel de `uydatos` que incluya `uydatos.caru` y `pdftotext` de Poppler en PATH. El wheel de prueba de `uydatos` debe satisfacer la restricción de dependencia del wheel MCP. La versión publicada de la dependencia todavía carece de ese lector. Para la prueba sobre la base actual, usar el wheel local de la rama de CARU construido sobre uydatos 0.19.

Al momento de esta prueba el piloto HTTP publicaba 22 herramientas; la instancia pública publica 27 desde el despliegue de la 0.32.0 (2026-12-22). La opción de informes permite verificar el lector y el contrato MCP antes de distribuirlo.
