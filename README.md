<!-- mcp-name: io.github.manusabbath-arch/mcp-uruguay -->

<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/manusabbath-arch/mcp-uruguay/main/assets/banner-dark.svg" />
  <img alt="mcp-uruguay: datos públicos de Uruguay, leídos de la fuente primaria" src="https://raw.githubusercontent.com/manusabbath-arch/mcp-uruguay/main/assets/banner-light.svg" width="100%" />
</picture>

[![tests](https://github.com/manusabbath-arch/mcp-uruguay/actions/workflows/tests.yml/badge.svg)](https://github.com/manusabbath-arch/mcp-uruguay/actions/workflows/tests.yml)
[![PyPI](https://img.shields.io/pypi/v/mcp-uruguay)](https://pypi.org/project/mcp-uruguay/)
[![Licencia: MIT](https://img.shields.io/badge/licencia-MIT-blue)](LICENSE)
![MCP](https://img.shields.io/badge/MCP-servidor-1F6FB2)
![Solo lectura](https://img.shields.io/badge/herramientas-solo%20lectura-1F6FB2)
[![Glama](https://glama.ai/mcp/servers/manusabbath-arch/mcp-uruguay/badges/score.svg)](https://glama.ai/mcp/servers/manusabbath-arch/mcp-uruguay)

**Probalo sin instalar** · [Vitrina](https://mcp.cuantocuestauruguay.com/) · [Instalación](#instalación) · [Herramientas](#herramientas)

**Español** · [English](https://github.com/manusabbath-arch/mcp-uruguay/blob/main/README.en.md)

</div>

> **In English:** an MCP server that gives AI agents Uruguayan and regional public data straight
> from the primary sources: Central Bank of Uruguay rates and index units, INE consumer prices,
> wages and construction, ANCAP fuel prices, INIA and INUMET weather, Uruguay River stations and
> the national river network, OSE drinking water, government purchases, elections, Parliament,
> tax deadlines and RUT/ID validation. Read-only, and every answer carries its source and
> retrieval time. Try it without installing anything: `https://mcp.cuantocuestauruguay.com/mcp`.

**Datos públicos de Uruguay con procedencia verificable:** cada número trae su fuente y la hora en que
se bajó, y el que sale de un archivo trae además el sha256 de los bytes leídos.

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

Esa instancia pública atiende 23 herramientas: el paquete de agua y agro (ríos, clima, agua potable,
balance hídrico, tierra y leche), el catálogo de datos abiertos, los cálculos de calendario
—feriados y semana del año—, el ajuste de alquiler —que lee índices de IMPO e IPC del INE— y el kit
del contador —vencimientos y tasas de la DGI—, más `que_puedo_consultar`, que dice qué preguntar
según tu trabajo ([detalle](docs/remoto.md)). Las herramientas que leen datos del BCU (dólar, UI,
pesos constantes y variación real) funcionan solo con la instalación local. Sin experiencia técnica:
[Conectá mcp-uruguay](docs/conectar.md) paso a paso en Claude, ChatGPT y Mistral, y las guías para
[escribanos](docs/perfil-escribano.md) y [contadores](docs/perfil-contador.md).

**Con las 73 herramientas**, en tu máquina (hace falta [uv](https://docs.astral.sh/uv/)):

```sh
claude mcp add uruguay -- uvx mcp-uruguay
```

En Claude Desktop alcanza con abrir el `.mcpb` de la
[última Release](https://github.com/manusabbath-arch/mcp-uruguay/releases/latest). Otros clientes, en
[Instalación](#instalación).

**Desde la terminal o Hermes:** [consultá con `mcp2cli` e instalá la skill](docs/cli.md).

**¿Mejora las respuestas?** Con el plugin, Claude respondió bien **24 de 24** preguntas de prueba; sin él,
con búsqueda web, **16 de 24**. Son ocho casos con un solo modelo y miden servidor y skills juntos: el
detalle y sus límites están en [`plugin/evals/README.md`](plugin/evals/README.md).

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

`validar_documento` y el prompt `escribania` son exclusivos de la instalación local. No envíes
cédulas ni RUT al servidor remoto. En `validar_documento`, un documento inválido devuelve una respuesta estructurada con
`valido: false` y su `estado`. `normalizado` es texto si hay dígitos normalizados (aunque el
dígito verificador sea incorrecto), o `null` si no los hay. Un rechazo de este tipo no es
un error de ejecución del servidor.

> **Estado al 27/11/2026.** Desde la 0.16.0 responden otra vez `proyectos_parlamento` y
> `asistencia_parlamentaria`: el 403 de `parlamento.gub.uy` era la forma del `User-Agent`, no una
> caída ([diagnóstico](docs/2026-11-27-parlamento-403-es-el-user-agent.md)). `leyes` es
> **intermitente**: el sitio tarda unos 65 s en generar ese CSV y su CDN a veces corta y entrega una
> respuesta vacía, que se rechaza. El error de la herramienta lo dice y el recurso `uru://trampas`
> la lista. Seguimiento en el [issue #2](https://github.com/manusabbath-arch/mcp-uruguay/issues/2).

Cada respuesta trae `fuente` y `bajado` para citarla, y `procedencia` con el sha256 de cada
copia leída: el número se verifica contra los bytes. Lo que no se conoce es `null`, con su motivo
en `faltantes`. [Qué trae `procedencia`](docs/procedencia.md).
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
| `precio_racion` | Precio de raciones (aves, cerdos, terneros, lecheras) en USD por kilo a retirar de planta | Cámara Mercantil |
| `precio_tierra` | Arrendamientos o compraventas de campos por año, de todo el país o de un departamento: contratos, hectáreas, monto en USD y precio por hectárea (de operaciones de 10 o más hectáreas) | MGAP-DIEA |
| `stock_ganadero` | Existencias de vacunos y ovinos al 30 de junio, del país o de un departamento, de 2018 a 2025 | MGAP-DIEA |
| `poder_compra_leche` | Índice de poder de compra de la leche por mes, en pesos y dólares (base marzo 2014 y 2024) | INALE |
| `precio_industria_lactea` | Precio de venta de la industria por litro de leche equivalente, por destino y mes; no es el precio al productor | INALE |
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
| `adjudicaciones_recientes` | Compras adjudicadas que un organismo publicó en un rango del año en curso, con el id de cada una | ARCE (RSS) |
| `adjudicacion` | Una compra por su id: estado, monto, participantes e ítems con adjudicatario, cantidad y unidad | ARCE (detalle) |
| `proyectos_fdi` | Cartera del Fondo de Desarrollo del Interior de un departamento: estado, financiamiento y avance de obra | OPP (tablero FDI) |
| `debida_diligencia` | Por cédula o RUT: lista PEP, registro de proveedores del Estado y sanciones de Defensa del Consumidor | SENACLAFT, ARCE, Defensa del Consumidor |
| `compras_estado` | Cuánto adjudicó el Estado en un año, en pesos, por organismo o por texto, con los mayores ítems y un aviso si uno domina el total | ARCE (OCDS) |
| `compras_proveedor` | Cuánto se le adjudicó a un proveedor en un año, por organismo, desde su RUT o cédula y sin devolver su nombre | ARCE (OCDS) |
| `asistencia_parlamentaria` | Asistencia a sesiones del Senado o Diputados por legislatura, con un mínimo de citaciones y aviso de homónimos | Parlamento |
| `pedidos_de_informes` | Pedidos de informes de Diputados a ministerios: cuántos se contestaron por organismo, semestre y partido, con el enlace al oficio y la respuesta | Parlamento |
| `agenda_comisiones` | Citaciones de las comisiones del Parlamento, con las anuladas marcadas | Parlamento |
| `comision_parlamentaria` | Una comisión: correo para pedir audiencia, próximas citaciones con orden del día, asuntos a estudio y actas | Parlamento |
| `leyes` | Leyes promulgadas desde 1985 por texto, fecha o número, con el enlace a IMPO | Parlamento |
| `norma_impo` | Texto oficial de una norma de IMPO (leyes, decretos, resoluciones, códigos) por año y número | IMPO |
| `proyectos_parlamento` | Proyectos entrados desde 1985 por texto, legislatura o tipo | Parlamento |
| `validar_documento` | Dígito verificador de RUT o cédula | sin red |
| `semana` | Semana ISO (`W41`) de una fecha, con su lunes y su domingo | sin red |
| `que_puedo_consultar` | Para empezar: las herramientas de un perfil (escribano, contador, periodista o investigador) y 3 preguntas modelo | sin red |
| `feriados` | Feriados nacionales de un año (pagos, laborables y trasladados al lunes) o días hábiles de un rango, con las dos definiciones de hábil | sin red (leyes en IMPO) |
| `costo_ute` | Bandas horarias (punta, llano, valle) y costo de energía de tu CSV del portal de UTE con TRS, TRD y TRT, con los 15 feriados 2026 y los huecos del archivo | sin red (pliego 2026) |
| `buscar_indicador_social` | Busca entre los ~1.260 indicadores sociales del MIDES por palabras | MIDES (Observatorio Social) |
| `indicador_social` | Un indicador social (pobreza, empleo, educación, vivienda...) con su unidad, cálculo y fuente, por dimensión y año, hasta 2024 | MIDES (Observatorio Social) |
| `buscar_datasets_catalogo` | Busca fuentes por tema, organismo, licencia y enlace | Catálogo de Datos Abiertos |
| `recursos_catalogo` | Archivos vigentes de un dataset de catalogodatos.gub.uy | Catálogo de datos abiertos |
| `filas_catalogo` | Filas de una tabla del catálogo ya cargada en su datastore, con columnas y total | Catálogo de datos abiertos (CKAN DataStore) |
| `diagnostico` | De cuándo es cada copia en caché y si está vencida | sin red |
| `estado_fuentes` | Última descarga, último fallo, atraso y frescura de cada fuente | sin red |
| `catalogo` | Valores canónicos (estaciones, localidades, escalas, categorías, fuentes) | sin red |
| `serie` | Serie mensual o diaria de una cotización del BCU o un índice de precios | BCU / INE / INDEC / IBGE |
| `buscar_recursos` | Busca archivos (recursos) del catálogo por nombre, formato y año | Catálogo de datos abiertos |
| `vista_previa` | Esquema y primeras filas de un dataset sin bajar el archivo | Catálogo de datos abiertos (CKAN DataStore) |

**Todas son de solo lectura**, y así lo declaran al cliente.

## Qué herramientas se publican

Cada herramienta viaja en el `tools/list` de cada sesión: las 73 pesan unos 192.000 caracteres. Los clientes que difieren definiciones solos no necesitan nada; para los demás lo que se publica por defecto es el núcleo: 14 herramientas —las de uso más frecuente, `que_puedo_consultar` y las dos de búsqueda—, 41.380 caracteres, con `buscar_herramientas` y `usar_herramienta` para el resto. Se elige con `MCP_URUGUAY_SUPERFICIE` (`nucleo` por defecto; `completa` para las 73, recomendada cuando el cliente tiene búsqueda propia) y `MCP_URUGUAY_MODULOS`.

Módulos: `agro`, `agua`, `catalogo`, `clima`, `combustibles`, `estado`, `impuestos`, `indicadores`, `moneda`, `parlamento`, `rio`, `sistema`, `territorio`, `trabajo`, `utilidades`.

`buscar_herramientas` encuentra la que hace falta y `usar_herramienta` la ejecuta con la misma validación y la misma procedencia. El detalle —qué se pierde al achicar la superficie, cómo busca— está en [qué herramientas se publican](docs/superficie.md).

## Por qué estas cifras se pueden citar

Al hacer el balance del MCP oficial de data.gouv.fr, la DINUM reconoció (según Next y Alliancy) que «es muy
difícil auditar los resultados de un servidor MCP». Este servidor está hecho para que sí se pueda:

- **Rechaza en vez de arreglar.** Cada lector de `uydatos` conoce las trampas de su fuente: columnas
  invertidas, separadores decimales que cambian por localidad, una serie con meses de atraso, un id que lee
  otra red. Ante algo que no cumple, devuelve el motivo y no un número.
- **Cada respuesta dice de dónde y de cuándo** (`fuente` y `bajado`), `diagnostico` muestra qué copia de
  cada fuente se usa, y `procedencia` da el sha256 de cada copia leída: el número se verifica contra los
  bytes, no contra la palabra del servidor.
- **El número viene con su criterio de uso.** Lo que un profesional tiene que saber antes de usarlo (qué
  cotización pide la DGI, qué no prueba un dígito verificador, qué plazos no cuenta `feriados`) viaja en la
  misma respuesta, en `criterios`, con su fuente y su fecha de revisión. La lista está en
  [criterios de uso](docs/criterios.md).
- **La exactitud se mide**: `evals/` tiene preguntas con respuesta oficial y trampas donde lo correcto es
  avisar, y las corre con y sin el servidor (ver [evals/README.md](evals/README.md)).
- **Las fuentes se miden cada semana** contra una línea de base versionada en `uydatos`: si una cambia de
  forma, se sabe antes de que una respuesta salga mal.

## No es oficial

`mcp-uruguay` es un proyecto independiente: **no es de Agesic ni de ningún organismo**. Si una cifra no
coincide con la que publica el organismo, vale la del organismo, y acá hay un error para
[reportar](https://github.com/manusabbath-arch/mcp-uruguay/issues/new). No es asesoramiento
notarial, contable ni fiscal: el alcance y los límites están en el [aviso legal](AVISO-LEGAL.md), y
la licencia y frecuencia de cada fuente en [FUENTES.md](FUENTES.md). Qué es cada número (unidad, período,
si lo calculó el servidor) lo dice `contrato_datos`, descrito en [CONTRATO.md](CONTRATO.md).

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

**Cursor** (en su `mcp.json`): sirve el bloque de arriba, o la instancia pública sin instalar nada:

```json
{
  "mcpServers": {
    "uruguay": {
      "type": "http",
      "url": "https://mcp.cuantocuestauruguay.com/mcp"
    }
  }
}
```

**VS Code**

```sh
code --add-mcp '{"name":"uruguay","type":"stdio","command":"uvx","args":["mcp-uruguay"]}'
```

O la instancia pública: `code --add-mcp '{"name":"uruguay","type":"http","url":"https://mcp.cuantocuestauruguay.com/mcp"}'`.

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

## Alternativas

Hay otros servidores MCP con datos de Uruguay y conviene elegir según la pregunta. Lo que sigue sale de
sus README al 2026-12-29; salvo la fila medida, no los probamos.

| Servidor | Qué ofrece | En qué se diferencia este |
|---|---|---|
| [ine-uruguay-mcp](https://github.com/eduair94/ine-uruguay-mcp) | El catálogo de planillas del INE (342, de las cuales 228 legibles) detrás de cinco herramientas en cadena. Cita la planilla, los filtros, el período y las notas al pie. | Acá el INE son lectores directos de IPC, salarios, costo de construcción, desempleo y censo: una llamada por pregunta, con hora de descarga y sha256. No hay catálogo genérico del INE: si la planilla que buscás no es una de esas, usá el de ellos. [Medido el 2026-12-13](docs/2026-12-13-comparacion-ine.md) con cinco preguntas y una sola repetición: 5/5 con 1 llamada acá, 4/5 con 5,2 llamadas allá (la que falló fue por redondeo). |
| [cambio-uruguay](https://github.com/eduair94/cambio-uruguay) | Cotizaciones en vivo de casas de cambio y bancos, alquileres, autos usados y precios. Instancia remota sin clave. | Acá la cotización es la oficial del BCU, no la de pizarra. Para saber dónde conviene cambiar hoy, el de ellos. |
| [uruguay-mcp](https://github.com/Ellweb3/uruguay-mcp) | 84 herramientas en 17 módulos detrás de cinco meta-herramientas de descubrimiento; incluye Montevideo y transporte en tiempo real. | Acá cada herramienta se publica con su esquema de entrada y de salida, y la superficie `nucleo` hace de descubrimiento cuando hace falta. |
| [mcp-datos-uruguay](https://github.com/okfn/mcp-datos-uruguay) | Definiciones declarativas de datasets del catálogo nacional para el servidor MCP de OKFN. En etapa alfa, según su README. | Acá cada fuente tiene un lector escrito y probado contra el archivo primario. |

Si alguna fila quedó vieja o es injusta, [avisanos](https://github.com/manusabbath-arch/mcp-uruguay/issues/new/choose).

## Más

- [Contribuir](CONTRIBUTING.md): cómo reportar un dato incorrecto, proponer una fuente y mandar un cambio.
- [Procedencia](docs/procedencia.md): los campos de cada respuesta para citarla y verificarla.
- [Servidor remoto](docs/remoto.md): servirlo para varios clientes, con su proxy y su límite.
- [Staging offline](deploy/staging/README.md): verificar el piloto local sin publicar puertos ni consultar fuentes reales.
- [Escribanías](docs/escribanias.md): qué se puede afirmar en una escritura y qué no.
- [Flujos y referencias](docs/flujos.md): los 18 prompts y los 15 recursos.
- [Caché](docs/cache.md): qué vence, qué no, y por qué la primera llamada tarda. `--precalentar`
  tardó unos 11 minutos con caché fría en la [medición del 21/12/2026](https://github.com/manusabbath-arch/mcp-uruguay/issues/82)
  y devuelve 1 si falla alguna fuente que no estaba declarada caída.
- [Snapshot](docs/snapshot.md): empaquetar e instalar sin red las fuentes pesadas con sha256.
- [Desarrollo](docs/desarrollo.md): tests, organización del paquete y sesiones en paralelo.
- [Estabilidad](docs/estabilidad.md): qué cambio rompe un cliente y cuánto margen hay.
- [Despliegue](docs/despliegue-docker.md): la receta del VPS.

## Licencia

MIT. Usalo, adaptalo y compartilo; solo mantené el aviso de autoría.
