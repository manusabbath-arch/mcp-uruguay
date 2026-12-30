"""English OpenAPI copy for the HTTP surface only; MCP schemas remain the source of types."""

OPERACIONES = {
    "avisos_inumet": (
        "Current INUMET weather warnings",
        "Are there any official weather warnings in Uruguay right now? "
        "Returns issue and expiry dates, current status and warning text from INUMET. It does not offer a long-term "
        "archive or replace the official warning; an empty list does not mean conditions are safe.",
    ),
    "balance_hidrico": (
        "Monthly modelled pasture water balance",
        "How much soil water or water stress did INIA-GRAS model near this farm last year? "
        "Returns monthly values for the nearest grid cell (about 30 km); these are not field measurements and the "
        "source does not set drought thresholds. The current year can be rejected if a month is only partly published; "
        "use `clima` for observed rain and temperature at the INIA Salto Grande station.",
    ),
    "calidad_agua": (
        "OSE drinking water laboratory results",
        "What did OSE measure in Salto's drinking water last quarter? "
        "Returns a locality directory or quarterly results from 2017 onward, separating measured values from "
        "detection limits. This does not determine regulatory compliance; the first query may be slow.",
    ),
    "clima": (
        "Historical weather at INIA Salto Grande",
        "How much rain fell at INIA Salto Grande last month? How have annual temperatures changed since 1970? "
        "Returns one station's temperature trends or observations and anomalies against 1971-2025. Daily requests "
        "span up to 400 days; monthly and annual rainfall is summed, temperature is averaged, and rain is null if "
        "a day is missing. This is not a forecast; use `observaciones_inumet` for other stations.",
    ),
    "estaciones_cercanas": (
        "Nearby CTM Salto Grande stations",
        "Which Salto Grande monitoring stations are nearest to this point? "
        "Returns station names, IDs, variables and latest available observation metadata on either side of the river. "
        "Named places are resolved with Uruguay's INE data. Does not provide time series; use `nivel_rio` for levels.",
    ),
    "nivel_rio": (
        "Daily river levels at CTM Salto Grande stations",
        "How high is the river at Salto and how much has it risen? "
        "Summarises CTM quarter-hourly river levels by day, with the latest reading and change over up to 92 days. "
        "Reports mean flow when available, not a flow time series. See `estaciones_cercanas` for station IDs "
        "or `nivel_rio_ina` for Argentine gauge series.",
    ),
    "nivel_rio_comparado": (
        "Seasonal river level comparison at Salto Grande",
        "Is the river high at Salto for this time of year? "
        "Compares the mean level over 1 to 31 days with the same dates in earlier years since 2017 and lists years "
        "excluded for sparse readings. This is not a flood forecast and the first call may be slow.",
    ),
    "nivel_rio_ina": (
        "Argentina INA river levels and flows",
        "What were the Uruguay River levels or flows at Concordia last month? "
        "Returns summaries, coverage gaps and, for levels, gauge thresholds from INA. Check `dias_de_atraso` "
        "before calling a reading current: Concordia flow can lag by months. There is no fixed reading cadence, "
        "quality flags do not discard readings, and water levels are not comparable with CTM Salto gauges.",
    ),
    "observaciones_inumet": (
        "Daily observations at INUMET weather stations",
        "What was the daily maximum temperature at Salto or how much rain fell at Rocha? "
        "Returns coverage or daily summaries at seven stations over up to 400 days. Days use Uruguay local time "
        "(UTC-3), and incomplete days are null, not partial totals. For active warnings use `avisos_inumet`.",
    ),
    "stock_ganadero": (
        "Annual cattle and sheep stocks by department",
        "How many cattle and sheep were in Salto department in 2025? "
        "Returns DIEA-MGAP livestock stocks in thousands of head as of 30 June for years 2018–2025. "
        "Without a department it also includes all departments for the latest requested year. "
        "These are inventories, not prices, slaughter counts or production.",
    ),
    "poder_compra_leche": (
        "Monthly dairy farmer milk purchasing-power indices",
        "How did the purchasing power of milk change for Uruguayan dairy farmers? "
        "Returns INALE monthly indices in pesos and US dollars, with bases March 2014 and March 2024 = 100. "
        "These are index values, not cash amounts or a farm-level profitability estimate.",
    ),
    "precio_industria_lactea": (
        "Monthly dairy-industry sales prices",
        "What was the dairy industry's average sales price per litre of milk equivalent? "
        "Returns INALE monthly averages for domestic sales and exports. This is the industry's sale price, "
        "not the price paid to farmers or a retail shelf price.",
    ),
    "precio_tierra": (
        "Uruguay farmland sale and lease prices",
        "What did agricultural land rent or sell for per hectare in Salto? "
        "Returns annual counts, area, amounts and area-weighted price in current USD from DIEA-MGAP for registered "
        "transactions covering at least 10 hectares. This is not inflation-adjusted and does not cover smaller plots.",
    ),
    "remision_leche": (
        "Monthly milk deliveries and composition",
        "How many litres of raw milk reached Uruguay's dairy plants last month? "
        "Returns INALE monthly deliveries and composition; fat and protein are fractions, not percentages. "
        "This does not measure total production or prices; see `poder_compra_leche` for a related index.",
    ),
    "rios_del_pais": (
        "Uruguay river gauges and reservoir observations",
        "What is the latest river level near Paso de los Toros or what reservoir data is available? "
        "DINAGUA's live feed has about six days of readings; request up to 400 days for one gauge if local "
        "archive data is available. "
        "Levels are not comparable between stations. For Salto use `nivel_rio`; for long INA records use "
        "`nivel_rio_ina`.",
    ),
}

PROCEDENCIA = " Missing measurements are never zero. Check `procedencia` and `bajado` for source and download details."

DETALLE = ("Response detail: `completo` (default) or `minimo` for a compact result.", "completo")
ESTACION_CTM = ("CTM station name or ID. Default: Salto. Find IDs with `/v1/estaciones_cercanas`.", "Salto")
LAT = "Latitude in decimal degrees (-90 to 90)"
LON = "Longitude in decimal degrees (-180 to 180)"

PARAMETROS = {
    "avisos_inumet": {
        "incluir_vencidos": ("Include recently expired warnings. Default: false (only active warnings).", False),
    },
    "balance_hidrico": {
        "lat": (f"{LAT}; required.", -31.39),
        "lon": (f"{LON}; required.", -57.96),
        "variable": (
            "Model output: ibh (default; evapotranspiration ratio), anr (runoff/excess in mm), or pad "
            "(available soil water). ibh and pad are on a 0–100 scale.",
            "ibh",
        ),
        "anio": (
            "Four-digit year, or 0 (default) for the latest completed year. Coverage depends on the source.",
            2025,
        ),
    },
    "calidad_agua": {
        "localidad": ("OSE locality name. Omit to list localities with their departments.", "Salto"),
        "parametro": ("Lab parameter, e.g. turbidez (turbidity). Omit to return all published parameters.", "turbidez"),
        "desde": (
            "First year or quarter, YYYY or YYYY-T1 through YYYY-T4. Omit for earliest available if hasta is set; "
            "with neither bound, return the latest four available quarters.",
            "2025-T1",
        ),
        "hasta": ("Last year or quarter, YYYY or YYYY-T1 through YYYY-T4; omit for latest available.", "2025-T4"),
    },
    "clima": {
        "desde": (
            "Start: YYYY-MM-DD for dia, YYYY-MM for mes, YYYY for anio. If only hasta is set, use the first "
            "available date. Omit both with dia for trends.",
            "2025-11-01",
        ),
        "hasta": (
            "End: same format as desde. If only desde is set, use the latest available date. Daily ranges "
            "are at most 400 days; omit both dates with dia for trends.",
            "2025-11-30",
        ),
        "agregacion": ("Requested interval: dia (daily, default), mes (monthly), or anio (annual).", "dia"),
    },
    "estaciones_cercanas": {
        "lat": (f"{LAT}; supply both coordinates or omit both to use a named place.", -31.39),
        "lon": (f"{LON}; supply both coordinates or omit both to use a named place.", -57.96),
        "cantidad": ("Number of stations to return, 1–50. Default: 5.", 3),
        "localidad": (
            "Uruguayan locality instead of coordinates. Omit to use explicit coordinates or a capital.",
            "Salto",
        ),
        "departamento": (
            "Uruguayan department, to disambiguate a locality or use its capital. No default filter.",
            "Salto",
        ),
    },
    "nivel_rio": {
        "estacion": ESTACION_CTM,
        "desde": ("Start date, YYYY-MM-DD; defaults to 13 days before hasta. At most 92 days inclusive.", "2026-12-01"),
        "hasta": ("End date, YYYY-MM-DD; defaults to today in Uruguay. At most 92 days inclusive.", "2026-12-10"),
    },
    "nivel_rio_comparado": {
        "estacion": ESTACION_CTM,
        "dias": ("Window length in days, from 1 to 31. Default: 7.", 7),
        "hasta": ("Last day of the window, YYYY-MM-DD, not in the future. Default: today in Uruguay.", "2026-12-10"),
    },
    "nivel_rio_ina": {
        "escala": ("Argentine gauge: Concordia (default), Salto Grande Arriba or Salto Grande Abajo.", "Concordia"),
        "variable": ("H for level in metres (default) or Q for flow in cubic metres per second.", "H"),
        "desde": ("Start date, YYYY-MM-DD. Omit both dates for the last 30 days.", "2026-11-01"),
        "hasta": ("End date, YYYY-MM-DD. Omit both dates for the last 30 days.", "2026-12-01"),
        "agregacion": (
            "diaria, mensual, anual or decadal. By default: daily up to 400 days, monthly up to 30 years, "
            "annual beyond that. Requests producing too many points are rejected.",
            "diaria",
        ),
    },
    "observaciones_inumet": {
        "variable": ("Required: temperatura, precipitacion, humedad, viento or presion.", "temperatura"),
        "estacion": ("INUMET station name. With variable alone, returns coverage for all seven stations.", "Salto"),
        "desde": (
            "First local day, YYYY-MM-DD. Omit with the station, end date and aggregation for coverage only.",
            "2025-11-01",
        ),
        "hasta": (
            "Last local day, YYYY-MM-DD. Omit for coverage only; at most 400 days per daily request.",
            "2025-11-07",
        ),
        "agregacion": (
            "Required with dates: promedio, max, min or suma, depending on variable. Temperature uses "
            "max or min; rainfall uses suma. Omit for coverage only.",
            "max",
        ),
    },
    "stock_ganadero": {
        "departamento": ("Uruguayan department name. Omit for national and all-department totals.", "Salto"),
        "desde": ("First year as an integer, 2018–2025. Use 0 (default) for earliest available.", 2021),
        "hasta": ("Last year as an integer, 2018–2025. Use 0 (default) for latest available.", 2025),
    },
    "poder_compra_leche": {
        "desde": ("First month, YYYY-MM; requires hasta. Omit both for the latest 13 months.", "2025-01"),
        "hasta": ("Last month, YYYY-MM; requires desde. Omit both for the latest 13 months.", "2025-12"),
    },
    "precio_industria_lactea": {
        "desde": ("First month, YYYY-MM; requires hasta. Omit both for the latest 13 months.", "2025-01"),
        "hasta": ("Last month, YYYY-MM; requires desde. Omit both for the latest 13 months.", "2025-12"),
    },
    "precio_tierra": {
        "tipo": ("Transaction type: arrendamientos (leases, default) or compraventas (sales).", "arrendamientos"),
        "departamento": (
            "Uruguayan department; omit for nationwide figures. Montevideo has no lease figures.",
            "Salto",
        ),
        "desde": ("First year as an integer. Use 0 for the default; no dates returns the latest ten years.", 2019),
        "hasta": ("Last year as an integer, or 0 (default) for the latest available year.", 2023),
    },
    "remision_leche": {
        "desde": ("First month, YYYY-MM; requires hasta. Omit both for the latest 13 months.", "2025-01"),
        "hasta": (
            "Last month, YYYY-MM; requires desde. Range limit: 240 months. Omit both for the latest 13.",
            "2025-12",
        ),
    },
    "rios_del_pais": {
        "variable": (
            "nivel (default) and caudal require a name, provider or coordinate filter. For reservas, only buscar "
            "is supported as an optional filter.",
            "nivel",
        ),
        "buscar": (
            "Part of a station's place name (not its river) or a reservoir name. Default: no name filter.",
            "paso de los toros",
        ),
        "lat": (f"{LAT}; pair with lon for proximity. Omit for name or provider search.", -32.81),
        "lon": (f"{LON}; pair with lat for proximity. Omit for name or provider search.", -56.51),
        "proveedor": ("Station data provider as named by DINAGUA; omit to search across providers.", "DINAGUA"),
        "cantidad": ("Maximum number of stations, 1–25. Default: 10.", 3),
        "dias": (
            "0 (default) uses the live window. For 1–400 days, use buscar for one station, no coordinates "
            "and no reservas.",
            0,
        ),
    },
}
