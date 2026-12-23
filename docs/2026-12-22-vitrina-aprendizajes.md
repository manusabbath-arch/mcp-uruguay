# Vitrina: qué hacen otros MCP de datos abiertos y qué se aplicó

Fecha: 2026-12-22. Revisión de la página publicada en `https://mcp.cuantocuestauruguay.com/`
(`docs/vitrina.html`) contra proyectos similares y mediciones propias contra la instancia pública.

## Similares revisados

| Proyecto | Qué hace bien | Fuente |
| --- | --- | --- |
| data.gouv.fr MCP (gobierno francés) | Instancia pública sin cuenta como camino principal; instrucciones paso a paso por cliente; advierte requisitos (ChatGPT pago, modo desarrollador) | <https://github.com/datagouv/datagouv-mcp> |
| CKAN MCP Server (onData) | Endpoint alojado primero; guía por cliente; qué preguntar y para quién sirve; límites de cupo | <https://ondata.github.io/ckan-mcp-server/> |
| Data Commons MCP (Google) | Servicio alojado sin Python local; flujo en dos pasos (buscar indicador y después pedir observaciones) | <https://developers.googleblog.com/access-public-data-insights-faster-data-commons-mcp-is-now-hosted-on-google-cloud/> |
| OKFN AI Learning Labs + AGESIC (Uruguay) y CGU (Brasil) | La confianza depende de que el sistema entienda el dato: definiciones, campos, unidades, períodos y supuestos. La trazabilidad no impide explicaciones no soportadas (el caso de los «factores climáticos» inventados en el piloto uruguayo). Las preguntas frecuentes reales sirven de casos de prueba | <https://blog.okfn.org/2026/06/10/mcp-for-open-data-portals-trust-depends-on-understanding-the-data/> |
| OKFN, «An Honest Reflection on the Integration of LLMs into Open Data Portals» | El modelo no es una fuente de verdad; separar recuperación (datos) de presentación (modelo) | <https://blog.okfn.org/2026/04/07/an-honest-reflection-on-the-integration-of-llms-into-open-data-portals/> |

## Aprendizajes aplicados

1. **Decir el número real.** La vitrina decía 56 herramientas y el servidor publica 68: faltaban
   `adjudicacion`, `adjudicaciones_recientes`, `proyectos_fdi`, `balance_hidrico`, `remision_leche`,
   `buscar_recursos`, `catalogo`, `compras_proveedor`, `estado_fuentes`, `que_puedo_consultar`,
   `serie` y `vista_previa`. Se actualizaron el catálogo, los textos y las metas.
   `tests/test_vitrina.py` compara el catálogo de la página con `tools/list` y las marcas de la
   URL pública con `_HERRAMIENTAS_PILOTO`, para que no vuelva a envejecer en silencio.
2. **Decir dónde está cada herramienta.** Veintisiete de las 68 están en la instancia pública.
   Cada línea pública lleva la marca `URL` y hay un filtro «Solo las de la URL pública (27)».
   Antes, alguien leía el catálogo y al usar la URL recibía «herramienta no disponible».
3. **Instalar es una receta, no una URL.** La pestaña de la instancia pública tiene los pasos de
   menú verificados en pantalla el 18/12/2026 (los mismos de `docs/conectar.md`): Claude en
   `claude.ai/plugins`, ChatGPT en `chatgpt.com/plugins`, Mistral en Le Chat («Sin autenticación»)
   y OpenCode por comando, además de la configuración JSON remota y la de `uvx`/`mcpb`.
4. **La página decía «rechaza» sin mostrar un rechazo.** Se agregó una respuesta real del
   22/12/2026 (`base="2030-01"` → «el BCU no publica el futuro») y la pestaña de la URL ahora
   incluye una advertencia real de domingo. Es la lección de OKFN/AGESIC: el límite se muestra,
   no se afirma.
5. **Ejemplos medidos, no recetas disfrazadas.** Las tarjetas pasan a seis y se probaron contra
   la instancia pública hoy: alquiler por IPC (diciembre 2025 a noviembre 2026), dólar del
   domingo 4 de octubre de 2026 con `hacia_atras`, y lluvia 2025 en la estación INIA Salto
   Grande. Se quitó la tarjeta de escribanía que no tenía número y el duplicado del recibo del
   hero; «Cuatro preguntas» pasó a «Preguntas reales, por oficio».
6. **Estado visible del servicio.** El recuadro de la URL consulta `/health` en el mismo origen
   y dice «Instancia pública activa: responde ahora» sólo cuando contesta; si falla, lo informa
   en vez de callar.
7. **Jerarquía del hero.** El recibo ahora arranca a la altura del H1 (antes quedaba un hueco
   arriba a la derecha), hay una sola acción rellena en dorado («Copiar URL») y «Cómo pegarla en
   Claude» es un botón delineado. «Copiar una pregunta de prueba» se renombró a «Ver preguntas
   de prueba», porque el enlace lleva a la sección y no copia nada.
8. **Móvil.** La barra deja de esconder los enlaces de sección: en pantallas angostas pasan a
   una fila propia desplazable. La URL se corta con `<wbr>` entre el subdominio y el dominio, y
   los controles suben a 44 px.
9. **Contraste y compartir.** Se agrega `--on-accent`: en oscuro, el texto blanco sobre el azul
   claro daba 2,26:1 y pasa a ~8:1. `og:image` apunta a la tarjeta social que el script de
   despliegue ahora también copia al VPS; se agregan `theme-color` y `color-scheme`.

## Lo que no se adoptó

- La matriz de instrucciones por cliente de data.gouv.fr (19 clientes): el sitio apunta a
  cuatro caminos y no a una tabla exhaustiva.
- El GIF de demostración de CKAN MCP: el que hay en `docs/demo.gif` es oscuro, con espacio
  vacío y pesa 500 KB; el hero ya demuestra con un recibo real.
- No se cambiaron las afirmaciones de revisión semanal ni la nota de independencia.

## Evidencia y límites

- `uv run --extra test --extra remoto pytest -q tests/test_vitrina.py tests/test_docs.py tests/test_version.py`
  → 9 tests pasan.
- Llamadas reales a `https://mcp.cuantocuestauruguay.com/mcp` el 22/12/2026: antes del despliegue,
  `tools/list` → 22; después de desplegar la 0.32.0, `tools/list` → 27 (con `que_puedo_consultar`,
  `variacion_real`, `valor_bps`, `vencimientos_dgi` y `tasas_dgi`), y `ajuste_alquiler`,
  `cotizacion`, `clima`, `pesos_constantes`, `nivel_rio` y `feriados` devuelven lo esperado junto
  con el rechazo citado. La página quedó alineada con las 68 herramientas y las 27 públicas de
  `main`, y la instancia pública ya sirve esas 27.
- Verificado en Chrome sin interfaz a 1440 px y 390 px, y en modo oscuro: sin desborde
  horizontal, sin errores de los scripts (`node --check`), filtros de oficio y búsqueda
  funcionando.
- Despliegue del 22/12/2026: el servidor 0.32.0 se instaló desde `f1a86b5` en
  `/opt/mcp-uruguay-0.32.0` (systemd, con rollback en
  `/root/10-version-y-aislamiento.conf.bak-0.29.0`) y la vitrina se publicó en dos pasos: primero
  la versión de 61 herramientas (sha256 `d84a2015…`), y después la de 68 herramientas y 27
  públicas (sha256 `88543c37…`, que coincide con `docs/vitrina.html`; respaldo en
  `/var/www/vitrina/index.html.bak.20261222T225638Z`). `/health` responde
  `{"estado":"ok","version":"0.32.0","schema_version":"1.0"}` y `tools/list` da 27. La imagen
  social dio 404 el primer día porque nginx solo enrutaba `/` e `/index.html`; se agregó
  `location = /social-1280x640.png` (respaldo de la configuración en
  `/etc/nginx/sites-available/mcp-uruguay.bak.20261222T220512Z`).
- Al portar la vitrina a `origin/main` (0.32.0), `README.md`, `README.en.md` y
  `docs/superficie.md` ya decían 68 herramientas y 179.000 caracteres; sólo el docstring de
  `src/mcp_uruguay/superficie.py` seguía en 39 y 96.000 y se actualizó en el mismo commit.
