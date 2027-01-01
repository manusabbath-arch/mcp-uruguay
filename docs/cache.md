# Caché y primera llamada

Dónde queda lo bajado, qué vence y qué no, y por qué la primera consulta de algunas fuentes puede tardar más de un minuto.

Lo que se baja queda en `~/.cache/mcp-uruguay`, o en la carpeta que indique la variable
`MCP_URUGUAY_CACHE`.

- **Lo cerrado no se vuelve a pedir:** un mes ya terminado del BCU no cambia.
- **Lo vivo vence:** el mes en curso a las 3 horas; el IPC, el IPCA, ANCAP y las estaciones al
  día; el clima a la semana.
- **Una descarga ilegible nunca reemplaza a una copia buena.**

En BCU, una respuesta sin publicaciones del mes en curso se guarda aparte como `*.sin-datos.xml`.
La copia canónica legible tiene prioridad aun si está vencida: se conserva su sello, se avisa
`copia_vencida` y se vuelve a consultar en el siguiente pedido si las respuestas siguen vacías.
Si la canónica es ilegible o se borra, un auxiliar aún vigente puede respaldar una respuesta
sin publicaciones. Para forzar un refresco completo del mes en curso, considerá los dos archivos
y detené los clientes que compartan esa caché antes de borrarlos. Los meses cerrados ignoran
el auxiliar. Para evitar que un vacío pise la canónica, todos los escritores deben usar la
versión que separa ambos estados.

### Una fuente también puede contestar que el dato no existe

Cuando la respuesta lo **prueba** —hoy, la página de ingreso con que IMPO contesta por una norma que no
publica—, esa copia se guarda aparte, como `<archivo>.sin-datos.<ext>`, igual que el vacío del mes en
curso del BCU: nunca encima de los datos. La consulta responde que la fuente no lo publica, con el
motivo y el sello de la copia, y dentro del `ttl` no se vuelve a bajar. Un corte, una bajada que falla,
una respuesta cortada o una búsqueda sin resultados **no** son ausencia: suben como error, y si ya había
una copia legible se sirve esa, con `copia_vencida`.

### La primera llamada es lenta

Con la caché vacía, la primera consulta de `clima` (la serie completa de INIA, unos 57 archivos), de
`compras_estado` (un ZIP de decenas de MB) o de las herramientas del Parlamento tarda **de uno a un minuto
y medio**; medido el 16/11/2026: `clima` 81 s, `compras_estado` 88 s. Muchos clientes MCP cortan cerca de los
60 s. Las siguientes llamadas salen del disco.

Dos cosas ayudan:

- **Precalentar la caché**, una vez, después de instalar:

  ```
  uvx mcp-uruguay --precalentar
  ```

  Muestra el resultado de cada tarea en cuanto termina, aunque redirijas la salida a un archivo.
  Una corrida con caché fría tardó unos 11 minutos en la [medición del 21/12/2026](https://github.com/manusabbath-arch/mcp-uruguay/issues/82);
  el tiempo depende de las fuentes y la red. Una fuente caída no frena a las demás. Termina con código
  0 si todo anduvo o solo fallaron fuentes ya declaradas caídas en `guias.CAIDAS`, y con 1 si falló alguna otra.
  La [matriz de cobertura](cobertura-precalentar.md) detalla qué copias prepara y cuáles se bajan
  solo al consultarlas. Ante Ctrl+C o SIGTERM recibido por Python, ambos modos retiran sus propios
  `.nuevo` y `.parcial` asociados, sin borrar copias publicadas ni temporales ajenos. Un cierre
  forzado que no permite ejecutar limpieza (por ejemplo, SIGKILL) deja de ejecutar código en ese
  instante: el siguiente precalentamiento rescata el espacio limpiando solo temporales del protocolo
  nuevo para esa raíz de caché. Los de versiones anteriores no se eliminan automáticamente.
  Ambos modos comparten un bloqueo de archivo por caché (`.precalentar.lock`, que queda en disco):
  si otro precalentado ya está activo, el comando avisa y sale con 1 sin tocar sus temporales.
  Las consultas MCP normales no toman ese bloqueo. La recuperación requiere un sistema de archivos
  que respete los bloqueos del SO y no recorre enlaces a directorios ni puntos de unión. No edites ni
  borres el candado: también guarda la identidad de la caché. Si un temporal no se puede retirar, se
  informa su ruta y se sigue con los demás.
- **Avisos de progreso.** Mientras una herramienta trabaja, el servidor manda cada 10 segundos un aviso de
  progreso. Sirve si el cliente lo muestra o reinicia su plazo con él; no todos lo hacen, y para esos
  `--precalentar` sigue siendo la salida.

[← Volver al README](../README.md)
