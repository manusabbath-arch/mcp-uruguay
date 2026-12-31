# Para escribanías: cinco tareas paso a paso

Dos tareas con el [servidor remoto](conectar.md) (4 y 5) y tres solo con la instalación local (1, 2 y 3):
las que leen datos del BCU y la validación de documentos no están en la URL pública.
Las reglas de fondo están en [escribanías y estudios](escribanias.md) y en [criterios de uso](criterios.md).

En todas las tareas:

- Citá `fuente` y la fecha de descarga: `bajado` o `procedencia[].descargado`. La fecha de descarga dice cuándo
  se bajó la copia; no es la fecha del dato ni demuestra vigencia jurídica.
- Citá el período o el día que la herramienta usó de verdad, que puede no ser el que pediste.
- Leé el campo `criterios` de la respuesta: es lo que hay que saber antes de usar ese número. Citalo junto
  con el número.
- Si la respuesta trae `copia_vencida`, un aviso o un error, informalo. No lo reemplaces por un número de
  otro lado ni por cero.

Para empezar, pedile al asistente qué puede consultar para el perfil escribano: usa `que_puedo_consultar`.

## 1. Pasar a pesos un precio en dólares a la fecha de la firma

**Solo con la instalación local.** Las herramientas que leen datos del BCU no están en el conector remoto.

**Preguntá:** «¿Cuánto es la cotización del dólar del BCU para el 15 de noviembre de 2026? Si ese día no hubo
publicación, usá el último día hábil anterior y decime cuál usaste.»

**Responde:** `cotizacion`, con `moneda` USD, `fecha` y `hacia_atras` en true.

**Leé y citá:**

- `valor_en_pesos` y `fecha_cotizacion`: el día de la serie que se usó. Si no coincide con `fecha_pedida`, decilo.
- `nombre_bcu` y `nota`: el nombre de la serie del BCU que se usó. Por defecto es `billete`; `serie_dolar` permite pedir `cable` o
  `promedio_fondo`.
- `fuente` y `bajado`.

**Criterios que vienen en la respuesta:** `crit-tipo-de-cambio-lo-decide-el-profesional` (la herramienta no
decide qué cotización corresponde a lo pactado en el contrato) y `crit-cotizacion-fiscal-dgi` (qué indica la
guía de la DGI para fines fiscales).

## 2. El valor de la Unidad Indexada de un día

**Solo con la instalación local.** Las herramientas que leen datos del BCU no están en el conector remoto.

**Preguntá:** «¿Cuánto valía la Unidad Indexada el 1 de diciembre de 2026 según el BCU?»

**Responde:** `cotizacion`, con `moneda` UI y `fecha`.

**Leé y citá:** `valor_en_pesos`, `fecha_cotizacion`, `fuente` y `bajado`. Un día sin dólar publicado puede
tener UI del día pedido: no supongas que las dos monedas usan la misma fecha.

**Criterio:** `crit-tipo-de-cambio-lo-decide-el-profesional`. El de la DGI no viene con la UI: aplica a monedas.

Si lo que necesitás es actualizar montos de distintos meses, eso es `pesos_constantes`, que usa el promedio
del mes y no el valor de un día (`crit-ui-promedio-del-mes`).

## 3. Comprobar el RUT o la cédula de un compareciente

**Solo con la instalación local.** No envíes cédulas ni RUT al conector remoto.

**Preguntá:** «Validá el dígito verificador de este RUT: (el número).» Para varios a la vez: «Validá estas
cédulas: (la lista).»

**Responde:** `validar_documento`, con `tipo` y `numero`, o `numeros` para una lista de hasta 1000.

**Leé y citá:** `valido`, `estado` y `normalizado`. Con una lista, `lista` trae una fila por número y
`validos` e `invalidos` los cuentan. No consulta ningún registro: es un cálculo sobre el número.

**Criterio:** `crit-digito-verificador-no-es-registral`. El dígito verificador correcto no identifica a la
persona ni acredita la inscripción de una empresa ni su situación ante DGI o BPS. Si `normalizado` completó el
número con ceros, eso tampoco es una consulta registral.

## 4. Contar días hábiles de un plazo contractual

**Preguntá:** «¿Cuántos días hábiles hay entre el 1 y el 20 de abril de 2027? Mostrame las dos definiciones
de hábil.»

**Responde:** `feriados`, con `desde` y `hasta` (AAAA-MM-DD).

**Leé y citá:**

- `dias_habiles`: `lunes_a_viernes`, `sin_ningun_feriado` y `sin_feriados_pagos`. Decí cuál de las dos
  definiciones de hábil usaste.
- `feriados`: los que cayeron en el rango, con su tipo.
- `fuente`. Es un cálculo sin red: `procedencia[].descargado` puede venir en null, con el motivo en `faltantes`.

**Criterio:** `crit-habiles-no-son-plazos-procesales`. El rango incluye los dos extremos. No cuenta ferias
judiciales, feriados departamentales ni de convenios: el régimen del plazo lo determinás vos.

## 5. Ajustar el precio de un arrendamiento

**Preguntá:** «Un alquiler de 30000 pesos se ajusta por IPC. ¿Cuánto queda de 2025-11 a 2026-11?» Si el
contrato usa el coeficiente de reajuste de alquileres, pedí `cra`; también hay `ur` y `ura`.

**Responde:** `ajuste_alquiler`, con `monto`, `desde`, `hasta` (AAAA-MM) e `indice`. `hasta` acepta «ultimo»:
usa el último mes publicado y lo devuelve en `hasta`.

**Leé y citá:**

- `monto_ajustado`, `factor` y `variacion_pct`.
- `valor_inicial` y `valor_final`: el mes y el valor de cada extremo, con su decreto cuando lo hay.
- `formula`, `nota`, `fuente` y `bajado`.

**Criterio:** `crit-el-indice-lo-fija-el-contrato`. La herramienta aplica el índice y los meses que le pedís;
no los elige. Un mes sin publicar se rechaza diciendo cuál, sin estimarlo.

## Lo que el servidor no hace

- No hace control registral: identidad, representación, padrón, titularidad, linderos y certificados
  registrales siguen siendo controles del escribano con las fuentes registrales o autenticadas.
- No consulta la situación de una persona o empresa ante DGI o BPS.
- No decide qué tipo de cambio ni qué índice corresponden a un contrato o a un fin fiscal.
- No calcula plazos procesales ni ferias judiciales, ni incorpora feriados departamentales o de convenios.
- No dice si una norma está vigente ni cómo se aplica.
- No completa un dato faltante: un null es «sin dato», nunca cero.

## Con la instalación local

Estas herramientas no están en el servidor remoto; están en la [instalación local](../README.md#instalación):

- `cotizacion`, `cotizacion_mensual`, `pesos_constantes` y `variacion_real`: leen datos del BCU. Hasta
  tener autorización del BCU solo se ofrecen con la instalación local (tareas 1 y 2).
- `leyes`: leyes promulgadas desde 1985, con enlace a IMPO (`crit-leyes-vacio-no-es-ausencia`: un resultado
  vacío fuera de esa cobertura no prueba que no haya normas).
- `geocodificar_direccion`: ubica una dirección (`crit-direccion-no-es-padron`: no identifica padrón,
  titularidad ni linderos).

[← Volver al README](../README.md)
