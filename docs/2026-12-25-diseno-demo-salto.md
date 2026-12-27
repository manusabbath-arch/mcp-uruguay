# Diseño: demostración agrícola de Salto

Estado: borrador para aprobación. Nada de lo que describe está construido.

## Para qué

Mostrar, con un caso resuelto y reproducible, qué resuelve el proyecto cuando una pregunta de campo
necesita varias fuentes oficiales a la vez. Sirve para adjuntar a una postulación y para mostrar a
un tercero, y conserva su valor aunque ninguna postulación prospere.

La pregunta del caso:

> ¿Cómo vienen el arrendamiento de la tierra, la lluvia y el agua en el suelo en Salto en los
> últimos tres años completos?

## Qué se comprobó el 2026-12-25

Las cuatro herramientas se llamaron en proceso sobre `285d41f` (origin/main) y respondieron con
datos reales. Las cifras de abajo son una foto de ese día, no el contenido final del caso.

| Herramienta | Qué devuelve para Salto | Cobertura observada |
| --- | --- | --- |
| `precio_tierra` (arrendamientos) | USD corrientes por hectárea y año, departamento | 2019 a 2025, todos con semestres completos |
| `clima` (agregación anual) | lluvia y temperaturas, estación INIA Salto Grande | 2019 a 2025 completos; 2026 con lluvia `null` (334 de 365 días) |
| `balance_hidrico` (`pad`, `ibh`) | salida de un modelo, celda 54 a 6,42 km del punto pedido | 2022 a 2026 (2026 hasta noviembre) |
| `observaciones_inumet` (precipitación) | suma diaria, estación Salto G3 | responde para 2025; completitud de 2023 a 2025 sin revisar |

Período elegido: **2023, 2024 y 2025**, los tres años más recientes completos en tierra y en clima.

Cifras observadas, como referencia:

| Año | Arrendamiento (USD/ha/año) | Contratos | Lluvia INIA (mm) |
| --- | --- | --- | --- |
| 2023 | 91,13 | 136 | 1430,9 |
| 2024 | 85,10 | 180 | 1355,7 |
| 2025 | 85,45 | 161 | 1444,3 |

Dos comportamientos que el diseño tiene que respetar:

- `observaciones_inumet` con `estacion` exige `desde`, `hasta` y `agregacion`, y devuelve días. Un
  total mensual o anual lo calcula quien consume, y un día sin dato lo vuelve `null`.
- `balance_hidrico` para 2022 devuelve la celda con `id` nulo y las mismas coordenadas. Queda fuera
  del período del caso; se anota y no se corrige en este trabajo.

## Enfoques considerados

1. **Receta, caso resuelto y script (elegido).** Una receta para agentes, un documento con el caso
   resuelto y un script que lo regenera. No cambia la superficie de herramientas.
2. **Solo la receta.** Menos trabajo, pero no deja nada que un tercero pueda leer sin un agente, y
   no prueba que la receta produce una respuesta correcta.
3. **Una herramienta compuesta nueva.** Descartado: agranda las definiciones, cambia la superficie
   remota que el banco de elección de herramienta ya mide y mezcla cuatro procedencias en una
   respuesta.

## Qué se construye

1. **Receta `campo_en_salto`** junto a las guías existentes (`clima_de_salto`, `el_rio_en_salto`):
   qué herramientas llamar, en qué orden, con qué argumentos y cómo leer cada resultado. Se
   documenta en `docs/flujos.md`.
2. **Caso resuelto** en `docs/demo-salto.md` y su versión en inglés `docs/demo-salto.en.md`: la
   respuesta en lenguaje llano, una tabla por fuente, la procedencia de cada cifra (fuente, fecha de
   descarga, sha256) y los límites.
3. **Script `scripts/demo_salto.py`** que llama a las cuatro herramientas y escribe los dos
   documentos. El texto fijo vive en el script; las cifras salen de las respuestas.
4. **Tests sin red** con respuestas guardadas como fixtures: el script recibe quien responde las
   llamadas, de modo que el test no toca las fuentes.

## Reglas del caso

- Un promedio departamental de arrendamientos no es la tasación de un campo: solo operaciones de 10
  o más hectáreas inscriptas, monto total sobre superficie total.
- Cada cifra dice de dónde es: departamento, estación o celda modelada de unos 30 km.
- Un período sin dato se muestra como sin dato, nunca como cero. Un total anual con un día faltante
  es `null` y se informa cuántos días tiene.
- La lluvia y el precio se muestran juntos y no se correlacionan: tres años no sostienen una
  afirmación causal.
- Los precios son dólares corrientes; el caso lo dice y no los deflacta.
- Las dos estaciones de lluvia (INIA Salto Grande e INUMET Salto) se muestran por separado. Si
  difieren, se muestra la diferencia; no se promedian.

## Qué no entra

- Herramientas nuevas, cambios en el piloto remoto o en las definiciones.
- Gráficos, página web o cambios en la vitrina.
- Otros departamentos. El script puede quedar preparado para un punto y un departamento, pero el
  caso publicado es Salto.
- Publicación: sin push, sin versión, sin envío a terceros.

## Decisiones a cargo de quien implemente

- El texto exacto de la receta y del caso.
- Si INUMET entra como total anual o mensual, según la completitud que muestren 2023 a 2025.
- La forma de los fixtures.
