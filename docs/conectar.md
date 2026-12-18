# Conectá mcp-uruguay

Cómo sumar los datos públicos de Uruguay a tu asistente de IA, sin instalar nada. Alcanza con pegar una dirección
en la configuración del asistente.

La dirección es:

```
https://mcp.cuantocuestauruguay.com/mcp
```

No pide cuenta ni clave. Es un servidor MCP remoto (Streamable HTTP): el asistente le hace las preguntas y recibe
cada número con su fuente y la fecha en que se bajó.

La instancia publicada puede estar en una versión anterior a la de este repositorio. Si una herramienta que
nombra esta guía no aparece, la instancia todavía no la tiene: ver [el servidor remoto](remoto.md).

Elegí tu asistente:

- [Claude en la web](#claude-en-la-web)
- [Claude Desktop](#claude-desktop)
- [ChatGPT](#chatgpt)
- [Mistral (Le Chat)](#mistral-le-chat)

Los menús cambian seguido. Si un botón no tiene el nombre que dice esta guía, buscá el más parecido y avisanos.

## Claude en la web

**Plan:** funciona en todos los planes personales, incluido el gratuito. En el gratuito se puede agregar un solo
conector personalizado. En los planes Team y Enterprise lo agrega una persona con rol de Owner para toda la
organización; si no tenés ese rol, pedíselo.

**Pasos (planes Free, Pro, Max y Ultra):**

1. Entrá a [claude.ai](https://claude.ai) y abrí **Personalizar > Conectores** (la dirección directa es
   `claude.ai/customize/connectors`).
   <!-- captura: la página de Conectores de claude.ai, con el botón Agregar visible -->
2. Tocá **Agregar** y después **Agregar conector personalizado** (en inglés, *Add custom connector*).
3. Pegá la dirección `https://mcp.cuantocuestauruguay.com/mcp`. Si te pide un nombre, poné `Uruguay`. Tocá
   **Continuar**.
   <!-- captura: el diálogo de conector personalizado con la URL pegada -->
4. En el método de ingreso, dejá lo que Claude marque como **Detectado**. Si tenés que elegir, es
   **Sin inicio de sesión** (*No sign-in*): el servidor no pide cuenta.
5. Tocá **Agregar**.
   <!-- captura: el conector Uruguay ya agregado en la lista -->
6. Abrí una conversación nueva, tocá el botón **+** abajo a la izquierda, entrá a **Conectores** y verificá que
   el conector esté encendido.
   <!-- captura: el menú + de una conversación con el conector Uruguay encendido -->

**Fricciones conocidas:**

- En el plan gratuito, si ya tenés otro conector personalizado, no podés sumar este sin quitar aquel.
- La primera vez que Claude usa una herramienta puede pedirte permiso. Es una consulta de lectura: podés
  aprobarla. **Permitir siempre** conviene solo si confiás en el servidor.
- El conector se enciende o apaga por conversación. Si Claude contesta sin usar los datos, revisá el menú **+**.

**Preguntas de prueba:**

1. ¿Cuál fue la cotización del dólar del BCU el 1 de diciembre de 2026? Decime la fuente y qué día de la serie usaste.
2. ¿Qué feriados tiene Uruguay en 2027 y cuáles se trasladan?
3. Pedile qué puede consultar para tu perfil (escribano, contador, periodista o investigador).

## Claude Desktop

**Plan:** el mismo que en la web. Los conectores por dirección se guardan en tu cuenta de Claude, no en la
computadora.

**Pasos:**

1. Si ya lo agregaste en la web con la misma cuenta, no hay nada más que hacer: aparece en Desktop.
2. Si no, agregalo siguiendo los pasos de [Claude en la web](#claude-en-la-web), desde el navegador o desde la
   sección de conectores de la configuración de Desktop.
   <!-- captura: la sección de conectores dentro de Claude Desktop, con el conector Uruguay -->
3. En una conversación nueva, tocá **+**, entrá a **Conectores** y verificá que esté encendido.

No verificamos en una fuente oficial el nombre exacto del menú de conectores dentro de Desktop: la ayuda de
Anthropic describe el alta desde la página de conectores de la cuenta.

**Fricciones conocidas:**

- La conexión la hace Anthropic desde su nube, no tu computadora. Un firewall de la oficina no la bloquea, pero
  tampoco sirve para un servidor que solo existe en tu red.
- No hace falta editar archivos de configuración ni instalar Python. Eso es para la
  [instalación local](../README.md#instalación), que tiene más herramientas.

**Preguntas de prueba:**

1. ¿Cuántos días hábiles hay entre el 1 y el 31 de marzo de 2027? Decime cuál de las definiciones de hábil usaste.
2. ¿Cómo estuvo el nivel del río Uruguay en Salto en las últimas dos semanas?
3. ¿Cuánto valía la Unidad Indexada el 15 de noviembre de 2026, según el BCU?

## ChatGPT

**Plan:** las fuentes de OpenAI no coinciden y no lo pudimos confirmar.

- La ayuda de OpenAI dice que conectar un servidor MCP propio está disponible para los planes **Business,
  Enterprise y Edu**, en la web.
- La guía para desarrolladores de OpenAI describe los mismos pasos sin decir qué planes los tienen. Versiones
  anteriores de esa guía nombraban también Plus y Pro.
- Ninguna de las dos lo ofrece en el plan gratuito ni en el celular.

Si tu plan es Plus o Pro, probá los pasos: si no aparece la opción de agregar un servidor MCP, tu plan no la
tiene.

**Modo desarrollador:** antes había que activar el **modo desarrollador** en la configuración. La ayuda actual
de OpenAI dice que con la sección **Plugins** ya no hace falta activarlo primero. Si tu cuenta todavía muestra la
pantalla vieja, la ayuda indica **Configuración > Apps > Crear** (en Business, solo administradores y owners).

**Pasos (pantalla de Plugins):**

1. Entrá a [chatgpt.com/plugins](https://chatgpt.com/plugins) desde la web.
   <!-- captura: la página de Plugins de ChatGPT con el botón + -->
2. Tocá **+** y elegí **Agregar servidor MCP personalizado** (en inglés, *Add custom MCP server*).
3. Poné un nombre, por ejemplo `Uruguay`. La descripción es opcional.
4. En **Conexión**, pegá la dirección `https://mcp.cuantocuestauruguay.com/mcp` como URL del servidor.
   <!-- captura: el formulario con la URL pegada y la autenticación elegida -->
5. En autenticación, elegí **Sin autenticación** (*No authentication*).
6. Leé el aviso de riesgo y confirmá que querés continuar.
7. Creá el plugin y revisá la lista de herramientas que encontró.
   <!-- captura: la lista de herramientas del plugin Uruguay -->
8. En una conversación, escribí `@` y elegí el plugin.

**Fricciones conocidas:**

- Plan pago, y en Business solo un administrador u owner puede crearlo.
- ChatGPT trata como escritura toda herramienta que no esté marcada como de solo lectura y pide confirmación.
  Las de este servidor solo leen datos públicos.
- Conviene nombrar el plugin en la pregunta (con `@`). Si no, ChatGPT puede contestar de memoria.
- Cuando el servidor agrega herramientas, hay que abrir el plugin y actualizarlo para que aparezcan.

**Preguntas de prueba:**

1. @Uruguay ¿cuál fue el promedio mensual del dólar del BCU entre enero y junio de 2026?
2. @Uruguay ¿cuánto queda un alquiler de 25000 pesos ajustado por IPC de 2025-11 a 2026-11?
3. @Uruguay ¿qué avisos meteorológicos vigentes tiene INUMET?

## Mistral (Le Chat)

**Plan:** Mistral anunció que los conectores están disponibles para todos los usuarios de Le Chat, incluido el
plan gratuito. Agregar un conector es una función de administrador; en los planes Free, Pro y Student, la persona
dueña de la cuenta es administradora. En planes de equipo, pedíselo a quien administre.

**Pasos:**

1. Entrá a [chat.mistral.ai](https://chat.mistral.ai) y abrí la página de **Conectores**.
   <!-- captura: la página de Conectores de Le Chat con el botón Agregar conector -->
2. Tocá **+ Agregar conector** (*+ Add Connector*) y pasá a la pestaña **Conector MCP personalizado**
   (*Custom MCP Connector*).
3. Completá:
   - **Nombre del conector:** `uruguay` (sin espacios ni caracteres especiales).
   - **URL del servidor:** `https://mcp.cuantocuestauruguay.com/mcp`.
   - **Descripción:** opcional, por ejemplo «Datos públicos de Uruguay».
   <!-- captura: el formulario de conector MCP personalizado completo -->
4. Tocá **Conectar**. Le Chat detecta solo que el servidor no pide autenticación.
5. En una conversación, activá el conector desde la sección de conectores del chat.
   <!-- captura: el conector uruguay activado en una conversación -->

**Fricciones conocidas:**

- Mistral avisa que los conectores personalizados todavía no soportan todo MCP: no leen recursos ni plantillas
  de prompts. Las herramientas sí funcionan.
- Le Chat pide aprobar cada función la primera vez. En **Conectores > Mis conectores**, pestaña **Funciones**,
  se puede marcar **Permitir siempre** para las de este servidor, que solo leen.

**Preguntas de prueba:**

1. ¿Qué publicó OSE sobre la calidad del agua potable en Paysandú? (La primera consulta de agua tarda: baja un archivo grande.)
2. ¿Cuál fue el precio del novillo gordo de INAC en los últimos 12 meses?
3. Validá el dígito verificador de esta cédula: (una cédula tuya o de prueba).

## Si algo falla

- **El asistente contesta sin usar el servidor.** Revisá que el conector esté encendido en esa conversación y
  pedí explícitamente «usá el conector Uruguay».
- **Error al agregar la dirección.** Copiala de nuevo, completa y sin espacios:
  `https://mcp.cuantocuestauruguay.com/mcp`. Tiene que terminar en `/mcp`.
- **Pide usuario o clave.** No hace falta: elegí la opción sin inicio de sesión o sin autenticación.
- **Falta una herramienta.** La instancia publicada puede estar en una versión anterior. Pedile al asistente
  la lista de herramientas del conector.
- **La respuesta trae un error o un aviso de copia vencida.** Es a propósito: el servidor rechaza antes que
  inventar un número. El error dice el motivo; repetilo en vez de buscar la cifra en otro lado.
- **Ninguna de estas.** Abrí un issue en
  [GitHub](https://github.com/manusabbath-arch/mcp-uruguay/issues) con el asistente, el paso y el mensaje.

Qué registra el servidor público: [privacidad del servidor remoto](privacidad-servidor-remoto.md). Para tareas
de una profesión: [escribanía](perfil-escribano.md) y [estudio contable](perfil-contador.md).

## Fuentes de estos pasos (consultadas el 2026-12-18)

- Anthropic, «Add a connector that isn't in the directory»:
  <https://claude.com/docs/connectors/custom/add-unlisted>. Planes, límite de uno en Free, pasos, opción
  **No sign-in**, menú **+** de la conversación, conexión desde la nube de Anthropic.
- Anthropic, «Get started with custom connectors using remote MCP»:
  <https://support.claude.com/en/articles/11175166-get-started-with-custom-connectors-using-remote-mcp>.
  Disponible en Claude, Cowork y Claude Desktop; configuración a través de la cuenta.
- OpenAI, ayuda de ChatGPT sobre servidores MCP propios: <https://help.openai.com/en/articles/12584461>.
  Planes Business, Enterprise y Edu en la web; ya no hace falta activar el modo desarrollador; ruta vieja por
  **Apps > Crear**.
- OpenAI, «ChatGPT Developer mode»: <https://developers.openai.com/api/docs/guides/developer-mode>. Pasos en
  `chatgpt.com/plugins`, opción **No authentication**, uso con `@`, confirmación de escrituras.
- Mistral, «MCP Connectors»: <https://docs.mistral.ai/le-chat/knowledge-integrations/connectors/mcp-connectors>.
  Pasos, campos, función de administrador, autenticación detectada, limitaciones, **Permitir siempre**.
- Mistral, anuncio del 2 de septiembre de 2025: <https://mistral.ai/news/le-chat-mcp-connectors-memories>.
  Conectores disponibles para todos los usuarios de Le Chat, incluido el plan gratuito.

Lo que no pudimos verificar: el nombre del menú de conectores dentro de Claude Desktop; si los planes Plus y
Pro de ChatGPT pueden agregar un servidor MCP propio hoy; dónde se activa el conector por conversación en
Le Chat (la documentación de Mistral no lo describe).

[← Volver al README](../README.md)
