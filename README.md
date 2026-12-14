# mcp-uruguay

<!-- mcp-name: io.github.manusabbath-arch/mcp-uruguay -->

[![tests](https://github.com/manusabbath-arch/mcp-uruguay/actions/workflows/tests.yml/badge.svg)](https://github.com/manusabbath-arch/mcp-uruguay/actions/workflows/tests.yml)
[![PyPI](https://img.shields.io/pypi/v/mcp-uruguay)](https://pypi.org/project/mcp-uruguay/)
[![Licencia: MIT](https://img.shields.io/badge/licencia-MIT-blue)](LICENSE)

> **In English:** an MCP server that gives AI agents Uruguayan and regional public data straight
> from the primary sources: Central Bank of Uruguay rates and index units, INE consumer prices,
> wages and construction, ANCAP fuel prices, INIA and INUMET weather, Uruguay River stations and
> the national river network, OSE drinking water, government purchases, elections, Parliament,
> tax deadlines and RUT/ID validation. Read-only, and every answer carries its source and
> retrieval time. Try it without installing anything: `https://mcp.cuantocuestauruguay.com/mcp`.

Servidor [MCP](https://modelcontextprotocol.io) con **datos públicos de Uruguay y la región**,
leídos de la fuente primaria. Le da a cualquier agente de IA (Claude, o cualquier cliente MCP)
cotizaciones e índices del BCU, IPC, salarios y construcción del INE, combustibles de ANCAP, clima
de INIA e INUMET, el río Uruguay y la red nacional de ríos, agua de OSE, compras del Estado,
elecciones, Parlamento, impuestos, y validación de RUT y cédula.

Está construido sobre [uydatos](https://github.com/manusabbath-arch/uy-datos-abiertos), así que
hereda su regla: **rechazar en vez de arreglar**. Un agente que recibe un error con motivo puede
decirlo; uno que recibe un número plausible pero falso lo repite.

Otros servidores MCP con datos de Uruguay buscan en los metadatos del catálogo o atienden una sola
fuente. Este lee el archivo primario, declara sus trampas medidas y devuelve cada cifra con
`fuente` y `bajado`; las que salen de un archivo, también con el sha256 de los bytes que usó.

![Tres preguntas y sus respuestas: pesos constantes con la UI del BCU, compras del Estado en guantes y el dólar de un domingo](https://raw.githubusercontent.com/manusabbath-arch/mcp-uruguay/main/docs/demo.gif)

## Probalo en un minuto

**Sin instalar nada:** agregá `https://mcp.cuantocuestauruguay.com/mcp` como conector personalizado en
Claude, o en Claude Code:

```sh
claude mcp add --transport http uruguay https://mcp.cuantocuestauruguay.com/mcp
```

Esa instancia pública atiende doce herramientas: río, clima, agua de OSE y el catálogo de datos abiertos,
más los cálculos que no salen a la red —cédula y RUT, feriados, semana del año— y las cotizaciones e
índices —dólar, promedio mensual, pesos constantes y ajuste de alquiler— ([detalle](#servidor-remoto-http)).

**Con las 56 herramientas**, en tu máquina (hace falta [uv](https://docs.astral.sh/uv/)):

```sh
claude mcp add uruguay -- uvx mcp-uruguay
```

En Claude Desktop alcanza con abrir el `.mcpb` de la
[última Release](https://github.com/manusabbath-arch/mcp-uruguay/releases/latest). Otros clientes, en
[Instalación](#instalación).

**¿Mejora las respuestas?** Con el plugin, Claude respondió bien **24 de 24** preguntas de prueba; sin él,
con búsqueda web, **16 de 24**. Son ocho casos con un solo modelo y miden servidor y skills juntos: el
detalle y sus límites están en [`plugin/evals/README.md`](plugin/evals/README.md).

## Herramientas

| Herramienta | Qué responde | Fuente |
|---|---|---|
| `cotizacion` | Dólar (billete, cable o promedio fondo), UI, peso argentino o real de un día; si es fin de semana, dice qué día hábil usó | BCU |
| `cotizacion_mensual` | Promedio mensual (en dólares, de la serie elegida), con los días publicados y el mes en curso marcado como parcial | BCU |
| `pesos_constantes` | Lleva montos de distintos meses a pesos de un mes base, con la Unidad Indexada | BCU |
| `variacion_real` | Cuánto cambió un monto entre dos meses descontando la inflación (UI, IPC argentino o IPCA) | BCU, INDEC, IBGE |
| `ipc_argentina` | IPC nacional, base dic-2016 = 100 | INDEC |
| `ipca_brasil` | IPCA número-índice, base dic-1993 = 100 | IBGE |
| `ipc_uruguay` | IPC del total del país, base oct-2022 = 100: el último mes o un rango mensual | INE |
| `desempleo_ine` | Tasa de desempleo por área y frecuencia (mensual, trimestral o anual), con su etiqueta trimestral | INE |
| `balance_hidrico` | Balance hídrico modelado por celda de 30 km: IBH, agua en el suelo (PAD) o escurrimiento (ANR), mes a mes | INIA-GRAS |
| `remision_leche` | Litros de leche remitidos a plantas y su composición (sólidos, grasa y proteína) por mes, desde 2002 | INALE |
| `costo_construccion` | Índice del Costo de la Construcción de Vivienda (base jun-2023 = 100) por mes; `general` y `privada` empiezan en 2023 y solo `publica` llega a 1976 | INE |
| `indice_salarios` | Índice Medio de Salarios general, nominal (base jul-2008 = 100), por mes y su cociente entre dos meses | INE |
| `combustible_ancap` | Precio máximo al público de cada combustible, por mes | ANCAP |
| `paridad_combustibles` | ¿ANCAP vende por encima o por debajo de lo que costaría importar? Ex planta contra el precio de paridad de importación, sin impuestos, mes a mes, con el desglose desde el FOB | URSEA, ANCAP |
| `ventas_combustible` | Cuánto vendió ANCAP de cada combustible por mes y mercado, con los meses que la fuente no publicó | ANCAP |
| `clima` | Lluvia y temperaturas diarias en Salto desde 1970 con su anomalía, o la tendencia por década, con marcas de calidad (rango, plano, sin dato) | INIA |
| `observaciones_inumet` | Temperatura, lluvia, humedad, viento o presión de siete estaciones del país, agregada al día local (UTC-3); un día incompleto devuelve null, con marcas de calidad donde hay cotas medidas | INUMET |
| `nivel_rio` | Altura del río en una estación de la cuenca del río Uruguay, por día, y cuánto subió o bajó | CTM Salto Grande |
| `nivel_rio_comparado` | ¿El río está alto o bajo para la época? Contra los mismos días de cada año desde 2017 | CTM Salto Grande |
| `nivel_rio_ina` | Altura o caudal del río Uruguay en las escalas de Prefectura (Concordia desde 1931, Salto Grande Arriba y Abajo), con los niveles de alerta, cuántos días de atraso trae el dato y marcas de calidad de las lecturas crudas (rango, plano) | INA (Argentina) |
| `precio_hacienda` | Precio de la hacienda gorda (novillo, vaca, vaquillona, ovinos) por mes, en USD por kilo | INAC |
| `precio_tierra` | Arrendamientos o compraventas de campos por año, de todo el país o de un departamento: contratos, hectáreas, monto en USD y precio por hectárea (de operaciones de 10 o más hectáreas) | MGAP-DIEA |
| `valor_bps` | El salario mínimo nacional, la BPC, la BFC o la UR vigentes en un mes según el BPS (con cada cambio desde otro mes), con los nuevos pesos de antes de 1993 declarados | BPS |
| `bps_menu` | El menú del tablero «BPS en Cifras»: nodos con id, padre y nombre | BPS (Observatorio) |
| `bps_paneles` | Los paneles del tablero con sus bloques de indicadores | BPS (Observatorio) |
| `bps_indicador` | Un indicador del tablero por bloque: nombre, columnas y filas, con la fecha de subida del archivo | BPS (Observatorio) |
| `vencimientos_dgi` | Cuándo vence una obligación según el calendario general de la DGI: la fecha de un mes para CEDE, NO CEDE o entes, con los días que faltan y la resolución si está prorrogada, o un ordinal entero (IVA mínimo, IRPF, IMESI...) | DGI |
| `tasas_dgi` | Tasa de interés mensual de la DGI del año en curso: recargo por mora, facilidades y reducida, mes a mes | DGI |
| `ajuste_alquiler` | Cuánto queda un alquiler al ajustarlo entre dos meses por CRA, IPC, UR o URA, con los valores usados y su decreto; no elige el índice del contrato | IMPO, INE |
| `rios_del_pais` | Altura o caudal de más de cien estaciones de ríos de todo el país (Negro, Santa Lucía, Cuareim, Tacuarembó, Yí) y las reservas de agua de OSE; unos 6 días, sin historia | DINAGUA (Ministerio de Ambiente) |
| `avisos_inumet` | Los avisos meteorológicos que INUMET publica ahora, con emisión, vencimiento y texto | INUMET |
| `estaciones_cercanas` | Estaciones hidrometeorológicas de la cuenca del río Uruguay cerca de un punto | CTM Salto Grande |
| `geocodificar_direccion` | Coordenadas de una dirección o esquina, con su calidad; descarta otra calle o el centro de la localidad | IDE.uy |
| `ubicar_punto` | En qué departamento, localidad y cuenca cae un punto, con la población 2023 de la localidad: la de la capa y la oficial del Censo | INE, IDE.uy |
| `capa_geografica` | Playas, balnearios, áreas protegidas, cuencas hidrográficas, aguas navegables, lagunas y asentamientos (2014): por nombre, departamento o cercanía a un punto | DINAGUA, Ministerio de Ambiente, MTOP y PMB |
| `cercania` | Los espacios culturales de Montevideo (bibliotecas, museos, teatros, parques) más cercanos a un punto, con distancia en línea recta; solo ubicación, sin agenda ni horarios | Intendencia de Montevideo |
| `localidad` | Población oficial del Censo 2023 de una localidad, de un departamento o del país entero, separada de la población y viviendas de la capa cartográfica | INE |
| `calidad_agua` | Análisis del agua potable de OSE por localidad y trimestre desde 2017 (coliformes, E. coli, pH, turbidez, color, olor), con los límites de detección aparte de las mediciones | OSE |
| `resultados_electorales` | Nacionales 2024, balotaje 2024 y departamentales 2025: participación y votos por partido o candidato, del país o un departamento | Corte Electoral |
| `llamados_abiertos` | Licitaciones y compras del Estado que todavía reciben ofertas, con su plazo | ARCE (RSS) |
| `debida_diligencia` | Por cédula o RUT: lista PEP, registro de proveedores del Estado y sanciones de Defensa del Consumidor | SENACLAFT, ARCE, Defensa del Consumidor |
| `compras_estado` | Cuánto adjudicó el Estado en un año, en pesos, por organismo o por texto, con los mayores ítems y un aviso si uno domina el total | ARCE (OCDS) |
| `asistencia_parlamentaria` | Asistencia a sesiones del Senado o Diputados por legislatura, con un mínimo de citaciones y aviso de homónimos | Parlamento |
| `pedidos_de_informes` | Pedidos de informes de Diputados a ministerios: cuántos se contestaron por organismo, semestre y partido, con el enlace al oficio y la respuesta | Parlamento |
| `agenda_comisiones` | Citaciones de las comisiones del Parlamento, con las anuladas marcadas | Parlamento |
| `comision_parlamentaria` | Una comisión: correo para pedir audiencia, próximas citaciones con orden del día, asuntos a estudio y actas | Parlamento |
| `leyes` | Leyes promulgadas desde 1985 por texto, fecha o número, con el enlace a IMPO | Parlamento |
| `norma_impo` | Texto oficial de una norma de IMPO (leyes, decretos, resoluciones, códigos) por año y número | IMPO |
| `proyectos_parlamento` | Proyectos entrados desde 1985 por texto, legislatura o tipo | Parlamento |
| `validar_documento` | Dígito verificador de RUT o cédula | sin red |
| `semana` | Semana ISO (`W41`) de una fecha, con su lunes y su domingo | sin red |
| `feriados` | Feriados nacionales de un año (pagos, laborables y trasladados al lunes) o días hábiles de un rango, con las dos definiciones de hábil | sin red (leyes en IMPO) |
| `buscar_indicador_social` | Busca entre los ~1.260 indicadores sociales del MIDES por palabras | MIDES (Observatorio Social) |
| `indicador_social` | Un indicador social (pobreza, empleo, educación, vivienda...) con su unidad, cálculo y fuente, por dimensión y año, hasta 2024 | MIDES (Observatorio Social) |
| `buscar_datasets_catalogo` | Busca fuentes por tema, organismo, licencia y enlace | Catálogo de Datos Abiertos |
| `recursos_catalogo` | Archivos vigentes de un dataset de catalogodatos.gub.uy | Catálogo de datos abiertos |
| `filas_catalogo` | Filas de una tabla del catálogo ya cargada en su datastore, con columnas y total | Catálogo de datos abiertos (CKAN DataStore) |
| `diagnostico` | De cuándo es cada copia en caché y si está vencida | sin red |

**Todas son de solo lectura**, y así lo declaran al cliente.

## Tres preguntas para empezar

Lo más corto es pedirle al agente una de estas y mirar la respuesta. Se probaron el 2026-12-09
contra las fuentes reales y cada una dice su procedencia y su límite:

1. **«¿Cuánto equivalen 1.000 pesos de enero de 2020 en pesos de noviembre de 2026?»**
   `pesos_constantes({"2020-01": 1000}, base="2026-11")` → **1.534,80**, con la UI promedio usada
   (4,367629 → 6,703450). Es un cociente de la Unidad Indexada y no del IPC: con el IPC el número
   es otro (1.514,04), así que conviene decir en la pregunta qué índice corresponde.
2. **«¿Cuánto adjudicó el Estado en guantes en 2025 y a qué precio unitario?»**
   `compras_estado(anio=2025, buscar="guantes")` → 794 adjudicaciones y 5 grupos de precios por
   unidad y moneda; los guantes de nitrilo por UNIDAD tienen mediana 1,09 en 49 organismos. No
   compara una caja con una unidad ni imputa la modalidad que el archivo no trae.
3. **«¿Cómo viene el río en Salto?»** `nivel_rio(estacion="Salto")` → la media diaria de los
   últimos días con la fecha de bajada. El servicio no declara la unidad de la altura: no se le
   pone una.

Si la respuesta no alcanza, el servidor lo dice en vez de estimar: el error nombra el dato que
falta y el recurso `uru://trampas` lista las trampas conocidas de cada fuente.

En `validar_documento`, un documento inválido devuelve una respuesta estructurada con
`valido: false` y su `estado`. `normalizado` es texto si hay dígitos normalizados (aunque el
dígito verificador sea incorrecto), o `null` si no los hay. Un rechazo de este tipo no es
un error de ejecución del servidor.

> **Estado al 27/11/2026.** Desde la 0.16.0 responden otra vez `proyectos_parlamento` y
> `asistencia_parlamentaria`: el 403 de `parlamento.gub.uy` era la forma del `User-Agent`, no una
> caída ([diagnóstico](docs/2026-11-27-parlamento-403-es-el-user-agent.md)). `leyes` es
> **intermitente**: el sitio tarda unos 65 s en generar ese CSV y su CDN a veces corta y entrega una
> respuesta vacía, que se rechaza. El error de la herramienta lo dice y el recurso `uru://trampas`
> la lista. Seguimiento en el [issue #2](https://github.com/manusabbath-arch/mcp-uruguay/issues/2).

Cada respuesta trae dos campos para citar el dato:

- `fuente`: quién lo publica.
- `bajado`: cuándo se obtuvo la copia que se usó, en hora de Uruguay con su desplazamiento (`-03:00`).

Si para responder hubo que usar una copia que ya debía refrescarse y la fuente no respondió, la respuesta
trae además `copia_vencida: true` y un `aviso`: el dato puede estar desactualizado.

Y **todas** las herramientas agregan `procedencia`, una lista de bloques con la misma forma:

- `fuente`: la institución que publica el dato.
- `url`: una URL que permite repetir la consulta.
- `periodo`: el período que cubre el dato devuelto (`2026-01/2026-03`; un solo valor si es uno).
- `publicado`: cuándo lo publicó la fuente.
- `descargado`: cuándo se bajó la copia que se usó, en hora de Uruguay.
- `licencia`: la licencia que declara la fuente.
- `faltantes`: `{campo: motivo}` de cada campo que quedó en `null`.

Lo que no se conoce es `null` y su motivo está en `faltantes`: nunca una cadena vacía, nunca una URL o una
licencia supuesta. Si intervienen varias fuentes, hay bloques de cada una. Cuando la herramienta leyó
copias del disco, cada copia es un bloque que además trae su `archivo` (relativo a la caché), `sha256`,
`bajado` y `bytes`: con eso el número se verifica contra los bytes exactos que leyó el servidor, sin tener
que creerle. Una consulta en vivo o un cálculo local trae un solo bloque, sin esos cuatro campos.

```json
"procedencia": [
  {
    "fuente": "Banco Central del Uruguay (BCU), cotizaciones",
    "url": null,
    "periodo": "2026-10-02",
    "publicado": null,
    "descargado": "2026-10-09T20:45-03:00",
    "licencia": null,
    "faltantes": {
      "url": "el BCU se consulta por un web service SOAP (POST) en cotizaciones.bcu.gub.uy; no hay URL GET que repita la consulta",
      "publicado": "la fuente no informa su fecha de publicación en lo que este servidor lee",
      "licencia": "la fuente no declara una licencia en lo que este servidor lee; no se supone ninguna"
    },
    "archivo": "bcu/2225_2026-10.xml", "sha256": "9f2c…", "bajado": "2026-10-09T20:45-03:00", "bytes": 41233
  }
]
```

`descargado` y `bajado` valen lo mismo en un bloque con copia. Las licencias que se declaran son las que
el catálogo informa de cada dataset (medidas el 2026-12-09): «Licencia de DAG de Uruguay» en los datasets de
catalogodatos.gub.uy y «Licencia de Datos Abiertos - Uruguay» en el de OSE. El resto de las fuentes no
declara una en lo que el servidor lee, y se informa así.

```json
{
  "moneda": "USD",
  "fecha_pedida": "2026-10-04",
  "fecha_cotizacion": "2026-10-02",
  "valor_en_pesos": 40.342,
  "nota": "Se usó la cotización del 2026-10-02, último día publicado antes del 2026-10-04. ...",
  "fuente": "Banco Central del Uruguay, web service de cotizaciones (cotizaciones.bcu.gub.uy)",
  "bajado": "2026-10-09T20:45-03:00"
}
```

## Qué herramientas se publican

Cada herramienta publicada viaja en el `tools/list` de cada sesión: las 56 pesan unos 133.000 caracteres. Los
clientes con búsqueda propia (Claude Code, OpenCode) difieren esas definiciones solos y no necesitan nada.
Para los que no, o para un modelo chico, hay una superficie reducida. Se elige con variables de entorno:

| Variable | Valores | Qué hace |
|---|---|---|
| `MCP_URUGUAY_SUPERFICIE` | `completa` (por defecto) | Las 56 herramientas, cada una con su esquema, sus anotaciones y su salida tipada. |
| | `nucleo` | Las 11 de uso más frecuente, más `buscar_herramientas` y `usar_herramienta` para el resto: 13 herramientas y unos 29.600 caracteres (−71 %). |
| `MCP_URUGUAY_MODULOS` | lista separada por comas | Solo esos módulos, en cualquiera de las dos superficies: `moneda`, `combustibles`, `clima`, `rio`, `agua`, `agro`, `impuestos`, `territorio`, `estado`, `parlamento`, `utilidades`, `indicadores`, `catalogo`, `trabajo`, `sistema`. |

Por ejemplo, para un panel del litoral: `MCP_URUGUAY_SUPERFICIE=nucleo MCP_URUGUAY_MODULOS=rio,clima`.

`buscar_herramientas("cuánto sale la nafta")` devuelve la herramienta, su descripción y sus argumentos, y
`usar_herramienta(nombre, argumentos)` la ejecuta **con la misma validación, la misma procedencia y los mismos
avisos** que si estuviera publicada: no reimplementa nada, llama a la herramienta registrada. Un argumento que
la herramienta no declara es un error por los dos caminos. La búsqueda es BM25 sobre el nombre, el título, las
palabras clave y la descripción, sin tildes y sin depender de un modelo; con las 15 preguntas de `uru://elegir`
acierta en primer lugar las 15.

Un valor mal escrito en cualquiera de las dos variables corta el arranque nombrando la variable: volver
callado a la superficie completa dejaría a quien configuró `nucleo` creyendo que lo tiene.

La superficie reducida pierde, por herramienta, las anotaciones, la salida tipada y el permiso por nombre en el
cliente (se aprueba `usar_herramienta` y no `compras_estado`). Todas son de solo lectura, y por eso la superficie
completa sigue siendo la recomendada cuando el cliente sabe diferir.

## Uso en escribanías: datos públicos, no verificación registral

- Citar `fuente`, el período efectivamente usado y `bajado` o `procedencia[].descargado`.
  Una fecha de descarga no es la fecha de la cotización ni demuestra vigencia jurídica.
  Un cálculo local puede tener `descargado: null`, con el motivo en `faltantes`.
  Si aparecen `copia_vencida` o un error, se deben informar, no ocultar ni reemplazar por cero.
- `validar_documento` comprueba el dígito verificador; no identifica a una persona, no consulta
  la inscripción de una empresa y no acredita su actividad ni su situación ante DGI o BPS.
  La normalización puede completar un número corto con ceros: no equivale a una consulta registral.
- Para una conversión diaria se usan las cotizaciones de `cotizacion`, conservando la fecha de cada
  serie. El dólar puede retroceder al último día publicado y la UI tener valor del día solicitado.
  El tipo de cambio fiscal o pactado debe confirmarlo el profesional; la herramienta no lo decide.
- `serie_dolar` elige entre `billete` (por defecto, DLS. USA BILLETE, código 2225), `cable`
  (DLS. USA CABLE, 2224) y `promedio_fondo` (DLS.PROMED.FONDO, 2230), las tres que el BCU lista como
  cotizaciones interbancarias. El BCU no publica junto a ellas una definición y la herramienta no la
  supone. En los meses revisados el 2026-12-09, las tres coinciden en los de 2020 en adelante y
  `billete` difiere de las otras dos en meses de 2008 a 2018. No hay comprador y vendedor aparte:
  `TCC` y `TCV` vienen iguales en los meses revisados desde 2008, y un día antiguo en que difieren
  se rechaza en vez de elegir uno.
- `pesos_constantes` y `variacion_real` con UI usan el promedio del mes, no el valor de un día.
  El mes en curso se limita a las fechas transcurridas hasta hoy, aunque la fuente ya publique
  valores de días posteriores. No son herramientas de cálculo diario sin redondeo:
  los índices se informan con seis decimales, los importes con dos y los porcentajes con cuatro.
  La [precisión monetaria](docs/precision-monetaria.md) y el
  [corte temporal](docs/ui-cutoff.md) detallan estas reglas.
- Para una dirección, indicar `localidad` y `departamento` y confirmar `direccion_devuelta`.
  `puerta_exacta` describe la coincidencia dentro de la localidad devuelta: no prueba que sea
  el inmueble buscado, ni identifica un padrón, una titularidad o los linderos.
- `feriados` incluye ambos extremos del rango y devuelve dos definiciones de hábil. No calcula
  ferias judiciales ni plazos de un expediente, y no incorpora feriados departamentales o de
  convenios. Debe explicitarse qué contador se usó; el escribano determina el régimen aplicable.
- `leyes` cubre promulgaciones desde 1985. Un resultado vacío fuera de esa cobertura no demuestra
  ausencia de normas. El enlace a IMPO permite consultar el texto; no es una opinión sobre su
  vigencia o aplicación. La fuente puede fallar o tardar: un timeout no es una búsqueda sin resultados.

El asistente debe separar lo comprobado de lo pendiente. Identidad, representación, padrón,
titularidad, certificados registrales y situación ante DGI/BPS requieren los controles del
escribano y las fuentes registrales o autenticadas correspondientes.

## Flujos y referencias

Además de las herramientas, el servidor publica quince **prompts** (recetas que el usuario elige, con el orden
de las herramientas y lo que hay que desconfiar de cada paso) y diez **recursos** (páginas de referencia que
el cliente lee cuando las necesita). Cada prompt se genera además como Agent Skill en `plugin/skills/`
(`scripts/generar_skills.py`): la misma receta, con marcadores `<parametro>` en vez de un ejemplo fijo.

| Prompt | Qué arma |
|---|---|
| `combustible_en_pesos_constantes` | un combustible en pesos de un mismo mes, contra la paridad de importación y el volumen vendido |
| `clima_de_salto` | lluvia y temperatura de Salto desde las dos estaciones públicas, sin promediarlas |
| `el_rio_en_salto` | el río contra la misma época de otros años, con las advertencias de la unidad y de la cota |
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
| `escribania` | datos públicos para una escritura en dólares: documentos, conversión a pesos y UI del día, hábiles, inmueble, leyes y lo que queda sin verificar |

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

## Por qué estas cifras se pueden citar

Al hacer el balance del MCP oficial de data.gouv.fr, la DINUM reconoció (según Next y Alliancy) que «es muy
difícil auditar los resultados de un servidor MCP». Este servidor está hecho para que sí se pueda:

- **Rechaza en vez de arreglar.** Cada lector de `uydatos` conoce las trampas de su fuente: columnas
  invertidas, separadores decimales que cambian por localidad, una serie con meses de atraso, un id que lee
  otra red. Ante algo que no cumple, devuelve el motivo y no un número.
- **Cada respuesta dice de dónde y de cuándo** (`fuente` y `bajado`), `diagnostico` muestra qué copia de
  cada fuente se usa, y `procedencia` da el sha256 de cada copia leída: el número se verifica contra los
  bytes, no contra la palabra del servidor.
- **La exactitud se mide**: `evals/` tiene preguntas con respuesta oficial y trampas donde lo correcto es
  avisar, y las corre con y sin el servidor (ver [evals/README.md](evals/README.md)).
- **Las fuentes se miden cada semana** contra una línea de base versionada en `uydatos`: si una cambia de
  forma, se sabe antes de que una respuesta salga mal.

## No es oficial

`mcp-uruguay` es un proyecto independiente: **no es de Agesic ni de ningún organismo**. Si una cifra no
coincide con la que publica el organismo, vale la del organismo, y acá hay un error para
[reportar](https://github.com/manusabbath-arch/mcp-uruguay/issues/new).

## Instalación

**Claude Desktop, sin instalar nada más**: bajá `mcp-uruguay.mcpb` de la
[última Release](https://github.com/manusabbath-arch/mcp-uruguay/releases/latest) y abrilo con doble clic
(o arrastralo a *Configuración → Extensiones*). Claude Desktop instala Python y las dependencias por su cuenta.

Para Claude Code y otros clientes hace falta [uv](https://docs.astral.sh/uv/). No hace falta clonar nada.

**Claude Code**

```sh
claude mcp add uruguay -- uvx mcp-uruguay
```

**Otros clientes, o Claude Desktop a mano** (`claude_desktop_config.json` o el equivalente de tu cliente)

```json
{
  "mcpServers": {
    "uruguay": {
      "command": "uvx",
      "args": ["mcp-uruguay"]
    }
  }
}
```

Después, preguntale al agente cosas como:

- *"¿Cuánto valía el dólar el 4 de octubre de 2026?"*
- *"Vendí 1.200.000 pesos en septiembre de 2025 y 1.450.000 en septiembre de 2026. ¿Cuánto crecí en términos reales?"*
- *"¿Hizo más calor de lo normal en Salto en enero de 2026?"*
- *"¿El río Uruguay en Salto está alto para esta época del año?"*
- *"¿En qué departamento cae el punto -31.10, -57.30, y cuál es el pueblo más cercano?"*
- *"¿Cómo votó Salto en el balotaje de 2024?"*
- *"¿Cuánto gastó el Estado en ambulancias en 2025?"*
- *"¿Qué leyes sobre riego se aprobaron desde 2020?"*
- *"¿Cuál es la estación meteorológica más cercana a 18 de Julio y Ejido, en Montevideo?"*
- *"¿Cómo dio la turbidez del agua de OSE en Paysandú en 2025?"*
- *"¿El río en Concordia está cerca del nivel de alerta?"*

### Instalar como plugin de Claude Code

El plugin instala juntos el servidor y las skills de `plugin/skills/`. También necesita `uv`. Dentro de Claude Code:

```
/plugin marketplace add manusabbath-arch/mcp-uruguay
/plugin install uruguay
```

O en un solo paso, desde Claude Code 2.1.275: `/plugin install uruguay --marketplace manusabbath-arch/mcp-uruguay`.

Para arrancar, `/uruguay:empezar` ofrece las [tres preguntas](#tres-preguntas-para-empezar). La opción
**Módulos** es la variable `MCP_URUGUAY_MODULOS` (por ejemplo `moneda,impuestos,utilidades`); vacía, carga
todos. Se cambia desde `/plugin`.

El plugin fija la versión del servidor a la suya, así las skills y las herramientas coinciden. Se actualiza con
`claude plugin update uruguay@mcp-uruguay`.

Si ya lo habías agregado con `claude mcp add`, sacá esa copia con `claude mcp remove uruguay`: si no, quedan las
dos conectadas y cada herramienta aparece repetida.

## Caché

Lo que se baja queda en `~/.cache/mcp-uruguay`, o en la carpeta que indique la variable
`MCP_URUGUAY_CACHE`.

- **Lo cerrado no se vuelve a pedir:** un mes ya terminado del BCU no cambia.
- **Lo vivo vence:** el mes en curso a las 3 horas; el IPC, el IPCA, ANCAP y las estaciones al
  día; el clima a la semana.
- **Una descarga ilegible nunca reemplaza a una copia buena.**

En BCU, una respuesta sin publicaciones del mes en curso se guarda aparte como `*.sin-datos.xml`.
La copia canónica legible tiene prioridad aun si está vencida: se conserva su sello, se avisa
`copia_vencida` y se vuelve a consultar en el siguiente pedido si las respuestas siguen vacías.
Si la canónica es ilegible o se borra, un auxiliar aún vigente puede respaldar una respuesta
sin publicaciones. Para forzar un refresco completo del mes en curso, considerá los dos archivos
y detené los clientes que compartan esa caché antes de borrarlos. Los meses cerrados ignoran
el auxiliar. Para evitar que un vacío pise la canónica, todos los escritores deben usar la
versión que separa ambos estados.

### La primera llamada es lenta

Con la caché vacía, la primera consulta de `clima` (la serie completa de INIA, unos 57 archivos), de
`compras_estado` (un ZIP de decenas de MB) o de las herramientas del Parlamento tarda **de uno a un minuto
y medio**; medido el 16/11/2026: `clima` 81 s, `compras_estado` 88 s. Muchos clientes MCP cortan cerca de los
60 s. Las siguientes llamadas salen del disco.

Dos cosas ayudan:

- **Precalentar la caché**, una vez, después de instalar:

  ```
  uvx mcp-uruguay --precalentar
  ```

  Baja de una vez lo que tarda y dice qué pasó con cada fuente. Una fuente caída no frena a las demás.
  Termina con código 0 si todo anduvo o si solo falló lo que ya se declara caído en `guias.CAIDAS`
  (hoy, `leyes`), y con 1 si alguna otra falló.
- **Avisos de progreso.** Mientras una herramienta trabaja, el servidor manda cada 10 segundos un aviso de
  progreso. Sirve si el cliente lo muestra o reinicia su plazo con él; no todos lo hacen, y para esos
  `--precalentar` sigue siendo la salida.

## Servidor remoto (HTTP)

**Instancia pública, sin instalar nada:** `https://mcp.cuantocuestauruguay.com/mcp` (Streamable HTTP, sin
cuenta ni clave). En Claude Code: `claude mcp add --transport http uruguay https://mcp.cuantocuestauruguay.com/mcp`;
en Claude, como conector personalizado con esa URL. Publica las doce herramientas del modo remoto (abajo).

Qué registra y qué comparte el servidor público: [privacidad del servidor remoto](https://github.com/manusabbath-arch/mcp-uruguay/blob/main/docs/privacidad-servidor-remoto.md).

Para servir a varios clientes desde una máquina propia, en vez de que cada uno corra su copia por stdio:

```sh
uvx --from 'mcp-uruguay[remoto]' mcp-uruguay --remoto
```

Corre el transporte `streamable-http` del SDK de MCP en `http://127.0.0.1:8420/mcp`. Sin autenticación:
los datos son públicos y de solo lectura. Todos los clientes comparten la misma caché, así que el segundo
que pide un dato lo recibe de la copia que bajó el primero.

| Variable | Por defecto | Qué hace |
| --- | --- | --- |
| `MCP_URUGUAY_HTTP_HOST` | `127.0.0.1` | Dirección donde escucha. |
| `MCP_URUGUAY_HTTP_HOSTS_EXTRA` | *(vacío)* | Dominios propios además del `Host`: separados por coma, para cuando el proxy público redirige al proceso. |
| `MCP_URUGUAY_HTTP_PORT` | `8420` | Puerto. |
| `MCP_URUGUAY_RATE_LIMIT_POR_MIN` | `30` | Pedidos HTTP por minuto y por IP. |
| `MCP_URUGUAY_RATE_LIMIT_RAFAGA` | `5` | Pedidos seguidos permitidos antes de empezar a limitar. |

Pasado el límite responde **HTTP 429** con `Retry-After` en segundos. El límite cuenta pedidos HTTP, no
llamadas a herramientas: abrir la sesión MCP y listar herramientas también consume. Vive en la memoria de
un solo proceso; con más de un worker o réplica cada uno llevaría su cuenta. Las cubetas por IP se podan
solas (primero las vencidas, después las menos usadas) al llegar a 10.000, y un valor inválido en
cualquiera de estas variables falla al arrancar nombrando la variable y su valor.

**Ponelo detrás de un reverse proxy** (nginx, Caddy, cloudflared) que termine TLS; por eso escucha en
`127.0.0.1`. `X-Forwarded-For` solo se tiene en cuenta cuando el pedido llega desde la propia máquina
(el proxy), y se lee de derecha a izquierda salteando los saltos locales: sirve igual si el proxy
reemplaza el encabezado o le agrega (`$proxy_add_x_forwarded_for`), y lo que mande el cliente queda a
la izquierda sin usarse. Un pedido que llega directo de afuera se limita por su IP real.

El encabezado `Host` también se valida: se aceptan `localhost`, `127.0.0.1`, `[::1]`, el
`MCP_URUGUAY_HTTP_HOST` configurado y los dominios de `MCP_URUGUAY_HTTP_HOSTS_EXTRA`; cualquier otro
responde **HTTP 421** sin gastar el límite de nadie (protección contra DNS rebinding, la misma lista
que se le pasa al SDK para su control en `/mcp`).

En modo remoto se publican **doce herramientas** —`nivel_rio`, `clima`, `calidad_agua`,
`buscar_datasets_catalogo` y `recursos_catalogo` del observatorio; `validar_documento`, `feriados` y
`semana`, que son cálculo local; y `cotizacion`, `cotizacion_mensual`, `pesos_constantes` y
`ajuste_alquiler`, que salen a la red la primera vez y quedan en la caché del servidor—, sin prompts ni
recursos, y se atienden como mucho dos llamadas a la vez. `diagnostico` no está entre ellas; si se
publicara, ocultaría la carpeta de la caché porque mostraría el usuario del sistema (`EN_REMOTO` en
`servidor.py`).

El diseño (caché compartida, límite de pedidos, `diagnostico`) está en
[`docs/2026-11-18-plan-http.md`](docs/2026-11-18-plan-http.md).

Para integrarlo a un proceso hay una política escrita: [`docs/estabilidad.md`](docs/estabilidad.md)
dice qué cuenta como cambio mayor, cuánto margen tiene un parámetro antes de irse, por qué un
argumento desconocido es un error y cómo se ve la versión desde el cliente.

Para correrlo en un VPS con Docker y Caddy (TLS automático) hay una receta en
[`docs/despliegue-docker.md`](docs/despliegue-docker.md), con los archivos en `deploy/`.

## Desarrollo

Para trabajar con varias sesiones: [coordinación e integración segura](docs/sesiones-paralelas.md).
`scripts/sesiones.py` verifica el SHA antes de integrar y serializa las integraciones cooperantes.
No sustituye hooks ni impide que un programa ejecute Git directamente.

```sh
git clone https://github.com/manusabbath-arch/mcp-uruguay && cd mcp-uruguay
uv run --with pytest --with-editable . pytest            # sin red
uv run --with pytest --with-editable . pytest -m red     # contra las fuentes reales
```

Cómo está organizado: `servidor.py` registra las herramientas y cada dominio vive en su módulo de
`src/mcp_uruguay/herramientas/` (`monedas`, `combustibles`, `rio_y_clima`, `territorio`, `estado`, `agua`,
`ambiente`, `alquileres`, `impuestos`, `sinred`, y `comun` con lo que comparten). El paquete reexporta todo, así que `herramientas.cotizacion`
sigue siendo la misma función; **un test que parchee una constante interna tiene que hacerlo en el módulo
donde vive**, no en `herramientas`.

Los tests del servidor conectan un cliente MCP real en el mismo proceso. Verifican que las herramientas
existan, que todas sean de solo lectura, que un error vuelva con su motivo y que los prompts y recursos se
puedan pedir y leer. La cobertura se mide con `pytest-cov` y el CI falla si baja del 88%.

## Licencia

MIT. Usalo, adaptalo y compartilo; solo mantené el aviso de autoría.
