# Privacidad del servidor público

Vale para el servidor `mcp-uruguay` publicado en `https://mcp.cuantocuestauruguay.com` (MCP y API JSON). Lo opera Manu Martinez,
autor del proyecto, como un servicio gratuito, sin cuentas y sin claves. Última revisión: 2026-12-25.

Si instalás el servidor en tu computadora (`uvx mcp-uruguay` o el plugin de Claude Code), esta página no aplica: vale
[PRIVACIDAD.md](../plugin/PRIVACIDAD.md).

## Qué recibe el servidor

**No envíes cédulas, RUT, direcciones particulares, credenciales ni documentos adjuntos.**
Para comprobar un dígito verificador, usá una herramienta en tu dispositivo sin pasar el número a un chat.
Un cálculo puede no consultar a ningún organismo y aun así recibir tus datos si se ejecuta en un servidor remoto.

| Canal | Qué viaja | Qué conviene evitar |
| --- | --- | --- |
| MCP (`POST /mcp`) | El nombre de la herramienta y sus argumentos viajan en el cuerpo del pedido. | El asistente puede incluir partes de la conversación en los argumentos. Revisalos antes de confirmar. |
| API JSON (`GET /v1/<función>`) | La función y los parámetros forman parte de la URL. | La URL puede quedar en el historial, en registros del cliente o del proxy y en enlaces compartidos, incluso si el pedido falla. |

El protocolo no requiere enviar toda la conversación. La política de tu navegador, asistente o proveedor de IA
es independiente de esta. HTTPS protege el trayecto, no borra lo que registran los extremos.

## Qué guarda

- **Registro HTTP de la aplicación:** el mensaje de duración incluye el código de respuesta y el tiempo,
  no la URL, la IP ni el cuerpo. Esto no describe los registros de errores, del cliente ni de nginx.
- **Conteo de uso:** desde el despliegue de la versión 0.32.0, el 2026-12-22, un archivo por día con cuántas veces se llamó cada herramienta, cómo
  terminó cada llamada (respondió, rechazó el pedido, la fuente no respondió o falló el servidor) y cuántos pedidos
  llegaron de cada familia de programa cliente: Claude, ChatGPT, Mistral, otro o sin dato. Del encabezado
  `User-Agent` solo queda esa familia, no el texto. No guarda la IP, los argumentos, las respuestas ni ningún
  identificador de persona o de dispositivo: con esos números no se puede saber quién preguntó qué ni si alguien
  volvió. Sirve para ver qué herramientas se usan y qué fuentes fallan. Los archivos quedan en el servidor, fuera
  de la carpeta de copias que muestra `diagnostico`, y no se publican crudos. El código está en
  [`telemetria.py`](../src/mcp_uruguay/telemetria.py).
  El contador no fija un vencimiento automático para estos archivos agregados.
- **Registro de nginx:** el proxy recibe la IP y puede registrar fecha, hora, método, ruta, parámetros de la URL,
  estado y programa cliente. La referencia de operación es una rotación diaria con 14 días de retención;
  el formato y el plazo efectivos dependen de la configuración del servidor y no están verificados en esta revisión.
- **Límite de pedidos:** para frenar abusos, cuenta los pedidos de cada IP en la memoria del proceso. Esas cuentas no
  se escriben en disco, se borran al reiniciar y se descartan cuando una IP deja de pedir.
- **Datos públicos:** las copias que baja de los organismos quedan en el disco del servidor, igual que en una
  instalación local.

## Qué sale hacia otros

- **Cloudflare:** solo resuelve el nombre del dominio (DNS). El tráfico no pasa por Cloudflare: va directo al
  servidor, que termina la conexión cifrada con su propio certificado.
- **Los organismos que publican los datos:** el servidor les pide los archivos. Una búsqueda en el catálogo envía el
  texto buscado a `catalogodatos.gub.uy`. Según la fuente, el pedido puede incluir filtros como una fecha
  o un identificador de recurso. El organismo recibe la conexión del servidor, no una conexión directa de tu dispositivo.
- **Nadie más:** no hay publicidad, analítica de terceros ni venta de datos. El conteo de uso no sale del servidor.

## Contacto

Para avisar de una posible exposición, seguí la [política de seguridad del servicio](seguridad-remota.md).
Usá los [issues públicos](https://github.com/manusabbath-arch/mcp-uruguay/issues) solo para consultas generales
sin datos personales, capturas, enlaces de consultas ni detalles de incidentes.
