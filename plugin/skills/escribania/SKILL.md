---
name: escribania
description: "Datos públicos para una escritura en dólares. Conversión a pesos y UI del día, documentos, plazos, inmueble, leyes y lo que queda sin verificar."
---

# Datos públicos para una escritura en dólares

> Archivo generado por `scripts/generar_skills.py` desde `src/mcp_uruguay/guias.py`. No editar a mano: se regenera y `--check` falla si difiere.

Soy de una escribanía. Compraventa por USD <monto_usd>, firma el <fecha_firma>. Juntá los datos públicos en este orden y separá siempre lo comprobado de lo pendiente:

1. `validar_documento` por cada cédula (tipo `ci`) o RUT (tipo `rut`) que te dé; si no te di ninguno, pedilos. Solo comprueba el dígito verificador: no prueba identidad, existencia ni inscripción.
2. `cotizacion` con moneda `USD`, fecha `<fecha_firma>`, serie_dolar `<serie_dolar>` y hacia_atras=true. Decí la serie (`nombre_bcu`), el día pedido y el día usado (`fecha_cotizacion`). Es una cotización de referencia del BCU: no la elijas como criterio de la escritura o del impuesto.
3. `cotizacion` con moneda `UI`, fecha `<fecha_firma>` y hacia_atras=true. No uses `pesos_constantes` para esto: usa la UI promedio del mes, no la del día.
4. Pesos = <monto_usd> × cotización del dólar; UI = esos pesos / valor de la UI. Calculá en decimal, sin redondear pasos intermedios; informá cada resultado con 4 decimales y como respaldo la fracción exacta (numerador/denominador).
5. `feriados` con `desde` y `hasta` para contar días hábiles, y con `anio` para listar los feriados. Decí qué definición de hábil usaste: no cubre ferias judiciales ni feriados departamentales.
6. `geocodificar_direccion` con dirección, localidad y departamento del inmueble. Mostrá la dirección devuelta y la calidad: unas coordenadas no identifican un padrón, un titular ni linderos.
7. `leyes` por número o por texto del título. Dá el enlace a IMPO y no opines sobre vigencia ni aplicación. Si la fuente falla, es un error, no una búsqueda sin resultados.
8. `debida_diligencia` por cada cédula o RUT de las partes: PEP, proveedor del Estado y sanciones. Cero es «no figura en la copia consultada» (decí `copia_del`), no «no es PEP»; `figura: null` es que no se consultó. No consultes a nadie más que a las partes.

Junto a cada cifra citá `fuente` y `bajado` (o `procedencia[].descargado`; si es `null`, el motivo). Si una herramienta rechaza o avisa `copia_vencida`, decilo: no estimes. Si la fecha de firma es futura todavía no hay cotización.

Cerrá con la lista de lo que NO se pudo verificar: identidad y representación, padrón y titularidad, certificados registrales, situación ante DGI, situación ante BPS y criterio cambiario aplicable (serie, día y comprador o vendedor).

## Trampas de las herramientas que nombra

- `validar_documento`: Excel convierte el RUT en número y se come el cero inicial; la validez es aritmética, no inscripción
- `cotizacion`: un fin de semana o feriado no tiene cotización (la UI sí, todos los días): devuelve null salvo `hacia_atras`, y no salta más de una semana
- `pesos_constantes`: usa la Unidad Indexada promedio del mes; el mes en curso usa solo los días publicados hasta hoy, no el mes completo; es una decisión de análisis, no una lectura
- `feriados`: el 19/4, el 18/5 y el 12/10 se observan el lunes más cercano; hábil tiene dos definiciones; no incluye el día del Censo ni feriados departamentales
- `geocodificar_direccion`: ante lo que no encuentra devuelve el centro de la localidad, una puerta vecina u otra calle, sin error: mirar la calidad y `direccion_devuelta`, e indicar la localidad
- `leyes`: las filas no son leyes: hay duplicadas y una ley 0
- `debida_diligencia`: «no figura» es de la copia consultada, no un certificado; `null` es no consultado; una cédula con dígito verificador inválido se rechaza antes de consultar; la mayoría de las sanciones traen el RUT ilegible y no se pueden cruzar
