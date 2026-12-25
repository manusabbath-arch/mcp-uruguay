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

Consultas de solo lectura. Preferí la herramienta MCP nativa si está disponible. Para terminal usá `mcp2cli --mcp https://mcp.cuantocuestauruguay.com/mcp` (versión probada: `4.4.9`; alternativa: `uvx mcp2cli==4.4.9`).

1. Buscá con `--search TEMA` (una palabra) o `--list --compact`. Inspeccioná `COMANDO --help`; para objetos o listas, `--schema COMANDO` y `COMANDO --req-json '{…}'` con las claves originales.
2. Pasá `--json` antes del comando y filtrá al período y ámbito pedidos. Revisá salida e `isError`; leé `structuredContent` o, si falta, `content`. Respetá unidades, notas y nulos; no confundas un cálculo con una medición.
3. Citá `cita` o `procedencia`: organismo, período efectivo, descarga y avisos de frescura. Si hay URL, citá la informada; si no, no la inventes ni la sustituyas por un enlace genérico. Conservá la huella si se informa y es pertinente.

El endpoint público ofrece un subconjunto. Si falta un comando, probá `--mcp-stdio mcp-uruguay` con el servidor instalado. Un timeout no prueba que no exista el dato. No envíes datos personales ni credenciales.
