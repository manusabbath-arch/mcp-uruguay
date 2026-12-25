---
name: mcp-uruguay-cli
description: Consultá datos públicos de Uruguay con mcp2cli y citá su procedencia.
version: 0.1.0
license: MIT
metadata:
  hermes:
    tags: [Uruguay, MCP, datos-publicos]
    requires_toolsets: [terminal]
---

# Datos públicos de Uruguay por CLI

Usá esta skill para consultas de solo lectura desde la terminal. Si ya tenés la herramienta MCP nativa que necesitás, podés usarla directamente.

## Descubrí antes de consultar

La versión probada es `mcp2cli 4.4.9`. Si no tenés el binario, sustituí `mcp2cli` en los comandos por `uvx mcp2cli==4.4.9`. Buscá por tema (`--search` también mira la descripción), revisá `--help` y usá `--schema` si la ayuda aplana un objeto, una lista o un `anyOf`.

```sh
UY=https://mcp.cuantocuestauruguay.com/mcp
mcp2cli --mcp "$UY" --list --compact
mcp2cli --mcp "$UY" --search alquiler
mcp2cli --mcp "$UY" ajuste-alquiler --help
mcp2cli --mcp "$UY" --schema pesos-constantes
```

## Consultá y citá

Usá el período pedido; estos son ejemplos históricos:

```sh
mcp2cli --mcp "$UY" --json cotizacion --moneda USD --fecha 2025-03-16 --hacia-atras
mcp2cli --mcp "$UY" --json ajuste-alquiler --monto 20000 --desde 2024-02 --hasta 2025-02 --indice ipc
mcp2cli --mcp "$UY" --json feriados --fecha 2025-08-25
mcp2cli --mcp "$UY" --json pesos-constantes --req-json '{"montos":{"2025-02":1000},"base":"2025-03","indice":"IPC"}'
```

- Verificá el código de salida y `isError`. Leé `structuredContent` o, si falta, `content`. Citá `cita` o `procedencia` si existen; conservá organismo, período efectivo, descarga, hash y avisos de frescura cuando se informen. En BCU distinguí fecha pedida de fecha usada. No inventes licencias, fuentes ni cifras faltantes.
- En CLI los flags globales van antes del subcomando. El nombre de argumento `hacia_atras` se escribe `--hacia-atras`; en `--req-json` conserva el guion bajo. Omití opcionales que no necesitás: omisión y `null` no siempre equivalen.
- El HTTP público ofrece un subconjunto. Si falta un comando, buscá con `mcp2cli --mcp-stdio mcp-uruguay --search TEMA` si el servidor ya está instalado, o usá `--mcp-stdio 'uvx mcp-uruguay'` si hay `uvx`. Si falla HTTP, probá `--transport streamable --protocol legacy` como diagnóstico; el flag no acepta `2025-11-25`. No confundas un timeout o un comando ausente con un dato inexistente.
- No envíes identificadores personales ni credenciales al endpoint público. Para alquileres, distinguí IPC de CRA; no elijas por el usuario el índice de un contrato.

Si el usuario quiere guardar la conexión, primero revisá `mcp2cli bake list`. Si no existe el nombre, crealo con `mcp2cli bake create mcp-uruguay --mcp https://mcp.cuantocuestauruguay.com/mcp --transport streamable` y luego usá `mcp2cli @mcp-uruguay --list --compact`. Si ya existe, comprobá el destino con `bake show mcp-uruguay`; no lo sobrescribas. No hace falta un wrapper.
