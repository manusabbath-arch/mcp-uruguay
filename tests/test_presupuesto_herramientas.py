"""Las definiciones de herramientas viajan en cada turno: su tamaño es un costo fijo por pedido.

Si este test falla porque creció a propósito, subir el tope en el mismo commit y decir por qué en el
mensaje. Si bajó, bajarlo: el trinquete solo se mueve con intención.
"""

from __future__ import annotations

import json

import anyio
from mcp import Client

from mcp_uruguay.servidor import servidor

# 2026-11-27: 21.002 medidos con `feriados` (558: una herramienta para feriados y días hábiles, en vez
# de dos), sobre los 20.444 de las 32 anteriores.
# 2026-11-28: 21.084 con el filtro `modalidad` y los precios unitarios de `compras_estado` (+34: que un
# modelo sepa que `buscar` trae precios de referencia; el resto se ganó reescribiendo la descripción).
# 2026-12-08: 21.636 (+552) con `agregacion` en `nivel_rio_ina` y su explicación en la descripción, que antes
# viajaba como `nota` en cada respuesta.
# 2026-12-09: 22.648 (+1.012) con `additionalProperties: false` en los 33 esquemas de entrada: la herramienta
# rechaza un argumento que no declara y el cliente lo ve antes de llamar (informe de fallas, 08/12/2026).
# 2026-12-09: 22.847 (+199) con `fuentes` en `diagnostico`: por fuente, de cuándo es la copia y hasta qué fecha
# llega el dato cuando el disco lo dice, más la versión del servidor.
# 2026-12-09: 24.472 (+1.625) con `avisos_inumet` y `rios_del_pais`: dos herramientas nuevas, 35 en total.
# 2026-12-09: 25.379 (+907) con `ajuste_alquiler`: 36 herramientas.
# 2026-12-09: 26.309 (+930) con `vencimientos_dgi`: 37 herramientas.
# 2026-12-09: 27.117 (+808) con `valor_bps`: 38 herramientas.
# 2026-12-09: 28.058 (+941) con `precio_tierra`: 39 herramientas.
# 2026-12-09: 28.246 (+188) con `dias` en `rios_del_pais`: la serie acumulada por la captura diaria,
# sin herramienta nueva.
# 2026-12-10: 28.606 (+360 sobre el tope anterior) con `serie_dolar` en `cotizacion` y `cotizacion_mensual`:
# sin el enum en el esquema, un modelo no puede saber qué series del dólar existen.
# 2026-12-10: 28.620 (+14) por los nombres de la calle en `combustible_ancap` (informe de uso 0.24): si
# la descripción no los nombra, un modelo no los pasa y la herramienta sigue respondiendo 0 de 5.
# 2026-12-10: 28.712 (+92) con `hasta="ultimo"` en `ajuste_alquiler`: un valor que no está en el esquema
# no se puede adivinar, y sin nombrarlo el cliente sigue reintentando el mes en curso (cuatro rechazos).
# 2026-12-10: 28.975 (+263) con `por_departamento` en `resultados_electorales`: un booleano y su forma de
# salida, que en el informe de uso costaba 19 llamadas armar la tabla del balotaje.
# 2026-12-10: 29.093 (+118) con `indice` IPC en `pesos_constantes` y `variacion_real`: un valor de enum que
# el modelo no puede adivinar, y el costo de decir cuál se usó.
# 2026-12-10: 29.802 (+827) con `cercania`: una herramienta de lo más cercano a un punto de Montevideo,
# con la capa `cultura`. Las capas que sigan entran como valores de `capa`: 40 herramientas.
# 2026-12-10: 29.920 (+118) al juntar `cercania` con el IPC como deflactor: los dos cambios se midieron por
# separado y acá se suman.
# 2026-12-10: 30.079 (+159) con `archivos` y `copias` en `diagnostico`: el booleano que evita la lista de
# 32.600 caracteres en cada respuesta, y el contador que la reemplaza.
# 2026-12-10: 30.428 (+349) con `agregacion` en `clima` y el tipo de una fila por mes o por año: es lo que
# permite la lluvia anual de 46 años en una llamada, en vez de bajar la serie y sumarla afuera.
# 2026-12-10: 30.651 (+223) con `rubro` en `compras_estado`: el código del catálogo de la ARCE, que es lo
# único que separa una retroexcavadora «sobre neumáticos» de un neumático.
# 2026-12-11: 30.933 (+282) con `ultimo` en `variacion_real` y `pesos_constantes` y con
# `consultar_version` en `diagnostico`: dos parámetros que un modelo no puede adivinar del esquema.
# 2026-12-13: 32.116 (+1.183) con `capa_geografica` (41 herramientas): once capas en un enum. No entran en `cercania`,
# que es de Montevideo, exige un punto y devuelve datos de un espacio cultural.
# 2026-12-13: 32.183 (+850) con `filas_catalogo`: la salida tipada con filas como diccionario. La
# herramienta 42.
# 2026-12-13: 32.964 (+781) con `desempleo_ine`: zona, periodicidad, puntos con etiqueta y las notas del INE.
# 2026-12-13: 33.582 (+618) con `precio_hacienda`: categoría como enum y dos meses. 44 herramientas.
# 2026-12-13: 41.252 con `costo_construccion` e `indice_salarios`: dos lectores del INE que uydatos ya tenía
# (ICCV e IMS) y el servidor no exponía. 56 herramientas.
# 2026-12-13: 41.759 (+507) con `remision_leche`: un lector de INALE con cinco campos por mes. 57 herramientas.
# 2026-12-13: 42.651 (+892) con `balance_hidrico`: la celda, las tres décadas de cada mes y su unidad. 58 herramientas.
# 2026-12-13: 35.197 (+1.615) con `tasas_dgi` y `norma_impo`: serie con enum, puntos con tasa y el articulado
# con texto y URL. 46 herramientas.
# 2026-12-13: 36.497 (+1.300) con el Observatorio del BPS: menú, paneles y las filas del indicador. 49 herramientas.
# 2026-12-13: 37.614 (+1.117) con `llamados_abiertos` y `debida_diligencia`: 51 herramientas.
# 2026-12-13: 38.797 al unir los dos main: las 51 de main local mas `capa_geografica`: 52 herramientas.
# 2026-12-13: 38.846 (+1.232) con `agenda_comisiones` y `comision_parlamentaria`: 53 herramientas.
# 2026-12-13: 40.029 al unir las comisiones al arbol unificado (capa incluida): 54 herramientas.
# 2026-12-14: 42.987 (+336) con `organismo` y `desde` en `llamados_abiertos`: sin ellos no se podía listar
# un comprador entero (Montevideo tenía 93 abiertos y el tope es 50), y `texto` traía llamados de otro
# organismo (auditoría con una lista de leads de intendencias).
# 2026-12-14: 44.340 (+1.353) con `adjudicaciones_recientes` y `adjudicacion`: 60 herramientas. `compras_estado` no
# tiene el año en curso (no hay «Compras 2026») y en 2025 le faltan cinco intendencias; una lista de 590
# adjudicaciones de intendencias de 2026 no se podía validar con este servidor.
# 2026-12-14: 45.028 (+688) con `proyectos_fdi`: 61 herramientas. No había fuente del FDI en el servidor; una
# lista de leads trataba como «aprobado, sin licitación» un pluvial de Rivera que ya certificaba obra.
# 2026-12-14: 45.489 (+461) con `numeros` en `validar_documento` y `razon_social` en `debida_diligencia`: una
# lista de 397 RUT eran 397 llamadas, y las sanciones decían «buscá por razón social» sin parámetro para hacerlo.
# 2026-12-22: 62.483 (+111) con `posibles_duplicados` en la descripción de `compras_estado`: sumaba dos veces
# las compras que la ARCE publicó dos veces ($50,6 millones en Salto 2025).
# 2026-12-22: 62.585 (+102) con los registros imposibles en la descripción de `compras_estado`: el 20 % pasó
# a solo avisar y `total_depurado` saca otra cosa, y quien lo cita tiene que saber qué.
# 2026-12-25: 63.253 (+668) con `stock_ganadero`: tres argumentos y una tabla nueva. 69 herramientas.
#: 2026-12-25: 64.339 (+1.086) con `poder_compra_leche` y `precio_industria_lactea`. 71 herramientas.
#: 2026-12-25: 64.981 (+642) con `precio_racion`. 72 herramientas.
#: 2026-12-26: 65.071 (+90) con la base del Código General del Proceso en `norma_impo`, ya sin `codigos`.
#: 2026-12-30: 66.016 (+945) con las notas «para X usá Y» en las descripciones de las familias que Glama
#: marcó solapadas: la superficie por defecto pasa a `nucleo`.
#: 2026-12-31: 67.080 (+1.064) con `costo_ute`, el CSV del portal de UTE convertido en bandas y costo. 73 herramientas.
TOPE_CARACTERES = 67_080
TOPE_HERRAMIENTAS = 73


async def _definiciones():
    async with Client(servidor) as s:
        return (await s.list_tools()).tools


def test_las_definiciones_no_crecen_sin_decidirlo():
    tools = anyio.run(_definiciones)
    tamano = sum(len(t.description or "") + len(json.dumps(t.input_schema)) for t in tools)
    assert len(tools) <= TOPE_HERRAMIENTAS, f"{len(tools)} herramientas (tope {TOPE_HERRAMIENTAS})"
    assert tamano <= TOPE_CARACTERES, f"{tamano} caracteres de definiciones (tope {TOPE_CARACTERES})"


def test_las_descripciones_viajan_sin_la_sangria_del_docstring():
    """Antes de Python 3.13 el docstring conserva la sangría del código: 360 espacios de más por turno
    en 31 herramientas (medido el 2026-11-21: 11.140 caracteres en 3.11 contra 10.780 en 3.13)."""
    tools = anyio.run(_definiciones)
    con_sangria = [t.name for t in tools if any(linea.startswith(" ") for linea in (t.description or "").splitlines())]
    assert not con_sangria, con_sangria


#: El `tools/list` completo, como lo cuenta el informe de fallas (114.000 el 08/12/2026). El 09/12/2026
#: eran 116.914, de los cuales 85.595 eran esquemas de salida. Publicarlos sin los `title` de cada campo,
#: con `procedencia` como lista de objetos y sin las definiciones que ningún `$ref` usa los dejó en
#: 48.452, y la lista completa en 79.771.
#: 2026-12-09: 80.212 (+441) al unir el contrato de procedencia: siete herramientas sin copias en disco
#: (`semana`, `feriados`, `validar_documento`...) pasan a declarar `procedencia` en su salida.
#: 2026-12-09: 86.362 (+6.150) con `avisos_inumet` y `rios_del_pais`: son fuentes que antes no se leían
#: (ríos Negro y Santa Lucía, embalses, avisos) y la salida de los ríos trae estaciones, días y reservas.
#: 2026-12-09: 88.648 (+2.286) con `ajuste_alquiler`: una herramienta para el CRA, el IPC, la UR y la URA, en vez de
#: cuatro; su salida trae los dos valores usados con su decreto.
#: 2026-12-09: 92.016 (+3.368) con `vencimientos_dgi`: la salida lleva un ordinal entero (tablas, filas y celdas).
#: 2026-12-09: 93.885 (+1.869) con `valor_bps`: salario mínimo, BPC, BFC y UR en una herramienta.
#: 2026-12-09: 96.164 (+2.279) con `precio_tierra`: serie anual de contratos, hectáreas, monto y precio.
#: 2026-12-09: 96.411 (+247) con `dias` en `rios_del_pais` (parámetro nuevo, no herramienta) y `huecos` en su salida.
#: 2026-12-10: 96.773 (+362 sobre el tope anterior) con `serie_dolar` en `cotizacion` y `cotizacion_mensual`.
#: 2026-12-10: 96.787 (+14) con los alias de nombres comunes en `combustible_ancap`.
#: 2026-12-10: 96.882 (+95) con `hasta="ultimo"` en `ajuste_alquiler`, en el mismo cambio.
#: 2026-12-10: 97.837 (+955) con `por_departamento` en `resultados_electorales`: la mitad es el tipo de
#: salida con partidos y opciones por departamento. Se paga una vez para no pedir 19 veces lo mismo.
#: 2026-12-10: 97.985 (+148) con el IPC como deflactor en `pesos_constantes` y `variacion_real`.
#: 2026-12-10: 100.177 (+2.340) con `cercania`: la salida lleva nueve campos por resultado y la procedencia.
#: 2026-12-10: 100.325 (+148) al juntar `cercania` con el IPC como deflactor.
#: 2026-12-10: 100.514 (+189) con `archivos` y `copias` en `diagnostico`.
#: 2026-12-10: 101.782 (+1.268) con `agregacion` en `clima`: el tipo de una fila por período (seis campos)
#: y su enum. La lluvia anual de 46 años pasa a ser una llamada.
#: 2026-12-10: 102.120 (+338) con `rubro` en `compras_estado` y el `catalogo` en los mayores ítems.
#: 2026-12-11: 102.512 (+392) con `ultimo`, `consultar_version` y los nombres de lugar como se escriben.
#: 2026-12-13: 105.802 (+3.290) con `capa_geografica` y la `cuenca` en la salida de `ubicar_punto`.
#: 2026-12-13: 103.858 (+1.346) con `ipc_uruguay`: su salida tipada y la procedencia de la planilla del INE.
#: 2026-12-13: 105.482 (+1.624) con `filas_catalogo`: las filas como diccionario de texto y su procedencia.
#: 2026-12-13: 107.487 (+2.005) con `desempleo_ine`: quince series posibles, la etiqueta trimestral y las notas.
#: 2026-12-13: 109.104 (+1.617) con `precio_hacienda`: los meses con su diccionario de precios y la procedencia.
#: 2026-12-13: 113.236 (+4.132) con `tasas_dgi` y `norma_impo`: el enum de serie, el articulado con texto y URL.
#: 2026-12-13: 117.857 (+4.621) con el Observatorio del BPS: menú, paneles y la tabla del indicador.
#: 2026-12-13: 121.755 (+3.898) con `llamados_abiertos` y `debida_diligencia`: los llamados tipados y las tres
#: consultas con su «no consultado».
#: 2026-12-13: 125.045 al unir los dos main: 121.755 + la capa y la cuenca: 52 herramientas.
#: 2026-12-13: 126.084 (+4.329) con las dos de comisiones: la agenda tipada y la ficha con citaciones,
#: asuntos y actas.
#: 2026-12-13: 129.374 al unir las comisiones al arbol unificado: 54 herramientas.
#: 2026-12-13: 133.067 (+3.693) con `costo_construccion` e `indice_salarios`: dos series mensuales con su
#: procedencia. 56 herramientas.
#: 2026-12-13: 134.632 (+1.565) con `remision_leche`: los cinco campos de cada mes. 57 herramientas.
#: 2026-12-13: 137.065 (+2.433) con `balance_hidrico`: la salida tipada de la celda y sus décadas. 58 herramientas.
#: 2026-12-14: 146.258 (+1.002) con `numeros`/`lista` en `validar_documento` y `razon_social`/coincidencias en
#: `debida_diligencia`. Es el tope de la 0.31.0: 61 herramientas.
#: 2026-12-17: al fusionar la línea de compras (`senales`, `avisos`, `senales.por_organismo`, `umbrales` y
#: `compras_proveedor`) el tope pasa a **154.290** con 62 herramientas y **47.166** de definiciones,
#: medido el 2026-12-17 sobre la 0.31.0; +128 por los dos _total. El detalle de cada delta está en
#: «Sin publicar» del CHANGELOG.
#: 2026-12-21: 178.877 con las dos líneas juntas: la 0.32.0 de compras, los sprints 1 a 4, el contrato de
#: datos v1.0 y los 68 herramientas (`estado_fuentes`, `que_puedo_consultar`, `criterios`). Los valores
#: en las 63, manifiesto de procedencia, `cita` y campos de frescura en la salida.
#: 2026-12-21: 179.029 (+152) con el kit del contador en el remoto: `vencimientos_dgi`, `tasas_dgi`,
#: `valor_bps` y `variacion_real` declaran `contrato_datos` en su salida, como las otras del remoto.
#: 2026-12-22: 179.567 (+690) con `posibles_duplicados`, `posibles_duplicados_total` e `importe_duplicado_pesos`
#: en la salida de `compras_estado`: las compras publicadas dos veces se sumaban dos veces.
#: 2026-12-22: 179.670 (+103) con el criterio nuevo de `total_depurado` en la descripción de `compras_estado`.
#: 2026-12-22: 179.721 (+51) con `proveedores` en cada mayor ítem de `compras_estado`: un ítem repartido entre
#: proveedores llegaba como dos filas y el aviso del 20 % no saltaba (Belén, Salto 2025).
#: 2026-12-23: 179.873 al juntar main con origin: el kit del contador (+152) y la depuración de compras (+844).
#: 2026-12-23: 180.161 (+334) con `fuera_de_escala` en cada trimestre de `calidad_agua`: el pH imposible de Melo (#94).
#: 2026-12-25: 182.317 (+2.156) con `stock_ganadero`: vacunos y ovinos por año y departamento. 69 herramientas.
#: 2026-12-25: 185.945 (+3.628) con las dos series lecheras de INALE: índice y precios por destino. 71 herramientas.
#: 2026-12-25: 187.659 (+1.714) con `precio_racion`. 72 herramientas.
#: 2026-12-26: 187.750 (+91) con la base del Código General del Proceso en `norma_impo`.
#: 2026-12-27: 187.831 (+81) con `en_conflicto` en `leyes`: las leyes que la fuente publica con dos contenidos.
#: 2026-12-30: 188.784 (+953) con las notas «para X usá Y» en las descripciones que Glama marcó solapadas:
#: la superficie por defecto pasa a `nucleo`.
#: 2026-12-31: 192.018 (+3.234) con `costo_ute`. 73 herramientas.
TOPE_LISTA_COMPLETA = 192_018


def test_la_lista_completa_no_crece_sin_decidirlo():
    """`tools/list` viaja en cada sesión y es lo que más pesa: 85.595 de los 116.914 eran salidas."""
    tools = anyio.run(_definiciones)
    completo = sum(len(json.dumps(t.model_dump(exclude_none=True), ensure_ascii=False)) for t in tools)
    assert completo <= TOPE_LISTA_COMPLETA, f"{completo} caracteres de tools/list (tope {TOPE_LISTA_COMPLETA})"
