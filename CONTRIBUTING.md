# Cómo contribuir

Gracias por el interés. Este proyecto lo mantiene una sola persona, así que lo que más ayuda es un
reporte que se pueda reproducir.

## Reportar un dato incorrecto

Es el aporte más valioso. Usá la plantilla
[«Dato incorrecto»](https://github.com/manusabbath-arch/mcp-uruguay/issues/new?template=dato-incorrecto.yml)
e incluí:

- la herramienta y los argumentos exactos de la llamada;
- los campos `fuente` y `bajado` de la respuesta (y `cita`, si vino);
- el valor que publica el organismo y dónde se ve (enlace o captura).

Si la cifra del servidor y la del organismo no coinciden, vale la del organismo: el error es de acá.
No pegues datos personales ni credenciales en el issue.

## Proponer una fuente o una herramienta

Usá la plantilla
[«Fuente que falta»](https://github.com/manusabbath-arch/mcp-uruguay/issues/new?template=fuente-que-falta.yml).
Sirve saber qué pregunta concreta querías responder: una fuente entra cuando hay una pregunta real
que hoy no se puede contestar, no por completar un catálogo. La licencia y la frecuencia de cada
fuente ya incorporada están en [FUENTES.md](FUENTES.md).

## Mandar un cambio

1. Abrí antes un issue si el cambio agrega una herramienta, cambia una salida o toca una fuente:
   [docs/estabilidad.md](docs/estabilidad.md) dice qué cambios rompen a un cliente.
2. Trabajá en una rama propia. Los tests sin red corren con:

   ```sh
   uv run --with pytest --with-editable . pytest
   ```

   El resto está en [docs/desarrollo.md](docs/desarrollo.md).
3. Un defecto se reproduce primero con un test en rojo y después se arregla.
4. Las reglas del proyecto valen para todo cambio:
   - ante un dato inválido se rechaza con motivo; no se inventan cifras ni se convierte un nulo en cero;
   - cada respuesta conserva fuente, fecha de descarga y procedencia;
   - no se versionan credenciales, cachés ni rutas locales.
5. Si cambia la descripción de una herramienta, regenerá la documentación con
   `uv run python -m mcp_uruguay.documentar` y revisá el presupuesto de definiciones.
6. Commits convencionales (`feat:`, `fix:`, `docs:`…), chicos y revisables.

Los lectores de las fuentes viven en otro repositorio,
[uy-datos-abiertos](https://github.com/manusabbath-arch/uy-datos-abiertos) (paquete `uydatos`): si el
error está en cómo se lee un archivo, el arreglo va allá.
