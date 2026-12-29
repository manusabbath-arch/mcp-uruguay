# Flujos y referencias: los 18 prompts y los 15 recursos

Recetas que el usuario elige, con el orden de las herramientas y lo que hay que desconfiar de cada paso, y las páginas de referencia que el cliente lee cuando las necesita.

Además de las herramientas, el servidor local publica 18 **prompts** (recetas que el usuario elige, con el orden
de las herramientas y lo que hay que desconfiar de cada paso) y quince **recursos** (páginas de referencia que
el cliente lee cuando las necesita). Cada prompt se genera además como Agent Skill en `plugin/skills/`
(`scripts/generar_skills.py`): la misma receta, con marcadores `<parametro>` en vez de un ejemplo fijo.

| Prompt | Qué arma |
|---|---|
| `combustible_en_pesos_constantes` | un combustible en pesos de un mismo mes, contra la paridad de importación y el volumen vendido |
| `clima_de_salto` | lluvia y temperatura de Salto desde las dos estaciones públicas, sin promediarlas |
| `el_rio_en_salto` | el río contra la misma época de otros años, con las advertencias de la unidad y de la cota |
| `campo_en_salto` | arrendamiento de la tierra, lluvia y agua en el suelo en Salto, cada serie con su alcance y sin relacionarlas (caso resuelto: [demo-salto.md](demo-salto.md)) |
| `compras_del_estado` | lo que el Estado adjudicó de un producto, sin dejar que un solo ítem engañe |
| `real_o_nominal` | si un monto subió o bajó descontando la inflación |
| `ajuste_de_alquiler` | un alquiler ajustado por el índice que dice el contrato, con los cuatro índices lado a lado y sin elegir |
| `ficha_de_un_departamento` | población, indicadores sociales, resultado electoral y agua de un departamento, cada bloque con su año |
| `de_una_direccion_a_sus_datos` | de una dirección a su localidad, su departamento y las estaciones cercanas |
| `el_rio_en_perspectiva` | el río Uruguay en Concordia por década, leyendo la cobertura antes de comparar |
| `un_monto_en_la_region` | el poder de compra de un monto en Uruguay, Argentina y Brasil en el mismo período |
| `participar_sobre_un_tema` | del tema a la comisión que lo estudia y a cómo pedir audiencia |
| `un_tema_en_el_parlamento` | proyectos, leyes y pedidos de informes sobre un tema |
| `verificar_una_cifra` | contrastar una afirmación con el dato oficial y responder si coincide o no es comparable |
| `dias_habiles_de_un_plazo` | los días hábiles de un rango, con las dos definiciones de hábil |
| `constancia_de_consulta` | la constancia de una consulta para un expediente: pregunta, resultado, fuente, copia, advertencias y versión |
| `escribania` | Solo en la instalación local (el remoto general ofrece los otros 17 prompts): datos públicos para una escritura en dólares: documentos, conversión a pesos y UI del día, hábiles, inmueble, leyes y lo que queda sin verificar |

| Recurso | Qué trae |
|---|---|
| `uru://trampas` | la trampa que declara cada herramienta |
| `uru://fuentes` | quién publica cada dato, como lo cita el campo `fuente` |
| `uru://inumet/estaciones` | las siete estaciones de `observaciones_inumet` |
| `uru://bcu/monedas` | qué es cada moneda que acepta `cotizacion` |
| `uru://elegir` | qué herramienta responde cada pregunta y con cuál no confundirla |
| `uru://tamano` | qué rango y qué agregación pedir, y qué tarda la primera vez |
| `uru://sin-dato` | qué significa cada forma de «no hay»: null, lista vacía, hueco, pocos días, copia vencida |
| `uru://citar` | la plantilla para citar valor, fuente y fechas |
| `uru://vecinos` | otros servidores y APIs para lo que este no cubre: estadísticas del INE, texto de leyes y jurisprudencia, BEN, macro, cotizaciones de calle, alquileres y autos, catálogo entre países y lo horario |
| `uru://glosario` | UI, IPC, ex planta, paridad, altura y caudal, votos observados, cota |

Un test falla si un prompt nombra una herramienta que ya no existe, si una herramienta queda sin su trampa,
o si una guía de referencia manda a una herramienta con un nombre viejo.

[← Volver al README](../README.md)
