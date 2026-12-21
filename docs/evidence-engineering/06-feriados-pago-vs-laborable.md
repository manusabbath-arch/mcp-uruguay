# 6. «Feriado» no es «no laborable ni pago»

**Pregunta:** ¿Cuántos feriados no laborables y pagos hay en Uruguay en 2026?

**Respuesta correcta:** **5 pagos** y **15 laborables** (20 feriados en total). Solo los cinco de la
Ley 12.590 son de pago obligatorio: 1/1 (Año Nuevo), 1/5 (Trabajadores), 18/7 (Jura de la
Constitución), 25/8 (Independencia) y 25/12 (Navidad). El resto es **laborable**: la actividad puede
seguir. Y «hábil» tiene dos definiciones que no coinciden: sin *ningún* feriado, o sin feriados de
pago. No incluye el día del Censo, los feriados departamentales ni los de convenios colectivos.

**El error ingenuo:** contar los 20 feriados como días no laborables (o como pagos), o asumir que
«feriado» significa «no se trabaja». Un calendario de días hábiles armado así le regala a la gente
15 días de más (o le paga doble 15 días de más). También falla el que ignora el traslado: el 19/4,
18/5 y 12/10 se observan el lunes más cercano, y `fecha` es el día observado, no el del calendario.

**Qué lo atrapa:** cada feriado trae `tipo` (`pago`, `laborable`, `no_laborable`), `trasladado` y
`fecha_original`. La herramienta no suma «días hábiles» a escondidas: devuelve la lista y explica
las dos definiciones de hábil para que quien consume decida cuál aplica a su caso.

**Cómo reproducir:** `feriados(anio=2026)` — sin red, es un cálculo local sobre las normas citadas.

**Procedencia:** Decreto-Ley 14.977 (lista), Ley 12.590 art. 18 (pagos), Ley 16.805 con la redacción
de la Ley 17.414 (traslados), MTSS (1 de marzo de transmisión de mando). Cálculo local, sin descarga.
