# Land, rainfall and soil water in Salto, 2023 to 2025

A worked case built on public data from four official Uruguayan sources, read through this server's tools. It is written by `scripts/demo_salto.py`: the figures come from the tool responses and the fixed text from the script. This server is not official: if a figure differs, the publishing agency's figure prevails.

## The question

> How have farmland rents, rainfall and soil water behaved in Salto over the last three complete years?

## The short answer

- **Rent** (department of Salto, current USD per hectare per year): 91.13 (2023), 85.10 (2024), 85.45 (2025).
- **Rainfall at INIA Salto Grande (-31,27 / -57,89)** (millimetres per year): 1,430.9 (2023), 1,355.7 (2024), 1,444.3 (2025).
- **Rainfall at INUMET's Salto G3 station**: 0 of the 3 years have every day. Where a day is missing there is no annual total, only a lower bound.
- **Available soil water** (model, cell 54): the lowest month of each year was 17.8 % (2023-01), 39.5 % (2024-02), 19.4 % (2025-01).

The three series are shown side by side and are not related to each other: three years are not enough to claim that rainfall explains the price.

## Farmland rents

Scope: the whole department of Salto. Source: MGAP-DIEA, from contracts filed with the registry. Only operations of 10 hectares or more. The price is the year's total amount over the year's total area, not the average of each contract's price.

| Year | USD per hectare per year | Contracts | Hectares |
|---|---|---|---|
| 2023 | 91.13 | 136 | 74,090 |
| 2024 | 85.10 | 180 | 91,763 |
| 2025 | 85.45 | 161 | 98,795 |

## Rainfall measured at the INIA station

Scope: one point, the INIA Salto Grande (-31,27 / -57,89) station. This station's day runs from 9:00 to 9:00. If a year is missing a day, its total is left as no data.

| Year | Rainfall (mm) | Days with data |
|---|---|---|
| 2023 | 1,430.9 | 365 of 365 |
| 2024 | 1,355.7 | 366 of 366 |
| 2025 | 1,444.3 | 365 of 365 |

## Rainfall measured at the INUMET station

Scope: a different point, the Salto G3 station, with days in local time. It is not in the same place as the INIA station and does not cut the day at the same hour: the two series are not averaged. The sum column is a lower bound (what fell on the days with data), not the year's total.

| Year | Year total (mm) | Sum of days with data (mm) | Days with data |
|---|---|---|---|
| 2023 | no data | 1,197.0 | 348 of 365 |
| 2024 | no data | 1,191.6 | 358 of 366 |
| 2025 | no data | 1,080.2 | 343 of 365 |

## Available soil water

Scope: cell 54 of the INIA-GRAS model, about 30 km wide, centred 6.42 km from the requested point (-31.38, -57.96). It is the output of a water-balance model for a pasture, not a measurement in a field. The value is available water as a percentage of potentially available water, from 0 to 100, as a monthly average. The source declares no drought thresholds and no month is classified here.

| Year | Jan | Feb | Mar | Apr | May | Jun | Jul | Aug | Sep | Oct | Nov | Dec | Lowest month |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2023 | 17.8 | 21.2 | 40.2 | 83.7 | 95.5 | 93.3 | 96.6 | 79.8 | 92.1 | 63.9 | 90.1 | 90.6 | 2023-01 (17.8) |
| 2024 | 66.8 | 39.5 | 77.0 | 96.7 | 98.4 | 94.6 | 82.6 | 89.4 | 84.1 | 88.5 | 85.4 | 68.1 | 2024-02 (39.5) |
| 2025 | 19.4 | 46.4 | 67.8 | 82.3 | 80.3 | 95.7 | 92.8 | 91.0 | 88.9 | 61.9 | 78.3 | 75.2 | 2025-01 (19.4) |

## What this case does not say

- It does not appraise a farm. A departmental price averages different soils, sizes and uses.
- It does not compare with other departments or with years before 2023.
- It does not deflate: prices are current dollars of each year.
- It does not explain the price by the rainfall, or the rainfall by the price.
- It does not replace an official warning or an agronomic report.

## Where each figure comes from

One line per query, with the citation the tool returns (source, download time and file hash).

- `precio_tierra` (`tierra`): MGAP-DIEA, serie Precio de la tierra, catálogo de datos abiertos, 2023/2025, descargado 2026-12-25T20:00-03:00, sha256 6d4a9aee…
- `clima` (`clima`): INIA, Unidad GRAS, estación Salto Grande, descargado 2026-12-21T11:03-03:00, sha256 ed7d319f…
- `balance_hidrico` (`pad_2023`): INIA-GRAS, balance hídrico por grilla (IBH, ANR, PAD), catálogo de datos abiertos, 2023-01/2023-12, descargado 2026-12-25T20:01-03:00, sha256 8ef2e090…
- `balance_hidrico` (`pad_2024`): INIA-GRAS, balance hídrico por grilla (IBH, ANR, PAD), catálogo de datos abiertos, 2024-01/2024-12, descargado 2026-12-25T20:01-03:00, sha256 2564f202…
- `balance_hidrico` (`pad_2025`): INIA-GRAS, balance hídrico por grilla (IBH, ANR, PAD), catálogo de datos abiertos, 2025-01/2025-12, descargado 2026-12-25T20:00-03:00, sha256 69db1d40…
- `observaciones_inumet` (`inumet_2023`): INUMET, observaciones meteorológicas, catálogo de datos abiertos, 2023-01-01/2023-12-31, descargado 2026-12-25T20:02-03:00, sha256 18ec0dac…
- `observaciones_inumet` (`inumet_2024`): INUMET, observaciones meteorológicas, catálogo de datos abiertos, 2024-01-01/2024-12-31, descargado 2026-12-25T20:02-03:00, sha256 18ec0dac…
- `observaciones_inumet` (`inumet_2025`): INUMET, observaciones meteorológicas, catálogo de datos abiertos, 2025-01-01/2025-12-31, descargado 2026-12-25T20:02-03:00, sha256 18ec0dac…

## How to reproduce it

With the repository cloned, `uv run python scripts/demo_salto.py` queries the sources again and rewrites this document. An agent connected to the server can follow the `campo_en_salto` recipe.
