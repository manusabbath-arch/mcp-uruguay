# 4. ¿Cuánto se ajusta un alquiler por CRA?

**Pregunta:** ¿Cuánto queda un alquiler de $ 30.000 que se ajusta por CRA en noviembre de 2026?

**Respuesta correcta:** **$ 31.461** (+4,87 %). El CRA publicado para 2026-11 es 1,0487
(decreto 299/026), y se aplica tal cual: $ 30.000 × 1,0487 = $ 31.461.

**El error ingenuo:** calcular «el ajuste» como IPC(mes)/IPC(mes−12). El CRA publicado para 2026-11
es **1,0487** (+4,87 %, decreto 299/026), y desde febrero de 2023 coincide con **IPC(2026-10) /
IPC(2025-10)** —un mes de rezago—. Quien use IPC(2026-11)/IPC(2025-11) obtiene **+5,04 %**
($ 31.512): le mete la inflación de noviembre, que el CRA rezagado todavía no recoge. Son $ 51 de
diferencia sobre $ 30.000, y en un contrato el índice no se elige: lo dice el contrato. Otro error,
más básico, es pedirle a la herramienta un período que no es anual: el CRA es un coeficiente anual y
`desde` tiene que ir doce meses antes de `hasta`.

**Qué lo atrapa:** la primera consulta de este benchmark pidió `desde=2025-01, hasta=ultimo` y fue
**rechazada** con el motivo exacto: «el CRA es un coeficiente anual: `desde` tiene que ser doce meses
antes de `hasta` (2025-01 a 2026-11 son 22)». `ajuste_alquiler` devuelve el `factor`, el
`monto_ajustado`, el decreto y la `formula` («CRA publicado para 2026-11»), y rechaza un mes sin
publicar o con un typo de la fuente en vez de estimarlo.

**Cómo reproducir:**

1. `ajuste_alquiler(monto=30000, desde="2025-11", hasta="ultimo", indice="cra")` → $ 31.461.
2. `ajuste_alquiler(monto=30000, desde="2025-11", hasta="2026-11", indice="ipc")` → $ 31.512,10.

**Procedencia:** IMPO `impo/valores.html` (sha256 `635955fb…`, 263.958 bytes) para el CRA; INE
`ine/ipc.xlsx` (sha256 `74c22b61…`) para el IPC. Descargados el 2026-12-19 y 2026-12-18.
