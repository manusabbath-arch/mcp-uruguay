# Qué herramientas se publican

La superficie completa y la reducida, la búsqueda sin modelo y qué se pierde al achicarla.

Cada herramienta publicada viaja en el `tools/list` de cada sesión: las 56 pesan unos 133.000 caracteres. Los
clientes con búsqueda propia (Claude Code, OpenCode) difieren esas definiciones solos y no necesitan nada.
Para los que no, o para un modelo chico, hay una superficie reducida. Se elige con variables de entorno:

| Variable | Valores | Qué hace |
|---|---|---|
| `MCP_URUGUAY_SUPERFICIE` | `completa` (por defecto) | Las 56 herramientas, cada una con su esquema, sus anotaciones y su salida tipada. |
| | `nucleo` | Las 11 de uso más frecuente, más `buscar_herramientas` y `usar_herramienta` para el resto: 13 herramientas y unos 29.600 caracteres (−71 %). |
| `MCP_URUGUAY_MODULOS` | lista separada por comas | Solo esos módulos, en cualquiera de las dos superficies: `moneda`, `combustibles`, `clima`, `rio`, `agua`, `agro`, `impuestos`, `territorio`, `estado`, `parlamento`, `utilidades`, `indicadores`, `catalogo`, `trabajo`, `sistema`. |

Por ejemplo, para un panel del litoral: `MCP_URUGUAY_SUPERFICIE=nucleo MCP_URUGUAY_MODULOS=rio,clima`.

`buscar_herramientas("cuánto sale la nafta")` devuelve la herramienta, su descripción y sus argumentos, y
`usar_herramienta(nombre, argumentos)` la ejecuta **con la misma validación, la misma procedencia y los mismos
avisos** que si estuviera publicada: no reimplementa nada, llama a la herramienta registrada. Un argumento que
la herramienta no declara es un error por los dos caminos. La búsqueda es BM25 sobre el nombre, el título, las
palabras clave y la descripción, sin tildes y sin depender de un modelo; con las 15 preguntas de `uru://elegir`
acierta en primer lugar las 15.

Un valor mal escrito en cualquiera de las dos variables corta el arranque nombrando la variable: volver
callado a la superficie completa dejaría a quien configuró `nucleo` creyendo que lo tiene.

La superficie reducida pierde, por herramienta, las anotaciones, la salida tipada y el permiso por nombre en el
cliente (se aprueba `usar_herramienta` y no `compras_estado`). Todas son de solo lectura, y por eso la superficie
completa sigue siendo la recomendada cuando el cliente sabe diferir.

[← Volver al README](../README.md)
