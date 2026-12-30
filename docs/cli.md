# Consultá datos de Uruguay desde la terminal o Hermes

`mcp2cli` convierte las herramientas de `mcp-uruguay` en comandos al vuelo. No genera código ni requiere wrappers. Para probar el endpoint público solo necesitás [uv](https://docs.astral.sh/uv/) o el binario de [mcp2cli](https://github.com/knowsuchagency/mcp2cli). No necesitás instalar el servidor ni configurar una cuenta.

## Primera consulta

En una shell compatible con POSIX, usá la versión probada de `mcp2cli`. Si ya tenés esa versión instalada, podés reemplazar `uvx mcp2cli==4.4.9` por `mcp2cli`.

```sh
uvx mcp2cli==4.4.9 --version
UY=https://mcp.cuantocuestauruguay.com/mcp
uvx mcp2cli==4.4.9 --mcp "$UY" --search alquiler
uvx mcp2cli==4.4.9 --mcp "$UY" ajuste-alquiler --help
uvx mcp2cli==4.4.9 --mcp "$UY" --json ajuste-alquiler \
  --monto 20000 --desde 2024-02 --hasta 2025-02 --indice ipc
```

Es un ejemplo histórico por IPC del INE, no por CRA. Mirá `isError` además del código de salida. Si está presente, leé `structuredContent`; si falta, leé `content`. No interpretes ambas copias como dos observaciones. Al citar, conservá la fuente, el período efectivo, la fecha de descarga y los avisos de frescura (y el hash si está disponible).

Para explorar sin conocer el tema, usá `--list --compact`. Para un argumento compuesto, usá `--schema COMANDO` y luego `--req-json` con los nombres originales del esquema. Los flags globales, como `--json`, van antes del subcomando. No envíes documentos personales ni credenciales al endpoint público.

## Elegí la superficie

| Si querés… | Usá… |
| --- | --- |
| Consultar el subconjunto público sin arrancar el servidor | `--mcp https://mcp.cuantocuestauruguay.com/mcp` |
| Descubrir el catálogo completo en tu propia máquina | `MCP_URUGUAY_SUPERFICIE=completa` con `--mcp-stdio 'uvx mcp-uruguay'` |
| Acotar lo que publica a un cliente nativo (es el valor por defecto) | [`MCP_URUGUAY_SUPERFICIE=nucleo`](superficie.md), con módulos opcionales |

```sh
uvx mcp2cli==4.4.9 --mcp-stdio 'uvx mcp-uruguay' --json feriados --fecha 2025-08-25
```

El piloto [no expone todas las herramientas](remoto.md). Si una búsqueda no devuelve un comando, buscá en stdio antes de concluir que no existe. Un timeout tampoco prueba que el dato no exista. `--list --compact` reduce el texto impreso, no el esquema MCP servido.

## Skill para Hermes

Inspeccioná la [skill mantenida por el proyecto](../skills/mcp-uruguay-cli/SKILL.md) e instalala desde GitHub:

```sh
hermes skills install manusabbath-arch/mcp-uruguay/skills/mcp-uruguay-cli
```

La skill se ejecuta desde terminal, no instala un servidor MCP ni requiere un alias. Probá pedirle: «Con la skill `mcp-uruguay-cli`, consultá el feriado del 25 de agosto de 2025 en Uruguay y citá la fuente». Es una skill del proyecto `mcp-uruguay`, no una skill oficial de Hermes ni del Estado uruguayo.
