# Tierra, lluvia y agua en el suelo en Salto, 2023 a 2025

Caso resuelto con datos públicos de cuatro fuentes oficiales, leídos por las herramientas de este servidor. Lo escribe `scripts/demo_salto.py`: las cifras salen de las respuestas y el texto fijo, del script. Este servidor no es oficial: ante una diferencia vale la cifra del organismo.

## La pregunta

> ¿Cómo vienen el arrendamiento de la tierra, la lluvia y el agua en el suelo en Salto en los últimos tres años completos?

## La respuesta corta

- **Arrendamiento** (departamento de Salto, USD corrientes por hectárea y por año): 91,13 (2023), 85,10 (2024), 85,45 (2025).
- **Lluvia en INIA Salto Grande (-31,27 / -57,89)** (milímetros por año): 1.430,9 (2023), 1.355,7 (2024), 1.444,3 (2025).
- **Lluvia en la estación Salto G3 de INUMET**: 0 de los 3 años tienen todos sus días. Donde falta un día no hay total anual, solo un piso.
- **Agua disponible en el suelo** (modelo, celda 54): el mes más bajo de cada año fue 17,8 % (2023-01), 39,5 % (2024-02), 19,4 % (2025-01).

Las tres series se muestran juntas y no se relacionan entre sí: tres años no alcanzan para afirmar que la lluvia explica el precio.

## Arrendamiento de la tierra

Alcance: el departamento de Salto entero. Fuente: MGAP-DIEA, sobre contratos inscriptos en el registro. Solo operaciones de 10 o más hectáreas. El precio es el monto total del año sobre la superficie total del año, no el promedio de los precios de cada contrato.

| Año | USD por hectárea y por año | Contratos | Hectáreas |
|---|---|---|---|
| 2023 | 91,13 | 136 | 74.090 |
| 2024 | 85,10 | 180 | 91.763 |
| 2025 | 85,45 | 161 | 98.795 |

## Lluvia medida en la estación de INIA

Alcance: un punto, la estación INIA Salto Grande (-31,27 / -57,89). El día de esta estación va de 9:00 a 9:00. Si al año le falta un día, el total queda sin dato.

| Año | Lluvia (mm) | Días con dato |
|---|---|---|
| 2023 | 1.430,9 | 365 de 365 |
| 2024 | 1.355,7 | 366 de 366 |
| 2025 | 1.444,3 | 365 de 365 |

## Lluvia medida en la estación de INUMET

Alcance: otro punto, la estación Salto G3, con el día en hora local. No está en el mismo lugar que la de INIA ni corta el día a la misma hora: las dos series no se promedian. La columna de suma es un piso (lo que llovió en los días con dato), no el total del año.

| Año | Total del año (mm) | Suma de los días con dato (mm) | Días con dato |
|---|---|---|---|
| 2023 | sin dato | 1.197,0 | 348 de 365 |
| 2024 | sin dato | 1.191,6 | 358 de 366 |
| 2025 | sin dato | 1.080,2 | 343 de 365 |

## Agua disponible en el suelo

Alcance: la celda 54 del modelo de INIA-GRAS, de unos 30 km de lado, con su centro a 6,42 km del punto pedido (-31,38, -57,96). Es la salida de un modelo de balance hídrico para una pastura, no una medición en un campo. El valor es el porcentaje de agua disponible sobre la potencialmente disponible, de 0 a 100, como promedio mensual. La fuente no declara umbrales de sequía y acá no se clasifica ningún mes.

| Año | ene | feb | mar | abr | may | jun | jul | ago | sep | oct | nov | dic | Mes más bajo |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2023 | 17,8 | 21,2 | 40,2 | 83,7 | 95,5 | 93,3 | 96,6 | 79,8 | 92,1 | 63,9 | 90,1 | 90,6 | 2023-01 (17,8) |
| 2024 | 66,8 | 39,5 | 77,0 | 96,7 | 98,4 | 94,6 | 82,6 | 89,4 | 84,1 | 88,5 | 85,4 | 68,1 | 2024-02 (39,5) |
| 2025 | 19,4 | 46,4 | 67,8 | 82,3 | 80,3 | 95,7 | 92,8 | 91,0 | 88,9 | 61,9 | 78,3 | 75,2 | 2025-01 (19,4) |

## Qué no dice este caso

- No tasa un campo. Un precio departamental promedia suelos, tamaños y destinos distintos.
- No compara con otros departamentos ni con años anteriores a 2023.
- No deflacta: los precios son dólares corrientes de cada año.
- No explica el precio por la lluvia ni la lluvia por el precio.
- No reemplaza un aviso oficial ni un informe agronómico.

## De dónde sale cada cifra

Una línea por consulta, con la cita que devuelve la herramienta (fuente, descarga y huella del archivo).

- `precio_tierra` (`tierra`): MGAP-DIEA, serie Precio de la tierra, catálogo de datos abiertos, 2023/2025, descargado 2026-12-25T20:00-03:00, sha256 6d4a9aee…
- `clima` (`clima`): INIA, Unidad GRAS, estación Salto Grande, descargado 2026-12-21T11:03-03:00, sha256 ed7d319f…
- `balance_hidrico` (`pad_2023`): INIA-GRAS, balance hídrico por grilla (IBH, ANR, PAD), catálogo de datos abiertos, 2023-01/2023-12, descargado 2026-12-25T20:01-03:00, sha256 8ef2e090…
- `balance_hidrico` (`pad_2024`): INIA-GRAS, balance hídrico por grilla (IBH, ANR, PAD), catálogo de datos abiertos, 2024-01/2024-12, descargado 2026-12-25T20:01-03:00, sha256 2564f202…
- `balance_hidrico` (`pad_2025`): INIA-GRAS, balance hídrico por grilla (IBH, ANR, PAD), catálogo de datos abiertos, 2025-01/2025-12, descargado 2026-12-25T20:00-03:00, sha256 69db1d40…
- `observaciones_inumet` (`inumet_2023`): INUMET, observaciones meteorológicas, catálogo de datos abiertos, 2023-01-01/2023-12-31, descargado 2026-12-25T20:02-03:00, sha256 18ec0dac…
- `observaciones_inumet` (`inumet_2024`): INUMET, observaciones meteorológicas, catálogo de datos abiertos, 2024-01-01/2024-12-31, descargado 2026-12-25T20:02-03:00, sha256 18ec0dac…
- `observaciones_inumet` (`inumet_2025`): INUMET, observaciones meteorológicas, catálogo de datos abiertos, 2025-01-01/2025-12-31, descargado 2026-12-25T20:02-03:00, sha256 18ec0dac…

## Cómo repetirlo

Con el repositorio clonado, `uv run python scripts/demo_salto.py` vuelve a consultar las fuentes y reescribe este documento. Un agente conectado al servidor puede seguir la receta `campo_en_salto`.
