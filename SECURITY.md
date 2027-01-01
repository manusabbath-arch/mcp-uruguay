# Seguridad

## Qué versión recibe arreglos

Solo la última versión publicada en PyPI. `mcp-uruguay` no mantiene ramas viejas.

## Cómo avisar de una vulnerabilidad

En privado, por el aviso de seguridad de GitHub: pestaña **Security** del repositorio, botón
**Report a vulnerability**. No abras un issue público: queda a la vista antes de que haya arreglo.

Contá qué versión usás, qué hiciste y qué pasó. Si tenés un caso mínimo que lo reproduce, mejor.

## Qué cuenta como vulnerabilidad en este repositorio

Vale para el servidor MCP local (stdio), el modo remoto (`--remoto`), el paquete `.mcpb` de la
Release y el plugin de Claude Code (`plugin/`):

- Exponer rutas locales, secretos o credenciales.
- Ejecutar o escribir algo fuera de lo pedido a partir del contenido de una fuente externa (una
  ruta, un nombre de archivo, una URL).
- Una salida a la red distinta de las consultas documentadas a las fuentes públicas.
- Un secreto o un dato personal que haya quedado en el repositorio o en un paquete publicado.

Un dato mal formateado o mal leído no es una vulnerabilidad: es un error de la herramienta o del
lector y va por un issue común.

## Cómo se publica

- La publicación en PyPI y en el registro de MCP sale de `.github/workflows/publicar.yml`, al
  publicar una Release en GitHub.
- El trabajo `publicar` corre en el entorno `pypi`, que exige la aprobación de una persona en
  Actions, con permisos `contents: read` e `id-token: write`. Corre los tests en Python 3.10 y 3.13,
  construye el paquete, lo publica en PyPI con *trusted publishing* y publica en el registro de MCP
  con `github-oidc`: no hay tokens ni contraseñas guardadas en el repositorio.
- El trabajo `extension` corre aparte, después de `publicar`, con `contents: write` y el
  `GH_TOKEN` del workflow para adjuntar `mcp-uruguay.mcpb` a la Release. Antes verifica que la
  integridad de `@anthropic-ai/mcpb` publicada por npm coincida con la fijada en el workflow.
- Las acciones de GitHub están fijadas por SHA.
