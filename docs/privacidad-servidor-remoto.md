# Privacidad del servidor público

Vale para el servidor `mcp-uruguay` publicado en `https://mcp.cuantocuestauruguay.com/mcp`. Lo opera Manu Martinez,
autor del proyecto, como un servicio gratuito, sin cuentas y sin claves. Última revisión: 2026-12-13.

Si instalás el servidor en tu computadora (`uvx mcp-uruguay` o el plugin de Claude Code), esta página no aplica: vale
[PRIVACIDAD.md](../plugin/PRIVACIDAD.md).

## Qué recibe el servidor

Cada pedido trae la herramienta que se llama y sus argumentos, como `estacion: "Salto"` o el texto de una búsqueda en
el catálogo. No recibe la conversación con Claude ni archivos tuyos.

## Qué guarda

- **Registro del servidor:** de cada pedido, solo el código de respuesta y cuánto tardó. No guarda la IP, la
  herramienta ni los argumentos.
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
- **Nadie más:** no hay publicidad, analítica ni venta de datos.

## Contacto

[Issues del repositorio](https://github.com/manusabbath-arch/mcp-uruguay/issues). Son públicos: no incluyas datos
personales.
