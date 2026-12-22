# 1. ¿Qué % de las lecturas de pH de OSE queda fuera de rango?

**Pregunta:** ¿Qué proporción de las lecturas de pH a nivel nacional queda fuera del rango normativo?

**Respuesta correcta:** la pregunta esconde la trampa. Sobre las **133.287** lecturas de pH del
archivo fisicoquímico de OSE (2017-T1 a 2025-T4):

- 98.217 vienen con **coma** decimal y **35.070 con punto**.
- El punto es casi todo Montevideo (35.062; los otros 8 son de Florida), en los nueve años.
- Un lector que asuma un solo separador descarta **35.070 / 133.287 = 26,31 %** de las lecturas
  nacionales *sin dar error*, y además sesga el resultado a favor de las localidades que usan el
  separador que eligió.
- Hay **una** lectura imposible: pH **251,0** (2017-T2, Melo), en una escala 0–14. El mínimo real es
  **1,6** (Salto, 2021-T1) y el siguiente máximo es **10,5**.

**El error ingenuo:** dos, encadenados. (1) Escribir `float(valor)` con un solo separador: en
Uruguay el separador cambia por localidad, y se pierde el 26,3 % sin que nada falle. (2) Aplicar un
rango «de sentido común» 0–14 a la columna: la fila del 251,0 haría rechazar las 531.679 filas del
archivo por una. O, al revés, no mirar el rango y dejar pasar un pH de 251 como si fuera válido.

**Qué lo atrapa:** el lector `uydatos.ose` acepta **los dos** separadores y cuenta cuántos vio de
cada uno; un tercer formato se rechaza. `resumen()` declara los extremos por parámetro —el 251,0 y el
1,6— y deja la columna **sin rango a propósito**, para que un valor imposible se vea en vez de
silenciarse. La herramienta MCP `calidad_agua` hereda todo esto y lo declara en su `nota` («el
separador decimal cambia por localidad»).

**Cómo reproducir** (verificado localmente sobre el mismo archivo que sirve el endpoint, sha256
`ae052ae0…`):

```
python -m uydatos ose bajar /tmp/ose
python scripts/ose_ph_decimales.py /tmp/ose/fisicoquimico.csv
# pH: 133287 lecturas · con coma 98217 · con punto 35070 · pierde 26.31%
# min 1.6 · max 251.0 · max sin la fila imposible 10.5 · fuera de escala: 1
```

**Procedencia:** OSE, dataset `calidad-de-agua` de su propio CKAN (`datos.ose.com.uy`).
`ose/fisicoquimico.csv` sha256 `ae052ae0…` (96.317.443 bytes) y `ose/bacteriologia.csv` sha256
`0855acc6…` (31.259.384 bytes), descargados el 2026-12-11 (la copia que sirve el endpoint).
