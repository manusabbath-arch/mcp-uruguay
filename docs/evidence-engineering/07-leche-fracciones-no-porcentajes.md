# 7. La grasa y la proteína de la leche son fracciones, no porcentajes

**Pregunta:** ¿Cuál es el tenor graso y proteico de la remisión de leche?

**Respuesta correcta:** en octubre de 2026, **grasa 3,95 %** y **proteína 3,62 %** sobre
238.285.731 litros remitidos. El dato crudo viene como fracción (0,0395 y 0,0362), no como
porcentaje ni como kilos.

**El error ingenuo:** leer `"grasa": 0.0395` como 0,0395 % (cien veces menos) o como 3,95 kg. Y,
más sutil, tratar los «kilos de sólidos» como una medición aparte: son una **cuenta** de la planilla
(`litros × 1,03 × (grasa + proteína)`), no algo que se pesó. Además, la fuente declara que una parte
de la serie es **estimada** pero no dice qué meses: ningún mes se marca como estimado.

**Qué lo atrapa:** la `nota` lo dice explícito: «Grasa y proteína son fracciones, no porcentajes:
0,0352 es 3,52 %», y «Los kilos de sólidos son una cuenta de la planilla… no una medición aparte».
La herramienta entrega la fracción tal cual y deja la conversión a porcentaje al que la consume, en
vez de multiplicar por 100 a escondidas (lo que arreglaría a uno y rompería al otro).

**Cómo reproducir:** `remision_leche()` devuelve los últimos 13 meses con `litros`, `grasa`,
`proteina` y `solidos_kg` por mes.

**Procedencia:** INALE, remisión de leche a plantas, `inale/remision.xls` (sha256 `b6a6341e…`,
165.376 bytes), descargado el 2026-12-19. La URL del `.xls` cambia cada mes; `uydatos` la resuelve
al bajar.
