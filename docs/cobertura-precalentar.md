# Cobertura de `--precalentar` (#82)

El precalentamiento local elige **copias que vale la pena tener antes de la primera consulta**, no una
llamada por cada herramienta. Se conserva el plan previo y se suma una tarea: de 20 a 21 tareas, y
hoy son 22 porque `uydatos` 0.22.22 sumó las Elecciones BPS 2026, sobre 18 de las 73 herramientas de
`superficie.CATALOGO`. `--precalentar-piloto` mantiene las mismas
7 tareas sobre 5 herramientas. No cambia qué publica el servidor remoto ni la política BCU (#134).

## Qué se suma y por qué

- **`nivel_rio_comparado()`**: la consulta por defecto (Salto, últimos siete días) tardó 7,4 s en frío
  y 1,33 s de mediana en caliente en la [medición del 27/12/2026](2026-12-27-linea-base-rendimiento.md).
  Baja la ventana correspondiente en cada año desde 2017, pero la caché guarda **meses enteros** por
  estación, no el resultado de esos siete días. Los meses cerrados no vencen y se reutilizan también
  en `nivel_rio`; el mes en curso vence a los 30 min. No se descargan los demás meses ni estaciones.
  La tarea completó en 10,0 s con caché vacía
  en la comprobación del 31/12/2026.
- **`observaciones_inumet("precipitacion")` queda bajo demanda.** Había dado 9,8 s en frío en la
  medición del 27/12, pero en la comprobación del 31/12 no terminó en los ~65 s disponibles tras la
  tarea de río, dentro de un límite total de 75 s. La copia vence al día. No se agrega esa demora
  potencial a cada precalentamiento por una copia de corta vigencia.

Los tiempos son observaciones puntuales, no un presupuesto ni una nueva corrida integral. Para el
orden de magnitud del comando previo en frío, ver la [medición del 21/12 en #82](https://github.com/manusabbath-arch/mcp-uruguay/issues/82)
y la [guía de caché](cache.md).

## Decisión por herramienta del catálogo completo

**Mantener** = ya era tarea local; **Sumar** = alta local; **No** = sin tarea local propia. Las dos
columnas numéricas cuentan invocaciones del plan, no archivos ni todos los argumentos posibles.
Un 0 puede compartir una copia preparada por otra tarea. Las fuentes cuya descarga no se midió no
se agregan solo porque tengan caché.

| Herramienta | Decisión local | Tareas local | Tareas piloto | Motivo y alcance |
| --- | --- | ---: | ---: | --- |
| `cotizacion` | No | 0 | 0 | BCU, copia por moneda y mes (mes abierto: 3 h); se baja lo pedido, sin elegir un par ni un rango arbitrario. |
| `cotizacion_mensual` | No | 0 | 0 | Comparte los XML de `cotizacion` y un rango amplio multiplica los pedidos BCU. |
| `pesos_constantes` | No | 0 | 0 | IPC del INE o UI del BCU según el índice; no precalentar combinaciones arbitrarias de montos, fechas e índices. |
| `ajuste_alquiler` | No | 0 | 0 | CRA exige un origen relativo al último mes publicado; 258 KB y 190 ms en frío según `tareas_piloto()`. |
| `precio_hacienda` | No | 0 | 0 | Un XLSX de INAC para todas las categorías, TTL de un día y sin costo en frío alto documentado. |
| `precio_racion` | No | 0 | 0 | Un XLSX diario; la fuente puede responder HTML de WAF, no hay beneficio medido para agregarla al arranque. |
| `stock_ganadero` | No | 0 | 0 | Una planilla MGAP para todos los departamentos; 3,6 s en frío en la medición del 27/12. |
| `precio_tierra` | No | 0 | 0 | Planillas distintas por compraventas/arrendamientos; el caso frío medido el 27/12 tardó 4,7 s. |
| `valor_bps` | No | 0 | 0 | Una página BPS por valor; calentar un valor de referencia no deja listos los demás. |
| `bps_menu` | No | 0 | 0 | Un JSON de menú (91 nodos según el changelog); no incluye filas de indicadores. |
| `bps_paneles` | No | 0 | 0 | Un JSON de paneles; descubre bloques pero no baja sus datos. |
| `bps_indicador` | No | 0 | 0 | JSON por bloque y página; muchos bloques no publican datos, no barrerlos. |
| `vencimientos_dgi` | No | 0 | 1 | Una página; se mantiene en el kit del contador del piloto, no justifica otra tarea local. |
| `tasas_dgi` | No | 0 | 3 | Una página por serie; `mora`, `facilidades` y `reducida` siguen en el piloto. |
| `ipc_argentina` | Mantener | 1 | 0 | Copia completa INDEC con rango acotado al año anterior; no depende del mes recién publicado. |
| `ipca_brasil` | Mantener | 1 | 0 | Copia completa IBGE con rango acotado al año anterior. |
| `ipc_uruguay` | No | 0 | 0 | Un XLSX diario del INE que comparte con los consumidores del IPC UY; sin costo alto documentado. |
| `desempleo_ine` | No | 0 | 0 | Una planilla ECH por día reutilizable entre filtros, sin costo alto documentado. |
| `costo_construccion` | No | 0 | 0 | Una planilla ICCV por día compartida entre series, sin costo alto documentado. |
| `indice_salarios` | No | 0 | 0 | Un XLS de IMS por día, sin costo alto documentado. |
| `remision_leche` | No | 0 | 0 | Una planilla INALE; 2,5 s en frío el 27/12. |
| `poder_compra_leche` | No | 0 | 0 | Una planilla INALE; 2,0 s en frío el 27/12. |
| `precio_industria_lactea` | No | 0 | 0 | Otra planilla INALE; 2,5 s en frío el 27/12. |
| `variacion_real` | No | 0 | 0 | Cálculo sobre índices existentes, no tiene descarga propia. Su modo UI puede consultar BCU. |
| `combustible_ancap` | Mantener | 1 | 0 | Serie de precios de surtidor: una copia para distintos combustibles y fechas. |
| `ventas_combustible` | Mantener | 1 | 0 | Copia de ventas ANCAP distinta de la de precios, reutilizada entre consultas. |
| `paridad_combustibles` | Mantener | 1 | 0 | Serie URSEA de precios de paridad; una copia reutilizada entre filtros. |
| `balance_hidrico` | No | 0 | 0 | Un archivo por variable y año (TTL 1 día); el PAD de 2025 tardó 1,0 s en frío el 27/12. |
| `clima` | Mantener | 1 | 1 | Histórico INIA, decenas de archivos: 128,3 s en frío en #82. |
| `observaciones_inumet` | No | 0 | 0 | CSV por variable con TTL diario; precipitación no terminó dentro del plazo de la comprobación en frío. |
| `estaciones_cercanas` | No | 0 | 0 | Lista CTM compartida con `nivel_rio_comparado`; poca carga adicional y no requiere otro pedido para el mismo archivo. |
| `nivel_rio` | No | 0 | 1 | 1,4 s en frío el 27/12; Salto queda en piloto y comparte meses con `nivel_rio_comparado` local. |
| `nivel_rio_comparado` | Sumar | 1 | 0 | Salto y ventana por defecto llenan meses históricos reutilizables. Ver justificación arriba. |
| `nivel_rio_ina` | Mantener | 1 | 0 | Conserva la consulta Concordia/H; no cubre otras escalas, variables ni ventanas, que tienen su propia copia. |
| `rios_del_pais` | No | 0 | 0 | DINAGUA: 4,3 s en el caso frío medido; nivel/reservas vencen a los 30 min e históricos dependen de la estación. |
| `avisos_inumet` | No | 0 | 0 | Avisos vigentes de vida corta (TTL 5 min); 0,6 s en frío el 27/12. |
| `calidad_agua` | Mantener | 1 | 1 | Salto dispara el archivo OSE compartido (122 MB); 71,4 s en frío el 27/12. |
| `cercania` | No | 0 | 0 | Capa cultural acotada de Montevideo (249 filas medidas según el changelog). |
| `ubicar_punto` | Mantener | 1 | 0 | Salto dispara las capas base y busca cuenca; las cuencas se piden además por separado para visibilizar fallas. |
| `capa_geografica` | Mantener | 2 | 0 | Solo `cuencas_1` y `cuencas_3`, que usa `ubicar_punto`; no recorrer las capas temáticas restantes. |
| `localidad` | Mantener | 1 | 0 | Un resultado de Salto alcanza para traer la fuente censal reutilizable. |
| `geocodificar_direccion` | No | 0 | 0 | IDE responde a la dirección concreta; no hay copia general que dejar lista. |
| `resultados_electorales` | Mantener | 4 | 0 | Una tarea por elección (nacionales 2024, balotaje 2024, departamentales 2025 y BPS 2026): CSV de hasta 21 MB y 53 s en frío en la medición del 27/11. |
| `compras_estado` | Mantener | 1 | 0 | ZIP anual ARCE del año anterior; 325,1 s en frío en #82. |
| `compras_proveedor` | No | 0 | 0 | Reutiliza el ZIP de `compras_estado` para el mismo año; no inventar un RUT, cédula u OCID de ejemplo. |
| `asistencia_parlamentaria` | Mantener | 1 | 0 | Conserva el archivo de asistencia de Senado; no cubre otras cámaras ni legislaturas. |
| `pedidos_de_informes` | Mantener | 1 | 0 | El CSV del Parlamento se baja aunque se devuelva un solo pedido. |
| `leyes` | Mantener | 1 | 0 | Un resultado basta para traer el CSV completo; se conserva el reporte de fallas de fuente de #82. |
| `norma_impo` | No | 0 | 0 | Una copia por tipo, año y número de norma; no hay un texto representativo de los demás. |
| `agenda_comisiones` | No | 0 | 0 | Cachea citaciones por cámara y ventana concreta, que cambia con el día. |
| `comision_parlamentaria` | No | 0 | 0 | Consulta por comisión y cámara que combina catálogo, citaciones y documentos específicos. |
| `proyectos_parlamento` | Mantener | 1 | 0 | Recorre los CSV de proyectos de las legislaturas disponibles, aunque la salida sea de una fila. |
| `validar_documento` | No | 0 | 0 | Dígito verificador calculado localmente. |
| `que_puedo_consultar` | No | 0 | 0 | Ayuda del catálogo local. |
| `semana` | No | 0 | 0 | Cálculo de calendario ISO local. |
| `feriados` | No | 0 | 0 | Reglas de calendario locales. |
| `costo_ute` | No | 0 | 0 | Cálculo local sobre el pliego 2026 y los feriados de UTE en `uydatos`; no descarga nada. |
| `buscar_indicador_social` | No | 0 | 0 | Solo consulta el índice de nombres del MIDES, no las fichas y series individuales. |
| `indicador_social` | No | 0 | 0 | Ficha y posible CSV por indicador; precalentar un identificador no cubre los demás. |
| `buscar_datasets_catalogo` | No | 0 | 0 | Búsqueda CKAN por texto y página, no descarga datasets. |
| `recursos_catalogo` | No | 0 | 0 | Metadatos CKAN por dataset, no el contenido de los recursos. |
| `filas_catalogo` | No | 0 | 0 | Lectura en DataStore por recurso, filtro y página; no deja una copia general. |
| `llamados_abiertos` | No | 0 | 0 | XML vivo por organismo o global; el abierto relevante cambia con el tiempo. |
| `adjudicaciones_recientes` | No | 0 | 0 | XML de ARCE por inciso y rango; no son las copias anuales cerradas de `compras_estado`. |
| `adjudicacion` | No | 0 | 0 | Detalle HTML por identificador de compra. |
| `proyectos_fdi` | No | 0 | 0 | Tablero y cartera OPP por departamento y año, sin una copia anual común. |
| `debida_diligencia` | No | 0 | 0 | PEP/RUPE requieren documento concreto; un CSV compartido de sanciones no justifica ejecutar esa consulta. |
| `diagnostico` | No | 0 | 0 | Lee el estado de la caché local, no baja los datos. |
| `estado_fuentes` | No | 0 | 0 | Resume caché y registro local de fallos, no sondea las fuentes. |
| `catalogo` | No | 0 | 0 | Mezcla listas locales y catálogos compartidos (p. ej. CTM y OSE); no hay una descarga general. |
| `buscar_recursos` | No | 0 | 0 | Busca metadatos CKAN por texto y formato, sin descargar cada recurso. |
| `vista_previa` | No | 0 | 0 | Pide metadatos y primeras filas de un dataset/DataStore concreto. |
| `serie` | No | 0 | 0 | Despacha a fuentes de índices o BCU según parámetro; no tiene una copia propia que calentar. |
