# Uruguay: datos públicos

Plugin de Claude con datos públicos de Uruguay y la región, leídos de la fuente primaria: cotizaciones e índices del
BCU, precios y salarios del INE, combustibles de ANCAP, clima, ríos, agua de OSE, compras del Estado, elecciones,
Parlamento, impuestos y validación de RUT y cédula. Cada cifra trae su fuente y la fecha en que se descargó. Si un
dato no se puede obtener, la herramienta dice el motivo en vez de estimarlo.

No es un servicio oficial: si una cifra no coincide con la que publica el organismo, vale la del organismo. Tampoco es
asesoramiento legal, impositivo ni contable: para un trámite, confirmá el dato con un profesional.

> **In English:** Uruguayan and regional public data for Claude, read from the primary sources: exchange rates, prices and
> wages, fuel, weather, rivers, drinking water, government purchases, elections, Parliament and taxes. It runs a local,
> read-only MCP server and ships skills in Spanish. Every figure carries its source and download date. It is an
> independent project, not affiliated with any government agency.

## Instalar

Hace falta [uv](https://docs.astral.sh/uv/). En Claude Code 2.1.275 o posterior:

```
/plugin install uruguay --marketplace manusabbath-arch/mcp-uruguay
```

Para arrancar, `/uruguay:empezar` ofrece tres preguntas ya probadas:

- «¿Cuánto equivalen 1.000 pesos de enero de 2020 en pesos de noviembre de 2026?»
- «¿Cuánto adjudicó el Estado en guantes en 2025 y a qué precio unitario?»
- «¿Cómo viene el río en Salto?»

## Qué trae

- **Un servidor MCP local**, `mcp-uruguay`, con herramientas de solo lectura. No pide claves ni cuentas.
- **Skills**, recetas que dicen qué herramientas usar, en qué orden y qué advertir. Por ejemplo, si un monto subió
  en términos reales o cómo contrastar una cifra con la fuente oficial.
- **Una opción, Módulos**, para cargar solo algunos temas, por ejemplo `moneda,impuestos,utilidades`. Vacía, carga todos.

## Qué ejecuta, qué descarga y qué envía

- **Ejecuta** `uvx` con una versión exacta del paquete [`mcp-uruguay`](https://pypi.org/project/mcp-uruguay/), que se
  descarga de PyPI con sus dependencias. El código está en
  [este repositorio](https://github.com/manusabbath-arch/mcp-uruguay).
- **Descarga** datos de los sitios de los organismos que los publican, y los guarda en `~/.cache/mcp-uruguay`.
- **Envía** a esos organismos solo lo necesario para la consulta. Una dirección o unas coordenadas van al servicio público
  de IDE.uy, y una búsqueda en el catálogo, a catalogodatos.gub.uy. Un RUT o una cédula se validan en tu computadora y no
  se envían.
- **No tiene** telemetría ni manda datos al autor. El detalle está en [PRIVACIDAD.md](PRIVACIDAD.md).

## Dónde funciona

En Claude Code y en Cowork cuando la sesión corre en tu computadora. El chat de claude.ai no inicia servidores locales:
ahí las skills se ven, pero las herramientas no están.

Problemas y cifras que no cierran: [issues](https://github.com/manusabbath-arch/mcp-uruguay/issues).
