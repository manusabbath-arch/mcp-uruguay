# Matriz de exposición y permisos (diagnóstico offline)

Desde la raíz, con las dependencias disponibles en caché:

```sh
uv run --offline --extra remoto python scripts/matriz_exposicion.py
```

La salida es una lista JSON. Cada fila identifica canal, operación, variante y fuente.
Para revisar una propuesta de cambio, generá la salida antes y después y compará esas claves.
Contá operaciones distintas por canal, no filas: una operación puede tener varios índices.

- `mcp` y `mcp_comercial` salen de `list_tools()` de los servidores piloto y comercial.
- `json` y `json_comercial` salen del catálogo que usa `APIAguaAgro` para `/v1` en cada paquete.
- No incluye stdio, recursos, prompts ni rutas auxiliares. Describe el código del checkout,
  no el paquete activo en producción. No arranca HTTP, llama herramientas ni consulta organismos.

## Cómo leer la evidencia

El script recorre el primer selector enumerado entre `indice`, `variable`, `tipo` y `moneda`
y distingue la omisión según el valor por defecto del esquema. No enumera todas las combinaciones
(por ejemplo, las series del dólar comparten fuente). Evalúa `contrato.ESPECIFICACIONES` con el
selector efectivo como argumento y como campo de resultado para operaciones que lo devuelven.
Es una proyección del contrato, no la procedencia observada de una respuesta real.

- `cotizacion` y `cotizacion_mensual` usan BCU. En `pesos_constantes` y `variacion_real` solo UI
  (también por omisión) usa BCU. IPC usa INE; en `variacion_real`, IPC_AR usa INDEC e IPCA_BR, IBGE.
  `ajuste_alquiler` usa INE para `ipc` e IMPO para `cra`, `ur` y `ura`, nunca BCU.
- `conjunto` y `licencia_url` contrastan la cita con `comercial.NOTAS`, también en las filas
  generales. OSE tiene catálogo propio. INIA Salto Grande es distinto de las grillas: cada
  variable de `balance_hidrico` selecciona su conjunto. Para grillas y tierra se coteja el
  nombre del conjunto con el selector; en los demás casos se exige coincidencia de URL.
- `estado` distingue licencia registrada, términos restrictivos, cálculo local y evidencia
  pendiente según `contrato.FUENTES`. Leé `motivo`: en BCU queda sin resolver el alcance de la
  excepción regulatoria. Un `null` indica que no se identificó el dato, no que no exista.
- `permiso_redistribucion` queda pendiente de decisión humana por recurso y canal. Ni la
  pertenencia al paquete comercial ni una licencia registrada sustituyen la revisión de vigencia,
  atribución, automatización, caché y transformación. La matriz no habilita ni bloquea rutas.
- Si `validar_documento` está registrado, la CI o el RUT llega al servidor remoto aunque el
  cálculo no consulte un padrón. Revisar registros y retención, sin probar con datos personales.
  Si se retira, desaparece de ese canal. `privacidad: pendiente` no significa ausencia de riesgo.

Al incorporar selectores nuevos, verificá si cambian la fuente o el recurso y ampliá los casos
 de `tests/test_matriz_exposicion.py`. Una operación sin especificación conserva su fila pendiente.
