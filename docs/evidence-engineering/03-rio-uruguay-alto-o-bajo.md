# 3. ¿El río Uruguay está alto o bajo para la época?

**Pregunta:** ¿El nivel actual del río Uruguay en Salto está alto o bajo para esta época del año?

**Respuesta correcta:** **Alto.** La media de la última semana (13–19 dic 2026) fue **7,98 m**, el
**2.º valor más alto de los últimos 10 años** para esos mismos 7 días del calendario. Solo 2023 —el
año de la crecida— estuvo más alto.

Media de la altura en los mismos 7 días, por año:

| 2017 | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | **2026** |
|---|---|---|---|---|---|---|---|---|---|
| 2,67 | 4,52 | 4,56 | 2,31 | 1,40 | 0,78 | 10,42 | 6,18 | 2,69 | **7,98** |

(metros; `posicion`: lugar 2 de 10, de mayor a menor)

**El error ingenuo:** citar «el río está en 9,81 m» sin contexto. Ese es el último dato puntual
(2026-12-19 01:00, con 5 de las 96 lecturas esperadas del día), tomado en plena crecida: la semana
arrancó en 7,98, bajó a 6,24 el día 13 y volvió a subir a 9,81 en seis días. Un número puntual en
mitad de una crecida no describe el estado del río. También fallan quienes comparan alturas entre
estaciones (cada escala tiene su cero) o contra un promedio anual en vez de contra la misma semana.

**Qué lo atrapa:** `nivel_rio_comparado` compara la media de los últimos `dias` contra los **mismos
días de cada año desde 2017**, excluye los años con menos del 50 % de las lecturas y devuelve el
`posicion` (aquí, 2 de 10). `nivel_rio` trae la `cobertura` (1.253 de 1.344 lecturas esperadas) para
que nadie confunda un día a medias con uno completo, y deja `Q` en `null` cuando la estación no mide
caudal (la fuente usa −999 para «sin dato»).

**Cómo reproducir:**

1. `nivel_rio_comparado(estacion="Salto", dias=7)` → la comparación estacional.
2. `nivel_rio(estacion="Salto")` → la serie diaria y la última lectura.

**Procedencia:** CTM Salto Grande, web service `saltogrande.org/ws.php`. `salto_grande.xml`
(sha256 `6e3a9668…`) más un archivo por año (`A501258E_<año>-12.xml`), descargados el 2026-12-19.
