# Conectá mcp-uruguay

Cómo sumar los datos públicos de Uruguay a tu asistente de IA, sin instalar nada. Alcanza con pegar una dirección
en la configuración del asistente.

La dirección es:

```
https://mcp.cuantocuestauruguay.com/mcp
```

No pide cuenta ni clave. Es un servidor MCP remoto (Streamable HTTP): el asistente le hace las preguntas y recibe
cada número con su fuente y la fecha en que se bajó. No envíes cédulas ni RUT al conector remoto. Las herramientas
que leen datos del BCU (dólar, Unidad Indexada, pesos constantes y variación real) no están en la instancia
pública: se usan solo con la instalación local.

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

1. Entrá a [claude.ai](https://claude.ai) y abrí **Plugins** en la barra de la izquierda (la dirección directa
   es `claude.ai/plugins`).
2. Tocá **Añadir** y elegí **Añadir conector personalizado**.
3. Pegá la dirección `https://mcp.cuantocuestauruguay.com/mcp` en **URL del servidor** y tocá **Continuar**.
   El nombre lo pone el servidor: aparece como **MCP Uruguay**.

   ![El diálogo «Añadir conector personalizado» de claude.ai con la URL pegada](img/conectar/01-claude-agregar.png)

4. Si Claude pregunta cómo iniciar sesión, elegí **Sin inicio de sesión**: el servidor no pide cuenta.
5. Se abre la página del conector, marcada como **Añadido**. En **Permisos** están las herramientas, todas de
   solo lectura.

   ![La página del conector MCP Uruguay en claude.ai, pestaña Permisos](img/conectar/02-claude-conector-agregado.png)

6. Tocá **Probar en chat**, o abrí una conversación nueva, tocá el botón **+** abajo a la izquierda y verificá
   que el conector esté encendido.

**Fricciones conocidas:**

- En el plan gratuito, si ya tenés otro conector personalizado, no podés sumar este sin quitar aquel.
- Claude puede pedirte permiso antes de usar una herramienta. En **Permisos** se elige por herramienta:
  **Permitir siempre** o pedir aprobación. Son consultas de lectura.
- El conector se enciende o apaga por conversación. Si Claude contesta sin usar los datos, revisá el menú **+**.

**Preguntas de prueba:**

1. ¿Cuál fue la temperatura máxima de ayer en Salto según INUMET? Decime la fuente y la estación.
2. ¿Qué feriados tiene Uruguay en 2027 y cuáles se trasladan?
3. Pedile qué puede consultar para tu perfil (escribano, contador, periodista o investigador).

## Claude Desktop

**Plan:** el mismo que en la web. Los conectores por dirección se guardan en tu cuenta de Claude, no en la
computadora.

**Pasos:**

1. Si ya lo agregaste en la web con la misma cuenta, no hay nada más que hacer: aparece en Desktop.
2. Si no, agregalo desde **Plugins > Tus plugins**, pestaña **Conectores**, con el botón **Añadir**. Los pasos
   son los de [Claude en la web](#claude-en-la-web).
3. En una conversación nueva, tocá **+** y verificá que esté encendido.

En esa misma lista puede aparecer **Uruguay: datos públicos** como *Extensión de escritorio*. Es la
[instalación local](../README.md#instalación), otra cosa: corre en tu computadora y tiene más herramientas. Su
versión se ve al abrirla; si es vieja, actualizala o quitala para no tener dos conectores con los mismos datos.

**Fricciones conocidas:**

- La conexión la hace Anthropic desde su nube, no tu computadora. Un firewall de la oficina no la bloquea, pero
  tampoco sirve para un servidor que solo existe en tu red.
- No hace falta editar archivos de configuración ni instalar Python. Eso es para la
  [instalación local](../README.md#instalación), que tiene más herramientas.

**Preguntas de prueba:**

1. ¿Cuántos días hábiles hay entre el 1 y el 31 de marzo de 2027? Decime cuál de las definiciones de hábil usaste.
2. ¿Cómo estuvo el nivel del río Uruguay en Salto en las últimas dos semanas?
3. ¿Cuánto queda un alquiler de 25.000 pesos ajustado por IPC de 2025-11 a 2026-11?

## ChatGPT

**Plan:** funciona en el plan **Plus** (lo probamos el 2026-12-18). La ayuda de OpenAI nombra también
Business, Enterprise y Edu. No está en el plan gratuito ni en el celular. En Business solo lo crea un
administrador u owner.

**Pasos:**

1. Entrá a [chatgpt.com/plugins](https://chatgpt.com/plugins) desde la web. En la barra de la izquierda se
   llama **Complementos**.
2. Tocá **Añadir** y elegí **Añadir servidor MCP personalizado**.
3. Completá:
   - **Nombre:** `MCP Uruguay` (o el que quieras). La descripción y el ícono son opcionales.
   - **Conexión:** dejá **URL del servidor** y pegá `https://mcp.cuantocuestauruguay.com/mcp`.
   - **Autenticación:** viene en **OAuth**; cambiala a **Sin autenticación**.
4. Leé el aviso de riesgo y marcá **Lo entiendo y quiero continuar**. Tocá **Crear como complemento**.

   ![El formulario de ChatGPT completo, con la URL, Sin autenticación y el aviso de riesgo marcado](img/conectar/03-chatgpt-formulario.png)

5. Tocá **Conectar MCP Uruguay**.

   ![El diálogo de ChatGPT con el botón Conectar MCP Uruguay](img/conectar/04-chatgpt-conectar.png)

6. En una conversación, escribí `@` y elegí el complemento.

**Fricciones conocidas:**

- Plan pago: Plus o uno de empresa.
- ChatGPT trata como escritura toda herramienta que no esté marcada como de solo lectura y pide confirmación.
  Las de este servidor solo leen datos públicos.
- Conviene nombrar el plugin en la pregunta (con `@`). Si no, ChatGPT puede contestar de memoria.
- Cuando el servidor agrega herramientas, hay que abrir el plugin y actualizarlo para que aparezcan.

**Preguntas de prueba:**

1. @Uruguay ¿qué avisos meteorológicos vigentes tiene INUMET?
2. @Uruguay ¿cuánto queda un alquiler de 25000 pesos ajustado por IPC de 2025-11 a 2026-11?
3. @Uruguay ¿cuánto llovió en Salto en 2025?

## Mistral (Le Chat)

**Plan:** funciona en el plan gratuito (lo probamos el 2026-12-18). Agregar un conector es una función de
administrador; en los planes Free, Pro y Student, la persona dueña de la cuenta es administradora. En planes de
equipo, pedíselo a quien administre.

**Pasos:**

1. Entrá a [chat.mistral.ai](https://chat.mistral.ai) y abrí **Contexto > Conectores** en la barra de la
   izquierda (la dirección directa es `chat.mistral.ai/connections`).
2. Tocá **Nuevo conector** y elegí el conector personalizado.

   ![La página Conectores de Le Chat con el botón Nuevo conector](img/conectar/05-mistral-conectores.png)

3. En **Añadir conector personalizado**, completá:
   - **Servidor:** `https://mcp.cuantocuestauruguay.com/mcp`.
   - **Título:** `Uruguay` (o el que quieras).
   - **Descripción:** opcional.
   - **Método de autenticación:** **Sin autenticación**.

   ![El formulario Añadir conector personalizado de Le Chat completo](img/conectar/06-mistral-formulario.png)

4. Tocá **Añadir conector**. Se abre la página del conector, con la conexión **default** («No se requiere
   autenticación») y la lista de herramientas de solo lectura.

   ![La página del conector en Le Chat, con la conexión y las herramientas](img/conectar/07-mistral-conector.png)

5. Tocá **Probar ahora** para abrir una conversación con el conector.

**Fricciones conocidas:**

- Mistral avisa que los conectores personalizados todavía no soportan todo MCP: no leen recursos ni plantillas
  de prompts. Las herramientas sí funcionan.
- En la página del conector, cada herramienta se puede dejar en **Permitir** para que no pida aprobación cada
  vez. Son de solo lectura.
- Le Chat avisa que desde el 6 de enero de 2027 los conectores quedan vinculados al espacio de trabajo en que
  se crearon. Si usás varios espacios, agregalo en el que vayas a usar.

**Preguntas de prueba:**

1. ¿Qué publicó OSE sobre la calidad del agua potable en Paysandú? (La primera consulta de agua tarda: baja un archivo grande.)
2. ¿Cuál fue el precio del novillo gordo de INAC en los últimos 12 meses?
3. ¿A qué semana ISO corresponde el 15 de enero de 2027?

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

Los pasos de Claude en la web, ChatGPT (plan Plus) y Le Chat (plan gratuito) se siguieron en pantalla el
2026-12-18; las capturas son de ese día. Las páginas de ayuda de abajo cubren lo demás.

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

Lo que no pudimos verificar: si ChatGPT Pro tiene la opción (Plus sí); cómo se enciende o apaga el conector
dentro de una conversación ya abierta en Le Chat.

[← Volver al README](../README.md)
