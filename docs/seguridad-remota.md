# Seguridad del servicio remoto: MCP y API JSON

## Si creés que una consulta expuso información

Dejá de enviar datos y no intentes reproducir el caso con información de terceros. Una URL de la API
puede incluir parámetros privados. No publiques el enlace, registros, capturas ni la conversación.
Si enviaste una credencial, revocala con el proveedor que la emitió.

En [Seguridad del repositorio](https://github.com/manusabbath-arch/mcp-uruguay/security), usá **Report a vulnerability**
solo si GitHub ofrece el botón de aviso privado. Si no aparece y no disponés de otro contacto privado confirmado,
pedí al responsable que habilite un canal privado. En un issue público escribí únicamente «Solicito un canal
privado de contacto», sin describir el incidente ni identificar a personas afectadas.

Por el canal privado, indicá versión si la conocés, canal (MCP o JSON), fecha aproximada con zona horaria,
resultado esperado y observado. Usá un ejemplo sintético. No envíes secretos ni datos personales por ese canal tampoco.

## Para quien opera el servicio

Estas son pautas de operación, no una certificación del despliegue.

1. Identificá versión, configuración y canal. Si hay exposición, limitá la función afectada y revisá también
   cachés, respuestas de error y enlaces compartidos. Restringí el acceso a la evidencia al personal necesario.
2. En un entorno autorizado y aislado, usá marcas sintéticas distintas en el cuerpo de `POST /mcp` y en la URL
   de `GET /v1/`. Revisá por separado cliente, proxy, aplicación, telemetría y registros de errores, tanto para
   respuestas correctas como para rechazos. No copies registros reales a un issue ni a un asistente.
3. Minimizá los campos registrados. Comprobá el formato efectivo de nginx, la rotación, el borrado y la retención
   de copias y archivos agregados. Documentá fecha, alcance y resultado sin conservar identificadores.
4. Evaluá las obligaciones de notificación aplicables con asesoramiento competente. Antes de reactivar la función,
   repetí el caso sintético y agregá una prueba de regresión. Comunicá el alcance y la corrección sin exponer a nadie.

[Qué recibe el servicio y qué se registra](privacidad-servidor-remoto.md) · [Operación del servidor](remoto.md)
