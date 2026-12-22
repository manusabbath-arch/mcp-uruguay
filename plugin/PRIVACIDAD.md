# Privacidad

Vale para el plugin `uruguay` y el servidor `mcp-uruguay` que ejecuta en tu computadora. Última revisión: 2026-12-10.

**En una línea:** el autor no recibe ni guarda ningún dato tuyo. No hay cuentas, claves, telemetría ni un servidor del
autor de por medio.

## Qué sale de tu computadora

El servidor consulta los sitios públicos que publican los datos. La mayoría de las consultas baja un archivo completo o
una serie por fecha, sin nada que hayas escrito. Estas herramientas sí envían lo que les pasás:

| Herramienta | Qué envía | A quién |
|---|---|---|
| `geocodificar_direccion` | la dirección, la localidad y el departamento | `direcciones.ide.uy` (IDE.uy, Estado uruguayo) |
| `ubicar_punto` | las coordenadas | `direcciones.ide.uy` |
| `buscar_datasets_catalogo`, `recursos_catalogo` | el texto buscado o el nombre del dataset | `catalogodatos.gub.uy` |
| `indicador_social`, `buscar_indicador_social` | qué indicador se abre, porque cada uno es una página; el texto buscado no | el Observatorio Social del MIDES |

Como en cualquier conexión, cada sitio ve tu dirección IP, y lo que haga con ella lo define su propia política. Los
sitios son de BCU, INE, ANCAP, URSEA, INIA, INUMET, IDE.uy, OSE, ARCE, Corte Electoral, Parlamento, IMPO, DGI, BPS, MIDES,
Ministerio de Ambiente y MGAP, de Uruguay; INDEC e INA, de Argentina; IBGE, de Brasil; y la CTM de Salto Grande. La primera
vez, `uvx` descarga el paquete y sus dependencias de PyPI.

## Qué no sale

- **RUT y cédula:** `validar_documento` hace la cuenta en tu computadora y no los envía.
- **La conversación:** el servidor recibe solo los argumentos de cada herramienta.

## Qué se guarda

Las copias de los datos públicos quedan en `~/.cache/mcp-uruguay`, o en la carpeta que indique `MCP_URUGUAY_CACHE`, hasta
que las borres. Las direcciones, las coordenadas y los documentos que consultás no se guardan ahí.

Lo que le escribís a Claude se rige por la política de Anthropic, no por esta.

## Contacto

Por preguntas o problemas: [issues del repositorio](https://github.com/manusabbath-arch/mcp-uruguay/issues). Son públicos:
no incluyas datos personales.

---

**In English:** the author receives and stores no user data. There are no accounts, keys, telemetry or author-run server.
The local server queries public sites. Address lookups, coordinates and catalog searches send what the user typed, and opening a social
indicator reveals which one, to the Uruguayan government services listed above. Tax and ID numbers are checked locally and never sent. Downloaded public
data is cached in `~/.cache/mcp-uruguay` until the user deletes it.
