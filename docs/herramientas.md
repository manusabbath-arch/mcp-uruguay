# Las herramientas del servidor

**Archivo generado. No se edita a mano**: se regenera con
`python -m mcp_uruguay.documentar`, y `tests/test_docs.py` falla si quedo viejo.


## `adjudicacion` — Detalle de una compra del Estado por su id (ARCE)

Una compra de ARCE por su id (1371708 o i492735, el de la URL de la publicación): estado de la
resolución, monto total, proveedores participantes e ítems con adjudicatario, cantidad, unidad y precio.
Avisa cuando un importe puede ser una tarifa (1 HORA, 1 MES) y no el total.

Ejemplo: `{"id":"id"}`

| parametro | tipo | obligatorio |
|---|---|---|
| `id` | `string` | si |
| `detalle` | `string` | no |

## `adjudicaciones_recientes` — Compras adjudicadas recientes de un organismo (ARCE)

Compras adjudicadas que ARCE publicó entre dos fechas (AAAA-MM-DD; por defecto, los últimos 30 días),
de un `organismo` («Intendencia de Maldonado») o `inciso`. Es el año en curso, que `compras_estado` no tiene.
Trae el `id` de cada una: el monto y el proveedor salen de `adjudicacion`. ARCE corta en 1000 y lo avisa
`truncada`. Más de `cantidad`: `desde` = `siguiente`.

Ejemplo: `{}`

| parametro | tipo | obligatorio |
|---|---|---|
| `organismo` | `string` | no |
| `inciso` | `integer` | no |
| `publicado_desde` | `string` | no |
| `publicado_hasta` | `string` | no |
| `cantidad` | `integer` | no |
| `desde` | `integer` | no |
| `detalle` | `string` | no |

## `agenda_comisiones` — Agenda de las comisiones del Parlamento

Citaciones de comisiones de senado, diputados o ambas, con las anuladas marcadas; por defecto, de hoy a
catorce días (hasta 92). `texto` busca en el nombre de la comisión; fechas AAAA-MM-DD.

Ejemplo: `{}`

| parametro | tipo | obligatorio |
|---|---|---|
| `camara` | `string` | no |
| `texto` | `string` | no |
| `desde` | `string` | no |
| `hasta` | `string` | no |
| `detalle` | `string` | no |

## `ajuste_alquiler` — Ajuste de un alquiler entre dos meses (CRA, IPC, UR o URA)

Cuánto queda un alquiler de `monto` pesos al ajustarlo de `desde` a `hasta` (AAAA-MM) por el `indice`
del contrato: cra (el coeficiente que IMPO publica para el mes del ajuste; `desde` va doce meses antes),
ipc (INE, cociente de los dos meses), ur o ura (cociente de sus valores). `hasta` acepta "ultimo" y
usa el último mes publicado de ese índice, que vuelve en `hasta`. Devuelve factor, monto ajustado,
los valores usados con su decreto y la fórmula. No elige el índice ni los meses del contrato: aplica los
que se piden. Un mes sin publicar o con un typo de la fuente se rechaza diciendo cuál; no se estima. Para
convertir montos entre meses fuera de un contrato de alquiler, `pesos_constantes`.

Ejemplo: `{"monto":20000,"desde":"2025-11","hasta":"ultimo","indice":"ipc"}`

| parametro | tipo | obligatorio |
|---|---|---|
| `monto` | `number` | si |
| `desde` | `string` | si |
| `hasta` | `string` | si |
| `indice` | `string` | no |
| `detalle` | `string` | no |

## `asistencia_parlamentaria` — Asistencia de legisladores (Parlamento)

Asistencia a sesiones del Senado o de Diputados en una legislatura (46 a 50, la actual): menor y mayor
asistencia entre quienes tuvieron al menos `minimo_citaciones` (para no comparar suplentes con dos citaciones),
y las filas que contienen `nombre`. Avisa de nombres repetidos, que pueden ser homónimos.

Ejemplo: `{"camara":"senado"}`

| parametro | tipo | obligatorio |
|---|---|---|
| `camara` | `string` | si |
| `legislatura` | `integer` | no |
| `nombre` | `string` | no |
| `minimo_citaciones` | `integer` | no |
| `cantidad` | `integer` | no |
| `detalle` | `string` | no |

## `avisos_inumet` — Avisos meteorológicos vigentes de INUMET

Los avisos meteorológicos que INUMET publica ahora (tormentas, viento, calor, frío), con fecha de
emisión, vencimiento, si siguen vigentes y el texto. Por defecto trae solo los vigentes; con
`incluir_vencidos=true` suma los vencidos (con `vigente: false`) para consultar el histórico reciente.
Sin histórico largo. Una lista vacía es lo que publica el sitio, no una garantía de buen tiempo; no
reemplaza el aviso oficial.

Ejemplo: `{"incluir_vencidos":false}`

| parametro | tipo | obligatorio |
|---|---|---|
| `incluir_vencidos` | `boolean` | no |
| `detalle` | `string` | no |

## `balance_hidrico` — Balance hídrico por celda de 30 km (INIA-GRAS)

El balance hídrico de una pastura que modela INIA-GRAS en la celda de unos 30 km más cercana a
(`lat`, `lon`), mes a mes: ibh (evapotranspiración real sobre potencial, 0 a 100), anr (escurrimiento y
excesos, mm) o pad (agua disponible en el suelo, 0 a 100). Es un modelo, no una medición; la fuente no
declara umbrales de sequía. `anio` por defecto es el último cerrado; el año en curso se pide explícito y
trae solo los meses cerrados. Para lluvia y temperatura de una estación:
`clima`.

Ejemplo: `{"lat":-31.39,"lon":-57.96,"variable":"ibh","anio":2025}`

| parametro | tipo | obligatorio |
|---|---|---|
| `lat` | `number` | si |
| `lon` | `number` | si |
| `variable` | `string` | no |
| `anio` | `integer` | no |
| `detalle` | `string` | no |

## `bps_indicador` — Indicador del Observatorio del BPS por bloque

El indicador de un bloque del tablero «BPS en Cifras»: nombre, descripción, columnas y filas tal
como las publica (valores heterogéneos, sin convertir), la fecha de subida del archivo fuente y los
filtros que ofrece. Una lista vacía no es un error: es un bloque sin datos (medido: 16 de los 118
bloques de los paneles responden). `pagina` no siempre pagina. No calcula ni agrega: devuelve la
tabla del tablero.

Ejemplo: `{"bloque":1}`

| parametro | tipo | obligatorio |
|---|---|---|
| `bloque` | `integer` | si |
| `pagina` | `integer` | no |
| `detalle` | `string` | no |

## `bps_menu` — Menú del Observatorio del BPS

El menú del tablero «BPS en Cifras»: 91 nodos con id, padre, orden y nombre (algunos con path).
Trae días conmemorativos y nodos de prueba, que no se filtran. Los nombres son del sitio, no un
índice de indicadores: los indicadores se consultan por bloque con `bps_indicador`.

Ejemplo: `{}`

| parametro | tipo | obligatorio |
|---|---|---|
| `detalle` | `string` | no |

## `bps_paneles` — Paneles del Observatorio del BPS

Los paneles del tablero «BPS en Cifras» con sus bloques (ids enteros). La mayoría de esos bloques
no publica datos: `bps_indicador` lo dice con encontrado=false y no inventa filas.

Ejemplo: `{}`

| parametro | tipo | obligatorio |
|---|---|---|
| `detalle` | `string` | no |

## `buscar_datasets_catalogo` — Buscar datasets del catalogo de Uruguay

Encuentra fuentes por tema en el catalogo nacional CKAN. Devuelve fichas y licencias, no cifras.
Los archivos de una ficha los lista recursos_catalogo; las cifras, la herramienta del tema. Para buscar
archivos sueltos en todo el catálogo, `buscar_recursos`.

Ejemplo: `{"consulta":"salud","limite":5}`

| parametro | tipo | obligatorio |
|---|---|---|
| `consulta` | `string` | si |
| `limite` | `integer` | no |
| `pagina` | `integer` | no |
| `detalle` | `string` | no |

## `buscar_indicador_social` — Buscar indicadores sociales del MIDES

Busca entre los ~1.260 indicadores sociales del Observatorio Social del MIDES (pobreza, empleo,
desempleo, educación, vivienda, salud, ingresos, cuidados, juventud, personas mayores, censos...) por
palabras, sin tildes. Devuelve los nombres para pasar a indicador_social. Para un departamento,
incluir la palabra 'departamento' (por ejemplo 'pobreza departamento').

Ejemplo: `{"texto":"pobreza"}`

| parametro | tipo | obligatorio |
|---|---|---|
| `texto` | `string` | si |
| `cantidad` | `integer` | no |
| `detalle` | `string` | no |

## `buscar_recursos` — Buscar archivos (recursos) del catálogo de Uruguay

Busca a nivel de archivo en el catálogo nacional CKAN: nombre del recurso, dataset, formato, año, URL.
`formato` filtra por extensión (csv, xlsx, pdf...). Para ver el esquema y unas filas sin bajar el archivo,
usar `vista_previa(dataset)`. Para los archivos vigentes de un dataset ya conocido, `recursos_catalogo`.

Ejemplo: `{"consulta":"salud"}`

| parametro | tipo | obligatorio |
|---|---|---|
| `consulta` | `string` | si |
| `formato` | `string` | no |
| `limite` | `integer` | no |
| `pagina` | `integer` | no |
| `detalle` | `string` | no |

## `calidad_agua` — Calidad del agua potable de OSE por localidad

Los análisis de laboratorio con que OSE controla el agua potable, por localidad y trimestre,
desde 2017: coliformes totales y Escherichia coli (presencia o ausencia), pH, turbidez (NTU), color
verdadero (UC) y olor.

Sin `localidad`, la lista de localidades con su departamento. Con `localidad`, cada trimestre con la
cantidad de muestras y, por parámetro, cuántos análisis fueron mediciones y cuántos límites de
detección (`<5`), con el mínimo y el máximo de las mediciones. `parametro` filtra uno (por ejemplo
`turbidez`); `desde`/`hasta` son AAAA o AAAA-Tn (por ejemplo 2024-T3). No dice si el agua cumple la
norma: informa lo que OSE publicó. La primera consulta baja unos 122 MB y tarda.

Ejemplo: `{"localidad":"Salto","parametro":"turbidez","desde":"2025-T1","hasta":"2025-T4"}`

| parametro | tipo | obligatorio |
|---|---|---|
| `localidad` | `string` | no |
| `parametro` | `string` | no |
| `desde` | `string` | no |
| `hasta` | `string` | no |
| `detalle` | `string` | no |

## `capa_geografica` — Playas, cuencas, áreas protegidas y otras capas geográficas

Lista lugares de una capa oficial: playas, balnearios (`planos_balnearios`), áreas protegidas, cuencas
hidrográficas (nivel 1, la más grande, a 5), cursos de agua navegables, lagunas públicas y asentamientos
irregulares (foto de 2014). Filtra por parte del `nombre` o por `departamento` (playas, balnearios y
asentamientos). Con `lat` y `lon`, ordena del más cercano al más lejano y dice si el punto está adentro.

Ejemplo: `{"capa":"playas"}`

| parametro | tipo | obligatorio |
|---|---|---|
| `capa` | `string` | si |
| `nombre` | `string` | no |
| `departamento` | `string` | no |
| `lat` | `number | null` | no |
| `lon` | `number | null` | no |
| `cantidad` | `integer` | no |
| `detalle` | `string` | no |

## `catalogo` — Catálogo de valores canónicos

Valores canónicos para pasar a otras herramientas: estaciones_ctm (nivel_rio), localidades_ose
(calidad_agua), escalas_ina (nivel_rio_ina), categorias_hacienda (precio_hacienda) o datasets (las
fuentes que declara este servidor). Lee la copia local; localidades_ose y estaciones_ctm pueden
bajar datos la primera vez.

Ejemplo: `{"tipo":"estaciones_ctm"}`

| parametro | tipo | obligatorio |
|---|---|---|
| `tipo` | `string` | no |
| `detalle` | `string` | no |

## `cercania` — Lo más cercano a un punto de Montevideo

Los espacios culturales de Montevideo (bibliotecas, museos, teatros, parques) más cercanos a un punto,
con distancia en línea recta y dirección. `tipo` filtra (Biblioteca, Museo, Teatro, Parque...): sin él,
casi todo lo cercano son espacios descentralizados. Solo ubicación: no hay agenda ni horarios. Para pasar
de una dirección a un punto, usar geocodificar_direccion.

Ejemplo: `{"lat":-31.39,"lon":-57.96}`

| parametro | tipo | obligatorio |
|---|---|---|
| `lat` | `number` | si |
| `lon` | `number` | si |
| `capa` | `string` | no |
| `tipo` | `string | null` | no |
| `cantidad` | `integer` | no |
| `detalle` | `string` | no |

## `clima` — Clima en Salto Grande (INIA)

Clima de la estacion INIA Salto Grande, la misma serie desde 1970.

Sin fechas: la tendencia de las medias anuales de la máxima y de la mínima, en grados Celsius por decada,
cada una con su error estandar. Con `desde` y `hasta` (AAAA-MM-DD, hasta 400 dias): la lluvia y las
temperaturas maxima y minima de cada dia, con la anomalia respecto de la normal 1971-2025. Con `agregacion`
`mes` (desde y hasta en AAAA-MM) o `anio` (AAAA): una fila por periodo con la lluvia sumada y la
temperatura promediada —la lluvia no se promedia ni la temperatura se suma—, y la lluvia en null
si al periodo le falta un dia. Una fecha sola completa el rango.

Ejemplo: `{"desde":"2026-11-01","hasta":"2026-11-30","agregacion":"dia"}`

| parametro | tipo | obligatorio |
|---|---|---|
| `desde` | `string` | no |
| `hasta` | `string` | no |
| `agregacion` | `string` | no |
| `detalle` | `string` | no |

## `combustible_ancap` — Precios de combustibles de ANCAP

Precio máximo al público, con IVA, de los combustibles de ANCAP fijado por el Poder Ejecutivo.
Sin `producto`, lista los productos. Acepta nafta, súper, gasoil o supergás si coinciden con uno solo.
Con `producto`, la serie mensual; con `anio` y `mes`, ese mes.

Ejemplo: `{"producto":"GASOIL 50-S","anio":2026,"mes":11}`

| parametro | tipo | obligatorio |
|---|---|---|
| `producto` | `string | null` | no |
| `anio` | `integer | null` | no |
| `mes` | `integer | null` | no |
| `detalle` | `string` | no |

## `comision_parlamentaria` — Una comisión del Parlamento: cómo participar, qué estudia y qué trató

De una comisión vigente (código o nombre; `camara` senado o diputados): correo para pedir audiencia, días de
reunión, próximas citaciones con orden del día, asuntos a estudio y las últimas `actas`. `texto` filtra asuntos
y actas. A quién recibió está en texto libre: que no aparezca no prueba que no lo haya recibido.

Ejemplo: `{"comision":"salud","camara":"diputados"}`

| parametro | tipo | obligatorio |
|---|---|---|
| `comision` | `string` | si |
| `camara` | `string` | si |
| `texto` | `string` | no |
| `actas` | `integer` | no |
| `detalle` | `string` | no |

## `compras_estado` — Compras del Estado (ARCE)

Cuánto adjudicó el Estado uruguayo en un año, en pesos, con los organismos que más compraron y
los mayores ítems. Filtros: `organismo` («Intendencia de Salto»), `buscar` en los ítems («ambulancia»;
trae precios unitarios por unidad), `modalidad` («Compra Directa») y `rubro`, el código del catálogo de
la ARCE (7570 son neumáticos; va por prefijo). 2 de cada 3 adjudicaciones no traen modalidad
(sin_modalidad) y 1 de cada 7 ítems no trae catálogo, así que `rubro` lo deja afuera y lo dice.
Monedas a pesos con la cotización del día. Avisa si un ítem domina el total, porque hay registros
imposibles, y devuelve `total_depurado`, el total sin los registros imposibles (un ítem en pesos que
vale más de diez veces el resto del año de su comprador) ni las copias que la ARCE publicó con otro
ocid (`posibles_duplicados`, cada una con el ocid del que es copia). Pesar el 20 % solo avisa.
`senales` dice qué parte del importe se llevan los 1, 5 y 10 mayores proveedores (sin nombres ni
documentos) y cuántos procesos no traen modalidad, organismo por organismo (el ranking) y en total;
`avisos` trae cada aviso con su código y su `ocid`.
La primera consulta de un año baja ~30 MB y tarda.

Ejemplo: `{"anio":2025}`

| parametro | tipo | obligatorio |
|---|---|---|
| `anio` | `integer` | si |
| `organismo` | `string` | no |
| `buscar` | `string` | no |
| `cantidad` | `integer` | no |
| `modalidad` | `string` | no |
| `rubro` | `string` | no |
| `detalle` | `string` | no |

## `compras_proveedor` — Compras de un proveedor (ARCE)

Cuánto se le adjudicó a un proveedor en un año, por organismo. Se entra por `documento` (RUT o cédula,
que ponés vos) o por `ocid` (una adjudicación del archivo): las dos dan los mismos agregados y ninguna
devuelve el nombre. Con `ocid` sirve para ver si el mismo proveedor aparece en otros organismos. Con
`organismo`, agrega qué parte del importe de ese organismo es suya (convierte el organismo entero).
Rechaza con motivo un documento que no figure: no es «no vendió». Si es una persona física, lo que le
vendió al Estado es un dato personal.

Ejemplo: `{"anio":2026}`

| parametro | tipo | obligatorio |
|---|---|---|
| `anio` | `integer` | si |
| `documento` | `string` | no |
| `organismo` | `string` | no |
| `cantidad` | `integer` | no |
| `ocid` | `string` | no |
| `detalle` | `string` | no |

## `costo_construccion` — Costo de la construcción (ICCV) del INE: índice mensual

Índice del Costo de la Construcción de Vivienda (INE), base junio 2023 = 100, entre dos meses AAAA-MM;
sin fechas, los últimos 13. `general` y `privada` empiezan en junio de 2023; `publica` llega a 1976 y es
la única serie larga. Con los dos extremos, `factor` y `variacion_pct` entre ellos. Devuelve el índice, no
la inflación. Para actualizar un alquiler: `ajuste_alquiler`.

Ejemplo: `{}`

| parametro | tipo | obligatorio |
|---|---|---|
| `serie` | `string` | no |
| `desde` | `string` | no |
| `hasta` | `string` | no |
| `detalle` | `string` | no |

## `costo_ute` — Bandas y costo de energía de UTE desde el CSV del portal

Bandas horarias (punta, llano, valle) y costo de energía de tu consumo de UTE, sin red.
`consumo_csv` es el CSV que exporta el portal de UTE (Curva de Consumo, período de 1 hora), pegado
tal cual. Devuelve los kWh por banda y el costo de energía con las tres tarifas residenciales
(TRS, TRD y TRT: pliego 2026 sin IVA, IVA 22 %, cargo fijo y potencia informados aparte), los 15
feriados 2026 sin punta y los huecos del archivo. `punta_inicio`: 17, 18 (por omisión, el de UTE)
o 19. Solo hay edición 2026.

Ejemplo: `{"consumo_csv":"Fecha Hora;Energia Activa Entrante kWh;Tipo de medida;Energia Reactiva - Q1 kVArh;Tipo de medida\n13-02-2026 00:00:00;0,50;Real;0;Real\n"}`

| parametro | tipo | obligatorio |
|---|---|---|
| `consumo_csv` | `string` | si |
| `punta_inicio` | `integer` | no |
| `detalle` | `string` | no |

## `cotizacion` — Cotización del BCU de un día

Cotización oficial del Banco Central del Uruguay, en pesos uruguayos, para una fecha AAAA-MM-DD.
Para el promedio de un mes, `cotizacion_mensual`; para la serie de cualquier cotización o índice, `serie`.

Monedas: USD (dólar billete), UI (Unidad Indexada), ARS (peso argentino billete), BRL (real billete).
`serie_dolar` (solo USD) elige la serie interbancaria del BCU; no hay comprador y vendedor aparte.
Fines de semana y feriados no tienen publicación: con hacia_atras=true se usa el último día hábil
previo (hasta 7 días) y la respuesta dice qué día se usó. La cotización del día se publica durante la
mañana: si todavía no está, la respuesta lo dice en vez de darla por faltante.

Ejemplo: `{"moneda":"USD","fecha":"2026-12-17"}`

| parametro | tipo | obligatorio |
|---|---|---|
| `moneda` | `string` | si |
| `fecha` | `string` | si |
| `hacia_atras` | `boolean` | no |
| `serie_dolar` | `string` | no |
| `detalle` | `string` | no |

## `cotizacion_mensual` — Promedio mensual de una cotización del BCU

Promedio mensual de una cotización del BCU entre dos meses AAAA-MM (hasta 240 meses), con la
cantidad de días publicados de cada mes. El mes en curso viene marcado como incompleto. `serie_dolar` como
en cotizacion. Para un día, `cotizacion`; para los índices y otras series, `serie`.

Ejemplo: `{"moneda":"USD","desde":"2026-01","hasta":"2026-12"}`

| parametro | tipo | obligatorio |
|---|---|---|
| `moneda` | `string` | si |
| `desde` | `string` | si |
| `hasta` | `string` | si |
| `serie_dolar` | `string` | no |
| `detalle` | `string` | no |

## `debida_diligencia` — Debida diligencia por cédula o RUT: PEP, proveedor del Estado y sanciones

De una cédula o un RUT (con o sin puntos): si figura en la lista PEP de SENACLAFT (solo cédula), en el
registro de proveedores del Estado y, si es RUT, en las sanciones de Defensa del Consumidor. Son datos
personales: consultá solo a las partes de la operación. `figura: null` es «no se sabe» (mirá `motivo`), no «no».
Casi todas las sanciones traen el RUT ilegible: con `razon_social` (solo con RUT) se listan aparte las que
coinciden por nombre, que no prueban que sean de ese RUT.

Ejemplo: `{"documento":"1.234.567-2"}`

| parametro | tipo | obligatorio |
|---|---|---|
| `documento` | `string` | si |
| `razon_social` | `string` | no |
| `detalle` | `string` | no |

## `desempleo_ine` — Tasa de desempleo del INE por área

Tasa de desempleo de la ECH (INE) por área y frecuencia. Sin fechas, el último período publicado;
con `desde` y `hasta`, el rango inclusivo con la forma de la frecuencia: AAAA-MM, AAAA-T# o AAAA.
No mezcla el mes con el trimestre ni con el total anual.

Ejemplo: `{}`

| parametro | tipo | obligatorio |
|---|---|---|
| `zona` | `string` | no |
| `periodicidad` | `string` | no |
| `desde` | `string` | no |
| `hasta` | `string` | no |
| `detalle` | `string` | no |

## `diagnostico` — Que copia de cada fuente se esta usando

Que copia de cada fuente esta cacheada en esta maquina, agrupada por fuente: de cuando es, cuanto
pesa y hasta que fecha llega el dato cuando el nombre del archivo lo dice (el mes del BCU). En el resto
`ultimo_dato` va en null con el motivo: la fecha de la copia no es la del dato. Trae la `version` del
servidor. Sirve para saber si un numero viejo viene de una copia vieja. No sale a la red.
Con `archivos=true`, la lista de cada archivo; `fuentes` ya dice cuantos tiene cada una.
Con `consultar_version=true`, le pregunta a PyPI la ultima version publicada (esa consulta sale a la
red) y deja `version_publicada` y `actualizada`: es la unica forma de saber si esta viejo.

Ejemplo: `{}`

| parametro | tipo | obligatorio |
|---|---|---|
| `archivos` | `boolean` | no |
| `consultar_version` | `boolean` | no |
| `detalle` | `string` | no |

## `estaciones_cercanas` — Estaciones hidrometeorológicas cercanas (Salto Grande)

Estaciones de la red de la Comisión Técnica Mixta de Salto Grande (cuenca del río Uruguay, las dos
orillas) más cercanas a un punto, con las variables que publica cada una y su último dato. Acepta
`lat`/`lon` o un nombre: `localidad` (o `departamento`, que usa su capital) se resuelve con la capa
del INE y la respuesta dice en `lugar` qué punto se usó. El nivel de una estación se consulta con
`nivel_rio`.

Ejemplo: `{"localidad":"Salto","cantidad":5}`

| parametro | tipo | obligatorio |
|---|---|---|
| `lat` | `number | null` | no |
| `lon` | `number | null` | no |
| `cantidad` | `integer` | no |
| `localidad` | `string` | no |
| `departamento` | `string` | no |
| `detalle` | `string` | no |

## `estado_fuentes` — Estado de las fuentes y su frescura

Estado de cada fuente sin salir a la red: última descarga, último intento fallido, días de
atraso de la copia, si hay copia en disco, tamaño, umbral de frescura y si está desactualizada.
Sirve para saber por qué una respuesta trae `copia_vencida` o para distinguir una fuente caída
de una que todavía no se pidió en esta máquina. No consulta las fuentes: el último intento
fallido sale de los errores anotados en la caché.

Ejemplo: `{}`

| parametro | tipo | obligatorio |
|---|---|---|
| `detalle` | `string` | no |

## `feriados` — Feriados de Uruguay y días hábiles

Feriados nacionales de Uruguay, sin red: con `anio`, los del año y su tipo (pago o laborable)
con el día al que se trasladan; con `desde` y `hasta`, los días hábiles del rango con las dos
definiciones de hábil; `fecha` es atajo para un solo día. También acepta fechas relativas
(`hoy`, `ayer`) y `ultimo_habil`. Una de las formas, no ninguna.

Ejemplo: `{"anio":2026}`

| parametro | tipo | obligatorio |
|---|---|---|
| `anio` | `integer | null` | no |
| `desde` | `string` | no |
| `hasta` | `string` | no |
| `fecha` | `string` | no |
| `detalle` | `string` | no |

## `filas_catalogo` — Filas de una tabla del catálogo ya cargada en su datastore

Consulta las filas de un recurso del catálogo que CKAN cargó en su datastore (el id sale de
recursos_catalogo). Es la copia que el catálogo cargó de un archivo, no el archivo original: puede no
estar al día. Los valores vuelven como texto, `total` cuenta la fila de encabezado y `filtros` compara
texto exacto. No todos los recursos están en el datastore: si el recurso no está, el catálogo lo rechaza.

Ejemplo: `{"recurso":"0"}`

| parametro | tipo | obligatorio |
|---|---|---|
| `recurso` | `string` | si |
| `limite` | `integer` | no |
| `desde` | `integer` | no |
| `filtros` | `object | null` | no |
| `detalle` | `string` | no |

## `geocodificar_direccion` — Geocodificar una dirección de Uruguay (IDE.uy)

Coordenadas (lat, lon) de una dirección o esquina de Uruguay con la API oficial de IDE.uy, con la
calidad del resultado: puerta exacta, puerta aproximada, esquina o centro de calle. Si la API devuelve
otra calle, el centro de la localidad o una esquina que aparece en varias localidades, no se da
coordenada. Pasar localidad y departamento mejora mucho el resultado. Esquinas: '18 de Julio y Ejido' o
'Artigas esq. Solari'.

Ejemplo: `{"direccion":"18 de Julio 1234","localidad":"Salto"}`

| parametro | tipo | obligatorio |
|---|---|---|
| `direccion` | `string` | si |
| `localidad` | `string` | no |
| `departamento` | `string` | no |
| `detalle` | `string` | no |

## `indicador_social` — Un indicador social del MIDES, con su ficha

Lee un indicador del Observatorio Social del MIDES (el nombre sale de buscar_indicador_social):
título, unidad, forma de cálculo, fuente del dato (casi siempre la Encuesta Continua de Hogares del
INE) y la tabla por dimensión y período, con datos hasta 2023-2024. `filtro` deja solo las filas con
esos valores de dimensión, separados por coma (por ejemplo 'Salto' o 'Mujeres,Pobre'). Leer los
`avisos`: filas de total mezcladas, mapas que muestran un solo año (`parcial`), y una ficha que no
coincide con la tabla.

Ejemplo: `{"indicador":"tasa-empleo-segun-departamento-total-pais"}`

| parametro | tipo | obligatorio |
|---|---|---|
| `indicador` | `string` | si |
| `filtro` | `string` | no |
| `detalle` | `string` | no |

## `indice_salarios` — Índice Medio de Salarios (IMS) del INE: mensual, nominal

Salarios nominales de Uruguay (INE), base julio 2008 = 100, entre dos meses AAAA-MM; sin fechas, los
últimos 13. Con los dos extremos, `factor` y `variacion_pct` entre ellos. No descuenta la inflación: el
índice real es otra planilla. Para el salario mínimo o la BPC: `valor_bps`.

Ejemplo: `{}`

| parametro | tipo | obligatorio |
|---|---|---|
| `desde` | `string` | no |
| `hasta` | `string` | no |
| `detalle` | `string` | no |

## `ipc_argentina` — IPC de Argentina (INDEC)

Índice de precios al consumidor nacional de Argentina, base dic-2016 = 100, entre dos meses AAAA-MM.
Devuelve el índice, no la inflación.

Ejemplo: `{"desde":"2025-01","hasta":"2026-11"}`

| parametro | tipo | obligatorio |
|---|---|---|
| `desde` | `string` | si |
| `hasta` | `string` | si |
| `detalle` | `string` | no |

## `ipc_uruguay` — IPC del Uruguay (INE): índice mensual

Índice de precios al consumo del total del país (INE), base octubre 2022 = 100, entre dos meses
AAAA-MM. Sin fechas, el último mes publicado. Devuelve el índice, no la inflación. La serie de cualquier
índice o cotización se pide con `serie`.

Ejemplo: `{"desde":"2025-01","hasta":"2026-11"}`

| parametro | tipo | obligatorio |
|---|---|---|
| `desde` | `string` | no |
| `hasta` | `string` | no |
| `detalle` | `string` | no |

## `ipca_brasil` — IPCA de Brasil (IBGE)

IPCA de Brasil como número-índice (base dic-1993 = 100), entre dos meses AAAA-MM.
Devuelve el índice, no la inflación.

Ejemplo: `{"desde":"2025-01","hasta":"2026-11"}`

| parametro | tipo | obligatorio |
|---|---|---|
| `desde` | `string` | si |
| `hasta` | `string` | si |
| `detalle` | `string` | no |

## `leyes` — Leyes promulgadas (Parlamento)

Leyes promulgadas desde 1985: por texto del título (sin importar tildes), por rango de fechas AAAA-MM-DD o
por número. Devuelve el enlace al texto actualizado en IMPO.

Ejemplo: `{"desde":"2025-01-01","hasta":"2025-12-31"}`

| parametro | tipo | obligatorio |
|---|---|---|
| `buscar` | `string` | no |
| `desde` | `string` | no |
| `hasta` | `string` | no |
| `numero` | `integer | null` | no |
| `cantidad` | `integer` | no |
| `detalle` | `string` | no |

## `llamados_abiertos` — Llamados de compras del Estado que todavía reciben ofertas (ARCE)

Licitaciones y compras directas con plazo sin vencer, la que cierra primero adelante. `organismo` es el
comprador entero («Intendencia de Paysandú», sin tildes da igual); `texto` busca en título y objeto, y
«Artigas» trae también la Avenida Artigas de otro departamento. `inciso` es el número del organismo (0,
todos); `cierra_antes` es AAAA-MM-DD. Más de `cantidad`: seguir con `desde` = `siguiente`. Para lo ya
adjudicado, `compras_estado`.

Ejemplo: `{}`

| parametro | tipo | obligatorio |
|---|---|---|
| `texto` | `string` | no |
| `inciso` | `integer` | no |
| `cierra_antes` | `string` | no |
| `cantidad` | `integer` | no |
| `organismo` | `string` | no |
| `desde` | `integer` | no |
| `detalle` | `string` | no |

## `localidad` — Población y viviendas de una localidad (INE)

Población oficial del Censo 2023 (INE) y viviendas de una localidad uruguaya, y la población
oficial de su departamento. Por nombre (sin importar tildes); si existe en más de un departamento,
devuelve todas y `departamento` desambigua. Solo con `departamento`, lista sus localidades de mayor
a menor población (hasta `cantidad`). Sin argumentos, el país: `poblacion_oficial_total`, los 19
departamentos y las localidades más pobladas.

Ejemplo: `{"nombre":"Salto"}`

| parametro | tipo | obligatorio |
|---|---|---|
| `nombre` | `string` | no |
| `departamento` | `string` | no |
| `cantidad` | `integer` | no |
| `detalle` | `string` | no |

## `nivel_rio` — Nivel del río en una estación de Salto Grande

Altura del río (H) en una estación de la Comisión Técnica Mixta de Salto Grande, resumida por día
(mínimo, media y máximo), con la última lectura y cuánto subió o bajó en el período. Lecturas cada 15
minutos. `estacion` es el nombre o el id (por defecto Salto); `desde`/`hasta` AAAA-MM-DD, hasta 92 días,
por defecto los últimos 14. Para encontrar una estación cerca de un lugar, usar estaciones_cercanas. ¿Alto
o bajo para la época? `nivel_rio_comparado`. Las escalas de Prefectura (INA), `nivel_rio_ina`.

Ejemplo: `{"estacion":"Salto","desde":"2026-12-01","hasta":"2026-12-10"}`

| parametro | tipo | obligatorio |
|---|---|---|
| `estacion` | `string` | no |
| `desde` | `string` | no |
| `hasta` | `string` | no |
| `detalle` | `string` | no |

## `nivel_rio_comparado` — Nivel del río comparado con años anteriores

¿El río está alto o bajo para la época? Media de la altura en los últimos `dias` (1 a 31) hasta
`hasta` (por defecto hoy), comparada con los mismos días de cada año desde 2017, y en qué lugar queda.
Los años con pocas lecturas se excluyen y se listan. La primera consulta puede tardar. El nivel de un día
está en `nivel_rio`; las escalas de Prefectura, en `nivel_rio_ina`.

Ejemplo: `{"estacion":"Salto","dias":7}`

| parametro | tipo | obligatorio |
|---|---|---|
| `estacion` | `string` | no |
| `dias` | `integer` | no |
| `hasta` | `string` | no |
| `detalle` | `string` | no |

## `nivel_rio_ina` — Nivel y caudal del río Uruguay en las escalas de Prefectura (INA)

Altura (H, en metros) o caudal (Q, en m³/s) del río Uruguay en las escalas de Prefectura Naval
Argentina que publica el sistema de alerta del INA: Concordia (frente a Salto, desde 1931) y Salto
Grande Arriba y Abajo (la represa). Con H trae los niveles de alerta, evacuación y aguas bajas (m).

`desde`/`hasta` AAAA-MM-DD, por defecto los últimos 30 días. `agregacion`: diaria, mensual, anual o
decadal; vacía, diaria hasta 400 días, mensual hasta 30 años y anual más allá. Una respuesta
demasiado grande se rechaza diciendo cuál pedir. Cada punto trae mínimo y máximo de las lecturas y la
media de las medias diarias. `cobertura` lista los huecos y los días con dato por período (por mes si
es diaria); no se rellena nada. La cadencia no es fija y la fuente no declara unidades. `calidad`
marca lecturas (rango, plano) sin descartarlas; no prueba saltos, que bajo la represa son operación.
`nota` trae solo las advertencias de la consulta. `dias_de_atraso` es la edad del último dato: el
caudal de Concordia viene con meses de atraso. Las alturas no son comparables con las de la estación
Salto de la CTM (nivel_rio, nivel_rio_comparado).

Ejemplo: `{"escala":"Concordia","variable":"H","desde":"2026-11-01","hasta":"2026-12-01","agregacion":"diaria"}`

| parametro | tipo | obligatorio |
|---|---|---|
| `escala` | `string` | no |
| `variable` | `string` | no |
| `desde` | `string` | no |
| `hasta` | `string` | no |
| `agregacion` | `string` | no |
| `detalle` | `string` | no |

## `norma_impo` — Texto oficial de una norma de IMPO por número

El articulado oficial de una norma del Banco de Datos de IMPO, por tipo (`leyes` por defecto; también
`constitucion`, `decretos`, `resoluciones`...), año y número: nombre, leyenda, fechas de promulgación y
publicación, firmantes, la ficha del Diario Oficial y cada artículo con su texto. El Código General del
Proceso se pide con tipo `codigo-general-proceso`, número `15982`, año `1988`. Es la fuente oficial del
texto; `leyes` sigue siendo la búsqueda por título, fecha o número y enlaza acá. No resuelve vigencia ni
reformas: la concordancia puede actualizarse y `leyenda` lo dice.

Ejemplo: `{"anio":2026,"numero":"146","tipo":"decretos"}`

| parametro | tipo | obligatorio |
|---|---|---|
| `anio` | `integer` | si |
| `numero` | `string` | si |
| `tipo` | `string` | no |
| `detalle` | `string` | no |

## `observaciones_inumet` — Observaciones horarias de INUMET, por día local

Observaciones meteorológicas de INUMET en siete estaciones del país (Salto, Artigas, Colonia,
Mercedes, Paso de los Toros, Rocha y Aeropuerto Melilla).

Solo con `variable`: la cobertura de cada estación (filas, días completos, nulos, extremos). Con
`estacion`, `desde`, `hasta` (AAAA-MM-DD, hasta 400 días) y `agregacion`: el valor de cada día local.
La fuente publica en UTC y acá el día es el de Uruguay (UTC-3). Un día incompleto devuelve null,
nunca un total parcial. La agregación es obligatoria: temperatura se pide con max o min, lluvia con suma.

Ejemplo: `{"variable":"temperatura","estacion":"Salto","desde":"2026-12-01","hasta":"2026-12-07","agregacion":"max"}`

| parametro | tipo | obligatorio |
|---|---|---|
| `variable` | `string` | si |
| `estacion` | `string` | no |
| `desde` | `string` | no |
| `hasta` | `string` | no |
| `agregacion` | `string` | no |
| `detalle` | `string` | no |

## `paridad_combustibles` — Combustibles: ANCAP contra el precio de paridad de importación

¿ANCAP vende el combustible por encima o por debajo de lo que costaría importarlo? Compara el precio
ex planta de ANCAP con el precio de paridad de importación (PPI) que calcula URSEA, los dos sin
impuestos, en $/litro, mes a mes desde 2022. Sin `producto`: el último mes y el promedio de 12 meses de
Gasolina Super 95, Gasolina Premium 97, Gasoil 50-S y Gasoil 10-S. Con `producto`: la serie (`desde` y
`hasta` en AAAA-MM) y el desglose del último PPI desde el precio internacional (FOB) hasta los
impuestos. Leer `metodo`: la comparación es una construcción de este servidor, no una cifra oficial.

Ejemplo: `{"producto":"GASOIL 50-S","desde":"2025-01","hasta":"2026-06"}`

| parametro | tipo | obligatorio |
|---|---|---|
| `producto` | `string` | no |
| `desde` | `string` | no |
| `hasta` | `string` | no |
| `detalle` | `string` | no |

## `pedidos_de_informes` — Pedidos de informes de Diputados y si se contestaron

Pedidos de informes de la Cámara de Diputados a ministerios y organismos (artículo 118 de la
Constitución), legislatura actual: cuántos se contestaron por organismo y por semestre, sobre los que ya
cumplieron el plazo legal de 45 días, y cuántos pidió cada partido. `organismo` y `tema` filtran por texto
(sin tildes) y devuelven los pedidos con el enlace al oficio y a la respuesta. `presentados_hasta`
(AAAA-MM-DD) compara una misma cohorte: las respuestas llegan tarde, así que los pedidos nuevos siempre
parecen menos contestados. Leer `nota` antes de comparar.

Ejemplo: `{}`

| parametro | tipo | obligatorio |
|---|---|---|
| `organismo` | `string` | no |
| `presentados_hasta` | `string` | no |
| `tema` | `string` | no |
| `cantidad` | `integer` | no |
| `detalle` | `string` | no |

## `pesos_constantes` — Pesos constantes: Unidad Indexada o IPC

Lleva montos en pesos corrientes de distintos meses a pesos de un mes base. `indice`: UI (Unidad
Indexada promedio del BCU, por defecto) o IPC (total del país, INE). `montos` es {"AAAA-MM": monto}
o una lista [{"mes":"AAAA-MM","monto":1000}, ...]; `base` es "AAAA-MM" o "ultimo". Compara en
términos reales; la respuesta dice el índice. Para la variación entre dos meses de un monto,
`variacion_real`; para un alquiler con su índice de contrato, `ajuste_alquiler`.

Ejemplo: `{"montos":[{"mes":"2025-01","monto":1000}],"base":"ultimo","indice":"UI"}`

| parametro | tipo | obligatorio |
|---|---|---|
| `montos` | `object | array` | si |
| `base` | `string` | si |
| `indice` | `string` | no |
| `detalle` | `string` | no |

## `poder_compra_leche` — Poder de compra de la leche (INALE)

Índice de poder de compra de la leche por mes, según INALE, en pesos y en dólares, base marzo 2014 y
marzo 2024 = 100; sin fechas, los últimos 13. Es un índice, no un monto de dinero.

Ejemplo: `{}`

| parametro | tipo | obligatorio |
|---|---|---|
| `desde` | `string` | no |
| `hasta` | `string` | no |
| `detalle` | `string` | no |

## `precio_hacienda` — Precio de la hacienda gorda por mes (INAC)

Precio de la hacienda para faena en Uruguay (INAC), promedio de cada mes en USD corrientes por kilo, en
pie y en 4ta balanza (ovinos, en gancho). Sin fechas, los últimos 12 meses; `desde` y `hasta` son AAAA-MM.
No hay precio semanal ni de hacienda de reposición.

Ejemplo: `{"categoria":"novillo"}`

| parametro | tipo | obligatorio |
|---|---|---|
| `categoria` | `string` | no |
| `desde` | `string` | no |
| `hasta` | `string` | no |
| `detalle` | `string` | no |

## `precio_industria_lactea` — Precio de venta de la industria láctea (INALE)

Precio de venta de la industria por litro de leche equivalente (promedio, mercado interno y
exportación), por mes, según INALE; sin fechas, los últimos 13. No es el precio pagado al productor.

Ejemplo: `{}`

| parametro | tipo | obligatorio |
|---|---|---|
| `desde` | `string` | no |
| `hasta` | `string` | no |
| `detalle` | `string` | no |

## `precio_racion` — Precio de raciones a retirar de planta (Cámara Mercantil)

Precio de alimentos balanceados en Uruguay (Cámara Mercantil), en USD corrientes por kilo a retirar
de planta. Sin `fecha`, la última de la planilla; `producto` filtra por nombre. No es el precio de la
hacienda ni de los granos. La Cámara no declara licencia.

Ejemplo: `{"producto":"TERNEROS RECRIA"}`

| parametro | tipo | obligatorio |
|---|---|---|
| `fecha` | `string` | no |
| `producto` | `string` | no |
| `detalle` | `string` | no |

## `precio_tierra` — Precio de la tierra: arrendamientos y compraventas por departamento (DIEA)

Precio de la tierra de uso agropecuario por año, de todo el país o de un `departamento`, según DIEA-MGAP
(operaciones de 10 o más hectáreas inscriptas en la DGR): contratos, hectáreas, monto en USD y precio por
hectárea (al año en arrendamientos; en compraventas, el de la operación). `desde` y `hasta` son años (por
defecto, los últimos diez). Montevideo no tiene arrendamientos. Dólares corrientes, no constantes; un año
sin dato no es cero. El precio es el monto total sobre la superficie total, como lo publica el MGAP.

Ejemplo: `{}`

| parametro | tipo | obligatorio |
|---|---|---|
| `tipo` | `string` | no |
| `departamento` | `string` | no |
| `desde` | `integer` | no |
| `hasta` | `integer` | no |
| `detalle` | `string` | no |

## `proyectos_fdi` — Proyectos del Fondo de Desarrollo del Interior (OPP)

Cartera de proyectos del FDI de un departamento en un año (0, el actual; desde 2015): código, nombre,
categoría, estado, financiamiento, certificado, saldo y el último mes con avance de obra pagado. Filtros:
`estado` (EJECUCIÓN, SUSPENDIDO, CIERRE, APROBADO) y `buscar` en el nombre. Montevideo no recibe FDI.

Ejemplo: `{"departamento":"Salto"}`

| parametro | tipo | obligatorio |
|---|---|---|
| `departamento` | `string` | si |
| `anio` | `integer` | no |
| `estado` | `string` | no |
| `buscar` | `string` | no |
| `detalle` | `string` | no |

## `proyectos_parlamento` — Proyectos entrados al Parlamento

Proyectos entrados al Parlamento desde 1985 (legislaturas 42 a 50), por texto del título, legislatura o
tipo («ley», «resolución», «minuta», «declaración»). Un proyecto que aparece en dos legislaturas cuenta una
vez. La primera búsqueda sin legislatura baja nueve archivos.

Ejemplo: `{}`

| parametro | tipo | obligatorio |
|---|---|---|
| `buscar` | `string` | no |
| `legislatura` | `integer | null` | no |
| `tipo` | `string` | no |
| `cantidad` | `integer` | no |
| `detalle` | `string` | no |

## `que_puedo_consultar` — Qué puedo consultar según mi trabajo

Para empezar: las herramientas que le sirven a un perfil y 3 preguntas modelo para copiar.
`en_remoto` dice si se usa en la URL pública o solo con la instalación local.

Ejemplo: `{"perfil":"escribano"}`

| parametro | tipo | obligatorio |
|---|---|---|
| `perfil` | `string` | si |
| `detalle` | `string` | no |

## `recursos_catalogo` — Recursos de un dataset del catálogo de Uruguay

Los archivos vigentes (nombre, URL, formato, fecha) de un dataset de catalogodatos.gub.uy, por su
identificador (por ejemplo `inia-precipitacion-temps-extremas-sg`). Con `formato` (csv, xlsx, xml...)
deja solo esos: la misma serie suele estar publicada en varios. Para ver el esquema y las primeras filas,
`vista_previa`.

Ejemplo: `{"dataset":"ancap-precio-combustible-pe"}`

| parametro | tipo | obligatorio |
|---|---|---|
| `dataset` | `string` | si |
| `formato` | `string` | no |
| `detalle` | `string` | no |

## `remision_leche` — Remisión de leche a plantas y composición (INALE)

Litros de leche cruda remitidos a plantas industriales y su composición (sólidos, grasa y proteína) por
mes, según INALE; sin fechas, los últimos 13. Grasa y proteína son fracciones, no porcentajes. No es la
producción total de leche ni el precio.

Ejemplo: `{}`

| parametro | tipo | obligatorio |
|---|---|---|
| `desde` | `string` | no |
| `hasta` | `string` | no |
| `detalle` | `string` | no |

## `resultados_electorales` — Resultados electorales (Corte Electoral)

Resultados de una elección uruguaya, del país o de un departamento: habilitados, emitidos,
participación, votos por partido (nacionales y departamentales) y por opción (candidatos del balotaje,
plebiscitos). Sale de los datos por mesa de la Corte Electoral e incluye los votos observados, que se
escrutan en mesas especiales sin localidad. Los porcentajes son sobre los votos emitidos.
Con `por_departamento` (solo sin `departamento`), los 19 totales en la misma llamada: es la tabla del
país por departamento, y la suma de los 19 cierra con el total del país.

Ejemplo: `{"eleccion":"nacionales-2024"}`

| parametro | tipo | obligatorio |
|---|---|---|
| `eleccion` | `string` | si |
| `departamento` | `string` | no |
| `por_departamento` | `boolean` | no |
| `detalle` | `string` | no |

## `rios_del_pais` — Nivel, caudal y embalses de los ríos de todo el país (DINAGUA)

Altura (m) o caudal (m³/s) de más de cien estaciones de ríos de todo el país (Negro, Santa Lucía,
Cuareim, Tacuarembó, Yí, Uruguay...) y las reservas de agua de OSE, del Observatorio Hidrológico de
DINAGUA. Pasar `buscar` (parte del lugar, por ejemplo «paso de los toros»; las estaciones no se llaman
como su río), `lat` y `lon` (las más cercanas) o `proveedor`. Trae unos 6 días: la última lectura con
su atraso, la variación en 24 horas y el resumen por día; la API no tiene historia. La altura no es comparable
entre estaciones. Con `variable` reservas solo se filtra por `buscar`. Para el río Uruguay en Salto,
nivel_rio; para historia larga, nivel_rio_ina. Con `dias` (hasta 400) y `buscar` de una sola estación,
la serie acumulada por la captura diaria propia, con `huecos`.

Ejemplo: `{"variable":"nivel","buscar":"Salto"}`

| parametro | tipo | obligatorio |
|---|---|---|
| `variable` | `string` | no |
| `buscar` | `string` | no |
| `lat` | `number | null` | no |
| `lon` | `number | null` | no |
| `proveedor` | `string` | no |
| `cantidad` | `integer` | no |
| `dias` | `integer` | no |
| `detalle` | `string` | no |

## `semana` — Semana ISO de una fecha

Semana ISO 8601 (W1, W2...) de una fecha AAAA-MM-DD, con su lunes y su domingo.

Ejemplo: `{"fecha":"2026-12-09"}`

| parametro | tipo | obligatorio |
|---|---|---|
| `fecha` | `string` | si |
| `detalle` | `string` | no |

## `serie` — Serie de una cotización o índice (BCU/INE)

Serie mensual o diaria de una cotización del BCU (USD, USD_cable, UI, UR, ARS, BRL) o de un índice
de precios (IPC del INE, IPC_AR del INDEC, IPCA_BR del IBGE). `desde`/`hasta` en AAAA-MM (o
AAAA-MM-DD con agregacion='diaria', solo BCU); sin fechas, últimos 24 meses; con un solo extremo se
completa con el inicio o el fin de la serie. Devuelve el índice o la cotización, no la variación:
`pesos_constantes`, `variacion_real`, `cotizacion_mensual` y `ajuste_alquiler` son los atajos.

Ejemplo: `{"indicador":"UI","desde":"2026-01","hasta":"2026-06","agregacion":"mensual"}`

| parametro | tipo | obligatorio |
|---|---|---|
| `indicador` | `string` | no |
| `desde` | `string` | no |
| `hasta` | `string` | no |
| `agregacion` | `string` | no |
| `detalle` | `string` | no |

## `stock_ganadero` — Stock ganadero: vacunos y ovinos por departamento (DIEA)

Cuántos vacunos y ovinos hay, en miles de cabezas al 30 de junio, por año (2018 a 2025), del país o de un
`departamento`, según el Anuario 2026 de DIEA-MGAP. Sin `departamento` trae además los 19 departamentos del
último año pedido. `desde` y `hasta` son años. Son existencias: no es precio, faena ni producción.

Ejemplo: `{}`

| parametro | tipo | obligatorio |
|---|---|---|
| `departamento` | `string` | no |
| `desde` | `integer` | no |
| `hasta` | `integer` | no |
| `detalle` | `string` | no |

## `tasas_dgi` — Tasas de interés mensuales de la DGI (mora, facilidades, reducida)

Las tasas de interés que fija la DGI para el año en curso, mes a mes: recargo por mora (Art. 94),
facilidades de pago (Art. 33) y la reducida. El valor es un porcentaje mensual tal como lo publica la
tabla (0,80 es 0,80 %); la reducida es capitalizable cuatrimestralmente. El año entero va publicado por
adelantado y `desde`/`hasta` (AAAA-MM) recortan el rango. La historia anterior a este año está en los
.ods de la DGI y no se sirve. No decide qué tasa corresponde a una deuda: eso lo fija la norma.

Ejemplo: `{}`

| parametro | tipo | obligatorio |
|---|---|---|
| `serie` | `string` | no |
| `desde` | `string` | no |
| `hasta` | `string` | no |
| `detalle` | `string` | no |

## `ubicar_punto` — En qué departamento y localidad cae un punto

Dado un punto (latitud y longitud en grados), en qué departamento y en qué localidad de Uruguay cae,
según los polígonos oficiales del INE, con la población 2023 de la localidad y la oficial del Censo 2023
(`poblacion_oficial_2023`, que es la que se cita). Si cae en el campo, la localidad más cercana y a qué
distancia. Suma la cuenca hidrográfica (DINAGUA) y la dirección más cercana de IDE.uy con su distancia.
Combinar con geocodificar_direccion para pasar de una dirección a su departamento.

Ejemplo: `{"lat":-31.39,"lon":-57.96}`

| parametro | tipo | obligatorio |
|---|---|---|
| `lat` | `number` | si |
| `lon` | `number` | si |
| `detalle` | `string` | no |

## `validar_documento` — Validar RUT o cédula uruguaya

Valida el DV de RUT o CI. Admite puntos, guiones y comas internos; rechaza signo negativo inicial.
`normalizado`: texto o `null` si no hay dígitos. No consulta DGI. Para muchos, `numeros` (hasta 1000)
en vez de `numero`: una fila por número en `lista`.

Ejemplo: `{"numero":"1.234.567-2","tipo":"ci"}`

| parametro | tipo | obligatorio |
|---|---|---|
| `tipo` | `string` | si |
| `numero` | `string` | no |
| `numeros` | `array | null` | no |
| `detalle` | `string` | no |

## `valor_bps` — Salario mínimo, BPC, BFC o UR vigentes en un mes (BPS)

El valor del `indicador` vigente en `mes` (AAAA-MM, por defecto el actual) según el BPS: salario mínimo
nacional (desde 1992), BPC (desde 2005), UR (desde 1993) o BFC. `vigente` trae el valor y el mes desde el que
rige; con `desde` (AAAA-MM) trae además cada cambio entre `desde` y `mes`. Antes de 1993 los valores están en
N$ (nuevos pesos) y no se convierten. Un mes futuro se rechaza. La UR del BPS y la de IMPO difieren en 8 meses
y no se decide cuál vale.

Ejemplo: `{"tipo":"salario_minimo","mes":"2026-11"}`

| parametro | tipo | obligatorio |
|---|---|---|
| `indicador` | `string` | no |
| `mes` | `string` | no |
| `desde` | `string` | no |
| `detalle` | `string` | no |

## `variacion_real` — Variación real descontando la inflación

Cuánto cambió un monto entre dos meses (AAAA-MM) en términos nominales y reales: ventas, precios,
sueldos o alquileres. `indice`: UI (Unidad Indexada del BCU, por defecto), IPC (INE, la inflación
oficial), IPC_AR (INDEC) o IPCA_BR (IBGE). Devuelve la variación nominal, la inflación del período, la
variación real y cuánto valdría el monto inicial en moneda del mes final. Para llevar un monto a pesos
de otro mes, `pesos_constantes`.

Ejemplo: `{"monto_inicial":1000,"mes_inicial":"2020-01","monto_final":1500,"mes_final":"2026-10"}`

| parametro | tipo | obligatorio |
|---|---|---|
| `monto_inicial` | `number` | si |
| `mes_inicial` | `string` | si |
| `monto_final` | `number` | si |
| `mes_final` | `string` | si |
| `indice` | `string` | no |
| `detalle` | `string` | no |

## `vencimientos_dgi` — Vencimientos de la DGI: fecha de un mes para CEDE, NO CEDE o entes

Cuándo vence una obligación según el calendario general de la DGI. Con `mes` (AAAA-MM, por defecto el
actual) y `grupo` (cede, no_cede o entes autónomos) devuelve la fecha del vencimiento de ese mes, los días
que faltan y la resolución si está prorrogada. Con `ordinal` (1 a 28) devuelve ese ordinal entero: IVA
mínimo, IRPF, IMESI, enseñanza primaria, etc., con sus tablas y notas. El mes es el del vencimiento, no
el del período, y la página no dice a qué períodos corresponde cada columna: eso lo fija la norma del
impuesto. Rangos y cuotas salen como texto. No reemplaza la consulta a la DGI.

Ejemplo: `{"anio":2026}`

| parametro | tipo | obligatorio |
|---|---|---|
| `mes` | `string` | no |
| `grupo` | `string` | no |
| `ordinal` | `integer` | no |
| `detalle` | `string` | no |

## `ventas_combustible` — Ventas de combustibles de ANCAP

Cantidad vendida por ANCAP de cada combustible, por mes (volúmenes, no precios; para precios usar
combustible_ancap). Sin `linea`, lista los productos (GAS OIL, GASOLINAS, JET A1, SUPERGAS...) con su
familia, su unidad y los mercados, y los meses que la fuente no publicó. Con `linea`, la serie
mensual y el total de cada año con cuántos meses lo forman: no comparar años con distinta cantidad
de meses. `mercado`: INTERNO, Bunker, UTE, ZONA FRANCA o Exportaciones (vacío = todos). `desde` y
`hasta` en AAAA-MM. Unidades: miles de m3, salvo el petcoke en toneladas.

Ejemplo: `{}`

| parametro | tipo | obligatorio |
|---|---|---|
| `linea` | `string` | no |
| `mercado` | `string` | no |
| `desde` | `string` | no |
| `hasta` | `string` | no |
| `detalle` | `string` | no |

## `vista_previa` — Vista previa de un dataset del catálogo (sin bajar el archivo)

Esquema (nombres de columnas) y primeras `filas` de un dataset del catálogo que CKAN cargó en su
datastore, sin descargar el XLSX/CSV. Si el dataset no tiene ningún recurso en el datastore, lo rechaza y
dice qué hacer: `recursos_catalogo` lista los archivos; `filas_catalogo` consulta un recurso ya cargado.

Ejemplo: `{"dataset":"ancap-precio-combustible-pe"}`

| parametro | tipo | obligatorio |
|---|---|---|
| `dataset` | `string` | si |
| `filas` | `integer` | no |
| `formato` | `string` | no |
| `detalle` | `string` | no |
