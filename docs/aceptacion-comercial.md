# Aceptación del paquete comercial

Son dos comprobaciones distintas. Que los lectores pasen con fixtures no prueba que los proveedores
respondan ahora. Que un endpoint responda desde caché tampoco prueba una descarga reciente del proveedor.
Ninguna de estas pruebas publica, despliega, crea tareas periódicas ni sustituye los permisos de las fuentes.

## Regresión reproducible sin fuentes externas

    uv run --extra test --extra remoto pytest -q tests/test_aceptacion_comercial.py tests/test_estado_comercial.py tests/test_aceptar_comercial_cli.py

La aceptación enumera exactamente las cinco funciones comerciales y usa lectores reales de `uydatos`,
la validación SDK, las llamadas MCP y la API JSON. Compara ambos transportes y comprueba período,
mediciones conocidas, licencia, procedencia y huella de los bytes leídos.

| Función | Bytes del caso | Comprobación |
| --- | --- | --- |
| calidad_agua | CSV OSE sintético de formato real | Trimestre seleccionado; turbidez exacta y censurada no se mezclan |
| clima | CSV INIA sintético de formato real | Rango de días; lluvia cero y temperatura nula se distinguen |
| observaciones_inumet | CSV INUMET sintético de formato real | Día local completo e incompleto; máximo 33 y luego null, con advertencia |
| balance_hidrico | CSV público versionado de INIA | Doce meses de 2025; promedio de enero y licencia odc-uy |
| precio_tierra | XLSX público versionado de DIEA | Arrendamientos de 2025; contratos y precio agregado conocidos |

Cada caso guarda `respuesta`, `estado` y valores esperados en un JSON dentro de su directorio temporal.
Usar `--basetemp` con una carpeta nueva fuera del checkout si se quiere localizar esa evidencia;
pytest puede limpiar su carpeta base al empezar, por lo que no se reutiliza para guardar evidencia previa.
Los tests del CLI usan un servidor de transporte controlado: no son comprobaciones de disponibilidad externa.

Para probar una distribución, construir la wheel en una carpeta temporal, instalarla sin editable en
un entorno aislado y copiar allí `tests/` (incluidos helpers y fixtures) y `scripts/aceptar_comercial.py`.
Ejecutar la misma aceptación
desde esa carpeta con el Python del entorno; comprobar que `mcp_uruguay.__file__` está en `site-packages`,
no en `src/`. No copiar la caché del usuario ni instalar sobre el servicio que esté corriendo.

## Comprobación explícita de un endpoint

`scripts/aceptar_comercial.py` requiere destino, casos y archivo nuevo de salida. No adivina destinatarios,
no acepta credenciales en la URL, rechaza todas las redirecciones y exige HTTPS fuera de loopback. Por ejemplo, sobre un proceso local
que el operador ya haya iniciado en modo comercial:

    uv run --extra remoto python scripts/aceptar_comercial.py --url http://127.0.0.1:8420 --casos /ruta/a/casos.json --salida /ruta/a/evidencia-nueva.json

El manifiesto es una lista de cinco objetos, uno por función, con `funcion` y `argumentos` explícitos.
Ejemplo de una entrada: `{"funcion":"balance_hidrico","argumentos":{"lat":-31.39,"lon":-57.96,"anio":2025}}`.
Las otras cuatro entradas usan los argumentos documentados en OpenAPI; elegir períodos compatibles con
la cobertura de cada fuente, no trasladar automáticamente los períodos de los fixtures a producción.

La sonda exige exactamente cinco herramientas únicas en una lista completa sin cursor de continuación;
rechaza catálogos paginados o duplicados antes de consultar datos. Llama cada caso por MCP y JSON y conserva los
cuerpos completos, paridad, procedencia, copia vencida, notas de origen y estado. Exige proveedor,
conjuntos con enlaces HTTPS, licencia y cambios para cada nota; las funciones exitosas deben tener
un resumen observado, sin inventar períodos, cobertura ni fechas de publicación. Por defecto separa
los pedidos dos segundos y admite un plazo de 180 segundos por pedido; ambos se pueden configurar con
`--intervalo` y `--timeout`. No cambia los cupos del servidor, no reintenta ni programa futuras corridas.

Salida 0 significa que los cinco casos y los metadatos del endpoint pasaron; salida 1 deja evidencia de
una comprobación incompleta, incluso si solo falló una función; salida 2 rechaza argumentos inválidos
o una salida que ya exista. Nunca sobrescribe evidencia anterior. Un fallo externo, una consulta fuera
de cobertura o una fuente que cambió entre los dos pedidos no se clasifican automáticamente como bug.

Para evaluar una descarga real se necesita un proceso y una caché aislados y autorización para el destino.
Revisar antes el volumen y las condiciones: OSE e INUMET pueden requerir archivos grandes y el clima
histórico varios archivos. Una prueba con copias sembradas verifica el paquete instalado y los transportes,
pero debe etiquetarse como tal, no como disponibilidad de las fuentes. Este trabajo no habilita consultas
periódicas, pruebas de carga, publicación ni cambios en instalaciones ajenas.
