# 5. ¿El déficit hídrico se refleja en la remisión de leche?

**Pregunta:** ¿El balance hídrico de INIA-GRAS (IBH) explica la variación mensual de la remisión de
leche a planta?

**Respuesta correcta:** **No se puede afirmar con estos datos.** La correlación cruda entre litros e
IBH (24 meses, 2024–2025) es r≈**0,09**: prácticamente nula y engañosa, porque las dos series son
estacionales y están desfasadas —la leche pica en primavera (235 M litros en octubre) y el IBH en
invierno (99 % en junio)—. Desestacionalizando por diferencias interanuales la correlación sube a
r≈0,63, pero sobre solo 12 puntos no es significativa.

Además, el dato mismo se resiste a la comparación ingenua:

- **IBH es un modelo por celda de ~30 km**, no una medición, y una celda (Florida, −34,3 / −56,5) no
  representa la cuenca lechera nacional.
- **La remisión no es la producción**: deja afuera lo que se consume o industrializa en el tambo.
- **La fuente declara que parte de la serie es estimada pero no dice qué meses**; no se marcan.
- **El IBH de 2026 fue rechazado** por el lector: la fila de diciembre viene incompleta
  (`2026-12 trae ['d1'] y se esperaban d1, d2, d3 y mes`). Mejor un rechazo con motivo que un año a
  medias presentado como completo.

**El error ingenuo:** correr `corr(litros, ibh)` sobre los meses crudos y publicar el coeficiente; o,
peor, hacerlo sobre un solo año (o cruzando una celda con la serie nacional) y concluir «la sequía
bajó la leche». En 2025, de hecho, enero fue seco en esa celda (IBH 36,4 frente a 57,5 en 2024) y aun
así la remisión subió todo el año frente a 2024.

**Qué lo atrapa:** no hay una herramienta que haga la correlación, y eso es lo honesto: las
herramientas entregan los datos con sus trampas declaradas (`balance_hidrico`: «es un modelo, no una
medición»; `remision_leche`: «grasa y proteína son fracciones» y «una parte de la serie es
estimada»), y el lector rechaza el año incompleto. La correlación es una **receta** que hay que
escribir con desestacionalización —y esa es la capa de «conocimiento aplicado» que falta construir—.

**Cómo reproducir:**

1. `balance_hidrico(lat=-34.3, lon=-56.5, variable="ibh", anio=2024)` y `anio=2025`.
2. `remision_leche(desde="2024-01", hasta="2026-10")`.
3. La correlación (r cruda y r de diferencias interanuales) está en `scripts/correlacion_leche_ibh.py`.

**Procedencia:** INIA-GRAS `inia_grilla/ibh_2024.csv` (sha256 `3276ed4f…`) e `ibh_2025.csv`
(sha256 `03a903e0…`); INALE `inale/remision.xls` (sha256 `b6a6341e…`). Descargados el 2026-12-19.
