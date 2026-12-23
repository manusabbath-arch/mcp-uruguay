# Privacidad del servidor público

Vale para el servidor `mcp-uruguay` publicado en `https://mcp.cuantocuestauruguay.com/mcp`. Lo opera Manu Martinez,
autor del proyecto, como un servicio gratuito, sin cuentas y sin claves. Última revisión: 2026-12-22.

Si instalás el servidor en tu computadora (`uvx mcp-uruguay` o el plugin de Claude Code), esta página no aplica: vale
[PRIVACIDAD.md](../plugin/PRIVACIDAD.md).

## Qué recibe el servidor

Cada pedido trae la herramienta que se llama y sus argumentos, como `estacion: "Salto"` o el texto de una búsqueda en
el catálogo. No recibe la conversación con Claude ni archivos tuyos.

## Qué guarda

- **Registro del servidor:** de cada pedido, solo el código de respuesta y cuánto tardó. No guarda la IP, la
  herramienta ni los argumentos.
- **Conteo de uso:** desde el despliegue de la versión 0.32.0, el 2026-12-22, un archivo por día con cuántas veces se llamó cada herramienta, cómo
  terminó cada llamada (respondió, rechazó el pedido, la fuente no respondió o falló el servidor) y cuántos pedidos
  llegaron de cada familia de programa cliente: Claude, ChatGPT, Mistral, otro o sin dato. Del encabezado
  `User-Agent` solo queda esa familia, no el texto. No guarda la IP, los argumentos, las respuestas ni ningún
  identificador de persona o de dispositivo: con esos números no se puede saber quién preguntó qué ni si alguien
  volvió. Sirve para ver qué herramientas se usan y qué fuentes fallan. Los archivos quedan en el servidor, fuera
  de la carpeta de copias que muestra `diagnostico`, y no se publican crudos. El código está en
  [`telemetria.py`](../src/mcp_uruguay/telemetria.py).
- **Registro de nginx:** nginx recibe la conexión cifrada delante del servidor y guarda su registro de acceso
  habitual: la IP, la fecha y hora, la ruta (`/mcp`), el código de respuesta y el nombre que anuncia el programa
  cliente. No guarda los argumentos, que viajan en el cuerpo del pedido. En Ubuntu ese registro se rota cada día
  y se borra a los 14 días.
- **Límite de pedidos:** para frenar abusos, cuenta los pedidos de cada IP en la memoria del proceso. Esas cuentas no
  se escriben en disco, se borran al reiniciar y se descartan cuando una IP deja de pedir.
- **Datos públicos:** las copias que baja de los organismos quedan en el disco del servidor, igual que en una
  instalación local.

## Qué sale hacia otros

- **Cloudflare:** solo resuelve el nombre del dominio (DNS). El tráfico no pasa por Cloudflare: va directo al
  servidor, que termina la conexión cifrada con su propio certificado.
- **Los organismos que publican los datos:** el servidor les pide los archivos. Una búsqueda en el catálogo envía el
  texto buscado a `catalogodatos.gub.uy`. Las demás herramientas del servidor público no envían nada que hayas
  escrito. Los organismos ven la IP del servidor, no la tuya.
- **Nadie más:** no hay publicidad, analítica de terceros ni venta de datos. El conteo de uso no sale del servidor.

## Contacto

[Issues del repositorio](https://github.com/manusabbath-arch/mcp-uruguay/issues). Son públicos: no incluyas datos
personales.
