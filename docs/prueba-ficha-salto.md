# Prueba de la ficha de Salto con asesores agropecuarios

Guion para decidir si la ficha alcanza o hay que corregirla antes de construir el comparador. Viene de la
[etapa P1 del plan](2026-12-29-plan-portal-p1-p4.md). Son cinco sesiones: dan una señal, no una muestra del país.

## A quién

Cinco personas que hoy escriban informes o recomendaciones para productores. No hace falta que usen IA ni que
conozcan este proyecto. Usar una versión de `docs/fichas/salto/2023-2025/`, no una vista de prueba.

## Antes de mostrar la ficha

1. Pedir que cuenten el último informe donde usaron precio de arrendamiento o lluvia: qué pregunta respondía,
   cuánto tiempo llevó y qué tuvieron que verificar.
2. Preguntar cuántos informes así hacen por mes y a qué costo horario los calculan.
3. No pedir ni guardar el informe, nombres de clientes, padrones ni ubicaciones de campos.

## La tarea

> ¿Cómo evolucionó el arrendamiento en Salto entre 2023 y 2025, y qué dicen las estaciones cercanas sobre
> las lluvias? Dame las cifras con su fuente, como las pondrías en un informe.

Cada persona la hace dos veces: con su método actual y con la ficha. Las sesiones 1, 3 y 5 empiezan por el
método actual; la 2 y la 4, por la ficha. Quien hace la segunda vuelta ya conoce la respuesta, así que el
tiempo de esa vuelta queda favorecido: por eso se alterna y se anota el orden.

No ayudar durante la tarea. Si la persona pide ayuda, darla y anotar que la necesitó. Cortar cada vuelta a los
30 minutos y anotarla como no completada.

## Qué cuenta como respuesta correcta

Los valores de referencia son los de la versión de la ficha que se usó. La respuesta es correcta si:

- da el arrendamiento de los tres años con su unidad (USD corrientes por hectárea y por año) y dice que es del
  departamento, no de un campo;
- da la lluvia de INIA Salto Grande como la de una estación;
- dice que en la estación de INUMET hay días incompletos, y no presenta el piso como el total del año;
- nombra la fuente de cada cifra.

## Después

1. ¿Qué cifra de la ficha pondrías en un informe y cuál no? ¿Por qué?
2. ¿Qué significa «sin dato» en la tabla de INUMET? No sugerir la respuesta.
3. ¿Qué te faltó para usarla en tu trabajo?
4. A las dos semanas: ¿volviste a abrirla o a pedir algo parecido? ¿Para qué?

## Planilla

Una fila por sesión, identificada solo con un número. La planilla completa se guarda fuera del repositorio;
acá entran únicamente los resultados agregados.

| Dato | Cómo se anota |
| --- | --- |
| Sesión y orden | 1 a 5; empieza por el método actual o por la ficha |
| Versión de la ficha | fecha de la versión |
| Minutos con el método actual | hasta la respuesta correcta con fuente; «no completó» si no llegó |
| Minutos con la ficha | igual |
| Necesitó ayuda con la ficha | sí o no, y en qué |
| Errores de escala | tomó el departamento por un campo, una estación por el departamento o el modelo por una medición |
| Leyó un faltante como cero | sí o no |
| Descarga útil | abrió `datos.json` y le sirvió, no le sirvió o no la abrió |
| Informes por mes y costo horario | lo que declara la persona |
| Volvió a usarla a las dos semanas | sí o no |

## Decisión

Se pasa al comparador si se cumplen las tres condiciones:

- al menos cuatro de las cinco personas completan la tarea con la ficha sin ayuda;
- la mediana de minutos con la ficha es al menos 30 % menor que con el método actual;
- nadie interpreta un faltante como cero.

Con cinco sesiones, tres vueltas con la ficha son segundas y solo dos lo son con el método actual: la mediana general
favorece a la ficha. Informar aparte las primeras vueltas de cada método. Si en ellas la ficha no resulta más rápida,
la baja no está demostrada: sumar una sexta sesión que empiece por la ficha antes de decidir.

Una vuelta no completada cuenta como 30 minutos en la mediana. Si falla la comprensión, se corrige la ficha y se
repite antes de ampliar la cobertura.

## Costo y valor

Registrar por versión las horas de preparación, las de mantenimiento y el costo de infraestructura.

Valor mensual para la persona = informes por mes × horas ahorradas por informe × costo horario declarado.

Es un ahorro de quien la usa, no un ingreso del proyecto. La disposición a pagar se prueba aparte, con una oferta
concreta.
