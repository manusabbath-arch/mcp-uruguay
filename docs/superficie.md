# Qué herramientas se publican

La superficie reducida por defecto, la completa, la búsqueda sin modelo y qué se pierde al achicarla.

Cada herramienta publicada viaja en el `tools/list` de cada sesión: las 73 pesan unos 192.000 caracteres. Los
clientes con búsqueda propia (Claude Code, OpenCode) difieren esas definiciones solos y piden la superficie
completa; para los demás esa lista de 73 es un costo fijo por pedido, y por eso sin configurar nada se publica
el núcleo. Se elige con variables de entorno:

| Variable | Valores | Qué hace |
|---|---|---|
| `MCP_URUGUAY_SUPERFICIE` | `nucleo` (por defecto) | Las 12 de uso más frecuente —con `que_puedo_consultar` como puerta de entrada—, más `buscar_herramientas` y `usar_herramienta` para el resto: 14 herramientas y 41.380 caracteres (−78 %). |
| | `completa` | Las 73 herramientas, cada una con su esquema, sus anotaciones y su salida tipada: para el cliente que tiene búsqueda propia y difiere definiciones. |
| `MCP_URUGUAY_MODULOS` | lista separada por comas | Solo esos módulos, en cualquiera de las dos superficies: `moneda`, `combustibles`, `clima`, `rio`, `agua`, `agro`, `impuestos`, `territorio`, `estado`, `parlamento`, `utilidades`, `indicadores`, `catalogo`, `trabajo`, `sistema`. |

Por ejemplo, para un panel del litoral: `MCP_URUGUAY_SUPERFICIE=completa MCP_URUGUAY_MODULOS=rio,clima`.

`buscar_herramientas("cuánto sale la nafta")` devuelve la herramienta, su descripción y sus argumentos, y
`usar_herramienta(nombre, argumentos)` la ejecuta **con la misma validación, la misma procedencia y los mismos
avisos** que si estuviera publicada: no reimplementa nada, llama a la herramienta registrada. Un argumento que
la herramienta no declara es un error por los dos caminos. La búsqueda es BM25 sobre el nombre, el título, las
palabras clave y la descripción, sin tildes y sin depender de un modelo; con las 15 preguntas de `uru://elegir`
acierta en primer lugar las 15.

Un valor mal escrito en cualquiera de las dos variables corta el arranque nombrando la variable: volver
callado a la superficie por defecto dejaría a quien configuró otra creyendo que la tiene.

La superficie reducida pierde, por herramienta, las anotaciones, la salida tipada y el permiso por nombre en el
cliente (se aprueba `usar_herramienta` y no `compras_estado`). Todas son de solo lectura, y por eso la superficie
completa sigue siendo la recomendada cuando el cliente sabe diferir definiciones: se pide con
`MCP_URUGUAY_SUPERFICIE=completa`.

[← Volver al README](../README.md)
