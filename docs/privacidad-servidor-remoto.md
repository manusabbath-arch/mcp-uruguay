# Privacidad del servidor público

Vale para el servidor `mcp-uruguay` publicado en `https://mcp.cuantocuestauruguay.com/mcp`. Lo opera Manu Martinez,
autor del proyecto, como un servicio gratuito, sin cuentas y sin claves. Última revisión: 2026-12-12.

Si instalás el servidor en tu computadora (`uvx mcp-uruguay` o el plugin de Claude Code), esta página no aplica: vale
[PRIVACIDAD.md](../plugin/PRIVACIDAD.md).

## Qué recibe el servidor

Cada pedido trae la herramienta que se llama y sus argumentos, como `estacion: "Salto"` o el texto de una búsqueda en
el catálogo. No recibe la conversación con Claude ni archivos tuyos.

## Qué guarda

- **Registro:** de cada pedido, solo el código de respuesta y cuánto tardó. No guarda la IP, la herramienta ni los
  argumentos. El registro rota solo y comparte un tope de 200 MB con el resto del servidor.
- **Límite de pedidos:** para frenar abusos, cuenta los pedidos de cada IP en la memoria del proceso. Esas cuentas no
  se escriben en disco, se borran al reiniciar y se descartan cuando una IP deja de pedir.
- **Datos públicos:** las copias que baja de los organismos quedan en el disco del servidor, igual que en una
  instalación local.

## Qué sale hacia otros

- **Cloudflare:** el tráfico pasa por Cloudflare, que termina la conexión cifrada y ve la IP y el contenido de cada
  pedido. Se rige por la [política de Cloudflare](https://www.cloudflare.com/privacypolicy/).
- **Los organismos que publican los datos:** el servidor les pide los archivos. Una búsqueda en el catálogo envía el
  texto buscado a `catalogodatos.gub.uy`. Las demás herramientas del servidor público no envían nada que hayas
  escrito. Los organismos ven la IP del servidor, no la tuya.
- **Nadie más:** no hay publicidad, analítica ni venta de datos.

## Contacto

[Issues del repositorio](https://github.com/manusabbath-arch/mcp-uruguay/issues). Son públicos: no incluyas datos
personales.
