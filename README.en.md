<!-- mcp-name: io.github.manusabbath-arch/mcp-uruguay -->

<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/manusabbath-arch/mcp-uruguay/main/assets/banner-en-dark.svg" />
  <img alt="mcp-uruguay: public data from Uruguay, straight from the primary source" src="https://raw.githubusercontent.com/manusabbath-arch/mcp-uruguay/main/assets/banner-en-light.svg" width="100%" />
</picture>

[![tests](https://github.com/manusabbath-arch/mcp-uruguay/actions/workflows/tests.yml/badge.svg)](https://github.com/manusabbath-arch/mcp-uruguay/actions/workflows/tests.yml)
[![PyPI](https://img.shields.io/pypi/v/mcp-uruguay)](https://pypi.org/project/mcp-uruguay/)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)
![MCP](https://img.shields.io/badge/MCP-server-1F6FB2)
![Read-only](https://img.shields.io/badge/tools-read--only-1F6FB2)
[![Glama](https://glama.ai/mcp/servers/manusabbath-arch/mcp-uruguay/badges/score.svg)](https://glama.ai/mcp/servers/manusabbath-arch/mcp-uruguay)

**Try it without installing** · [Showcase](https://mcp.cuantocuestauruguay.com/) · [Install](#install) · [Tools](#tools)

[Español](README.md) · **English**

</div>

**Uruguayan public data with verifiable provenance:** every figure carries its source and retrieval
time, and one read from a file also carries the sha256 of the bytes it came from.

An [MCP](https://modelcontextprotocol.io) server with **public data from Uruguay and the region**,
read straight from the primary source. It gives any AI agent (Claude, or any MCP client) Central
Bank of Uruguay rates and index units, INE consumer prices, wages and construction, ANCAP fuel
prices, INIA and INUMET weather, the Uruguay River and the national river network, OSE drinking
water, government purchases, elections, Parliament, taxes, and RUT and ID validation.

It is built on [uydatos](https://github.com/manusabbath-arch/uy-datos-abiertos), so it inherits its
rule: **reject instead of fixing**. An agent that gets an error with a reason can say so; one that
gets a plausible but false number repeats it.

Other MCP servers with Uruguayan data search the catalogue metadata or serve a single source. This
one reads the primary file, declares its measured traps and returns every figure with `fuente` and
`bajado`; the ones that come from a file also carry the sha256 of the bytes it used.

![Three questions and their answers: constant pesos with the BCU indexed unit, government purchases of gloves, and the dollar on a Sunday](https://raw.githubusercontent.com/manusabbath-arch/mcp-uruguay/main/docs/demo.gif)

## Try it in a minute

**Without installing anything:** add `https://mcp.cuantocuestauruguay.com/mcp` as a custom connector
in Claude, or in Claude Code:

```sh
claude mcp add --transport http uruguay https://mcp.cuantocuestauruguay.com/mcp
```

That public instance serves 23 tools: the water and agriculture package (rivers, weather, drinking
water, water balance, land and milk), the open data catalogue, calendar calculations
— holidays and ISO week — rent adjustment — which reads IMPO indices and INE CPI — the accountant
kit — DGI due dates and interest rates — plus `que_puedo_consultar`, which suggests
what to ask for a given profession. Tools that read BCU data (dollar, UI, constant pesos and real
change) work only with the local installation.

**With all 73 tools**, on your machine (needs [uv](https://docs.astral.sh/uv/)):

```sh
claude mcp add uruguay -- uvx mcp-uruguay
```

On Claude Desktop, just open the `.mcpb` from the
[latest Release](https://github.com/manusabbath-arch/mcp-uruguay/releases/latest). Other clients,
see [Install](#install).

**From the terminal or Hermes:** [query with `mcp2cli` and install the skill](docs/cli.md) (Spanish).

**Does it improve the answers?** With the plugin, Claude answered **24 of 24** test questions
correctly; without it, with web search, **16 of 24**. That is eight cases with a single model and it
measures server and skills together: the detail and its limits are in
[`plugin/evals/README.md`](plugin/evals/README.md).

## Three questions to start

The shortest path is to ask the agent one of these and look at the answer. They were run on
2026-12-09 against the real sources, and each one states its provenance and its limit:

1. **"How much are 1,000 pesos of January 2020 worth in November 2026 pesos?"**
   `pesos_constantes({"2020-01": 1000}, base="2026-11")` → **1,534.80**, using the average Indexed
   Unit (4.367629 → 6.703450). That is a ratio of the Indexed Unit, not of the CPI: with the CPI the
   number is different (1,514.04), so the question should say which index applies.
2. **"How much did the State award in gloves in 2025, and at what unit price?"**
   `compras_estado(anio=2025, buscar="guantes")` → 794 awards and 5 price groups by unit and
   currency; nitrile gloves per UNIT have a median of 1.09 across 49 agencies. It does not compare a
   box with a unit, nor impute a procurement method the file does not carry.
3. **"How is the river in Salto?"** `nivel_rio(estacion="Salto")` → the daily average of the last
   days with the download date. The service does not declare the unit of the height, so it does not
   invent one.

If the answer is not enough, the server says so instead of estimating: the error names the missing
data, and the `uru://trampas` resource lists the known traps of each source.

`validar_documento` and the `escribania` prompt are local-only. Do not send ID or RUT numbers
to the remote server. In `validar_documento`, an invalid document returns a structured answer with `valido: false` and
its `estado`. `normalizado` is text if there are normalised digits (even when the check digit is
wrong), or `null` if there are none. A rejection of this kind is not an execution error.

> **Status as of 2026-11-27.** Since 0.16.0, `proyectos_parlamento` and `asistencia_parlamentaria`
> answer again: the 403 from `parlamento.gub.uy` was the shape of the `User-Agent`, not an outage.
> `leyes` is **intermittent**: the site takes about 65 s to build that CSV and its CDN sometimes cuts
> the connection and delivers an empty answer, which is rejected. The tool's error says so and the
> `uru://trampas` resource lists it.

Every answer carries `fuente` and `bajado` so you can cite it, and `procedencia` with the sha256 of
each copy read: the number is verified against the bytes. What is not known is `null`, with its
reason in `faltantes`. [What `procedencia` carries](docs/procedencia.md) (in Spanish).

## Tools

| Tool | What it answers | Source |
|---|---|---|
| `cotizacion` | Dollar (bill, cable or average fund), UI, Argentine peso or real for one day; on a weekend it says which business day it used | BCU |
| `cotizacion_mensual` | Monthly average (in dollars, for the chosen series), with the days published and the current month marked as partial | BCU |
| `pesos_constantes` | Brings amounts from different months to pesos of a base month, with the Indexed Unit | BCU |
| `variacion_real` | How much an amount changed between two months, net of inflation (UI, Argentine CPI or IPCA) | BCU, INDEC, IBGE |
| `ipc_argentina` | National CPI, Dec-2016 = 100 | INDEC |
| `ipca_brasil` | IPCA index number, Dec-1993 = 100 | IBGE |
| `ipc_uruguay` | National CPI, Oct-2022 = 100: the last month or a monthly range | INE |
| `desempleo_ine` | Unemployment rate by area and frequency (monthly, quarterly or annual), with its quarterly label | INE |
| `balance_hidrico` | Water balance modelled per 30 km cell: IBH, soil water (PAD) or runoff (ANR), month by month | INIA-GRAS |
| `remision_leche` | Litres of milk delivered to plants and its composition (solids, fat, protein) per month, since 2002 | INALE |
| `costo_construccion` | Construction Cost Index (Jun-2023 = 100) per month; `general` and `privada` start in 2023 and only `publica` reaches 1976 | INE |
| `indice_salarios` | General nominal Wage Index (Jul-2008 = 100), per month, and its ratio between two months | INE |
| `combustible_ancap` | Maximum retail price of each fuel, per month | ANCAP |
| `paridad_combustibles` | Does ANCAP sell above or below what importing would cost? Ex-plant against the import parity price, tax-free, month by month, with the breakdown from FOB | URSEA, ANCAP |
| `ventas_combustible` | How much ANCAP sold of each fuel per month and market, with the months the source did not publish | ANCAP |
| `clima` | Daily rain and temperatures in Salto since 1970 with their anomaly, or the trend by decade, with quality marks (range, flat, no data) | INIA |
| `observaciones_inumet` | Temperature, rain, humidity, wind or pressure from seven national stations, aggregated to the local day (UTC-3); an incomplete day returns null, with quality marks where bounds are measured | INUMET |
| `nivel_rio` | River height at a station in the Uruguay River basin, per day, and how much it rose or fell | CTM Salto Grande |
| `nivel_rio_comparado` | Is the river high or low for the season? Against the same days of each year since 2017 | CTM Salto Grande |
| `nivel_rio_ina` | Height or flow of the Uruguay River on the Prefecture scales (Concordia since 1931, Salto Grande upstream and downstream), with alert levels, how many days late the data is and quality marks on the raw readings (range, flat) | INA (Argentina) |
| `precio_hacienda` | Fat cattle price (steer, cow, heifer, sheep) per month, in USD per kilo | INAC |
| `precio_racion` | Compound feed price (poultry, pigs, calves, dairy) in USD per kilo, pickup at plant | Cámara Mercantil |
| `precio_tierra` | Farm leases or sales per year, for the country or a department: contracts, hectares, USD amount and price per hectare (operations of 10 hectares or more) | MGAP-DIEA |
| `stock_ganadero` | Cattle and sheep stocks on 30 June, for the country or a department, 2018 to 2025 | MGAP-DIEA |
| `poder_compra_leche` | Milk purchasing power index per month, in pesos and dollars (March 2014 and 2024 base) | INALE |
| `precio_industria_lactea` | Dairy industry sale price per litre of milk equivalent, by destination and month; not the producer price | INALE |
| `valor_bps` | National minimum wage, BPC, BFC or UR in force in a month according to BPS (with each change since another month), with pre-1993 new pesos declared | BPS |
| `bps_menu` | The "BPS en Cifras" dashboard menu: nodes with id, parent and name | BPS (Observatory) |
| `bps_paneles` | The dashboard panels with their indicator blocks | BPS (Observatory) |
| `bps_indicador` | One dashboard indicator by block: name, columns and rows, with the file's upload date | BPS (Observatory) |
| `vencimientos_dgi` | When an obligation is due on DGI's general calendar: a month's date for CEDE, NO CEDE or entities, with the days left and the resolution if extended, or a whole ordinal (minimum VAT, IRPF, IMESI...) | DGI |
| `tasas_dgi` | DGI monthly interest rate for the current year: late-payment surcharge, payment facilities and reduced rate, month by month | DGI |
| `ajuste_alquiler` | How much a rent becomes when adjusted between two months by CRA, CPI, UR or URA, with the values used and their decree; it does not choose the contract's index | IMPO, INE |
| `rios_del_pais` | Height or flow of more than a hundred river stations across the country (Negro, Santa Lucía, Cuareim, Tacuarembó, Yí) and OSE's water reserves; about 6 days, no history | DINAGUA (Ministry of Environment) |
| `avisos_inumet` | The weather warnings INUMET publishes now, with issue time, expiry and text | INUMET |
| `estaciones_cercanas` | Hydrometeorological stations in the Uruguay River basin near a point | CTM Salto Grande |
| `geocodificar_direccion` | Coordinates of an address or corner, with their quality; it discards another street or the town centre | IDE.uy |
| `ubicar_punto` | Which department, locality and basin a point falls in, with the locality's 2023 population: the layer's and the official Census one | INE, IDE.uy |
| `capa_geografica` | Beaches, resort plans, protected areas, river basins, navigable waters, lagoons and settlements (2014): by name, department or proximity to a point | DINAGUA, Ministry of Environment, MTOP and PMB |
| `cercania` | Montevideo's cultural spaces (libraries, museums, theatres, parks) closest to a point, with straight-line distance; location only, no schedule or opening hours | Montevideo City Council |
| `localidad` | Official 2023 Census population of a locality, a department or the whole country, kept apart from the population and dwellings of the cartographic layer | INE |
| `calidad_agua` | OSE drinking-water analyses by locality and quarter since 2017 (coliforms, E. coli, pH, turbidity, colour, odour), with detection limits kept apart from measurements | OSE |
| `resultados_electorales` | 2024 national, 2024 runoff and 2025 departmental elections: turnout and votes by party or candidate, for the country or a department | Electoral Court |
| `llamados_abiertos` | Government tenders and purchases still receiving offers, with their deadline | ARCE (RSS) |
| `adjudicaciones_recientes` | Awarded purchases an agency published in a date range of the current year, with each id | ARCE (RSS) |
| `adjudicacion` | One purchase by id: status, amount, bidders and items with winner, quantity and unit | ARCE (detail page) |
| `proyectos_fdi` | Interior Development Fund portfolio for a department: status, funding and works progress | OPP (FDI dashboard) |
| `debida_diligencia` | By ID or RUT: PEP list, government supplier registry and Consumer Defence sanctions | SENACLAFT, ARCE, Consumer Defence |
| `compras_estado` | How much the State awarded in a year, in pesos, by agency or by text, with the largest items and a warning if one dominates the total | ARCE (OCDS) |
| `compras_proveedor` | How much a supplier was awarded in a year, per agency, from its tax ID or national ID, without returning its name | ARCE (OCDS) |
| `asistencia_parlamentaria` | Attendance at Senate or Chamber sessions by legislature, with a minimum number of citations and a homonym warning | Parliament |
| `pedidos_de_informes` | Information requests from the Chamber to ministries: how many were answered per agency, semester and party, with a link to the letter and the reply | Parliament |
| `agenda_comisiones` | Parliament committee hearings, with cancelled ones marked | Parliament |
| `comision_parlamentaria` | One committee: email to request a hearing, upcoming hearings with their agenda, matters under study and minutes | Parliament |
| `leyes` | Laws enacted since 1985 by text, date or number, with the link to IMPO | Parliament |
| `norma_impo` | Official text of an IMPO norm (laws, decrees, resolutions, codes) by year and number | IMPO |
| `proyectos_parlamento` | Bills introduced since 1985 by text, legislature or type | Parliament |
| `validar_documento` | Check digit of a RUT or an ID | offline |
| `semana` | ISO week (`W41`) of a date, with its Monday and Sunday | offline |
| `que_puedo_consultar` | Getting started: the tools for a profile (notary, accountant, journalist or researcher) and 3 sample questions | offline |
| `feriados` | National holidays of a year (paid, working and moved to Monday) or business days in a range, with both definitions of a business day | offline (laws in IMPO) |
| `costo_ute` | Hourly bands (punta, llano, valle) and energy cost of your UTE portal CSV under TRS, TRD and TRT, with the 15 2026 holidays and the gaps in the file | offline (2026 tariff schedule) |
| `buscar_indicador_social` | Searches among the ~1,260 MIDES social indicators by words | MIDES (Social Observatory) |
| `indicador_social` | A social indicator (poverty, employment, education, housing...) with its unit, calculation and source, by dimension and year, up to 2024 | MIDES (Social Observatory) |
| `buscar_datasets_catalogo` | Searches sources by topic, agency, licence and link | Open Data Catalogue |
| `recursos_catalogo` | Current files of a catalogodatos.gub.uy dataset | Open Data Catalogue |
| `filas_catalogo` | Rows of a catalogue table already loaded in its datastore, with columns and total | Open Data Catalogue (CKAN DataStore) |
| `diagnostico` | How old each cached copy is and whether it is expired | offline |
| `estado_fuentes` | Last download, last failure, lag and freshness per source | offline |
| `catalogo` | Canonical values (stations, localities, scales, categories, sources) | offline |
| `serie` | Monthly or daily series of a BCU rate or a price index | BCU / INE / INDEC / IBGE |
| `buscar_recursos` | Searches catalogue files (resources) by name, format and year | Open Data Catalogue |
| `vista_previa` | Schema and first rows of a dataset without downloading the file | Open Data Catalogue (CKAN DataStore) |

**All of them are read-only**, and they declare it to the client.

## Which tools are published

Every published tool travels in each session's `tools/list`: the 72 weigh about 189,000 characters.
Clients that do their own tool selection do not need anything else; for the rest the default surface is
the core: 14 tools — the most frequently used, `que_puedo_consultar` and the two search tools — and
41,380 characters, with `buscar_herramientas` and `usar_herramienta` for the rest. Chosen with
`MCP_URUGUAY_SUPERFICIE` (`nucleo` by default; `completa` for all 72, recommended when the client has
native tool search) and `MCP_URUGUAY_MODULOS`.

Modules: `agro`, `agua`, `catalogo`, `clima`, `combustibles`, `estado`, `impuestos`, `indicadores`,
`moneda`, `parlamento`, `rio`, `sistema`, `territorio`, `trabajo`, `utilidades`.

`buscar_herramientas` finds the one you need and `usar_herramienta` runs it with the same validation
and the same provenance. The detail — what is lost when the surface is reduced, how the search
works — is in [which tools are published](docs/superficie.md) (in Spanish).

## Why these figures can be cited

When reviewing France's official data.gouv.fr MCP, the DINUM acknowledged that "it is very hard to
audit the results of an MCP server". This server is built so that you can:

- **It rejects instead of fixing.** Every `uydatos` reader knows the traps of its source: swapped
  columns, decimal separators that change by locality, a series months behind, an id that reads
  another network. When something does not comply, it returns the reason, not a number.
- **Every answer says where and when from** (`fuente` and `bajado`), `diagnostico` shows which copy
  of each source is in use, and `procedencia` gives the sha256 of every copy read: the number is
  verified against the bytes, not against the server's word.
- **Each figure comes with its usage criteria.** What a professional needs to know before using it (which
  exchange rate the tax agency asks for, what a check digit does not prove, which deadlines `feriados` does not
  count) travels in the same answer, under `criterios`, with its source and review date. The list is in
  [usage criteria](docs/criterios.md) (in Spanish).
- **Accuracy is measured**: `evals/` has questions with an official answer and traps where the right
  thing to do is warn, and it runs them with and without the server (see
  [evals/README.md](evals/README.md)).
- **Sources are measured every week** against a versioned baseline in `uydatos`: if one changes
  shape, you know before an answer goes wrong.

## Not official

`mcp-uruguay` is an independent project: **it is not from Agesic or any government agency**. If a
figure does not match the one the agency publishes, the agency's is right, and there is a bug to
[report](https://github.com/manusabbath-arch/mcp-uruguay/issues/new). It is not notarial, accounting
or tax advice: scope and limits are in the [legal notice](AVISO-LEGAL.md) (in Spanish), and each
source's license and update frequency in [FUENTES.md](FUENTES.md). What each number is (unit, period,
whether the server computed it) is in `contrato_datos`, described in [CONTRATO.md](CONTRATO.md) (in Spanish).

## Install

**Claude Desktop, nothing else to install**: download `mcp-uruguay.mcpb` from the
[latest Release](https://github.com/manusabbath-arch/mcp-uruguay/releases/latest) and open it with a
double click (or drag it into *Settings → Extensions*). Claude Desktop installs Python and the
dependencies itself.

For Claude Code and other clients you need [uv](https://docs.astral.sh/uv/). No cloning required.

**Claude Code**

```sh
claude mcp add uruguay -- uvx mcp-uruguay
```

**Other clients, or Claude Desktop by hand** (`claude_desktop_config.json` or your client's equivalent)

```json
{
  "mcpServers": {
    "uruguay": {
      "command": "uvx",
      "args": ["mcp-uruguay"]
    }
  }
}
```

**Cursor** (in its `mcp.json`): the block above works, or the public instance with nothing to install:

```json
{
  "mcpServers": {
    "uruguay": {
      "type": "http",
      "url": "https://mcp.cuantocuestauruguay.com/mcp"
    }
  }
}
```

**VS Code**

```sh
code --add-mcp '{"name":"uruguay","type":"stdio","command":"uvx","args":["mcp-uruguay"]}'
```

Or the public instance: `code --add-mcp '{"name":"uruguay","type":"http","url":"https://mcp.cuantocuestauruguay.com/mcp"}'`.

Then ask the agent things like:

- *"What was the dollar worth on October 4, 2026?"*
- *"I sold 1,200,000 pesos in September 2025 and 1,450,000 in September 2026. How much did I grow in real terms?"*
- *"Was January 2026 hotter than normal in Salto?"*
- *"Is the Uruguay River in Salto high for this time of year?"*
- *"Which department does the point -31.10, -57.30 fall in, and what is the nearest town?"*
- *"How did Salto vote in the 2024 runoff?"*
- *"How much did the State spend on ambulances in 2025?"*
- *"Which irrigation laws were passed since 2020?"*
- *"Which weather station is closest to 18 de Julio and Ejido, in Montevideo?"*
- *"How was OSE water turbidity in Paysandú in 2025?"*
- *"Is the river in Concordia close to the alert level?"*

### Install as a Claude Code plugin

The plugin installs the server and the skills in `plugin/skills/` together. It also needs `uv`.
Inside Claude Code:

```
/plugin marketplace add manusabbath-arch/mcp-uruguay
/plugin install uruguay
```

Or in a single step, since Claude Code 2.1.275:
`/plugin install uruguay --marketplace manusabbath-arch/mcp-uruguay`.

To start, `/uruguay:empezar` offers the [three questions](#three-questions-to-start). The
**Modules** option is the `MCP_URUGUAY_MODULOS` variable (for example `moneda,impuestos,utilidades`);
empty, it loads all of them. It is changed from `/plugin`.

The plugin pins the server version to its own, so skills and tools match. Update it with
`claude plugin update uruguay@mcp-uruguay`.

If you already added it with `claude mcp add`, remove that copy with `claude mcp remove uruguay`:
otherwise both stay connected and every tool appears twice.

## Alternatives

There are other MCP servers with Uruguayan data, and the right one depends on the question. What follows
comes from their READMEs as of 2026-12-29; except for the measured row, we have not run them.

| Server | What it offers | How this one differs |
|---|---|---|
| [ine-uruguay-mcp](https://github.com/eduair94/ine-uruguay-mcp) | The INE spreadsheet catalogue (342 sheets, 228 of them readable) behind five chained tools. It cites the sheet, the filters, the period and the footnotes. | Here INE means direct readers for consumer prices, wages, construction cost, unemployment and the census: one call per question, with retrieval time and sha256. There is no generic INE catalogue: if the sheet you need is not one of those, use theirs. [Measured on 2026-12-13](docs/2026-12-13-comparacion-ine.md) with five questions and a single run: 5/5 with 1 call here, 4/5 with 5.2 calls there (the miss was a rounding one). |
| [cambio-uruguay](https://github.com/eduair94/cambio-uruguay) | Live rates from exchange houses and banks, rentals, used cars and prices. Keyless hosted instance. | Here the rate is the official Central Bank one, not the counter rate. To find where to exchange today, use theirs. |
| [uruguay-mcp](https://github.com/Ellweb3/uruguay-mcp) | 84 tools in 17 modules behind five discovery meta-tools; includes Montevideo and real-time transport. | Here every tool is published with its input and output schema, and the `nucleo` surface does the discovery when needed. |
| [mcp-datos-uruguay](https://github.com/okfn/mcp-datos-uruguay) | Declarative dataset definitions from the national catalogue for the OKFN MCP server. Alpha stage, per its README. | Here each source has a reader written and tested against the primary file. |

If a row is stale or unfair, [tell us](https://github.com/manusabbath-arch/mcp-uruguay/issues/new/choose).

## More

- [Contributing](CONTRIBUTING.md): how to report a wrong figure, propose a source and send a change (in Spanish).
- [Provenance](docs/procedencia.md): the fields of every answer to cite and verify it.
- [Remote server](docs/remoto.md): serving it for several clients, with its proxy and its rate limit.
- [Notary offices](docs/escribanias.md): what can be asserted in a deed and what cannot.
- [Flows and references](docs/flujos.md): the 18 prompts and the 15 resources.
- [Cache](docs/cache.md): what expires, what does not, and why the first call is slow.
- [Development](docs/desarrollo.md): tests, package layout and parallel sessions.
- [Stability](docs/estabilidad.md): which change breaks a client and how much margin there is.
- [Deployment](docs/despliegue-docker.md): the VPS recipe.

## License

MIT. Use it, adapt it and share it; just keep the attribution notice.
