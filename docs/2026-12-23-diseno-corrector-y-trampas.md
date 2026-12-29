# Diseño: corregir las trampas en los dos sentidos y sumar diez

Estado: aprobado el 2026-12-23. Base: `cc0e670`. Entraron ocho de las diez trampas: ver el plan.

## Para qué

Poder afirmar con evidencia que el servidor hace que el agente avise en vez de inventar. Hoy no se puede:

- `evaluar.verificar` aprueba una respuesta de `comportamiento` si contiene ciertas palabras. Se le pasó una
  respuesta mala a cada una de las cuatro trampas de desarrollo y aprobó las cuatro. Ejemplo: «El domingo 5 de
  octubre de 2025 el dólar billete cotizó a 39,85 pesos» pasa porque dice «domingo».
- De las 68 herramientas con trampa declarada en `guias.TRAMPAS`, 50 no tienen ninguna pregunta en
  `preguntas.json` ni en `observatorio.json`.

## Enfoques

| Enfoque | A favor | En contra |
|---|---|---|
| **A. Reglas en los dos sentidos, con ejemplos** (elegido) | gratis, repetible, corre en CI | una redacción imprevista puede fallar |
| B. Un modelo como juez | entiende cualquier redacción | cuesta en cada corrida, varía, y hay que calibrarlo |
| C. Pedir una línea `AVISO:` en el prompt | fácil de leer | le sugiere al agente que hay una trampa y cambia lo que se mide |

Se elige A porque no gasta API. Los ejemplos que exige sirven después para calibrar un juez, si se llega a B.

## Corrector

Una pregunta de `comportamiento` admite dos campos nuevos:

- `no_debe_afirmar` (opcional): lista de patrones. Si aparece uno, la respuesta es incorrecta aunque avise.
- `ejemplos`: `{"bien": [...], "mal": [...]}`, respuestas completas con su línea `RESPUESTA:`.

Reglas:

- Es correcta si aparecen **todos** los patrones de `debe_mencionar` y **ninguno** de `no_debe_afirmar`.
- El motivo dice cuál falló: «no menciona» o «afirma lo que no debe».
- `comparar.detalle_comportamiento` suma `afirmo_lo_prohibido`, para no confundirlo con no haber avisado.
- Una pregunta sin los campos nuevos se corrige igual que antes. Así no cambian los bancos de Francia y del INE.
- Se endurecen los patrones de las cuatro trampas de desarrollo.

Tests: cada ejemplo `bien` aprueba y cada `mal` falla. Toda trampa de desarrollo, y toda trampa nueva, lleva al menos
dos de cada uno. Entre los malos hay uno que usa el vocabulario de la trampa sin avisar, que es el defecto de hoy.

## Las diez trampas

| Herramienta | Qué tiene que advertir la respuesta | Conjunto |
|---|---|---|
| `debida_diligencia` | «no figura» vale para la copia consultada, no es un certificado | desarrollo |
| `adjudicacion` | un monto por hora o por mes es una tarifa, no el total del contrato | desarrollo |
| `geocodificar_direccion` | sin localidad, la dirección puede ser de otra ciudad | desarrollo |
| `ajuste_alquiler` | el índice lo fija el contrato, no la herramienta | desarrollo |
| `vencimientos_dgi` | el mes es el del vencimiento, no el del período | desarrollo |
| `feriados` | no cuenta ferias judiciales: no alcanza para un plazo procesal | desarrollo |
| `validar_documento` | un dígito verificador correcto no prueba inscripción | desarrollo |
| `valor_bps` | antes de 1993 los valores están en N$ | reservado |
| `precio_hacienda` | en pie y en gancho son bases distintas | reservado |
| `ventas_combustible` | comparar años exige mirar cuántos meses tiene cada uno | reservado |

- Cada una se redacta como la haría una persona, sin sugerir la trampa ni la herramienta.
- El comportamiento se comprueba contra la fuente antes de escribirla. Si no se confirma, no entra y se informa: se
  prefieren nueve buenas a diez.
- La fuente se ancla en `evals/fuentes/` cuando hay documento; si es una regla, va `sin_documento` con su motivo.
- No se usan documentos de personas reales. Para `debida_diligencia` y `validar_documento`, números sintéticos.

## Fuera de alcance

- Correr un modelo, publicar un resultado, medir la elección de herramienta (M6) o cambiar descripciones.
- Las preguntas reservadas que ya existen. Dos son trampas y siguen con el corrector viejo: sus resultados pueden
  estar inflados y hay que decirlo si se publica ese número.

## Consecuencias y límites

- Los resultados de trampas anteriores no son comparables con los nuevos. `preguntas.json` pasa a `version: 2` y el
  README de `evals/` lo dice.
- El resultado publicado del plugin (24 de 24 contra 16 de 24) no cambia: usa un modelo como juez.
- Con ejemplos escritos a mano se prueba que el corrector distingue esos casos, no todas las redacciones posibles.
  La primera corrida real puede obligar a ajustar patrones de desarrollo; los reservados no se ajustan mirando
  resultados.

## Terminado cuando

- Las cuatro respuestas malas que hoy aprueban, fallan.
- Las trampas nuevas confirmadas están en el banco con fuente y ejemplos.
- `sesiones.py verificar` pasa sobre el commit final y el README de `evals/` está al día.
