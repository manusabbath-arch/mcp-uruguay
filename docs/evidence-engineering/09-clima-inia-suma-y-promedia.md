# 9. La lluvia se suma; la temperatura se promedia

**Pregunta:** ¿Cuánto llovió y qué temperatura hizo en julio de 2026 en Salto Grande?

**Respuesta correcta:** **138,6 mm** de lluvia (la suma del mes, 31 días con dato) y **tmax 19,8 °C /
tmin 8,9 °C** (los promedios). El «día» de INIA va de 9:00 a 9:00, así que el mes no corta a
medianoche.

**El error ingenuo:** promediar la lluvia diaria (o sumar las temperaturas), o asumir que el mes
corta a medianoche. Y el peor, que es silencioso: tratar un `null` (día sin dato) como **0 mm**. La
herramienta no lo hace: si al período le falta un día, `lluvia_mm` queda en `null`, porque «la suma
de lo que hay es un piso, no el total». Un 0 inventado da una sequía que no existió; un null obliga
a mirar `dias_con_dato` vs `dias_del_periodo`.

**Qué lo atrapa:** la `nota` dice «La lluvia suma y la temperatura promedia: no se mezclan», y
`lluvia_mm` es `null` cuando falta un día. En la vista diaria hay además un bloque `calidad` (QARTOD:
`rango`, `plano`, `sin_dato`) que **marca** las lecturas sospechosas sin descartarlas —un sensor
trabado se ve, no se borra—.

**Cómo reproducir:**
- `clima(agregacion="mes", desde="2026-07", hasta="2026-07")` → una fila, lluvia sumada.
- `clima(agregacion="dia", desde="2026-07-01", hasta="2026-07-05")` → cinco filas diarias con
  `tmax`, `tmin`, `lluvia_mm`, anomalía vs la normal 1971-2025 y el bloque `calidad`.

**Procedencia:** INIA Unidad GRAS, estación Salto Grande, un CSV por año
(`inia/ppt_tmax_tmin_sg_*.csv`; el de 2026, sha256 `ffbf1edd…`), descargados el 2026-12-19.
