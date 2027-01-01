# Para estudios contables: seis tareas paso a paso

Dos tareas con el [servidor remoto](conectar.md) (5 y 6) y cuatro solo con la instalación local (1 a 4):
las que leen datos del BCU y la validación de documentos no están en la URL pública.
Las reglas de fondo están en [criterios de uso](criterios.md) y en [escribanías y estudios](escribanias.md).

En todas las tareas:

- Citá `fuente` y la fecha de descarga: `bajado` o `procedencia[].descargado`. La fecha de descarga dice cuándo
  se bajó la copia, no la fecha del dato.
- Citá el día o los meses que la herramienta usó de verdad, que pueden no ser los que pediste.
- Leé el campo `criterios` de la respuesta y citalo junto con el número.
- Si la respuesta trae `copia_vencida`, un aviso o un error, informalo. No lo reemplaces por un número de
  otro lado ni por cero.

Para empezar, pedile al asistente qué puede consultar para el perfil contador: usa `que_puedo_consultar`.

## 1. El tipo de cambio de una operación en dólares

**Solo con la instalación local.** Las herramientas que leen datos del BCU no están en el conector remoto.

**Preguntá:** «Una factura en dólares es del 10 de noviembre de 2026. Dame la cotización interbancaria del BCU del
día anterior; si ese día no hubo publicación, el último día hábil anterior. Decime qué día usaste.»

**Responde:** `cotizacion`, con `moneda` USD, `fecha` del día anterior a la operación y `hacia_atras` en true.

**Leé y citá:** `valor_en_pesos`, `fecha_cotizacion` (el día que se usó), `nombre_bcu` y `nota` (la serie del
BCU), `fuente` y `bajado`. `serie_dolar` elige entre `billete` (por defecto), `cable` y `promedio_fondo`; no
hay comprador y vendedor aparte.

**Criterios:** `crit-cotizacion-fiscal-dgi`. La guía de la DGI «Operaciones en moneda extranjera»
(26/09/2023) indica el interbancario del día anterior a la operación o del último día hábil anterior; hay guías
privadas que indican la compra del BROU. Confirmá cuál corresponde. También viene
`crit-tipo-de-cambio-lo-decide-el-profesional`.

## 2. El promedio mensual del dólar para un período

**Solo con la instalación local.** Las herramientas que leen datos del BCU no están en el conector remoto.

**Preguntá:** «¿Cuál fue el promedio mensual del dólar del BCU de 2026-01 a 2026-12, con los días publicados
de cada mes?»

**Responde:** `cotizacion_mensual`, con `moneda`, `desde` y `hasta` (AAAA-MM, hasta 240 meses).

**Leé y citá:** en `meses`, para cada mes, `promedio`, `dias` (cuántos días publicados entraron) y `completo`.
El mes en curso viene con `completo` en false: no lo presentes como el promedio del mes. Además `nota`,
`fuente` y `bajado`.

**Criterio:** `crit-tipo-de-cambio-lo-decide-el-profesional`. El promedio es de la serie que publica el BCU;
si corresponde usarlo para un fin fiscal o contable lo decide el profesional.

## 3. Comparar importes de distintos meses en términos reales

**Solo con la instalación local.** Las herramientas que leen datos del BCU no están en el conector remoto.

**Preguntá:** «Llevá estas ventas a pesos de 2026-12 con la Unidad Indexada: 2026-01 1200000, 2026-06
1350000, 2026-11 1500000.» Para usar el IPC del INE, pedilo: «con el IPC».

**Responde:** `pesos_constantes`, con `montos` (`{"AAAA-MM": monto}`), `base` (AAAA-MM) e `indice` (UI por
defecto, o IPC).

**Leé y citá:** `montos_en_pesos_de_la_base`, `indice_usado` (el valor del índice de cada mes), `metodo`,
`indice`, `fuente` y `bajado`. Decí qué índice usaste.

**Criterio:** `crit-ui-promedio-del-mes`, cuando el índice es UI. Se usa el promedio del mes, no el valor de un
día, y el mes en curso llega solo hasta hoy. No sirve para un cálculo diario sin redondeo: los índices van con
seis decimales y los importes con dos.

## 4. Revisar el RUT de una lista de proveedores

**Solo con la instalación local.** No envíes cédulas ni RUT al conector remoto.

**Preguntá:** «Validá el dígito verificador de estos RUT: (la lista).»

**Responde:** `validar_documento`, con `tipo` `rut` y `numeros` (hasta 1000). Para cédulas, `tipo` `ci`.

**Leé y citá:** en `lista`, una fila por número con `numero`, `normalizado`, `estado` y `valido`; `validos` e
`invalidos` los cuentan. No consulta la DGI: es un cálculo sobre el número.

**Criterio:** `crit-digito-verificador-no-es-registral`. Un RUT con dígito correcto no acredita que la empresa
esté inscripta ni su situación ante DGI o BPS. Completar un número corto con ceros tampoco es una consulta
registral.

## 5. Los feriados del año y los días hábiles de un mes

**Preguntá:** «¿Qué feriados tiene Uruguay en 2027 y a qué día se traslada cada uno?» Después: «¿Cuántos días
hábiles tiene mayo de 2027?»

**Responde:** `feriados`. Con `anio`, la lista del año; con `desde` y `hasta`, los días hábiles del rango.

**Leé y citá:**

- Con `anio`: en `feriados`, `fecha`, `nombre`, `tipo` (pago o laborable), `trasladado` y `fecha_original`.
- Con `desde` y `hasta`: `dias_habiles`, con `lunes_a_viernes`, `sin_ningun_feriado` y `sin_feriados_pagos`.
  Decí cuál de las definiciones de hábil usaste.
- `fuente`. Es un cálculo sin red: `procedencia[].descargado` puede venir en null, con el motivo en `faltantes`.

**Criterio:** `crit-habiles-no-son-plazos-procesales`, solo en la consulta por rango (con `anio` no viene).
El rango incluye los dos extremos y no cuenta feriados departamentales ni de convenios.

## 6. Cuándo vence y a qué tasa

**Preguntá:** «¿Cuándo vence este mes el grupo NO CEDE según el calendario general de la DGI? ¿Qué tasa de
recargo por mora rige este mes?»

**Responde:** `vencimientos_dgi` (`mes` AAAA-MM y `grupo`: `cede`, `no_cede` o `entes`; con `ordinal`, la
sección entera, por ejemplo IRPF o IVA mínimo), `tasas_dgi` (`serie`: `mora`, `facilidades` o `reducida`). Para comparar dos importes descontada la
inflación con la instalación local, `variacion_real`.

**Leé y citá:** de `vencimientos_dgi`, `vencimiento.fecha`, `vencimiento.resolucion` si la fecha está prorrogada,
`nota`, `fuente` y `bajado`; de `tasas_dgi`, `puntos` y `unidad` (es **porcentaje mensual**: 0,80 es 0,80 %).

**Límites:** el mes del calendario es el del vencimiento, no el del período, y la página de la DGI no dice a qué
período corresponde cada columna: eso lo fija la norma del impuesto. El calendario es el del año que la DGI
publicó: un mes de otro año se rechaza hasta que salga el nuevo. Las tasas son las del año en curso. Ninguna
reemplaza la consulta a la DGI.

## Lo que el servidor no hace

- No consulta la situación de una empresa o una persona ante DGI o BPS, ni su inscripción.
- No decide qué cotización corresponde a una operación, un cierre o un contrato: devuelve la serie del BCU.
- No calcula impuestos, liquidaciones ni declaraciones juradas.
- No presenta un índice de precios como inflación: los índices se devuelven como índices.
- No hace cálculos diarios sin redondeo: los importes vienen con dos decimales.
- No completa un dato faltante: un null es «sin dato», nunca cero.

## Con la instalación local

Estas herramientas no están en el servidor remoto; están en la [instalación local](../README.md#instalación):

- `cotizacion`, `cotizacion_mensual`, `pesos_constantes` y `variacion_real`: leen datos del BCU. Hasta
  tener autorización del BCU solo se ofrecen con la instalación local (tareas 1 a 3).
- `valor_bps`: salario mínimo, BPC, BFC o UR vigentes en un mes, según el BPS. El sitio del BPS no acepta
  conexiones desde el servidor público, que está fuera de Uruguay.
- `ipc_uruguay`: el IPC mensual del INE.

[← Volver al README](../README.md)
