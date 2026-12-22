# Evidence Engineering — benchmark de precisión y reproducibilidad

Diez preguntas complejas sobre Uruguay, ejecutadas de punta a punta contra el endpoint público
`https://mcp.cuantocuestauruguay.com/mcp` el 2026-12-19. Para cada una: la respuesta correcta, el
**error que cometería una implementación ingenua** y **qué lo atrapa**.

No es un informe de marketing: cada número sale de una consulta real y cada bloque de `procedencia`
lleva la fuente, la fecha de descarga y —cuando hubo un archivo— el sha256 de los bytes leídos.

## Los cinco pilares

Cada pregunta se puntúa 0–2 contra cinco pilares. La puntuación mide **la capa de datos**, no la
calidad del análisis:

| Pilar | Qué significa | 2 | 1 | 0 |
|---|---|---|---|---|
| **Procedencia** | se puede citar fuente, URL, fecha y huella | declarado en la respuesta | declarado parcialmente | ausente |
| **Validación** | checks de esquema, unidades, decimales, rangos, dedup | rechaza el dato inválido con motivo | documenta pero no rechaza | ausente |
| **Trazabilidad** | el resultado se rastrea al dato crudo | vía sha256 | vía URL | solo palabra |
| **Detección de defectos** | neutraliza anomalías conocidas | medido y neutralizado | medido, no neutralizado | no medido |
| **Reproducibilidad** | misma consulta → mismo número | determinista y versionado | manual | no reproducible |

## El benchmark

| # | Pregunta | P | V | T | D | R | Error ingenuo que atrapa |
|---|---|---|---|---|---|---|---|
| [1](01-ose-ph-decimales.md) | ¿Qué % de las lecturas de pH de OSE queda fuera de rango? | 2 | 2 | 2 | 2 | 2 | asumir un solo separador decimal: pierde el 26,3 % de las lecturas de pH sin dar error |
| [2](02-precio-hacienda-pesos-constantes.md) | ¿Cuánto subió el precio real de la hacienda en 12 meses? | 2 | 2 | 2 | 1 | 2 | citar el +18 % nominal en USD como ganancia real; no deflactar |
| [3](03-rio-uruguay-alto-o-bajo.md) | ¿El río Uruguay está alto o bajo para la época? | 2 | 2 | 2 | 2 | 2 | citar «9,81 m» crudo sin referencia estacional |
| [4](04-ajuste-alquiler-cra-vs-ipc.md) | ¿Cuánto se ajusta un alquiler por CRA? | 2 | 2 | 2 | 2 | 2 | usar IPC(mes)/IPC(mes−12) sin el rezago de un mes del CRA, o pedir un período no anual |
| [5](05-clima-leche-correlacion.md) | ¿El déficit hídrico se refleja en la remisión de leche? | 2 | 2 | 2 | 2 | 1 | correlación cruda litros~ibh sin desestacionalizar |
| [6](06-feriados-pago-vs-laborable.md) | ¿Cuántos feriados son no laborables y pagos? | 2 | 2 | 2 | 2 | 2 | contar los 20 feriados como no laborables (solo 5 son de pago) |
| [7](07-leche-fracciones-no-porcentajes.md) | ¿Cuál es el tenor graso y proteico de la leche? | 2 | 2 | 2 | 2 | 2 | leer la fracción 0,0395 como 0,0395 % o como kilos |
| [8](08-cotizacion-bcu-fecha-del-dato.md) | ¿A cuánto está el dólar «hoy» (un sábado)? | 2 | 2 | 2 | 2 | 2 | citar la cotización del viernes como si fuera de hoy |
| [9](09-clima-inia-suma-y-promedia.md) | ¿Cuánto llovió y qué temperatura hizo? | 2 | 2 | 2 | 2 | 2 | promediar la lluvia o tratar un día sin dato como 0 mm |
| [10](10-validar-documento-dv.md) | ¿Es válida esta cédula? | 2 | 2 | 2 | 2 | 2 | asumir que «DV válido» significa «persona real» |

**Lectura de la tabla:** la capa de datos de mcp-uruguay puntúa alto en los cuatro pilares de
integridad (procedencia, validación, trazabilidad, detección). La columna que baja es
**reproducibilidad del análisis** (pregunta 5), no de los datos: la correlación es una *receta*, no
una herramienta. Ese es exactamente el hueco que la capa de «conocimiento aplicado» debe llenar.

## Lo que encontró la corrida

- **OSE** publica pH con coma y con punto según la localidad (Montevideo casi siempre con punto). Un
  lector de un solo separador descarta el **26,3 %** de las lecturas nacionales *sin dar error*. Hay
  además un valor imposible (pH 251,0 en una escala 0–14) que, si se aplicara un rango ingenuo,
  haría rechazar 531.679 filas por una.
- **INAC publica el precio en USD corrientes.** El +18 % nominal se convierte en +22 % en pesos y en
  **+16 % deflactado por IPC**. Tres números, una sola verdad: el nominal no es el real.
- **La altura del río no significa nada sin referencia estacional.** 7,98 m de media semanal es el
  **2.º valor más alto de los últimos 10 años** para esa misma semana (solo 2023, el año de la
  crecida, fue mayor).
- **El CRA es el IPC, pero con un mes de rezago.** El CRA publicado para 2026-11 (+4,87 %) coincide
  con IPC(2026-10)/IPC(2025-10); usar IPC(2026-11)/IPC(2025-11) da +5,04 % (incluye la inflación de
  noviembre que el CRA aún no recoge). La herramienta devuelve el CRA «tal cual» y rechaza pedirle un
  período no anual.
- **El balance hídrico 2026 fue rechazado** con motivo (la fila de diciembre viene incompleta), en
  vez de devolver un año a medias. Y la correlación ingenua litros~ibh da r≈0,09 (engañoso): las
  dos series son estacionales y están desfasadas.
- **Solo 5 feriados son de pago** (Ley 12.590); los otros 15 son laborables, y «hábil» tiene dos
  definiciones que no coinciden.
- **La grasa y la proteína de la leche vienen como fracciones** (0,0395 = 3,95 %), y los kilos de
  sólidos son una cuenta de la planilla, no una medición.
- **El BCU no publica los sábados**: pedir el dólar del sábado devuelve `null` y un aviso; con
  `hacia_atras` devuelve el viernes ($ 41,524) y declara qué día usó.
- **La lluvia se suma y la temperatura se promedia**; un día sin dato deja la lluvia en `null` (nunca
  0), y el bloque `calidad` marca lecturas sospechosas sin descartarlas.
- **Un dígito verificador válido es solo aritmética**: no prueba que la persona exista ni que esté
  inscrita en DGI.

## Verificación viva

`scripts/benchmark_evidence.py` re-corre las diez preguntas contra el endpoint público y verifica
los **invariantes estructurales** (no los números, que cambian con cada publicación nueva):

    uv run python scripts/benchmark_evidence.py

Sale 0 si pasan todos, 1 si alguno falla. Es el complemento vivo de este documento: los números de
cada receta quedan fechados con su sha256, y el harness vigila que los comportamientos sigan en pie
(el lector acepta los dos separadores, el CRA rechaza un período no anual, el IBH no devuelve un año
a medias en silencio…).

## Cómo reproducir

Cada receta trae las consultas exactas y, donde hay un paso local, el script para repetirlo. Las
consultas se hicieron contra el endpoint público; las fechas y los sha256 quedan fijados en cada
bloque `procedencia`, así que una corrida futura se puede contrastar contra esta.
