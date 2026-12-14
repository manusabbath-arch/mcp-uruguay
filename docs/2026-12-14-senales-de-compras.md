# Señales de concentración y de modalidad en `compras_estado`

Qué devuelve `senales`, sobre qué base, y lo que se midió antes de fijar los umbrales. Todo lo de acá se
midió el **2026-12-14** sobre el ZIP de 2025 que la ARCE publica en `arce-datos-historicos-de-compras`
(copia en caché de 27,1 MB, `~/.cache/mcp-uruguay/compras/2025.zip`), solo con importes en pesos para no
depender de la cotización del BCU.

## Qué problema resuelve

La auditoría de la AIN sobre la ARCE (hallazgos N° 02 y N° 03) señala dos cosas que este sistema puede
medir sin afirmar nada que el archivo no pruebe: el uso no excepcional de la compra directa y precios de
referencia que no reflejan el mercado. La respuesta existente ya daba `sin_modalidad` por adjudicación y
precios unitarios por catálogo, unidad y moneda. Faltaba poder decir **cuánto se lleva cada proveedor** y
**cuántos procesos no traen modalidad**, con la base a la vista.

## La base, que es la mitad de la cifra

`senales` se calcula sobre organismo y texto del ítem (y `rubro`), **sin** el filtro `modalidad`:

- Si el filtro entrara, pedir «Compra Directa» volvería cero la falta de modalidad, que es justo lo que
  se quiere medir.
- El umbral de concentración se midió sobre la compra entera. Un porcentaje calculado sobre una modalidad
  suelta no es comparable con esa medición.

La concentración usa como denominador el **importe convertible a pesos de esa base**. Aparte van
`importe_sin_proveedor_pesos` y `cobertura`, porque un 80 % con cobertura del 60 % no es lo mismo que con
cobertura del 100 %.

## Proveedores: sin nombre ni documento

El archivo trae `suppliers[].name` y `suppliers[].id`, y una persona física que le vende al Estado es un
dato personal (ver `evals/fuentes/uy-datos-abiertos-compras.md`, «Datos personales»). La respuesta da el
porcentaje, el importe, la cantidad de procesos y hasta tres `ocid` por proveedor dominante. El nombre
queda en el portal de la ARCE, que es donde se cita.

Para agrupar, el servidor guarda un hash de ocho bytes de la identificación del proveedor
(`blake2b(digest_size=8)`), no el RUT: la memoria del servidor no retiene el documento y el hash no se
devuelve en ninguna respuesta.

**Medido:** las 140.144 adjudicaciones del archivo de 2025 (140.128 activas) declaran **exactamente un
proveedor** cada una
—ninguna con varios, ninguna sin proveedor—, así que atribuir el importe al proveedor de la adjudicación no
pierde información en este archivo. Si un año declarara varios proveedores en una adjudicación sin desglose
de importes, el monto se atribuiría entero al primero; el lector de `uydatos` toma `suppliers[0]`. Es una
trampa a vigilar, no una que hoy se esté perdiendo.

## Procesos contra adjudicaciones

El archivo trae una fila por proveedor adjudicado, no una por procedimiento. Contar filas y contar `ocid`
da distinto, y las dos cifras se informan:

| cifra | 2025 | porcentaje |
|---|---|---|
| procesos (`ocid`) sin modalidad | 81.152 de 105.902 | **76,6 %** |
| adjudicaciones (filas) sin modalidad | 92.246 de 140.128 | **65,8 %** |

El 65,8 % es el «unas dos de cada tres» que ya decía la nota de la herramienta. El 76,6 % es más alto
porque los procedimientos con varios proveedores adjudicados —que sí traen modalidad— cuentan una vez en
procesos y varias en filas.

## Los umbrales y de dónde salen

Sobre los 231 organismos con veinte procesos o más y algún importe en pesos:

| señal | p10 | p25 | mediana | p75 | p90 | máximo |
|---|---|---|---|---|---|---|
| % top 1 proveedor | 10,4 | 15,4 | 23,1 | 38,8 | 51,2 | 99,2 |
| % top 5 proveedores | 34,6 | 43,2 | 56,3 | 71,3 | 81,5 | 99,7 |
| % top 10 proveedores | 48,6 | 59,2 | 72,3 | 82,9 | 91,3 | 100,0 |
| % procesos sin modalidad | 25,3 | 57,4 | 80,2 | 91,9 | 98,3 | 100,0 |
| % importe con proveedor | 100,0 | 100,0 | 100,0 | 100,0 | 100,0 | 100,0 |

De ahí salen `UMBRAL_CONCENTRACION_PCT = 80` (arriba del p90 de top 5) y
`UMBRAL_SIN_MODALIDAD_PCT = 90` (arriba del p75). El aviso de concentración deja señalado a uno de cada
diez organismos; el de modalidad, a uno de cada cuatro. Ninguno de los dos prueba irregularidad: ordenan
qué revisar primero.

Los tres números —los dos porcentajes y el mínimo de veinte procesos— viajan en cada respuesta, en
`senales.umbrales`. Así quien lee puede aplicar el mismo criterio a cada fila del ranking sin abrir este
documento, y si un día cambian, cambian en la respuesta y en el aviso al mismo tiempo.

La cobertura de proveedor es 100 % en todos los organismos medidos. Los 4.151 registros sin proveedor del
año son de importe despreciable, pero el campo `importe_sin_proveedor_pesos` existe porque eso es un hecho
de 2025, no una garantía.

## Referencias del archivo, para comparar a mano

Los mayores organismos de 2025, con la misma medición:

| organismo | procesos | proveedores | top 1 | top 5 | top 10 | sin modalidad |
|---|---|---|---|---|---|---|
| UTE | 1.011 | 491 | 94,5 % | 98,1 % | 98,7 % | 52,9 % |
| Intendencia de Montevideo | 15.185 | 2.314 | 24,9 % | 47,6 % | 56,6 % | 76,8 % |
| OSE | 1.164 | 479 | 13,1 % | 34,9 % | 51,9 % | 58,6 % |
| Intendencia de Salto | 34 | 23 | 48,2 % | 89,3 % | 99,1 % | 67,6 % |
| Comando General de la Armada | 829 | 482 | 7,0 % | 25,4 % | 40,7 % | 48,7 % |

UTE y la Intendencia de Salto están arriba del umbral de concentración; ninguna de las dos es una
conclusión, es el punto donde el ranking dice «empezá por acá». Los casos de prensa que motivaron esta
señal se citan con su `ocid`, no con el porcentaje solo.

## Costo medido

Con la caché caliente, la misma máquina y tres corridas por rama: la consulta del año entero sin filtros
tarda una **mediana de 6,3 s con señales y 6,3 s sin ellas**, sobre una lectura del ZIP de 15 s. El trabajo
agregado no se distingue del ruido entre corridas; una medición anterior daba 12 s contra 10 s porque las dos
ramas se midieron en momentos distintos con la máquina cargada, y así no vale.

El total no cambia: `senales.concentracion.importe_pesos` es exactamente `total_pesos` cuando no se filtra
por modalidad (246.882.986.415,92 en 2025, verificado con las dos ramas).

## El ranking por organismo

`senales.por_organismo` es la misma medición repetida en cada organismo que tiene importe convertible a
pesos, ordenada de mayor a menor y cortada con `cantidad` (hasta 50). Cada fila trae `importe_pesos`,
`cobertura`, `proveedores`, `pct_top_1/5/10`, `procesos`, `sin_modalidad` y su porcentaje.

Es el ranking para priorizar una revisión, no un puntaje de riesgo. Ordenado por importe, no por
concentración: ordenar por concentración devolvería arriba a los organismos con un solo proceso, donde el
100 % no significa nada. Con `cantidad=50` sobre el año entero salen los cincuenta mayores compradores con
sus dos señales al lado, que es la pregunta de la auditoría («¿dónde miro primero?»), no la de un ranking
de sospechosos.

**Verificado:** la fila de un organismo en el ranking es idéntica a pedir ese organismo solo —importe,
cobertura, proveedores, top 1 y top 5, procesos y sin modalidad—. Es un test, no una promesa: si la fila y
la consulta individual difieren, una de las dos está mal.

Un organismo cuyos ítems no se pudieron convertir a pesos no aparece en el ranking aunque tenga procesos:
su importe queda en `sin_convertir` y `senales.concentracion.importe_pesos` no lo incluye. Es la misma
regla que ya regía para `organismos`, y por eso `proveedores` y los porcentajes de cada fila cubren el
importe convertible, no el total del organismo.

## Lo que estas señales no hacen
- No dicen «compra directa» cuando falta la modalidad: dicen que no se sabe.
- No comparan con precios de mercado, de frontera ni de otros países.
- No detectan manipulación de umbrales (*bunching*): eso pide los montos estimados de los llamados y un
  análisis de densidad que este archivo no trae listo.
- No corrigen registros imposibles ni unidades mal declaradas: los señalan con su `ocid`.
