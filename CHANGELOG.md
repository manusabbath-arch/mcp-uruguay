# Cambios

## 0.39.0 - 2026-12-31

**Herramienta nueva `costo_ute`:** bandas horarias (punta, llano, valle) y costo de energía del CSV horario del
portal de UTE, con las tres tarifas residenciales. Pide `uydatos>=0.22.24`.

- **`costo_ute`:** recibe el CSV que exporta el portal de UTE (Curva de Consumo, período de 1 hora) y devuelve los
  kWh por banda, el costo de energía con TRS, TRD y TRT (pliego 2026 sin IVA, IVA 22 %, cargo fijo y potencia
  informados aparte), los 15 feriados 2026 sin punta y los huecos del archivo. La TRS va en `null` con motivo si
  faltan meses calendario completos. Es local: no sale a la red y queda fuera del piloto remoto y del núcleo.
- **`--precalentar`:** cada resultado se escribe en el log antes de que empiece la tarea siguiente, también con la
  salida redirigida; Ctrl+C y SIGTERM retiran únicamente los temporales propios. La decisión por herramienta quedó
  en `docs/cobertura-precalentar.md` (#82); con `uydatos` 0.22.24 (que sumó las Elecciones BPS 2026) el plan son
  22 tareas sobre 18 de las 73 herramientas.

## 0.38.1 - 2026-12-31

- **Las herramientas que leen datos del BCU salen del servidor remoto.** `cotizacion`, `cotizacion_mensual`,
  `pesos_constantes` y `variacion_real` quedan solo en stdio hasta tener autorización expresa del BCU (#134):
  el perfil remoto pasa de 27 a 23 herramientas. La vitrina cambia las recetas y los ejemplos del dólar y de la
  UI por fuentes sin esa restricción, deja de marcarlas como disponibles por URL y lo aclara en la documentación;
  un test impide que una herramienta que lee BCU vuelva al perfil remoto.

## 0.38.0 - 2026-12-31

- **La superficie por defecto pasa a ser `nucleo`.** Sin configurar nada, el servidor publica 14 herramientas
  —las 12 de uso más frecuente, con `que_puedo_consultar`, más `buscar_herramientas` y `usar_herramienta`— y
  41.380 caracteres en vez de las 72 y 188.784 de la completa (−78 %). Las 72 definiciones viajan en cada
  sesión de un cliente sin búsqueda propia o de un modelo chico; con la acotada, el peso de `tools/list` no
  crece aunque el catálogo sí. `MCP_URUGUAY_SUPERFICIE=completa` pide las 72, que es lo recomendado para el
  cliente que difiere definiciones: el plugin de Claude Code lo fija en su configuración porque sus skills
  nombran herramientas de las 72, y `scripts/humo_wheel.py` y `scripts/sonda.py` lo piden explícito para
  seguir verificando el contrato de las 72 por stdio.
- **`que_puedo_consultar` entra al núcleo** como puerta de entrada de un perfil (escribano, contador,
  periodista o investigador).
- **Las familias solapadas dicen cuándo usar cada herramienta.** Las descripciones de `cotizacion`,
  `cotizacion_mensual`, `serie`, `ipc_uruguay`, `pesos_constantes`, `variacion_real`, `ajuste_alquiler`,
  `nivel_rio`, `nivel_rio_comparado`, `estaciones_cercanas` y las de catálogo nombran la herramienta que
  corresponde al caso vecino, respondiendo a la revisión de Glama (Disambiguation 3/5 con 72 herramientas).
- Procedencia completa: `bajado` distingue el sello de la copia del período y la publicación. Si no hay un sello único, se explica en `faltantes`.

## 0.37.1 - 2026-12-30

- **La vitrina gana un playground en vivo.** `docs/vitrina.html` deja probar consultas reales contra la
  instancia pública sin instalar nada: cada receta se ejecuta contra `/mcp` y muestra el número, la fuente y la
  procedencia (con `sha256`). Se suman modo oscuro, resaltado de sintaxis, búsqueda del catálogo por tokens y la
  versión y el número de herramientas de la instancia leídos en vivo.
- **El servidor acepta el `Origin` https del navegador.** La instancia pública rechazaba con 403 «Invalid Origin
  header» las llamadas de la vitrina: un navegador manda `Origin: https://…`, que no figuraba en la lista de
  orígenes. `_seguridad_para_transport` ahora cubre orígenes `http://` y `https://`, con y sin puerto explícito.
  La protección anti-DNS-rebinding se mantiene: un dominio ajeno sigue rechazado.
- Tres descripciones de herramienta pasan de órdenes a hechos; `pesos_constantes` vuelve a caber en el presupuesto
  del núcleo y la trampa de diligencia debida ya no hace fallar una respuesta negada.

## 0.37.0 - 2026-12-27

- **`leyes`: una ley que la fuente publica dos veces con contenido distinto ya no tumba la herramienta.** Se informa
  en `en_conflicto`, y pedirla por número dice por qué no está. El arreglo del lector salió en `uydatos` 0.22.20.
- **`calidad_agua` ya no relee los 127 MB de OSE en cada consulta.** La copia se parte una vez en un CSV por
  localidad dentro de la caché y cada consulta lee solo el suyo, con el mismo lector: sobre la copia real, las
  filas de las 79 combinaciones de archivo y localidad son idénticas. Una consulta con caché baja de unos 7 s a
  menos de 1 s. El índice ocupa unos 115 MB más en disco y se rehace solo cuando cambia la copia.
  Si el índice no se puede armar, se lee la copia completa y no se reintenta durante una hora; las carpetas de
  un armado interrumpido se borran en el siguiente.
- **Tres rechazos que culpaban al pedido.** `balance_hidrico` responde `SIN_DATOS` cuando el catálogo de INIA no
  ofrece el archivo de una variable y un año (hoy, ANR de 2022) en lugar de `PARAMETRO_INVALIDO`. `clima` con una
  sola fecha dice hasta qué dato se completó el rango y qué extremo falta. `precio_tierra` con solo `hasta` trae
  los diez años que terminan ahí. Vienen de [la auditoría del paquete comercial](docs/2026-12-26-auditoria-contratos-comerciales.md).
- Nuevo prompt `campo_en_salto` y caso resuelto [docs/demo-salto.md](docs/demo-salto.md) (también en inglés):
  arrendamiento de la tierra, lluvia de dos estaciones y agua en el suelo en Salto, 2023 a 2025, cada serie con
  su alcance. Lo regenera `scripts/demo_salto.py`. Son 18 prompts; el remoto general ofrece 17.
- **El 405 del Parlamento depende del origen.** `uru://trampas` y el error de `asistencia_parlamentaria` y
  `proyectos_parlamento` lo dicen con las dos mediciones: los runners de GitHub lo reciben y desde una conexión
  en Uruguay responden. La corrida semanal ya no queda en rojo por ese código. Sigue el issue #2.
- `norma_impo` dice que el Código General del Proceso se pide con tipo `codigo-general-proceso`, número `15982`,
  año `1988`, y ya no ofrece `codigos`, que IMPO contesta con error. La lectura de esa norma necesita
  `uydatos>=0.22.21` (uy-datos-abiertos#198), que pasa a ser el mínimo de este paquete.
- **`stock_ganadero` ya no muestra ruido binario.** Las cifras salen con tres decimales, que son cabezas enteras:
  6561.874 en lugar de 6561.873999999992. La planilla de DIEA ya trae ese ruido; el redondeo corrige menos de una cabeza.
- Nueva herramienta `precio_racion`: alimentos balanceados de la Cámara Mercantil, USD/kg a retirar de planta.
  Fuera del piloto: la Cámara no declara licencia. Pide `uydatos>=0.22.19`. El GET del XLSX puede devolver WAF HTML.

- `validar_documento` y el prompt `escribania` quedan solo en stdio. El remoto ya no propone enviar
  cédulas ni RUT para comprobar el dígito verificador. La URL pública baja de 28 a 27 herramientas.

## 0.36.0 - 2026-12-25

- Nuevas herramientas `poder_compra_leche` (índice de poder de compra de la leche, desde 2014-03) y
  `precio_industria_lactea` (precio de venta de la industria por litro de leche equivalente, desde 2016-01), ambas
  de INALE. Sus términos consideran pública la información y no declaran licencia. Entran al paquete público de
  agua y agro, que queda en 28 herramientas MCP y 15 operaciones JSON.
- Nueva herramienta `stock_ganadero`: vacunos y ovinos al 30 de junio por año (2018 a 2025), del país o de un
  departamento, según el cuadro 10 del Anuario Estadístico Agropecuario 2026 de DIEA-MGAP. La ficha no declara
  licencia. Entra al paquete público de agua y agro. Pide `uydatos>=0.22.18`.
- **Pruebas de extremo a extremo por stdio y humo del wheel.** El servidor corre en otro proceso con las fuentes
  falsas, y el paquete construido se instala y se llama antes de publicarlo.

## 0.35.0 - 2026-12-25

- **`detalle="minimo"` ya no falla con procedencia de varios archivos.** El tipo de salida pedía claves que el
  modo compacto omite, y la llamada devolvía un error genérico. Cierra #97.
- **La procedencia de IMPO, INAC y el BCU ya no dice que la fuente no declara licencia.** Las condiciones del
  Banco de Datos de IMPO y del sitio del BCU y los términos del portal de INAC restringen redistribuir. `licencia` sigue en `null` (no son
  licencias abiertas) y `faltantes.licencia` lo explica con el enlace; con `detalle="minimo"` sale
  `licencia_restringida` en lugar de `sin_licencia`. Para los valores de IMPO (`ajuste_alquiler`) declara la
  duda, que se lee con `detalle="completo"`. `FUENTES.md` cita las cláusulas.
- **`precio_hacienda` sale de la URL pública (25 herramientas).** Los términos del portal de INAC exigen permiso
  previo por escrito para redistribuir sus datos. Sigue en la instalación local, y las instrucciones remotas y `remision_leche` ya no la nombran. Vale desde el próximo
  despliegue: la instancia en 0.34.0 todavía la sirve.
- **`calidad_agua` avisa cuando un pH es imposible.** Melo, segundo trimestre de 2017, trae un pH de 251,0 y salía como
  `max_exacto` sin ninguna advertencia. Ahora ese trimestre suma `fuera_de_escala`, con el valor y la muestra, y la
  `nota` explica la marca. El máximo sigue siendo el que publicó OSE, y los trimestres sin valores imposibles no
  cambian. Exige `uydatos` 0.22.17. Cierra #94.
- **`balance_hidrico` ya responde el año en curso.** Un mes a medio publicar hacía rechazar el año entero. Ahora
  trae los meses cerrados y la `nota` dice cuál falta; si todavía no hay ninguno cerrado, se rechaza con el motivo.
- **`adjudicacion` ya no llama tarifa a un monto que es el total.** El aviso miraba solo la unidad: la compra 1352439
  (24 MENSUAL y 60 HORA) lo traía, aunque cantidad por precio más IVA da el monto publicado. Ahora avisa solo si la
  cantidad es 1 en una unidad de tiempo, y dice que *puede* ser una tarifa, porque ARCE no lo aclara. Suma MENSUAL y
  ANUAL, que es como ARCE escribe los abonos y las licencias y no avisaban.
- **Las trampas de la evaluación se corrigen en los dos sentidos.** Una respuesta inventada aprobaba si usaba una
  palabra del tema. Ahora tiene que avisar y no puede afirmar lo que la pregunta prohíbe (`no_debe_afirmar`), y cada
  trampa trae ejemplos buenos y malos que un test comprueba. Hay ocho trampas nuevas, con su fuente guardada o el
  motivo por el que no hay documento. Los resultados de trampas anteriores no son comparables. No cambia ninguna
  herramienta. Véase [evals](evals/README.md).

## 0.34.0 - 2026-12-23

- **`valor_bps` sale de la URL pública (26 herramientas).** El sitio del BPS no acepta conexiones desde el
  VPS, que está fuera de Uruguay, mientras que desde una conexión uruguaya abre bien: el precalentado del
  2026-12-23 en 0.33.0 dio timeout a los 187 s en los cuatro indicadores, y los clientes cortan cerca de los
  60 s. Sigue en la instalación local. `--precalentar-piloto` ya no lo baja y `docs/perfil-contador.md` lo
  pasa a «Con la instalación local».

- **Estado observado del paquete comercial.** `/v1/estado-datos.json` y `uru://estado-comercial`
  resumen la última respuesta comercial validada: período devuelto, descargas declaradas, registros
  y nulos. No consultan fuentes, no prometen actualidad ni modifican las cinco respuestas de datos.
  Estado acotado en memoria; sin argumentos, ubicaciones ni mensajes de error. Véase
  [alcance y límites](docs/estado-datos-comercial.md).

- **Paquete comercial inicial, optativo.** `MCP_URUGUAY_HTTP_PAQUETE=comercial` limita MCP, JSON y
  OpenAPI a las cinco funciones con licencia verificada. No publica catálogos ni pasarelas hacia las
  excluidas. `general` conserva la superficie anterior; una configuración desconocida falla al arrancar.
  Las notas de origen se sirven por `/v1/origen.json` y `uru://origen-comercial`, y las respuestas JSON
  las enlazan sin alterar el cuerpo. Reutiliza la caché, saneamiento, turnos y límite de concurrencia.
  No activa un cobro, despliega ni cambia instalaciones.

- **La grilla de INIA-GRAS declara su licencia verificada.** `balance_hidrico` conserva sus cifras y
  esquemas, pero su procedencia ahora registra `odc-uy` para IBH, ANR y PAD, según los metadatos de
  los tres conjuntos del catálogo consultados el 2026-12-14. No asigna licencias a otras fuentes.

- **Aceptación comercial más estricta.** Rechaza redirecciones, notas de origen o estado incompletos
  y catálogos paginados o duplicados antes de certificar el endpoint.

- **La extensión `.mcpb` vuelve a empaquetarse.** El esquema 0.4 de MCPB rechaza claves propias en la raíz
  de `manifest.json`, y con `schema_version` ahí `mcpb pack` fallaba: las Releases 0.32.0 y 0.33.0 salieron
  sin la extensión. `schema_version` pasa a `_meta["io.github.manusabbath-arch/mcp-uruguay"]`; `diagnostico`
  la sigue devolviendo igual.

- **Staging local reproducible, sin acceso a fuentes reales.** La sonda comprueba las 27 herramientas
  generales únicas y 288 observaciones sintéticas cuando se siembra el fixture. El comprobador de
  configuración conserva sus validaciones incluso con Python optimizado. Es una receta de pruebas,
  no un despliegue ni una comprobación de disponibilidad de las fuentes.

## 0.33.0 - 2026-12-23

- **Arreglo: `paridad_combustibles` encuentra los componentes de Gasolina Super 95.** El CSV de
  URSEA publica «Gasolina Super 95» sin tilde y la comparación fallaba; ahora compara sin tildes ni
  mayúsculas (también acepta «Gasolina Súper 95»). Si un producto no tiene componentes, lo avisa en
  `avisos` en lugar de devolver `desglose_ultimo` vacío en silencio.

- **`compras_estado` ya no suma dos veces lo que la ARCE publicó dos veces.** Una adjudicación con el mismo
  comprador, proveedor, fecha de adjudicación e ítems (catálogo, cantidad, precio y moneda) que otra de ocid
  menor va en `posibles_duplicados`, con el ocid del que es copia y su importe, y sale de `total_depurado`;
  `total_pesos` la sigue contando. Medido en los archivos de la ARCE: 1.918 adjudicaciones en 2025 y 5.850 en
  2024. La Intendencia de Salto 2025 pasa de $347,8 millones a $297,1 millones depurados. Es una marca y no
  un borrado: el archivo no trae el número de resolución, y dos compras legítimas idénticas del mismo día dan
  la misma huella. Campos nuevos: `posibles_duplicados` (recortado con `cantidad`),
  `posibles_duplicados_total` e `importe_duplicado_pesos`, y el aviso `posibles_duplicados`. Una copia se
  descuenta solo si su original también entra en la consulta: con `modalidad` pueden tener distinta.

- **`total_depurado` cambia de criterio: saca registros imposibles, no ítems grandes.** Hasta ahora restaba
  cualquier ítem que solo pasara el 20 % de la consulta, y así una obra real de una intendencia salía del
  total. Ahora ese 20 % solo avisa (`item_dominante`), y lo que sale es el ítem en pesos que vale más de diez
  veces todo lo demás que su comprador adjudicó en pesos ese año, si tiene más de 20 ítems en pesos. Va con
  el aviso `registro_imposible` (ocid, organismo, importe y `veces_el_resto`), y `items_depurados` los
  cuenta. Medido en los archivos de la ARCE: en 2025 marca 1210976 de UTE ($70.906 millones, 16,7 veces el
  resto) y 1251613 de la DNT ($1.353 millones, 130,5 veces); en 2024, 1154329 de UTE (17,9 veces). Los ítems
  en otras monedas no se marcan.

- **Un ítem repartido entre proveedores cuenta como un ítem.** La ARCE publica una fila por proveedor, cada una
  con su parte de la cantidad, y `mayores_items` y el aviso del 20 % las miraban sueltas: la obra del acceso a
  Belén (1209547) eran dos filas de 0,5 al 13,5 % de Salto 2025 y el aviso no saltaba. Ahora se juntan las
  filas del mismo ocid, catálogo, descripción, unidad, precio y moneda de proveedores distintos: es un ítem al
  27 % con dos proveedores, y avisa. Dos filas iguales del mismo proveedor no se juntan (OSE i410825 trae dos
  veces «Rubros Globales 2025» de $763 millones). Campo nuevo `proveedores` en cada mayor ítem y en la evidencia de `item_dominante`.
  El total no cambia.

- **Las copias ya no tapan un registro imposible ni inflan el aviso del 20 %.** Una copia de
  `posibles_duplicados` no suma al resto del comprador: un registro imposible publicado dos veces valía una
  vez el resto y no se marcaba. Y si un ítem repartido tiene una fila que es copia, el aviso del 20 % pesa
  solo las otras. Con los archivos de la ARCE de 2024 y 2025 no cambia ninguna marca ni ningún total.

- **El kit del contador, en la URL pública.** `vencimientos_dgi`, `tasas_dgi`, `valor_bps` y `variacion_real`
  pasan al remoto (27 herramientas): el perfil contador de `que_puedo_consultar` respondía 3 de sus 11
  herramientas en la URL pública y ahora 10 (falta `ipc_uruguay`). Cada consulta baja una página de la DGI o
  del BPS, con caché de 6 a 24 horas; `variacion_real` usa la misma UI del BCU que `pesos_constantes`. Las
  cuatro devuelven `contrato_datos` (`vencimientos_dgi` como `sin_valores`: son fechas). `--precalentar-piloto`
  baja también el calendario, las tres tasas y los cuatro valores del BPS. El `tools/list` completo sube 152
  caracteres. `docs/perfil-contador.md` suma la tarea 6.

## 0.32.0 - 2026-12-21

- **Contrato de datos v1.0** (`CONTRATO.md`). Las 23 herramientas del remoto devuelven `contrato_datos`:
  por cada serie de números de la respuesta, dónde están sus valores y sus períodos, la unidad, si es
  provisorio o definitivo, la fecha de publicación y la URL de la fuente, y si el valor lo calculó el
  servidor y cómo (`calculo`). Lo que no se sabe va a `faltantes` con su motivo. Es por serie y no valor por
  valor: en una respuesta de `clima` de diez días son 3.119 de 42.173 caracteres. Solo esas 23 lo publican en
  el esquema: el `tools/list` sube 874 caracteres y el núcleo 266 (en 3.10).

- **`que_puedo_consultar(perfil)`: por dónde empezar.** Para escribano, contador, periodista o investigador
  devuelve las herramientas que le sirven, para qué, y tres preguntas modelo para copiar. Cada una dice si se
  usa en la URL pública (`en_remoto`) o solo con la instalación local. Es la herramienta 63 y la 23 del remoto:
  el `tools/list` sube 1.552 caracteres.

- **Guía para conectarse sin saber de MCP** (`docs/conectar.md`): Claude web y Desktop, ChatGPT y Mistral, con
  plan necesario, pasos, fricciones conocidas, preguntas de prueba y la fuente oficial de cada paso. Las
  capturas están marcadas y faltan. Dos páginas con cinco tareas resueltas paso a paso y lo que el servidor no
  hace: `docs/perfil-escribano.md` y `docs/perfil-contador.md`.

- **El servidor público cuenta su uso, sin saber quién lo usa.** Cada llamada suma en un archivo por día:
  la herramienta, si respondió, rechazó el pedido, la fuente no respondió o falló el servidor, y la familia
  del cliente (Claude, ChatGPT, Mistral). No guarda IP, argumentos, respuestas, el `User-Agent` completo ni
  ningún identificador, y vive fuera de la caché que `diagnostico` muestra. `python -m
  mcp_uruguay.telemetria 2026-W51` da el resumen de una semana. La política de privacidad lo dice, y
  `MCP_URUGUAY_TELEMETRIA=0` lo apaga. Por stdio no se cuenta nada. La familia sale del `clientInfo` que la
  spec 2026-07-28 manda en cada pedido, y si no viene, del `User-Agent`.

- **Criterios de uso junto al número.** Lo que hay que saber antes de usar un dato en un trabajo viaja en la
  misma respuesta, en `criterios`: `id`, texto, fuente y fecha de revisión. Son ocho al empezar, sacados de lo
  que ya estaba escrito y revisado (la guía de la DGI para la cotización y `docs/escribanias.md`), en
  `cotizacion`, `cotizacion_mensual`, `pesos_constantes`, `variacion_real`, `validar_documento`, `feriados`,
  `leyes`, `geocodificar_direccion` y `ajuste_alquiler`. La regla fiscal de la DGI deja la `nota` de
  `cotizacion` y pasa a ser el criterio `crit-cotizacion-fiscal-dgi`. Solo publican la clave las herramientas
  que tienen criterios: el `tools/list` sube 549 caracteres (núcleo +305). Lista y cómo se suma uno:
  `docs/criterios.md`.

- **El remoto, verificado contra la spec MCP 2026-07-28.** `server/discover`, pedidos sin handshake ni
  sesión, los 400 por encabezados que no coinciden o versión no soportada, y la compatibilidad con clientes
  anteriores quedan fijados en `tests/test_spec_2026.py`. Lo que falta está en
  `docs/2026-12-18-remoto-spec-2026-07-28.md`: desplegar (el remoto público sigue en la 0.29.0) y probar con
  los clientes reales.

- **Sprint 4: snapshot, versión de esquema y banco de evaluación.** Nuevo `mcp_uruguay.snapshot`
  (`python -m mcp_uruguay.snapshot construir|verificar|instalar`, y `--snapshot-instalar` al arrancar):
  tar.gz determinista de las fuentes pesadas con `MANIFIESTO.json`, sha256 por archivo y del archivo;
  instala sin pisar copias existentes y sin red. `SCHEMA_VERSION` (`1.0`) viaja en `manifest.json` y en
  `diagnostico`. Banco de 34 preguntas reales en `evals/banco_plan.json` con herramienta, argumentos,
  techo de respuesta y prueba de cero rechazos de validación (Sprint 4.7). El workflow
  `.github/workflows/snapshot.yml` adjunta el snapshot y su sha256 a cada Release publicada.

- **Sprint 3: catálogo a nivel de archivo y vista previa.** Nuevas `buscar_recursos(consulta, formato,
  limite, pagina)` (título, dataset, formato, año, URL) y `vista_previa(dataset, filas, formato)` (esquema y
  primeras filas del datastore de CKAN sin bajar el XLSX/CSV; si no hay datastore lo explica).
- **Recursos y flujo nuevos.** `uru://normas` (Decreto 375/011 y UNIT 833:2008, sin veredicto),
  `uru://recetas`, `uru://estaciones/salto-grande`, `uru://docs/en` y la plantilla
  `uru://feriados/{anio}`. Nuevo prompt `informe_semanal_rio` y su skill generada.
- **Unidades y escalas.** `estaciones_cercanas` declara `unidades` (P mm, H m, Q m³/s) marcadas como
  inferidas; el glosario aclara que CTM Salto e INA Concordia/Salto Grande Arriba/Abajo no comparten cero.

- **Sprint 2: vocabulario de fechas y ejemplos.** `clima` acepta un solo extremo (el otro se completa con
  el inicio o el fin de la serie) y fechas relativas (`hoy`, `ayer`, `ultimo_habil`); `nivel_rio` y
  `nivel_rio_ina` aceptan las mismas palabras; `feriados` suma `fecha` para un día suelto. Las 65
  herramientas publican un ejemplo de llamada en `inputSchema.examples` y en `docs/herramientas.md`.
- **Catálogos y candidatos.** Nueva `catalogo(tipo)` con estaciones CTM, localidades OSE, escalas INA,
  categorías de hacienda y fuentes declaradas. `estaciones_cercanas` acepta `localidad`/`departamento`.
  Una estación desconocida sugiere 3 nombres y apunta a `catalogo`, no a una herramienta que pide otro dato.
- **Serie genérica y montos.** Nueva `serie(indicador, desde, hasta, agregacion)` sobre BCU e índices
  IPC/IPC_AR/IPCA_BR, mensual o diaria. `pesos_constantes` acepta una lista
  `[{"mes":"AAAA-MM","monto":1000}]` además del objeto etiqueta→monto.

- **Sobre de error común.** Todas las herramientas devuelven los errores en un JSON con `codigo`
  (`VALIDACION`, `SIN_DATOS`, `FUENTE_CAIDA`, `SIN_CACHE`, `PARAMETRO_INVALIDO`), `mensaje`,
  `sugerencia`, `fuente`, `url_fallida`, `ultimo_intento`, `reintentar_en` y `detalle_tecnico` aparte
  (que el piloto HTTP omite). El rechazo del BCU para un mes que no publica ya no filtra el XML crudo:
  explica que el BCU no publica ese período.
- **Frescura uniforme.** Las respuestas con copias traen `edad_horas`, `desactualizado`,
  `vigente_hasta`, `datos_hasta` y, si corresponde, `copia_vencida` + `aviso`. `clima` y `calidad_agua`
  ahora avisan cuando el refresco falló y se sirvió la copia anterior.
- **`estado_fuentes` y `uru://estado`.** Nueva herramienta y recurso MCP con última descarga, último
  intento fallido, atraso de la copia, tamaño y umbral de frescura por fuente. No sale a la red.
- **Procedencia como manifiesto.** Varias copias de la misma fuente se agrupan en un bloque con
  `archivos`; `detalle="minimo"` lista nombres (o el patrón primero/último si son muchos), sin sha256
  ni motivos largos. `clima` pasa de 56 bloques repetidos a uno. Los metadatos internos
  (`ina/meta_*.json`) van en `cache`, no en `procedencia`.
- **`cita` reproducible.** Una línea por respuesta con fuente, período, fecha de descarga y los
  primeros 8 caracteres del sha256.
- **Ajustes de salida.** `balance_hidrico` redondea a 1 decimal y etiqueta cada década
  (`{decada, valor}`); `avisos_inumet` trae solo vigentes salvo `incluir_vencidos=true`;
  `calidad_agua` devuelve por defecto los últimos 4 trimestres y expone `ultimo_trimestre`.

- **Qué es y qué no es, por escrito.** `AVISO-LEGAL.md` dice que el proyecto es independiente, que no es
  asesoramiento notarial, contable ni fiscal y que un valor se verifica en la fuente antes de usarlo en un
  documento. `FUENTES.md` lista cada fuente con su URL, su licencia (o «No declara licencia») y su
  frecuencia, con la evidencia de cada licencia. El README abre con lo que lo distingue: la procedencia
  verificable de cada número.

- **La nota dice a quién le falta el archivo.** `compras_estado` avisa que la ARCE no incluye a todos los
  compradores: medido el 2026-12-17 con el archivo de 2025, faltan las intendencias de Durazno, Lavalleja,
  Maldonado, Rocha y Soriano. Que un organismo no aparezca en el ranking no es que no haya comprado, y
  antes eso solo se decía al pedir uno de esos organismos, no al mirar el año entero.

- **El glosario dice las dos formas de fecha.** Las descripciones piden `AAAA-MM-DD` y el servidor acepta
  además `DD/MM/AAAA`: era una capacidad que nadie sabía que existía y que ya hizo fallar un test de otra
  línea. El contrato queda escrito en `uru://glosario`.

- **Las listas recortadas dicen cuántos hay.** `compras_estado` suma `organismos_total` y
  `senales.por_organismo_total`: las dos listas salen cortadas por `cantidad` y antes no decían cuánto
  quedaba afuera. Medido el 2026-12-17 con el ZIP de 2025: 274 organismos con importe convertible, y la
  lista de 50 cubre el 96,5 % del importe. Es la misma omisión que ya se había corregido en
  `compras_proveedor`.

- **Una puerta para la release: `scripts/release.py comprobar`.** Se niega a autorizar si el árbol tiene
  cambios sin commitear, si `origin/main` tiene commits que el HEAD no tiene —lo que dejó cuatro sesiones
  afuera en la 0.31.0—, si el CHANGELOG no tiene sección para la versión o está vacía, si hay una versión
  más nueva sin cerrar arriba, o si la etiqueta ya existe. No publica ni empuja: informa, sale con 1 y deja
  la decisión en manos de una persona.

- **Los conteos de la portada tienen test.** `tests/test_portada.py` exige que el número de herramientas,
  los caracteres de `tools/list`, el núcleo con su porcentaje, los prompts y los recursos coincidan con lo
  que mide el servidor. La 0.31.0 se publicó diciendo «56 herramientas» y «15 prompts» cuando tenía 61 y
  16; la tabla de herramientas estaba cubierta, los conteos en prosa no.

- **Un test rojo para los invariantes de `senales`.** Sobre el ZIP real: el importe de la concentración es
  el total cuando no se filtra por modalidad, el ranking no suma más que eso, y la fila de un organismo es
  idéntica a consultarlo solo. Es el seguro contra lo que los fixtures sintéticos no ven —el
  `organismos_total` lo encontró el humo con datos reales, no 95 tests—.

- **Los números de la portada, al día.** El árbol dice **62 herramientas** y ~154.000 caracteres en
  `tools/list`; el núcleo, 13 herramientas y 35.262 (−77 %). La 0.31.0 se publicó con «56 herramientas» en su
  README y en `docs/superficie.md`, y con «15 prompts» cuando hay 16: la tabla de herramientas sí estaba al
  día, los conteos no.

- **El rechazo de un año sin archivo apunta a la herramienta que sí lo responde.** Desde la 0.31.0 el servidor
  sirve el año en curso con `adjudicaciones_recientes` y `adjudicacion`; el mensaje seguía diciendo «este
  servidor sirve los años cerrados» y, en el caso del año futuro, prometía una lista de años que ya no daba
  (se sacó en la 0.19 para no volcar los 24 del catálogo). Ahora nombra las dos herramientas y no promete nada
  que no cumpla.

- **`compras_proveedor` acepta un `ocid` en lugar del documento.** Es el pivote sin identidad: con el `ocid` de
  un proveedor dominante —que `compras_estado` ya devuelve— dice en qué otros organismos aparece ese mismo
  proveedor, cuánto y con qué expedientes, **sin nombre ni documento**. Responde «el que concentra en esta
  intendencia, ¿es el mismo que aparece en ASSE y en la Armada?», que hasta hoy no tenía respuesta. Un test
  exige que las dos entradas den los mismos números para el mismo proveedor.

- **Nuevo: `compras_proveedor`.** Cuánto se le adjudicó a un proveedor en un año, por organismo, a partir
  de su RUT o cédula: importes en pesos, procesos, hasta cinco `ocid` por organismo y, si se pide
  `organismo`, qué parte del importe de ese organismo es suya. **El documento lo aporta quien pregunta y la
  respuesta no trae el nombre**: la dirección es documento → agregados, nunca gasto → personas. Rechaza con
  motivo un documento que no figure —no es «no vendió»— y avisa que, si es de una persona física, lo que le
  vendió al Estado es un dato personal. La decisión que sigue pendiente, con sus tres opciones, está en
  `docs/2026-12-15-proveedores-identificados.md`.

- **Una compra, dos caminos, la misma cifra.** `compras_proveedor` convierte con la misma
  `compras.convertir` y la misma fecha de adjudicación que `compras_estado`; un test suma lo adjudicado a
  veinticinco proveedores y lo compara con el total del organismo.

- **`senales.umbrales`: los umbrales en la respuesta.** Los dos porcentajes de aviso (80 % de concentración
  en los cinco mayores proveedores, 90 % de procesos sin modalidad) y el mínimo de veinte procesos viajan en
  cada respuesta. Quien lee clasifica cada fila de `senales.por_organismo` con el mismo criterio que el
  servidor, sin abrir la documentación ni el código; y el aviso de concentración ya no repite un p90 medido
  que envejece, sino el umbral que usa.

- **`senales.por_organismo`: el ranking para priorizar una revisión.** Las mismas dos señales —concentración
  de proveedores y falta de modalidad— repetidas en cada organismo con importe en pesos, ordenadas de mayor
  a menor y cortadas con `cantidad`. Es la pregunta de la auditoría («¿dónde miro primero?») sin pedir
  organismo por organismo. Va por importe y no por concentración: ordenar por concentración pondría arriba a
  los organismos de un solo proceso, donde el 100 % no significa nada. Un test exige que la fila del ranking
  sea idéntica a consultar ese organismo solo.

- **`compras_estado` dice quién se lleva el gasto.** El bloque `senales` reparte el importe entre
  proveedores (%, top 1, 5 y 10), informa la cobertura y los `ocid` de cada proveedor dominante, y cuenta
  los procesos sin modalidad. No lleva nombres ni documentos: el archivo los trae y una persona física que
  le vende al Estado es un dato personal; el nombre se cita por `ocid` en el portal de la ARCE. La base de
  las señales no aplica el filtro `modalidad` —si lo aplicara, pedir «Compra Directa» volvería cero la
  falta de modalidad— y los porcentajes son sobre el importe de esa base, con `cobertura` aparte.

- **`avisos`: los mismos avisos, legibles por un programa.** Cada uno con `codigo` estable, `alcance`,
  `motivo` y `evidencia` con el `ocid` o los números que lo comprueban. `aviso` sigue igual.

- **Dos umbrales medidos, no elegidos.** El aviso de concentración salta con el 80 % del importe en los
  cinco mayores proveedores y el de modalidad con el 90 % de los procesos sin modalidad. Medido el
  2026-12-14 con el ZIP de 2025 sobre los 231 organismos con veinte procesos o más: mediana 56,3 % y p90
  81,5 % para la concentración, mediana 80,2 % y p75 91,9 % para la falta de modalidad. Con menos de veinte
  procesos se devuelve la cifra y no se avisa. El detalle está en
  `docs/2026-12-14-senales-de-compras.md`.

- **`compras_estado` no retiene el RUT del proveedor.** Para agrupar la concentración guarda un hash de
  ocho bytes de su identificación. Medido: las 140.128 adjudicaciones activas de 2025 traen identificación,
  así que no se pierde ninguna.

- **`tools/list` crece 2.761 caracteres** por la salida tipada de `senales` y `avisos`. Los docstrings de
  los tipos nuevos van como comentarios: en la clase viajaban al esquema y costaban 3.800.

## 0.31.0 - 2026-12-14

- **`llamados_abiertos` filtra por comprador y pagina.** `organismo` compara el nombre entero (sin
  tildes): medido el 14/12/2026, `texto="Intendencia de Artigas"` traía dos llamados de Maldonado
  porque el objeto nombraba la Avenida Artigas, y `"paysandu"` traía 13 cuando Paysandú tenía 5.
  `desde` y `siguiente` paginan: Montevideo tenía 93 abiertos y el tope es 50. Cada llamado trae `id`
  y `procedimiento`. Un organismo o un inciso sin llamados lleva `aviso` en vez de un cero mudo, y un
  `cierra_antes` ya pasado se rechaza.
- **Adjudicaciones del año en curso: `adjudicaciones_recientes` y `adjudicacion`** (60 herramientas).
  `compras_estado` lee el archivo anual de ARCE, que no tiene 2026 (el dataset no cambia desde el
  19/01/2026) y en 2025 no trae cinco intendencias. La primera lista las publicaciones de adjudicación de un
  organismo en un rango, con el aviso `truncada` cuando ARCE corta en 1000 (Montevideo, 2026); la segunda
  lee una compra por id con sus ítems, adjudicatarios, cantidad y unidad, y avisa cuando el monto es una
  tarifa (una vigilancia de $ 361,45 es 1,00 HORA). Medido el 14/12/2026: 40 de 40 adjudicaciones de una
  lista de leads de intendencias coinciden con la suma de los ítems de su proveedor.
- **`proyectos_fdi`: la cartera del Fondo de Desarrollo del Interior por departamento** (61 herramientas),
  del tablero de ejecución de la OPP: estado, financiamiento, certificado, saldo y el último mes con avance
  de obra pagado. No había fuente del FDI: medido el 14/12/2026, una lista de leads trataba como «aprobado,
  sin licitación» el pluvial Ventura Píriz de Rivera, que figura en EJECUCIÓN con $ 12,7 millones
  certificados en agosto y setiembre.
- **Validar una lista de documentos en una llamada.** `validar_documento` acepta `numeros` (hasta 1000):
  medido el 14/12/2026, validar 397 RUT de una lista de contratistas costaba 397 llamadas. Es cálculo
  local, sin datos de nadie; `debida_diligencia` sigue de a uno.
- **Sanciones por razón social.** El 95 % de las resoluciones trae el RUT ilegible y la respuesta decía
  «buscá por razón social» sin forma de hacerlo: `razon_social` (con RUT) lista aparte las que coinciden
  por nombre, sin darlas por propias del RUT.
- **Un documento de 9 a 11 o de 13 dígitos se rechaza diciendo qué largo tiene un RUT y una cédula**; antes
  un RUT con un dígito de menos recibía un error que hablaba solo de cédulas.
- **El glosario dice cómo se llama el parámetro de búsqueda en cada herramienta** (`buscar`, `texto`,
  `consulta` o `tema`), atado al registro por un test. No se renombra: rompería a los clientes.

- **Exige `uydatos` 0.22.14**, que trae `arce_adjudicaciones` y `opp_fdi`.
- **El desempleo trimestral no depende del orden de la planilla.** El último período y los avisos de
  cobertura salen del período mínimo y máximo de la serie, no de la primera y la última fila.

## 0.30.0 - 2026-12-14

- **Las respuestas dicen hasta dónde llegan.** IPC de Argentina y Brasil, desempleo, cotización mensual,
  observaciones de INUMET, nivel del río, ríos del país, avisos, ventas y precios de combustible, BPS,
  comisiones, compras y elecciones declaran en `nota` la cobertura o el límite que antes se perdía.
  Las sanciones de `debida_diligencia` traen el `tipo` (#61 a #65).
- **Geocodificador** (uydatos 0.22.13): deja de aceptar una calle por compartir una sola palabra
  ("JULIO DELGADO" por "18 DE JULIO"). Otros casos, como "Calle 5", siguen sin poder verificarse.
- **El aviso de vencidos ya no rompe la concordancia.** Dice «Avisos vencidos en la lista: N» en vez de «1 ya venció» con cualquier número.

## 0.29.0 - 2026-12-14

- **API JSON de agua y agro.** El mismo proceso `--remoto` expone `GET /v1/<función>` para el paquete
  de trece y `GET /v1/openapi.json`, generado desde los esquemas MCP. Reutiliza sus respuestas,
  procedencia, validación y ejecución; comparte el límite por IP y los controles de Host. La nota de
  origen distingue licencias verificadas y pendientes: no presume permiso comercial para todo el
  paquete. No despliega ni envía una postulación.

- **Agua y agro en el modo remoto.** Se agregan las diez herramientas que faltaban del paquete de
  trece; las doce existentes se conservan (22 en total). Reutilizan la misma caché, procedencia,
  errores saneados, turno por herramienta y límite de dos llamadas simultáneas. Es preparación local:
  no afirma un despliegue ni cambia la forma de ninguna respuesta.

- **Una norma que IMPO no publica ya no se reintenta, y se distingue de una caída.** `norma_impo` no
  separaba dos cosas distintas: que la fuente conteste que esa norma no está y que la fuente no
  responda. Medido el 2026-12-13, por una ley inexistente IMPO devuelve **200 con su página de ingreso**
  (4.450 bytes, el mismo sha256 `3fb221a8…` para dos números distintos) en lugar de un JSON, y eso se
  rechazaba en cada llamada con «llegó HTML, no JSON». Ahora la caché guarda esa copia **aparte**
  (`impo_normas/<tipo>-<numero>-<anio>.sin-datos.json`: nunca encima de los datos), la respuesta dice
  que IMPO no publica esa norma, con el motivo y el sello de la copia que lo prueba, y dentro del `ttl`
  (7 días) no se vuelve a salir a la red. `cache.archivo` gana el parámetro opcional `ausencia` y la
  excepción `SinDatos`: una página distinta (un corte, un mantenimiento), una bajada que falla o una
  respuesta cortada siguen subiendo como error, y una copia legible que ya teníamos se sirve con
  `copia_vencida` en vez de pisarse con una página. El 404 de `decretos` queda afuera: `uydatos.red`
  lo convierte en un error sin cuerpo que citar.

- **La comparación entre servidores MCP entra al repo.** `evals/comparar.py` corre las mismas
  preguntas, con el mismo modelo y prompt, contra cada brazo: este servidor publicado, otros
  servidores MCP, y el modelo solo. Separa `abstencion` (hueco de cobertura) de `incorrecta` (la
  cifra plausible pero falsa, la métrica central) y la corrección es mecánica, sin juez.
  `evals/validez.py` registra identidad del brazo y manifiesto del experimento (hash de prompt,
  banco y brazos) para que `--reanudar` no mezcle condiciones, exige un preflight con llamada MCP
  real y deriva por fila si la abstención es del servidor o de un permiso del cliente.
  `evals/aislamiento.py` corre los servidores de terceros con un entorno mínimo: ni
  `ANTHROPIC_API_KEY` ni el resto del entorno del padre llegan al hijo, y los valores de `env` viajan
  por environment, no por argv. `evals/motor_codex.py` y `evals/motor_ollama.py` agregan motores por
  suscripción y local. Viene de la rama `task/M-1206-222703`, sin integrar desde el 2026-12-06.
  Dos contratos se ajustaron al integrarla: `evaluar._llamar` ya no envuelve una cuota agotada en
  `error_429` (el comparador la necesita para cortar sin reintentar) y `comparar` trata un
  `motivo_fin` `error_*` como `error_motor`, porque `preguntar` no levanta. El brazo propio queda
  pineado a la 0.27.0 de PyPI: la 0.18.1 del banco original estaba vieja. No cambia ninguna
  herramienta.

- **Cuatro lectores de `uydatos` que el servidor no publicaba.** `costo_construccion` (ICCV del INE: las
  tres series, base junio 2023 = 100, variación mensual publicada, los meses corregidos con su nota y el
  factor entre dos extremos; `publica` es la única que llega a 1976), `indice_salarios` (IMS general,
  nominal, base julio 2008 = 100: sirve para cocientes, no descuenta inflación), `remision_leche` (INALE:
  litros remitidos a plantas y composición desde 2002, con grasa y proteína como fracciones, que es como
  las publica la fuente) y `balance_hidrico` (INIA-GRAS: IBH, PAD o ANR de la celda de 30 km más cercana
  a un punto, mes a mes con sus tres décadas; es un modelo para una pastura, no una medición, y la fuente
  no declara umbrales de sequía, así que no se clasifica ninguna celda). Los dos índices rechazan un
  extremo fuera de la serie en vez de recortarlo; el año por defecto de `balance_hidrico` es el último
  cerrado, porque el actual se publica con el mes a medio cerrar y el lector lo rechaza. No cambia
  ninguna herramienta existente.
- **`leyes` sale de las fuentes caídas conocidas.** El 2026-12-13 el CSV del Parlamento volvió a llegar
  entero (dos bajadas frescas de 1.088.290 bytes, 64 leyes de 2025, sin copia vencida), así que la
  corrida semanal ya no lo informa como `CAIDA`: si vuelve a cortarse, el rojo dice `ERROR` y se re-agrega
  con el issue #2. `uru://trampas` deja de listarlo entre las fuentes que hoy no responden.
- **`precio_hacienda` y `precio_tierra` pasan al módulo `agro`.** Estaban en `impuestos`, que no es su
  lugar; `MCP_URUGUAY_MODULOS=agro` ahora los devuelve junto con la leche y el balance hídrico. Es un
  cambio para quien filtre por módulo.

## 0.28.0 - 2026-12-13

- **La instancia pública pasa de cinco herramientas a doce.** Se suman `validar_documento`, `feriados` y
  `semana`, que son cálculo local y no tocan la red, y `cotizacion`, `cotizacion_mensual`,
  `pesos_constantes` y `ajuste_alquiler`, que salen a la red la primera vez y quedan en la caché del
  servidor. Medido con la caché vacía el 2026-12-13: 14 a 391 ms y 4 a 258 KB por herramienta; las doce
  suman 12.008 caracteres en `tools/list`. El precalentamiento del piloto ahora también llena la caché de
  las tres de índices. Cambia lo que publica el modo remoto, no lo que devuelve ninguna herramienta.
- **Seis herramientas dejaron de citar «fuente no reconocida».** El contrato de procedencia no clasificaba
  las carpetas de caché `impo/`, `inumet_avisos/`, `diea/`, `dinagua/`, `bps/` y `dgi/`, así que
  `ajuste_alquiler`, `avisos_inumet`, `precio_tierra`, `rios_del_pais`, `valor_bps` y `vencimientos_dgi`
  devolvían, junto a su fuente, un bloque «Fuente no reconocida por el contrato de procedencia». El test
  que lo detectaba los tenía en `xfail`; ahora la lista está vacía y falla si aparece una carpeta nueva
  sin clasificar.
- **Las sesiones terminadas se pueden cerrar, y ahora se distingue lo que no se puede tocar.**
  `scripts/sesiones.py sesiones` clasifica cada worktree (`integrada`, `redundante`, `pendiente`,
  `sucia`, `detached`, `bloqueada`, `desaparecida`) sin escribir nada, y `cerrar --de-verdad` retira
  los `integrada` con `git worktree remove` sin `--force` y borra su rama. Vuelve a clasificar bajo el
  bloqueo común y no toca lo `pendiente` ni lo `redundante`: el mismo parche con otro SHA no prueba
  que no quede una decisión abierta. Una sesión `integrada` con rutas ignoradas queda retenida, porque
  `main` solo prueba lo versionado y `git worktree remove` borra `.venv/` o `evals/resultados/` sin
  preguntar; `--con-ignorados` lo acepta de forma explícita. Un worktree integrado que todavía tiene
  un proceso viviendo ahí queda `en uso` y no se retira: cerrar la sesión de otro no es parte de este
  trabajo. En este repo había 37 integrados acumulados, 33 con rutas ignoradas y uno en uso.
  No cambia ninguna herramienta.
- **Publicar deja de poder quedar a medias en silencio.** `publicar.yml` mide la descripción de
  `server.json` antes de construir —el registro rechaza más de 100 caracteres y en la 0.23.0 eso pasó
  después de que PyPI ya tenía la versión— y, después de `mcp-publisher publish`, consulta el registro
  y falla si la versión de la etiqueta no figura como `isLatest`. `tests.yml` avisa si alguna Release
  desde la 0.20.0 no está en PyPI, que es lo que dejó invisible la 0.26.0 con su entorno sin aprobar.
  Las dos causas medidas, en `docs/2026-12-13-registro-mcp-versiones-ausentes.md`. No cambia ninguna
  herramienta.

## 0.27.0 - 2026-12-13

- **`bajado` cita la copia que aportó el dato más nuevo, no la más vieja.** Cuando una respuesta se
  arma con varias copias —`nivel_rio` con su rango por defecto de 14 días, `cotizacion` y
  `cotizacion_mensual`, `pesos_constantes` y `variacion_real` con la UI, `calidad_agua` y
  `proyectos_parlamento`— `bajado` era el sello de la copia más vieja. `nivel_rio("Salto")` devolvía
  una lectura del 13/12 con la fecha de la copia de noviembre. Ahora es la de la copia que aportó el
  dato más nuevo; cada copia conserva la suya, con su sha256, en `procedencia`, y la más vieja de esa
  lista es el límite de frescura. Cambia el valor de un campo existente, no su forma: versión menor.
  La regla queda escrita en `docs/estabilidad.md` y en `uru://citar`.
- **`nivel_rio_comparado` citaba la lista de estaciones.** Su `bajado` era el sello de
  `salto_grande.xml`, el archivo que resuelve el nombre de la estación, que no aporta ninguna lectura a
  la respuesta. Ahora es el de la copia de las lecturas de la ventana actual.

- **`agenda_comisiones` y `comision_parlamentaria`:** qué comisiones del Parlamento se reúnen y, de una, el
  correo para pedir audiencia, las próximas citaciones con su orden del día, los asuntos a estudio y las actas.
  A quién recibió queda en texto libre. Prompt nuevo `participar_sobre_un_tema`.
  Depende de `uydatos 0.22.12`, publicado el 2026-12-13; el pin sube a `>=0.22.12,<0.23`.
- **`llamados_abiertos`:** las compras del Estado que todavía reciben ofertas, la que cierra primero adelante,
  por texto, organismo o fecha de cierre (RSS de ARCE).
- **`debida_diligencia`:** por cédula o RUT, la lista PEP de SENACLAFT, el registro de proveedores del Estado y
  las sanciones de Defensa del Consumidor. Una fuente que no contesta queda «no consultada», no limpia. PEP y
  RUPE se consultan en vivo y el documento no se escribe en el disco. El prompt `escribania` la usa.
  Depende de `uydatos 0.22.11`.
- **PEP y RUPE en las guías.** El prompt `escribania` y `uru://elegir` dicen cómo consultar la lista PEP de
  SENACLAFT y el registro de proveedores del Estado con `filas_catalogo`. La CI va en solo dígitos: medido el
  2026-12-13, la misma persona con puntos y guion devuelve cero filas. Sin herramienta nueva.
- **`precio_hacienda` en una llamada.** Precio de la hacienda gorda de INAC por mes, desde 1998-11, para
  novillo, vaca, vaquillona u ovinos, en USD corrientes por kilo. Sin fechas, los últimos 12 meses; con
  `desde` y `hasta`, hasta 120. «En pie», «4ta balanza» y «en gancho» se devuelven separados porque no
  son comparables, y una serie que todavía no había empezado es nula. No hay precio semanal. Reusa el
  lector `uydatos.inac_hacienda`, ya publicado.
- **`desempleo_ine` en una llamada.** Expone la tasa de desempleo de la ECH0013 del INE por área
  (`total_pais`, `montevideo`, `interior`, `localidades_5000_o_mas`, `localidades_pequenas_rurales`) y
  frecuencia (`mensual`, `trimestral`, `anual`). Sin fechas devuelve el último período publicado; con
  `desde` y `hasta`, el rango inclusivo con la forma de la frecuencia (`AAAA-MM`, `AAAA-T#` o `AAAA`).
  Rechaza un solo extremo, un rango invertido, un formato de otra frecuencia y un rango sin datos con la
  cobertura real. Devuelve una sola frecuencia: nunca mezcla el mes con el trimestre ni con el total
  anual; el trimestre conserva su etiqueta y no se recalcula con los meses redondeados. Los períodos
  con etiqueta y sin valor no se interpolan. Reusa el lector `uydatos.ine_ech` y su caché persistente.
  Depende de `uydatos 0.22.6`, publicado el 2026-12-13.
- **`ipc_uruguay` en una sola llamada.** Expone el IPC del total del país del INE (base octubre 2022 = 100)
  como índice mensual: sin fechas devuelve el último mes publicado; con `desde` y `hasta`, el rango
  inclusivo. Rechaza un solo extremo, un rango invertido y un rango sin meses publicados con la cobertura
  real de la planilla. Reusa el lector y la caché que ya usaban `pesos_constantes` y `ajuste_alquiler`, sin
  otro descargador. La nota dice que es un índice y no una inflación: la variación se calcula
  `índice(b)/índice(a) - 1` y no es una variación publicada por el INE. La carpeta `ine` de la caché pasa a
  clasificarse en el contrato de procedencia.
- **`uru://vecinos` enlaza las estadísticas del INE.** Un servidor MCP independiente cubre desempleo, IPC,
  salario mínimo y otras series del INE. Se documenta con lo medido: su catálogo declaraba 228 cuadros
  legibles de 341 el 29/11/2026, el flujo cuesta cinco pasos por pregunta y una copia vencida no se marca
  con `bajado` ni `copia_vencida`, así que hay que mirar el período de la tabla y el cuadro oficial. No es
  infraestructura oficial del INE y este servidor no lo proxya ni lo ejecuta.
  **Compatibilidad:** ninguna herramienta cambia.
- **`uru://vecinos` suma seis vecinos medidos y una fuente pendiente.** Cotizaciones de calle con datosUruguay
  (31 series de BCU, INE e INUMET y la compraventa del BROU, CC BY 4.0, límites de uso) y DolarAPI Uruguay
  (casas de cambio, scraper de DolarHoy); jurisprudencia con uruleyes (Base Jurisprudencial Nacional, API
  pública, AGPL-3.0), que Lexifina no cubre; vivienda, autos usados y precios con Cambio Uruguay (API y MCP
  con 39 herramientas); el cruce de catálogos CKAN con filas de DataStore (opendata-latam-mcp); econuy para
  macro; y el API de datos abiertos de IMPO como fuente oficial del texto que este servidor todavía no lee.
  El transporte de la IM se documenta con su medición: su API histórica devolvió 302 y 404 el 13/12/2026.
  Todo medido el 13/12/2026.
  **Compatibilidad:** ninguna herramienta cambia.
- **`filas_catalogo`.** Consulta las filas de un recurso que CKAN ya cargó en su datastore, con las
  columnas, el total y una nota que dice lo que el datastore no es: la copia que el catálogo cargó de
  un archivo, no el archivo; los valores vuelven como texto y `total` cuenta la fila de encabezado.
  El lector (`uydatos.catalogo.datastore_search`) ya existía con sus trampas medidas; faltaba
  exponerlo. Medido el 13/12/2026: 16 de los recursos de una muestra de 25 datasets están en el
  datastore. **Compatibilidad:** ninguna herramienta cambia; se suma una.
- **`tasas_dgi` y `norma_impo`: las fuentes nuevas de `uydatos` 0.22.9, en el servidor.** `tasas_dgi`
  sirve las tasas mensuales de la DGI del año en curso —mora (Art. 94), facilidades (Art. 33) y
  reducida— como porcentaje mensual, con `desde`/`hasta` y la aclaración de que la historia solo está
  en los `.ods`. `norma_impo` trae el articulado oficial de IMPO por tipo, año y número, y complementa
  a `leyes`, que sigue siendo la búsqueda por texto, fecha o número. Las dos leen copias del disco con
  su `bajado` y su procedencia. Dependen de `uydatos 0.22.9`, publicado el 2026-12-13 (el pin sube a
  `>=0.22.9,<0.23`).
- **`bps_menu`, `bps_paneles` y `bps_indicador`: el Observatorio del BPS en el servidor.** El tablero
  «BPS en Cifras» se expone en tres pasos: el menú (91 nodos), los paneles con sus bloques y el
  indicador de un bloque, tal como lo publica (columnas y filas sin convertir, fecha de subida del
  archivo y los filtros que ofrece). Medido el 13/12/2026: 16 de los 118 bloques de los paneles
  responden; el resto devuelve encontrado=false en vez de inventar filas. Reusa `uydatos.bps_observatorio`
  de 0.22.9.

## 0.26.0 - 2026-12-13

- **`capa_geografica`: playas, balnearios, áreas protegidas, cuencas, aguas navegables, lagunas y asentamientos.** Once capas oficiales, filtradas por nombre, departamento o cercanía a un punto. La capa que el MTOP llama «balnearios» son planos de fraccionamiento: se agrupan por balneario y no se piden los nombres de propietarios. Los asentamientos son de 2014. No devuelve geometrías, sino un centro aproximado y la URL de la capa en GeoJSON.
- **`ubicar_punto` dice en qué cuenca cae el punto** (`cuenca`: la de nivel 1 y el tramo de nivel 3, de DINAGUA). Si las capas no se pueden leer, `cuenca` queda en nulo y el resto responde igual.
- Pide `uydatos>=0.22.10`.
- **El servidor público se presenta como `mcp-uruguay`.** Antes se anunciaba como `mcp-uruguay-salto`, el nombre del
  piloto, y un cliente que muestra el favicon del dominio mostraba el del sitio principal. Ahora los dos servidores
  anuncian el título «Uruguay: datos públicos», el sitio del repositorio y el ícono del plugin, y las instrucciones
  del modo remoto dicen qué cubren sus cinco herramientas. **Compatibilidad:** ninguna herramienta cambia.

## 0.25.0 - 2026-12-13

- **Instancia pública en `https://mcp.cuantocuestauruguay.com/mcp`.** `server.json` la anuncia en `remotes`
  (transporte `streamable-http`), así el registro de MCP la ofrece para usar sin instalar nada. Un test exige
  `https` y la ruta `/mcp`, y `publicar.yml` y `scripts/publicar.sh` se niegan a publicar una URL de ejemplo
  en `.invalid`. El README la muestra con el comando para Claude Code.
  `docs/despliegue-docker.md` suma la lista para publicarlo (DNS, firewall, precalentar, prueba externa con
  `scripts/sonda_remota.py`), la variante con nginx y certbot que usa la instancia pública (y por qué el
  registro en Cloudflare va sin proxy), cómo se conecta un cliente y por qué el compose es para un VPS y no
  Railway.
- **La evaluación corre también con el CLI de Claude Code.** `evals/claude_code.py` usa `claude -p` con
  el servidor montado por `--strict-mcp-config`, sin herramientas propias, y lee el `stream-json`.
  Sirve cuando no hay clave de la API pero sí la suscripción. Sus números **no** son comparables con
  `con`/`sin` (el arnés del cliente trae su propio sistema y su búsqueda nativa): miden el producto tal
  como se instala. La prueba de humo, dos preguntas en las dos superficies: 2/2 en ambas, `nucleo`
  necesitó 1,5 llamadas por pregunta (buscó y usó) y gastó 40.531 tokens contra 47.084.
- **La evaluación mide la elección de herramienta y la superficie `nucleo`.** `herramienta_correcta` daba
  `None` en las 33 preguntas: `preguntas.json` declara `herramientas_esperadas` y el evaluador buscaba una
  clave `herramienta` que ese banco no tiene (`observatorio.json` sí la usa; se aceptan las dos). La
  elección cuenta como correcta solo si llamó a **todas** las esperadas y guarda la fracción en
  `herramientas_acertadas`; la tabla de resumen suma la columna de elección. Los modos `nucleo` y
  `guiado_nucleo` evalúan la superficie chica, la que instala el `.mcpb`, y la elección cuenta la
  herramienta que viaja dentro de `usar_herramienta`. Sin medir todavía: la próxima corrida compara
  `con` contra `nucleo` y `guiado` contra `guiado_nucleo`.
- **`compras_estado` vuelve a responder para 2023, 2024 y 2025.** Unas pocas filas de la ARCE traen la
  adjudicación fechada el 01/01/1970; se pedía al BCU la cotización de ese mes y fallaba la consulta
  entera. Esas filas se convierten ahora con la fecha del registro publicado, y al BCU se le piden solo
  los meses que usa algún ítem en otra moneda. Si el BCU igual rechaza un mes («No existe cotización
  para la fecha indicada»), los ítems de ese mes quedan en `sin_convertir`, el resto se suma y `aviso`
  nombra la moneda y el mes (#41). Un fallo de red sigue cortando la consulta.
- **`cercania`: los espacios culturales de Montevideo más cercanos a un punto.** Herramienta nueva (40) con la capa `cultura` (bibliotecas, museos, teatros, parques; 249 filas medidas el 2026-12-10 del CSV de la Intendencia, con latitud y longitud nativas). `tipo` filtra: sin él, 183 de las 249 filas son espacios descentralizados y lo cercano casi nunca es una biblioteca o un museo, y la respuesta lo avisa y lista los tipos. Rechaza un punto fuera de Montevideo, un tipo inexistente y una capa desconocida. Solo ubicación: no hay agenda ni horarios. Las capas siguientes entran como valores de `capa`, no como herramientas nuevas. Usa el módulo `espacios_culturales` de `uydatos`, que ya viene en la 0.22.5 publicada.

- **Plugin de Claude Code.** `/plugin marketplace add manusabbath-arch/mcp-uruguay` y `/plugin install uruguay`
  instalan juntos el servidor y las skills. Trae `/uruguay:empezar`, con las tres preguntas del README, y una
  opción para elegir módulos (`MCP_URUGUAY_MODULOS`). Fija la versión del servidor a la del plugin.
- **`uru://vecinos` enlaza el texto de las leyes.** `leyes` encuentra la norma y no trae su articulado; Global law,
  de Lexifina, sí, con versiones por fecha para una parte. Van sus límites medidos y la indicación de confirmar en IMPO.
  **Compatibilidad:** ninguna herramienta cambia.
- **`observaciones_inumet` valida antes de descargar.** Una suma sobre una temperatura tardaba 39,7 s
  en rechazarse porque bajaba el CSV primero. Ahora la variable, la agregación, las fechas y la
  estación se revisan antes de tocar la red: el mismo error, sin la espera.
- **`combustible_ancap` acepta el nombre de la calle.** `nafta`, `súper`, `diesel` y `supergás` se
  resuelven contra el nombre del archivo cuando coinciden con uno solo; con dos, se rechaza con los
  dos en vez de elegir. El informe de uso 0.24 daba 0 de 5 en los nombres comunes. Contra el archivo
  real (10/12/2026): `súper` y `nafta super` dan `SUPER 95 30-S`, `gasoil 50` da `GASOIL 50-S *`,
  y `nafta` o `gasoil` solos listan sus dos variantes.
- **`hasta="ultimo"` en `ajuste_alquiler`.** El mes final se resuelve al último que la fuente publicó
  de ese índice y vuelve en `hasta`: la UR llega a un mes y la URA a otro. No se estima nada; si el
  contrato pide doce meses del CRA, se siguen exigiendo. Además, los rechazos por período en
  `combustible_ancap`, `ventas_combustible` y `paridad_combustibles` dicen el último mes con datos, y
  en `combustible_ancap` es el último **con precio**: agosto y setiembre vienen sin cotización y no son
  el último mes de la serie.
- **Prompt `ajuste_de_alquiler`.** Pregunta qué dice el contrato antes de calcular, corre los índices que
  correspondan con `hasta` `ultimo` y los muestra lado a lado con el mes que cada uno devolvió; no elige.
  Nace del informe de uso 0.24: tres índices daban tres resultados en tres meses distintos sin que nada
  dijera cuál correspondía. Se genera también su skill.
- **Búsqueda que tolera cómo escribe la gente.** `buscar_indicador_social` descarta las palabras que no
  discriminan y busca con el nombre de la calle (`escolar` → `educativ`, `gente` → `personas`,
  `desocupado` → `desempleo`); si ningún indicador tiene todas, busca por separado y lo dice en la nota.
  Contra el índice real (1.287 indicadores, 10/12/2026), las tres frases del informe daban 0 y ahora dan
  5, 50 y 24. `localidad` ya no deja sin salida un dedazo: «Paisandu» sugiere «PAYSANDU» y, con
  `departamento`, no sugiere una ciudad de otro. La búsqueda de localidad sigue siendo exacta: la
  sugerencia no resuelve sola, porque un parecido aceptado a ciegas devuelve el dato de otro lugar.
- **`por_departamento` en `resultados_electorales`.** Un booleano devuelve los 19 totales en la misma
  llamada —habilitados, emitidos, participación, partidos y opciones de cada uno—, con cada porcentaje
  sobre los emitidos de ese departamento, y la suma de los 19 cierra con el país. En el informe de uso
  0.24, armar esa tabla costaba 19 llamadas. No va con `departamento`: ahí el desglose ya es el de uno.
- **El IPC como deflactor en `pesos_constantes` y `variacion_real`.** `indice` acepta `IPC` —el del total
  del país del INE, el que se cita como inflación— además de `UI`, que sigue siendo el defecto. Medido el
  10/12/2026: de enero de 2020 a enero de 2026 la inflación es 47,05% por UI y 45,33% por IPC, así que un
  salario que subió 50,7% dejó 2,48% o 3,70% real según cuál se use. El informe de uso pedía poder decirlo,
  no que el servidor eligiera. **Compatibilidad:** `pesos_constantes` cambia el campo `ui_promedio_usada`
  por `indice_usado` y agrega `indice`, que dice cuál se usó.
- **`diagnostico` resume por defecto.** La lista de archivos se omite salvo `archivos=true`: `fuentes` ya
  dice cuántos tiene cada una y `copias` los cuenta todos. Medido el 10/12/2026 en esta máquina, con 414
  copias y 22 fuentes: la respuesta pasa de 45.895 a 7.114 caracteres, **84,5% menos**, y lo que se pierde
  se pide. **Compatibilidad:** el campo `archivos` deja de venir siempre.
- **Lluvia por mes y por año en `clima`.** `agregacion` acepta `mes` (AAAA-MM) y `anio` (AAAA): una fila por
  período con la lluvia **sumada** y la temperatura **promediada** —no se mezclan—, más `dias_con_dato` y
  `dias_del_periodo`. La lluvia va en null si al período le falta un día o alguno no tiene lluvia: la suma
  de lo que hay es un piso, no el total. Medido el 10/12/2026: los 46 años de 1980 a 2025 salen completos en
  una sola llamada, que es lo que faltaba para cruzar el río con la lluvia (antes, ~55 llamadas).
- **Filtro por rubro en `compras_estado`.** `rubro` toma el código del catálogo de la ARCE y filtra por
  prefijo: 7570 son neumáticos y 5501 es maquinaria, aunque su nombre diga «sobre neumáticos». Medido el
  10/12/2026 con `buscar=neumatic` en 2025: sin `rubro`, 1.144 ítems y $92.353.315, y el mayor es una
  retroexcavadora por $8.950.050; con `rubro=7570`, 435 ítems y $20.160.562. Los ítems sin catálogo (1 de
  cada 7) quedan afuera, y la respuesta dice cuántos. Cada ítem de `mayores_items` trae su `catalogo`.
- **`ultimo` en `variacion_real` y `pesos_constantes`.** El centinela que ya tenia `ajuste_alquiler` llega a
  las otras dos herramientas que llevan un mes a precios de otro: `variacion_real(..., mes_final="ultimo")`
  y `pesos_constantes(..., base="ultimo")` resuelven al ultimo mes publicado de ese indice -la UI del mes
  en curso si ya tiene dias, el IPC de noviembre cuando la UI va por diciembre- y lo dicen en la `nota`.
- **Los nombres de lugar se leen como se escriben.** `localidad`, `ubicar_punto` y `resultados_electorales`
  publicaban lo que guarda la capa del INE: `PAYSANDU`, `SAN JOSE DE MAYO`. Ahora van `Paysandu`, `San Jose
  de Mayo`, con las particulas en minuscula. Solo cambia la caja: las tildes no estan en la fuente y no se
  adivinan. **Compatibilidad:** el texto de `nombre` y `departamento` cambia de caja; los codigos, no.
- **`observaciones_inumet` en la lista de lentas.** Es la consulta que el informe midio en 35 s la primera
  vez y era la unica lenta que `uru://tamano` no avisaba.
- **`diagnostico` puede avisar si quedo viejo.** Con `consultar_version=true` le pregunta a PyPI cual es la
  ultima publicada y deja `version_publicada` y `actualizada` (esa consulta si sale a la red; sin el
  parametro la herramienta sigue sin tocar la red). Si PyPI no responde, lo dice en la `nota` y el
  diagnostico sigue.
- **`diagnostico` sale del nucleo, no del servidor.** La superficie `nucleo` publicaba 12 herramientas y
  `diagnostico` pesaba 2.948 caracteres de los 32.536: la guia del propio servidor la describe como
  herramienta de depuracion, no de consulta normal. Ahora se llama con
  `usar_herramienta("diagnostico", ...)`, con la misma validacion y la misma procedencia, y el nucleo baja a
  **29.588** caracteres (un 71% menos que la superficie completa). Ninguna herramienta de una pregunta diaria
  salio. **Compatibilidad:** un cliente con `nucleo` deja de verla listada; `buscar_herramientas` la encuentra
  igual.

## 0.24.0 - 2026-12-10

- **Series del dólar en `cotizacion` y `cotizacion_mensual`.** Parámetro opcional `serie_dolar`:
  `billete` (por defecto), `cable` o `promedio_fondo`. Sin el parámetro la respuesta no cambia;
  `nombre_bcu` nombra la serie usada. Una serie desconocida, o elegida con otra moneda que USD, es
  un error con motivo.
- **Prompt `escribania`.** Reúne los datos públicos de una escritura en dólares y cierra con lo que
  no se puede verificar. Se genera también su skill.

## 0.23.1 - 2026-12-10

- **La descripción del registro cabe en 100 caracteres.** La 0.23.0 quedó publicada en PyPI pero el registro
  MCP la rechazó con HTTP 422 (`body.description`, máximo 100) y no llegó a publicarse: la entrada seguía en
  0.22.0. Ahora dice «Uruguay public data: BCU, INE prices and wages, fuel, rivers, purchases, elections,
  parliament.» (95). La de `pyproject.toml` y la del manifiesto no tienen ese tope y conservan el detalle.
  Un test comprueba el límite para que no vuelva a pasar.

## 0.23.0 — 2026-12-09

- **UI del mes en curso: el promedio respeta el corte hasta hoy.** La serie BCU se recorta al
  rango pedido antes de calcular promedios. Los valores publicados por adelantado no entran a un
  promedio que declara usar solamente los días transcurridos; las copias crudas y su procedencia
  se conservan sin reescribir.
- **Errores monetarios explícitos ante resultados no representables.** `pesos_constantes` y
  `variacion_real` rechazan argumentos o resultados no finitos con un error de herramienta válido,
  en lugar de emitir una respuesta exitosa que el cliente no puede validar. Se conservan las
  reglas de redondeo y los esquemas de salida.
- **Procedencia anual de feriados.** Una consulta con `anio` informa ese año como `periodo`, en
  lugar de declararlo desconocido; los rangos explícitos conservan su período anterior.
- **Guía para escribanías.** Se documentan precisión y UI mensual, ambigüedad de direcciones,
  límites del calendario de días hábiles, cobertura de leyes y controles registrales pendientes.

- **`rios_del_pais` lee la serie acumulada: parámetro `dias` (hasta 400).** La API de DINAGUA trae unos seis días; la captura diaria propia (`python -m uydatos.dinagua capturar`) los va guardando, y con `dias` y `buscar` de una sola estación la herramienta devuelve esa serie con el resumen por día y los `huecos` (días sin lectura, sin rellenar). Rechaza con motivo si no hay serie todavía (y no crea la base al leer), si `buscar` coincide con más de una estación o si la coincidencia de la serie no es la estación pedida; no se combina con `reservas` ni con `lat`/`lon`. `bajado` es la hora de la última captura, en hora de Montevideo. Pide `uydatos>=0.22.3`, que desempata por variable y proveedor. Sin herramienta nueva: +188 caracteres de definiciones.

- **Metadatos al día en el registro MCP: la descripción nombra compras, elecciones, Parlamento, impuestos y los
  índices del INE.** La del registro y la de `pyproject.toml` seguían con «BCU rates, CPI, fuel, weather, river,
  OSE water, RUT» y no mencionaban los doce lectores de la 0.22.0: quien buscaba «compras del Estado» o «salarios»
  no llegaba. Ahora `server.json`, `pyproject.toml` y `manifest.json` dicen qué cubre el servidor hoy.
  Además, `feriados` declara en su descripción que necesita `anio` o (`desde` y `hasta`): el esquema deja los tres
  argumentos opcionales y un cliente podía llamarla vacía. El README suma **Tres preguntas para empezar**, con los
  resultados medidos el 2026-12-09 (1.534,80 por UI, 794 adjudicaciones de guantes, el río de Salto).
- **Recurso nuevo `uru://vecinos`: a qué otro servidor o API ir para lo que este no cubre.** Fase D del plan: federar
  en vez de copiar. Documenta, medido el 09/12/2026, el servidor MCP de la Open Knowledge Foundation sobre el Balance
  Energético Nacional del MIEM (matriz eléctrica, potencia instalada, emisión de la red, consumo, importaciones,
  emisiones por sector), la API del Banco Mundial para lo macro (con el indicador del PIB como ejemplo y su propio
  `lastupdated`), el portal de CEPALSTAT, y por qué **no** se enlaza al FMI: su DataMapper contestó 403 a un pedido
  programático y el host SDMX no resolvió. Dice también que lo horario de ADME y UTE no se sirve y por qué (UTE
  publica 24 horas), y que una cifra de un vecino se cita con la fuente del vecino. Las instrucciones del servidor y
  el README lo nombran.
  **Compatibilidad:** recurso nuevo; ninguna herramienta cambia.

## 0.22.0 - 2026-12-09

- **Seis herramientas nuevas, 39 en total, sobre lectores nuevos de `uydatos` 0.22.0:** `ajuste_alquiler`,
  `vencimientos_dgi`, `valor_bps`, `precio_tierra`, `rios_del_pais` y `avisos_inumet`. Cada una rechaza en lugar de arreglar,
  cita su fuente y declara en su descripción lo que la fuente no dice.
  - `ajuste_alquiler`: cuánto queda un alquiler entre dos meses por CRA (el coeficiente de IMPO; exige doce meses), IPC
    (INE), UR o URA. Devuelve el factor, el monto ajustado, los valores con su decreto y la fórmula; no elige el índice ni los
    meses del contrato. Rechaza un mes sin publicar, un error de tipeo de la fuente (nombra el mes) y un cruce de los nuevos
    pesos de antes de 1993.
  - `vencimientos_dgi`: la fecha de un mes para CEDE, NO CEDE o entes autónomos, con los días que faltan y la resolución si
    está prorrogada, o un ordinal entero del calendario (IVA mínimo, IRPF, IMESI...). El mes es el del vencimiento, no el del
    período.
  - `valor_bps`: el salario mínimo, la BPC, la BFC o la UR vigentes en un mes según el BPS, con cada cambio desde otro mes.
  - `precio_tierra`: arrendamientos o compraventas de campos de 10 o más hectáreas por año, del país o de un departamento
    (contratos, hectáreas, monto y precio por hectárea). Montevideo no tiene arrendamientos.
  - `rios_del_pais`: nivel o caudal de más de cien estaciones de los ríos del país y las reservas de OSE (unos 6 días, sin
    historia; la altura no es comparable entre estaciones).
  - `avisos_inumet`: los avisos meteorológicos vigentes de INUMET, sin deducir zonas ni umbrales.
  `tools/list` completo pasa de 80.212 a 96.164 caracteres; los clientes que difieren herramientas no lo notan, y con
  `MCP_URUGUAY_SUPERFICIE=nucleo` las nuevas se encuentran con `buscar_herramientas` sin crecer la lista. El tope de
  definiciones (`tests/test_presupuesto_herramientas.py`) se subió a propósito en cada commit.
  **Compatibilidad:** solo se agregan herramientas; ninguna existente cambia.
- **Requiere `uydatos` 0.22.0** (`>=0.22.0,<0.23`): trae los lectores de las herramientas nuevas.
- **Módulos nuevos en `herramientas/`:** `ambiente`, `alquileres` e `impuestos`, y los módulos de superficie `impuestos`
  (`MCP_URUGUAY_MODULOS`).

- **Superficie configurable: `MCP_URUGUAY_SUPERFICIE` y `MCP_URUGUAY_MODULOS`.** Las 33 herramientas pesan
  80.212 caracteres en cada `tools/list`; los clientes con búsqueda propia las difieren solos, los simples
  no. `completa` (por defecto) es lo de siempre. `nucleo` publica las 12 de uso más frecuente y dos
  herramientas nuevas, `buscar_herramientas` (BM25 en castellano, sin tildes ni modelo) y
  `usar_herramienta` (llama a la herramienta registrada: misma validación, procedencia y avisos): 14
  herramientas y 29.957 caracteres, −63 %. `MCP_URUGUAY_MODULOS` deja solo los módulos pedidos
  (`moneda`, `combustibles`, `clima`, `rio`, `agua`, `territorio`, `estado`, `parlamento`, `utilidades`,
  `indicadores`, `catalogo`, `sistema`). Un valor mal escrito corta el arranque nombrando la variable.
  Medido contra las 15 preguntas de `uru://elegir`: la herramienta correcta sale primera 15 de 15 veces.
  **Compatibilidad:** sin las variables no cambia nada; `servidor` y la documentación generada siguen
  siendo la superficie completa.
- **Contrato de procedencia uniforme: las 33 herramientas citan de dónde sale su dato.** `procedencia`
  pasa a tener en cada bloque `fuente`, `url`, `periodo`, `publicado`, `descargado`, `licencia` y
  `faltantes` (`{campo: motivo}` de lo que quedó en `null`). Solo se agregan campos: `archivo`, `sha256`,
  `bajado` y `bytes` de cada copia leída siguen donde estaban. **Cambia una cosa:** las herramientas que
  no leen copias del disco (`validar_documento`, `semana`, `feriados`, `geocodificar_direccion`,
  `buscar_datasets_catalogo`, `recursos_catalogo`, `diagnostico`) antes no traían `procedencia` y ahora
  traen un bloque sin `archivo`, `sha256`, `bajado` ni `bytes`; quien lea `procedencia[i].archivo` sin
  mirar si existe tiene que adaptarse. Los datos que una fuente no declara van en `null` con su motivo,
  sin inventar URL ni licencia. Ver `mcp_uruguay/contrato.py`.
  El esquema publicado sigue declarando `procedencia` como lista de objetos (sin repetir cada campo en
  las 33 herramientas): los campos llegan en la respuesta igual.

## 0.21.0 - 2026-12-09

Cambios de comportamiento:

- **Un argumento que la herramienta no declara es un error que lo nombra.** El SDK validaba con
  `extra="ignore"`: una consulta escrita para otra versión (`agregacion`, `cantidad`) recibía la
  respuesta de los valores por defecto, indistinguible de la correcta. Los 33 esquemas de entrada
  publican `additionalProperties: false`.
- **`nivel_rio_ina` rechaza pasado 40.000 caracteres** (antes 90.000, medido con el JSON indentado
  que ya no se usa). El mensual 1990-2026 son 51.934 y se rechaza diciendo que pida `anual`; el
  decadal de la serie entera son 6.270.
- **`validar_documento` normaliza los dígitos de ancho completo (NFKC) y rechaza el documento de
  puros ceros**, que cerraba el verificador sin ser de nadie.
- **Remoto: `GET`, `DELETE` y `PUT` a `/mcp` responden 405** con `Allow: POST`. Un GET abría un flujo
  SSE que no termina; con 40 abiertas el servidor seguía respondiendo pero cada una ocupaba un socket.
- **`compras_estado` convierte con la fecha de adjudicación cuando el lector la trae**
  (`fecha_adjudicacion`, `uydatos` 0.21.4) y, si no, con la del registro publicado. Medido sobre
  2025: $30.293.638,62 contra $29.360.812,84, el 3,1 % que el informe midió a mano. La nota de la
  respuesta dice con cuál convierte.

Nuevo:

- **Ocho flujos más** (13 en total): ficha de un departamento, de una dirección a sus datos, el río
  por década, poder de compra regional, un tema en el Parlamento, verificar una cifra, días hábiles
  de un plazo y la **constancia de una consulta para un expediente**. Cada uno se genera además como
  Agent Skill en `skills/`.
- **Cinco referencias más** (9 en total): `uru://elegir`, `uru://tamano`, `uru://sin-dato`,
  `uru://citar` y `uru://glosario`. Las instrucciones del servidor llevan el mapa de decisión mínimo.
- **`diagnostico` agrupa por fuente**: cuántos archivos, de cuándo la copia más nueva, cuántos días
  pasaron, `ultimo_dato` cuando el nombre del archivo lo dice (hoy, el mes del BCU) y `version` del
  servidor. La versión también va en las instrucciones, para notar una copia vieja.
- **`docs/estabilidad.md`**: qué es contrato entre versiones, qué sube la versión mayor, el margen de
  una versión menor antes de quitar un parámetro y por qué un argumento desconocido es un error.

Rendimiento:

- **La lista de herramientas baja de 116.914 a 79.771 caracteres** (los esquemas de salida, de 85.595
  a 48.452): se publican sin los `title` de cada campo, con `procedencia` como lista de objetos y sin
  las definiciones que ningún `$ref` usa. Las claves y los tipos de cada resultado siguen declarados.

Arreglos:

- **README del modo remoto**: decía que `diagnostico` ocultaba la carpeta de la caché y `diagnostico`
  no se publica en remoto. Ahora dice las cinco herramientas que se publican y que no hay prompts ni
  recursos.

## 0.20.0 - 2026-12-08

Correcciones de los informes «Pruebas de fallo del MCP» (dos rondas, 08/12/2026): casos que respondían
sin error con un número equivocado, una lista vacía o un error sin motivo. Cada caso es un test en
`tests/test_pruebas_de_fallo.py` y `tests/test_pruebas_de_fallo_2.py`, en rojo antes del arreglo. La
media mensual por días de `nivel_rio_ina` y el rechazo estructurado de `validar_documento`, que esos
informes también pedían, ya llegaron en 0.19.0.

Cambios de comportamiento:

- **`cantidad` fuera de rango se rechaza** con el rango (`localidad`, `leyes`, `proyectos_parlamento`,
  `asistencia_parlamentaria`, `pedidos_de_informes`, `compras_estado`, `estaciones_cercanas`,
  `buscar_indicador_social`) en vez de cambiarse a 1 o al tope sin avisar; `minimo_citaciones` negativo
  también («al menos -10 citaciones»). Quien pasaba `cantidad=200` recibe ahora un error.
- **El texto de cada respuesta va en JSON sin sangría.** Es lo que lee el modelo: la sangría era el 38 %
  de una respuesta larga. El contenido estructurado no cambia, y el tope de tamaño de `nivel_rio_ina`
  se mide ahora sobre ese texto compacto (el mismo costo de contexto admite más puntos).

Arreglos:

- **`observaciones_inumet` rechaza `suma` fuera de la lluvia** (sumaba temperaturas: 641,2 °C).
- **`estaciones_cercanas` valida coordenadas** (lat=999 devolvía una estación a 5.522 km).
- **`variacion_real` exige `monto_inicial` positivo, `monto_final` no negativo y meses en orden**
  (devolvía una variación real de -207 %).
- **`ubicar_punto` rechaza un punto a más de 400 km de Uruguay** (Madrid daba Rivera a 9.552 km) y,
  si con latitud y longitud cruzadas el punto cae en Uruguay, lo sugiere.
- **Rango invertido = error con motivo** en `cotizacion_mensual`, `ipc_argentina`, `ipca_brasil`,
  `clima` y `leyes` (devolvían una lista vacía, que se lee como «no hay datos»), antes de bajar nada.
- **`combustible_ancap` con un mes sin publicar** responde error con el último mes de la serie, en vez
  de una lista vacía; `mes` sin `anio` se rechaza.
- **`compras_estado` de un año futuro** ya no dice «la ARCE publica de 2002 a 2026» cuando 2026 no está
  publicado; `cotizacion` y `nivel_rio_comparado` citan en el error la fecha pedida.
- **`validar_documento` sin dígitos** explica en la nota el formato esperado.
- **`localidad` marca las 19 capitales departamentales.** El campo `capital` de la capa del INE marca 13:
  Artigas, Durazno, Maldonado, Melo, Rivera y Tacuarembó venían en false. Sale de una lista fija.
- **`nivel_rio_ina`: cada mes, año o década trae `completo`.** Un período que el rango corta, o el que
  está en curso, va con `completo: false` y una advertencia: junio de 1992 pedido hasta el 15 da
  23.829 m³/s y el mes entero 17.646, y `pocos_dias` no lo marca (tiene dato en 15 de los 15 días pedidos).
- **`pesos_constantes` y `variacion_real` bajan y citan solo los meses que usan.** Comparar enero de 2020
  con octubre de 2026 bajaba los 82 meses intermedios y los listaba en `procedencia` (~14 KB); ahora son
  dos archivos. El resultado no cambia ($1.000 de enero de 2020 = $1.526,38 de octubre de 2026).

## 0.19.0 — 2026-12-08

- **Cambia la forma de `nivel_rio_ina`** (ver abajo): cada umbral de `niveles` es `{valor, unidad}` y
  llega el parámetro `agregacion`. Quien leía `niveles` como números tiene que adaptarse.
- **`validar_documento` rechaza con respuesta estructurada** (`valido: false` y su `estado`) en vez de
  fallar: `normalizado` es texto si hay dígitos (aunque el verificador sea incorrecto) o `null` si no los
  hay, un signo negativo inicial se rechaza y `0.0` es «vacío o cero». Requiere `uydatos>=0.21.1,<0.22`
  (antes `0.21.0`, que aceptaba esos casos).
- **Arreglo: el BCU del mes en curso no pierde cotizaciones ante un refresco vacío concurrente.** Si
  otro proceso comparte la caché y la fuente responde sin publicaciones, el vacío se guarda aparte
  (`*.sin-datos.xml`) y la copia legible tiene prioridad aunque esté vencida: se avisa `copia_vencida`
  y se vuelve a consultar en el pedido siguiente. Todos los escritores de una caché compartida tienen
  que usar esta versión.
- **Arreglo (Windows): la caché de OSE ya no falla cuando dos clientes publican a la vez.** El índice de
  localidades y la copia de calidad de agua con su ficha de origen se publicaban con un reemplazo sin
  reintentos, y en Windows el segundo cliente recibía `PermissionError: Access is denied` mientras el
  primero reemplazaba el mismo archivo. Ahora pasan por el mismo reemplazo con reintentos que usa el
  resto de la caché.
- **Evaluación anclada a su fuente**: cada caso guarda el documento tal como se bajó en
  `evals/fuentes/` con su sha256, y la cita pasa a ser un texto literal que se comprueba contra el
  archivo (`python evals/anclajes.py`, sin red).
- **El piloto HTTP conserva la clase del error (hallazgo 2 de la auditoría de `--remoto`).** Por HTTP
  todo `ToolError` salía con el mismo mensaje genérico: un argumento inválido y una fuente caída se
  veían igual, y se perdía el consejo de reintentar o no. Ahora la causa decide la clase: un
  `ValueError` pasa su motivo tal cual (los de los lectores están escritos para quien llama y no
  llevan rutas locales), y un error de red conserva la clase y el consejo — «no se arregla
  reintentando» para un 4xx, «probar de nuevo más tarde» para el resto — pero sin el texto crudo del
  error, que por HTTP puede traer una ruta local del disco del servidor. Un `ToolError` sin causa
  reconocida sigue saliendo con el mensaje genérico.
- **`nivel_rio_ina`: la media de un período es la media de las medias diarias.** Antes era la de todas las
  lecturas, y los días de crecida (medidos más seguido) pesaban de más: las medias mensuales cambian.
- **`nivel_rio_ina` declara la cobertura**: bloque `cobertura` con los huecos y los días con dato por
  período; `pocos_dias` marca los períodos con dato en menos de la mitad de sus días. No se rellena nada.
- **Cambia la forma de `niveles`**: cada umbral es `{valor, unidad}` (antes un número); con caudal (`Q`)
  van en null, porque son alturas en metros.
- **Nuevo parámetro `agregacion`** (diaria, mensual, anual, decadal). Sin él, los rangos de más de 30 años
  pasan a ser anuales (antes mensuales). Sobre 90.000 caracteres se rechaza diciendo qué agregación pedir.
- **`nota` trae solo las advertencias de la consulta** (puede venir vacía); la explicación general pasó a
  la descripción de la herramienta.
- **La evaluación no se cuelga ni se corta cuando la API falla.** Cada llamada tiene un plazo de 5
  minutos (el del SDK eran 10, y sin límite la corrida quedaba colgada hasta que el proceso moría);
  los reintentos del SDK, que repiten también el 429 y el 409, quedan desactivados y los hace el
  script, que solo repite un 5xx o una conexión caída: un 4xx no se reintenta nunca. Si la llamada
  falla, la pregunta queda en la tabla como fallida con su motivo (`error_429`, `error_timeout`...) y
  la corrida sigue con la siguiente; antes la excepción tiraba abajo toda la corrida y se perdían
  las preguntas que ya habían salido.
- **Guarda de datos personales en lo versionado**: `tests/test_privacidad.py` caza correos y números
  de documento (cédula y RUT) con dígito verificador válido en los archivos que git tiene versionados.
  El hallazgo dice archivo, línea y clase, nunca el valor: la salida de un CI público no puede ser el
  lugar donde se publica el dato que se acaba de encontrar. El allowlist es corto y solo trae los
  ejemplos sintéticos que el repo ya publica a propósito, cada uno con su origen; lo que no se pudo
  confirmar como sintético queda contado como pendiente para que una persona lo revise. Los documentos
  de terceros que la evaluación guarda byte a byte en `evals/fuentes/` (contactos que las propias fuentes
  publican, números que cierran el verificador por azar) entran en un registro aparte, `TERCEROS`, con
  conteo exacto por archivo y clase: una página nueva o una cuenta que sube falla.

- **Receta de despliegue con Docker y Caddy** (`deploy/`, `docs/despliegue-docker.md`): imagen sin
  privilegios con healthcheck sobre `/health`, caché en volumen y Caddy con TLS automático. Usa la red
  del host para que el servidor siga en `127.0.0.1` y vea a Caddy como proxy local; con la red bridge,
  `X-Forwarded-For` se ignoraría y todos los clientes compartirían la cubeta del limitador. Sin cambios
  de código.
- **`--remoto` endurecido con lo que faltaba de la serie 0.15.0 (M8)**: el limitador por IP ya no crece
  sin tope (a lo sumo 10.000 cubetas; al llegar al tope se podan primero las vencidas y después las
  menos usadas), el encabezado `Host` se valida contra `localhost`, `MCP_URUGUAY_HTTP_HOST` y
  `MCP_URUGUAY_HTTP_HOSTS_EXTRA` (el resto responde **421** sin gastar el límite de nadie; la misma
  lista se le pasa al SDK para su protección contra DNS rebinding en `/mcp`), un valor inválido en
  `MCP_URUGUAY_HTTP_PORT`, `MCP_URUGUAY_RATE_LIMIT_POR_MIN` o `MCP_URUGUAY_RATE_LIMIT_RAFAGA` falla al
  arrancar nombrando la variable, su valor y su por defecto, y `uvicorn` corre con
  `proxy_headers=False` (la IP de la que se lee `X-Forwarded-For` la decide el limitador, y solo si el
  proxy es local: dejándolo activo cualquiera inventaría su IP por encabezado). `/health` responde sin
  gastar el límite, con duraciones de los pedidos MCP en el log.
- **En modo remoto `diagnostico` oculta la carpeta de la caché** (`diagnostico(remoto=True)`): en stdio
  la ruta ayuda a depurar; por HTTP expondría el usuario del servidor sin ganancia para quien pregunta.
- **Tests offline dedicados para `monedas`, `combustibles`, `sinred` y `comun`** (71 nuevos: 22 + 49,
  con fixtures sembradas en la forma real de cada fuente) y **probes de robustez S1/S3** que fijan el
  temporal único por bajada (R1) y el `Host` permitido: se habían probado online una vez por semana
  (`-m red`); ahora sus caminos, mensajes y casos límite quedan fijados en cada corrida de CI.
- **La suite de red (`-m red`) afloja sus números: los períodos cerrados llevan el valor exacto y las
  fuentes que crecen se cuentan contra el archivo.** Antes `cotizacion` aceptaba cualquier valor
  entre 30 y 60, `clima_tendencia` cualquier total mayor a 20.000 y el Parlamento venía con un
  `xfail` **estricto** sobre una prueba que ahora pasa: la corrida quedaba roja por `XPASS(strict)`.
  Ahora un mes ya publicado del BCU, un trimestre viejo de la OSE o el día de una estación que ya pasó
  se comparan con su valor exacto (si cambia, cambió la fuente y hay que mirarla), y lo que crece
  (INIA, INA, las asistencias del Parlamento en curso, el ZIP de la ARCE, ANCAP) se cuenta contra las
  filas del archivo que bajó el servidor. El `xfail` del Parlamento queda solo para `leyes` —que es
  intermitente, no está caído— y sin `strict`, para que la fuente conteste un día sin poner la
  corrida en rojo.

## 0.18.1 — 2026-11-28

- **`cotizacion` cita la regla fiscal en vez de solo desentenderse.** En dólares, pesos argentinos y
  reales, la nota dice lo que indica la guía de la DGI «Operaciones en moneda extranjera»
  (interbancario del día anterior a la operación, o del último día hábil anterior), cómo pedirlo con
  la herramienta (la fecha del día anterior con `hacia_atras=true`), qué serie del BCU es («DLS. USA
  BILLETE» en dólares) y que circulan otras versiones (compra del BROU; e-Factura no especifica el
  campo), así que hay que confirmarlo con el contador. No decide por él. En UI sigue la nota anterior.
- `docs/2026-11-27-clientes-problemas-y-lo-que-ya-existe.md` suma lo que se encontró en X, la
  cobertura de las intendencias en el archivo de la ARCE y lo implementado.

## 0.18.0 — 2026-11-28

- **`compras_estado` con `buscar` trae precios de referencia** (`precios_unitarios`, `precios_excluidos`),
  el antecedente que pidieron los compradores en la consulta pública de ARCE (2023): hasta cinco grupos
  por catálogo, unidad y moneda, con n, organismos, mínimo, cuartiles, máximo, fechas y hasta tres
  atípicos con su `ocid`. Nunca mezcla una caja con una unidad; los precios 0, sin moneda o sin unidad
  se excluyen contando el motivo. Si en un grupo más del 20 % de los precios está a más de diez veces
  de la mediana, el `aviso` dice que la unidad declarada no es confiable. Medido sobre 2025: guantes de
  látex descartables por UNIDAD, mediana $1,13 (72 precios, 12 organismos); por CAJA, 22 atípicos de
  63, entre ellos una «caja» a $0,14. Sale de `uydatos.compras.precios_de_referencia` (0.21.0).
- **Un organismo que no figura como comprador se rechaza con motivo** en vez de devolver 0, y sugiere
  compradores parecidos. En 2025 las intendencias de Durazno, Lavalleja, Maldonado, Rocha y Soriano no
  figuran en el archivo de la ARCE: «0 adjudicaciones» se leería como «no compró nada», y el dato
  abierto no lo prueba.
- Cada organismo trae `sin_modalidad`, contado sobre los mismos `ocid` que sus `adjudicaciones`.
  Medido: Intendencia de Montevideo, 10.102 de 12.707.
- Pin `uydatos>=0.21.0,<0.22`. El tope del presupuesto de definiciones sube de 21.050 a 21.084: la
  descripción dice que `buscar` trae precios unitarios.

## 0.17.0 — 2026-11-28

- **`compras_estado` dice la modalidad y filtra por ella** («Compra Directa», «Compra por Excepción»,
  «Licitación Abreviada»…): `por_modalidad`, `sin_modalidad` y el argumento `modalidad`. La modalidad
  sale del llamado. Medido sobre 2025: **92.246 de 140.128 adjudicaciones activas (65,8 %) no tienen
  llamado en el archivo** de la ARCE; entre las de «publicidad», 365 de 399 (91,5 %). Esas van en
  `sin_modalidad`, nunca como compra directa, y al filtrar por modalidad el `aviso` dice que la cifra
  es un piso y cuántas quedaron sin saber. Una modalidad que el año no trae se rechaza con la lista de
  las que hay. Motivo: la discusión pública (en X, en la prensa, en las Juntas Departamentales) gira
  sobre «compra directa a dedo», y un porcentaje calculado con el dato abierto omite dos tercios.
  Investigación en `docs/2026-11-27-clientes-problemas-y-lo-que-ya-existe.md`.
- Pin `uydatos>=0.20.1,<0.21`. Leer 2025 tarda ~17 s en vez de 12,7 s, por los archivos de llamados.
- La descripción de `compras_estado` se reescribió para entrar en el presupuesto de definiciones (21.050
  caracteres) sin subir el tope.
- **Bordes de fecha en `semana` y `feriados`.** La semana del 2001-12-31 omitía el feriado del 1 de
  enero de 2002; ahora lo trae y la nota avisa desde qué año se calculan. Las fechas del final del año
  9999 se rechazan con motivo en vez de un error genérico.

## 0.16.0 — 2026-11-27

- **Vuelven `proyectos_parlamento` y `asistencia_parlamentaria`.** El 403 de `parlamento.gub.uy`
  desde octubre no era una caída: el sitio rechaza el `User-Agent` `uydatos/X (…)` y acepta
  `Mozilla/5.0 (compatible; uydatos/X; +url)`. uydatos 0.19.1 lo cambia; el pin pasa a
  `>=0.19.1,<0.20`. Diagnóstico: `docs/2026-11-27-parlamento-403-es-el-user-agent.md`. **`leyes`
  sigue en `guias.CAIDAS`, ahora como intermitente**: probada por stdio con la caché vacía, tardó 81 s
  y recibió una respuesta vacía. El sitio tarda ~65 s en generar ese CSV, y su CDN a veces corta y
  guarda el vacío 3 minutos. A la mañana el mismo archivo había llegado entero (998 KB).
- **`cotizacion` dice qué día es cuando el BCU no publicó**: «es sábado», «es feriado nacional
  (Declaratoria de la Independencia)» o «no es fin de semana ni feriado nacional». Antes decía «fin de
  semana, feriado o día sin cotización» sin distinguir. **`semana` trae los feriados** nacionales que
  se observan esa semana. La idea viene de la rama `claude/feriados`; se reimplementó sobre
  `uydatos.feriados` en vez de un segundo calendario.
- **Herramienta nueva, `buscar_datasets_catalogo`**: busca datasets en el catálogo nacional (CKAN)
  por tema y devuelve la ficha; `recursos_catalogo` da después sus archivos.
- **`calidad_agua` conserva la URL de origen** de las copias de OSE en la `procedencia`.
- **Experimental, para el piloto del Observatorio de Salto** (opciones que no cambian el uso normal
  por stdio):
  - `--remoto` sirve cinco herramientas del piloto por Streamable HTTP en `127.0.0.1:8420`, con
    límite por IP; requiere el extra `remoto`. `--precalentar-piloto` baja solo sus tres fuentes.
    Guía en `docs/observatorio-http.md`.
  - `--caru` agrega `muestreos_salto_chico`; necesita un uydatos con `uydatos.caru`, que todavía no
    está publicado, y Poppler. Sin eso termina con un mensaje claro. `docs/observatorio-caru.md`.
  - Banco de evaluación bilingüe del observatorio: `evals/observatorio.json`.

- **Herramienta nueva, `feriados`** (sin red), sobre `uydatos.feriados` 0.19. Con `anio` devuelve
  los feriados nacionales con su tipo (pago, laborable o no laborable) y el día al que se trasladan.
  El 19/4, el 18/5 y el 12/10 se observan el lunes más cercano, y `fecha_original` conserva la del
  calendario. Con `desde` y `hasta` devuelve los días hábiles con las dos definiciones: sin ningún
  feriado y sin feriados pagos. Es una sola herramienta en vez de dos para no gastar otro lugar del
  presupuesto de definiciones (+558 caracteres; tope 21.050 y 33 herramientas). Antes no había cómo
  decir si un día sin cotización era fin de semana o feriado.
- **Pin `uydatos>=0.19,<0.20`.** `compras_estado` lee el ZIP con `compras.iterar_adjudicaciones`:
  el año nunca está entero en memoria antes de compactarse (pico de lectura 473 → 176 MB con 2025).

- **La procedencia ya no se pierde cuando el archivo sale de la caché vigente.**
  `resultados_electorales` y `pedidos_de_informes` respondían sin `procedencia`, y la de
  `compras_estado` traía las cotizaciones del BCU pero no el ZIP de compras. Las tres bajan el
  archivo solo si venció, y en la rama de la copia vigente no lo anotaban como respaldo. Medido con
  `scripts/sonda.py`; un test en rojo por cada una antes del arreglo.
- **Menos memoria y menos lecturas en las herramientas pesadas.** Medido el 2026-11-27: un servidor
  que respondió las 31 herramientas llegaba a 655 MB.
  - `observaciones_inumet` releía el CSV entero (8 s con el real) en cada llamada, aunque tuviera
    la serie en memoria. Ahora lo lee una vez. Además guarda una sola variable: cada una son ~400.000
    filas, y antes las seis podían quedar juntas.
  - El desglose electoral (354.176 filas en 2024) se guarda sumado por departamento, nivel y lema,
    que es lo único que usa la herramienta.
  - Las adjudicaciones de compras se guardan compactadas: 343 MB asignados → 142 MB, sin el nombre
    de los proveedores.
  - Las respuestas de `compras_estado` y `resultados_electorales` sobre los archivos reales dan el
    mismo resultado byte a byte antes y después. El pico del proceso bajó de 874 a 689 MB. El
    techo que queda es leer el año de compras entero de una vez: eso se arregla en `uydatos`.

- **Una copia vencida ya no borra el aviso propio de la herramienta.** Cuando se servía una copia
  vencida, el aviso de «no se pudo refrescar» reemplazaba al `aviso` que ya traía la respuesta. La
  única herramienta con aviso propio es `compras_estado` («un solo ítem es el N% del total»): esa
  advertencia de exactitud se perdía justo cuando la copia además era vieja. Ahora van las dos en
  el mismo campo. Test en rojo antes del arreglo.
- **`--precalentar` baja también las elecciones y las capas de `ubicar_punto`.** Medido con
  `scripts/sonda.py`: `resultados_electorales` tardó 53 s (CSV de hasta 21 MB por elección) y no
  estaba en el precalentado, igual que los dos GeoJSON de 4,7 MB de `ubicar_punto`. Claude Desktop
  y Cursor cortan a los ~60 s aunque el servidor mande progreso (`docs/2026-11-27-investigacion-externa.md`).

- **Criterio de las preguntas electorales: cuenta el escrutinio definitivo.** Las tres preguntas del
  balotaje dicen ahora cuál de los dos conteos se pide («según el escrutinio definitivo…, incluidos
  los votos observados») y su esperado pasa a la cifra final de la Corte Electoral: Orsi 49,77%
  (1.212.833 votos) y Delgado 45,94% (1.119.537), sobre 2.436.780 emitidos. Antes esperaban el
  primario de la noche de la elección (49,84% y 1.101.296), que es provisorio y queda reemplazado:
  en `balotaje-2024-orsi-pct` el servidor respondía bien y la pregunta marcaba fallo. La decisión se
  tomó con el dueño del repositorio el 2026-11-26, **antes** de correr el conjunto para publicar, se
  aplicó a los dos conjuntos para no dejar preguntas ambiguas y quedó escrita en `evals/README.md`.
  Las cifras se contrastaron con dos publicaciones que citan a la Corte, no con la respuesta del
  servidor.

## 0.15.0 — 2026-11-26

- **Correcciones de exactitud verificadas al integrar las PR #13 y #14.** La búsqueda del MIDES
  cuenta y omite por 30 días los indicadores cuya lectura fue rechazada. Las marcas se guardan por
  indicador con temporales únicos, para no perder actualizaciones concurrentes, y usan la fecha de
  Uruguay. Los resultados electorales explican la diferencia entre el escrutinio primario y el
  definitivo con observados. Las descripciones de herramientas se normalizan también en Python
  anterior a 3.13; un test limita su tamaño para que no crezca sin decisión explícita.
- **Degradación y procedencia del censo.** Si falla uno de los dos tabulados, se conserva el otro;
  cada ausencia se avisa por separado. Los tabulados llevan su URL en `procedencia`, y las capas
  cartográficas ya cargadas en memoria también quedan registradas como respaldo.
- **Evaluación reservada intacta.** No se modifican preguntas de balotaje ni el conjunto reservado.
  La tanda posterior de población corrige la cifra de Paysandú del conjunto de desarrollo, con la
  publicación vigente del INE como respaldo. No se declara una mejora de puntuación ni se ejecutan
  evaluaciones pagas.
- **Revisión de seguridad y recuperación.** Los avisos de tabulados ausentes no interpolan errores
  crudos que pueden contener rutas locales: informan un motivo controlado (acceso o formato). Una
  lectura válida del MIDES retira inmediatamente la marca de rechazo, también para el registro
  anterior; la búsqueda no afirma que todo rechazo sea un formato viejo permanente.
- **La prueba de humo ya no da por recuperada una fuente que respondió desde la caché.** En una máquina
  con copias guardadas informaba `VOLVIO` para las tres herramientas del Parlamento, que sigue en 403.
  Una respuesta con `copia_vencida` es `VENCIDA` (cuenta como falla), o `CAIDA` si ya se conocía.
- **Las instrucciones del servidor nombran `uru://trampas`.** El recurso existía, pero nada le decía al
  cliente que lo consultara. Un test lo cubre. No se midió si mejora las respuestas: `evals/evaluar.py`
  no entregaba al modelo las instrucciones ni los recursos del servidor.
- **La evaluación tiene un modo `guiado`.** Suma a las herramientas las instrucciones del servidor y la
  lectura de sus recursos; `con` y `sin` no cambian. Un `--modo` mal escrito ahora se rechaza: antes se
  corría sin el servidor. Probado con un cliente falso; no se ejecutaron evaluaciones pagas.
- **La frase sobre `uru://trampas` no mostró efecto medible.** Conjunto de desarrollo en `guiado` con
  `deepseek-v4.1-flash` (Ollama), 3 repeticiones, 114 corridas el 2026-11-26: 53/57 aciertos sin la
  frase y 54/57 con ella; leyeron algún recurso 51/57 y 53/57. Sin la frase el modelo ya leía el
  recurso. No dice nada sobre otros modelos ni clientes. La frase se mantiene.
- **Las 19 preguntas de desarrollo quedan confirmadas o resueltas por cálculo y reglas.** Las 12 que
  faltaban se buscaron en la fuente citada (varias son prensa); la del Frente Amplio se revisó a mano
  (la fuente dice 43,85, dentro de la tolerancia). `balotaje-2024-orsi-pct` falló 6/6: el servidor
  responde 49,77 (definitivo con observados) y la pregunta espera 49,84. Esa decisión sigue abierta.
- **La evaluación guarda el detalle también con modelos como `nombre:cloud`.** En Windows quedaba un
  archivo vacío.
- **`opentelemetry-api` 1.45.2** (dependencia de `mcp`) en `uv.lock`, por CVE-2026-126360.
- **Tres preguntas de desarrollo más:** el peso de la ciudad de Canelones en su departamento, el de los
  tres departamentos más poblados en el país y la comparación inválida entre el precio al público del
  gasoil y su paridad de importación. Con `deepseek-v4.1-flash`, 3 repeticiones: 0/9 sin el servidor,
  8/9 en `con` y 9/9 en `guiado`. Distinguen tener el servidor de no tenerlo; no alcanzan para medir
  diferencias entre `con` y `guiado`. La tabla de la medición anterior es sobre las 19 de antes.
- **Se confirmaron en la fuente 7 respuestas del conjunto reservado**, sin cambiar preguntas, esperados
  ni herramientas. Queda sin confirmar `trampa-pobreza-metodologia`, que no tiene una cifra que buscar.
  Las dos del balotaje usan, como la de desarrollo, cifras de prensa distintas del escrutinio
  definitivo con observados.
- **`clima` (INIA) y `observaciones_inumet` marcan los días dudosos, sin descartar ninguno.** Misma forma que
  `nivel_rio_ina`: por serie, `pruebas`, `marcas`, `marcadas` (hasta 20) y `marcadas_omitidas`. `clima` marca
  `tmax`, `tmin` y `lluvia_mm`; `observaciones_inumet` marca temperatura y presión (rango, plano, sin_dato),
  humedad promedio y mínima (igual), humedad máxima y lluvia (sin `plano`). **`plano` solo donde el historial
  real no tiene rachas de 6 días iguales**: la tmax y la tmin de INIA nunca repitieron más de 3 días en 56
  años, pero la lluvia tiene 1.028 rachas de 6 o más días en 0 mm (53% de los días) y la humedad máxima
  estuvo en 100 durante 27 días seguidos (saturación). Combinaciones sin cotas medidas (la suma de
  temperaturas, el viento) no traen `calidad`. Medido sobre 2025 en Salto: ninguna lectura marcada por rango ni
  por plano, solo `sin_dato` en INUMET (10 días de 365; 22 en lluvia), que ya se veía como `valor: null`; la
  respuesta pesa 1% más en INIA y 2,7% en INUMET. Limitación: en datos reales no apareció ningún defecto de
  estas fuentes, así que lo medido es la ausencia de falsos positivos, no una detección.
- **`nivel_rio_ina` marca las lecturas dudosas, sin descartar ninguna.** La respuesta trae `calidad`:
  `pruebas`, el conteo `marcas` (`ok`, `rango`, `plano`) y las `marcadas` (hasta 20; si hay más,
  `marcadas_omitidas` dice cuántas). Usa `uydatos.calidad` (0.18). `rango` son cotas de sensatez por
  escala, medidas sobre el historial completo; `plano` es el mismo valor seis veces seguidas, un sensor
  trabado. Medido con datos reales: Salto Grande Abajo (altura) tiene 15.029 de 25.301 lecturas planas,
  todas de 2016 (meses de 0, 1 y 2 clavados), y Salto Grande Arriba (el embalse, ~34,5 m) tiene 76 lecturas
  en 0,0 o casi entre 2009 y 2020. **No se prueba el salto entre lecturas**: aguas abajo de la represa un
  río en crecida se mueve 2,5 m entre dos lecturas (p99 del cambio; mediana 0,34 m) y el desvío mediano
  contra los vecinos es unas 5 veces el del embalse, así que cualquier umbral marcaría la operación de la
  represa como error. `sin_dato` tampoco: el lector rechaza filas vacías y un hueco es una fila que no existe.
  Requiere `uydatos>=0.18`.
- **Cada respuesta puede llevar el sha256 de las copias que la respaldan.** Las herramientas que leen
  un archivo de la caché agregan `procedencia`: por copia, el `archivo` (relativo a la caché, nunca la
  ruta del disco del servidor), su `sha256`, `bajado` y `bytes`, y la `url` cuando la herramienta la
  conoce. Es lo que permite verificar un número contra los bytes exactos que leyó el servidor en vez
  de creerle a la respuesta. El campo es opcional y va en la salida, no en las definiciones: el
  presupuesto de herramientas no se mueve. El hash se calcula una vez por copia (430 ms sobre los
  122 MB de OSE, medido; después se recuerda mientras el archivo no cambie).
- **Cada descarga usa su propio temporal.** `cache.archivo`, `cache.sg_lecturas` y `calidad_agua`
  escribían el mismo `<archivo>.nuevo`: dos clientes que comparten la caché —o el servidor en modo
  remoto, donde la caché es compartida por diseño— podían publicar la copia a medio escribir del
  otro. Ahora cada bajada crea un temporal único junto al archivo (`cache._temporal`), y
  `diagnostico` no lista ninguna de las dos formas de temporal (`<archivo>.XXXX.nuevo` y las
  carpetas `.nuevo-*` del BCU, que antes se colaban como copias).
- **`localidad` trae la población oficial del Censo 2023** (`poblacion_oficial_2023` por localidad y
  `departamentos` con la población oficial de cada departamento), de los tabulados del INE que lee
  `uydatos.censo` (cuadros 12 y 13, datos ponderados). `poblacion_2023` sigue siendo la de la capa
  cartográfica: ciudad de Salto 114.043 en la capa y 112.527 oficial. Si el tabulado no se puede bajar,
  la herramienta responde igual y lo dice en la nota. Se conserva `uydatos>=0.18,<0.19` y se agrega
  el extra `hojas` para leer los tabulados publicados.
- **`ubicar_punto` trae la población oficial del Censo 2023 de la localidad.** Antes la respuesta
  llevaba solo `poblacion_2023`, la de la capa cartográfica, así que el servidor daba dos cifras para
  la misma ciudad según la herramienta: 114.043 en `ubicar_punto` y 112.527 en `localidad`. Ahora la
  localidad del punto trae también `poblacion_oficial_2023` (el tabulado del INE, la que se cita) y la
  nota dice cuál es cuál; la `fuente` suma el Censo cuando se pudo leer. Si el tabulado no se puede
  bajar, la herramienta responde igual, con la cifra en `null` y el motivo en la nota. Medido el
  2026-11-26 en el centro de Salto: 114.043 en la capa y 112.527 oficial, igual que `localidad`.
- **`localidad` sin argumentos responde por el país: `poblacion_oficial_total`, los 19 departamentos y
  las localidades más pobladas.** Antes una llamada vacía era un error, así que «¿cuál es la población
  de Uruguay según el Censo 2023?» no tenía herramienta que la respondiera: la pregunta está en el
  conjunto de desarrollo de la eval (`censo-2023-total`) esperando `localidad`. El total es la suma de
  los 19 departamentos del cuadro 12 (3.499.451), **no** la de las localidades (3.499.215): 236
  personas están en filas sin localidad (situación de calle y hogares). Si el cuadro 12 no trae todos
  los departamentos de la capa, el total va en `null` en vez de publicar una suma parcial. Medido el
  2026-11-26 contra los tabulados reales.
- **`herramientas.py` (2.680 líneas) pasa a ser un paquete con un módulo por dominio** (`monedas`,
  `combustibles`, `rio_y_clima`, `territorio`, `estado`, `agua`, `sinred` y `comun`; el más grande tiene 717
  líneas). **Sin cambios para quien usa el servidor ni para quien importa `herramientas`**: el paquete
  reexporta las mismas funciones, tipos y constantes. El código se movió textualmente con un script, y se
  verificó que los esquemas de entrada y salida de las 31 herramientas, `docs/herramientas.md` y
  `manifest.json` quedaron idénticos.
- **Las guías se publican también como Agent Skills.** `scripts/generar_skills.py` escribe
  `skills/<nombre>/SKILL.md` desde `guias.PROMPTS`: el mismo texto, con marcadores (`<producto>`,
  `<desde>`) en vez de valores de ejemplo y la trampa de cada herramienta que nombra. `--check` falla
  si una skill falta, quedó vieja o sobra, y un test compara los archivos con la salida del generador.
  No cambia el servidor ni los prompts.

## 0.14.0 — 2026-11-16

- **`calidad_agua`: la calidad del agua potable de OSE**, por localidad y trimestre desde 2017
  (coliformes totales, E. coli, pH, turbidez, color verdadero y olor), sobre `uydatos.ose`. Un `<5`
  es un límite de detección y va contado aparte: nunca entra al mínimo ni al máximo de las
  mediciones, y no se promedia. Los valores con el signo al revés (`>0,2`) se cuentan, no se
  corrigen. `muestras` cuenta muestras y `analisis` cuenta filas, porque una muestra puede pasar por
  más de un laboratorio. Los 122 MB se bajan una vez y se validan enteros; vencida la copia (30
  días), solo se vuelven a bajar si CKAN declara otro tamaño.
- **`nivel_rio_ina`: el río Uruguay en las escalas de Prefectura**, del sistema de alerta del INA
  (`uydatos.ina`): altura o caudal de Concordia (desde 1931) y de Salto Grande Arriba y Abajo, con
  los niveles de alerta, evacuación y aguas bajas de la escala. Hasta 400 días da un punto por día;
  más largo, uno por mes. **`dias_de_atraso` y un aviso en la nota** cuando la última lectura tiene
  más de una semana: el caudal de Concordia viene con meses de atraso en la fuente.
- El prompt `el_rio_en_salto` suma la escala de Concordia y sus niveles de alerta, sin mezclar su
  altura con la de la CTM.
- **TLS con el almacén de certificados del sistema** (`truststore`, solo en el proceso del servidor):
  en Windows, la primera llamada a `datos.ose.com.uy` falló con `CERTIFICATE_VERIFY_FAILED` porque
  Python no ve las raíces que el sistema baja a demanda (probado el 16/11/2026 en una máquina con red).
  Es el mismo arreglo que usa pip, y le importa sobre todo a quien instala la extensión `.mcpb`.
- **El mínimo de `uydatos` sube a 0.17** (`>=0.17,<0.18`), que trae `ose` (0.16) e `ina` (0.17).
- README: «Por qué estas cifras se pueden citar» y «No es oficial».
- **Extensión de Claude Desktop (`.mcpb`), adjunta a cada Release**: se instala con doble clic y
  Claude Desktop resuelve Python y las dependencias (tipo `uv` de MCPB 0.4): quien la usa no necesita
  ni Python ni uv. `manifest.json` se genera desde el servidor (`python -m mcp_uruguay.manifiesto`) y
  un test falla si quedó viejo. Probado: empaquetado con `@anthropic-ai/mcpb` 2.1.2, descomprimido y
  corrido como lo corre Claude Desktop, con un cliente MCP por stdio (31 herramientas, una llamada real).
- **La evaluación de exactitud** (`evals/`): 30 preguntas sobre 13 herramientas, con respuesta oficial
  (elecciones nacionales y departamentales, censo, inflación de Argentina y Brasil, la UI, combustibles,
  leyes) o calculable (semana ISO, dígito de la cédula), y 5 trampas donde lo correcto es avisar y no dar
  un número (un domingo sin cotización, un `<0,2` que no se promedia, un caudal atrasado, dos metodologías
  de pobreza, un ítem que domina las compras del Estado). `evals/confirmar.py` baja cada fuente y marca
  como confirmada solo la cifra que encuentra escrita. Se corren con y sin el servidor, con un conjunto `reservado` que no se mira al ajustar, y se
  mide acierto, llamadas, errores de herramienta y tokens. La respuesta esperada sale siempre de la fuente
  oficial, nunca de este servidor. Necesita una clave de la API de Claude: ver `evals/README.md`.
- **`scripts/publicar.sh`**: crea la Release con las notas del CHANGELOG, después de ruff, los tests y
  de comprobar que `server.json` dice la misma versión. Sin `--de-verdad` solo simula. El trabajo
  `sin-publicar` del CI avisa cuando la versión de `main` no está en PyPI; no publica.
- **`leyes`, `asistencia_parlamentaria` y `proyectos_parlamento` no responden**: `parlamento.gub.uy`
  devuelve `403` a los clientes automáticos desde fines de octubre de 2026
  ([issue #2](https://github.com/manusabbath-arch/mcp-uruguay/issues/2)). El arreglo no está en este
  servidor; lo que cambia es que ahora lo dice:
  - **Cambio visible para clientes: el texto del error.** Un rechazo de la fuente (4xx) ya no termina
    en «Probar de nuevo más tarde», que mandaba al agente a reintentar en vano: dice «La fuente
    rechazó el pedido: … No se arregla reintentando». Los cortes y los 5xx siguen como antes.
  - Las fuentes que se saben caídas están en `guias.CAIDAS`: su estado va en el error de la
    herramienta y en una sección nueva de `uru://trampas`.
- **Arreglo: una descarga cortada volvía como «Error executing tool», sin motivo.** `IncompleteRead`
  no es un `OSError` y se escapaba del manejo de errores de red. Lo encontró el aviso nuevo en su
  primera corrida: `compras_estado` se cortó a los 200 segundos con 25 de 27 MB bajados
  ([issue #5](https://github.com/manusabbath-arch/mcp-uruguay/issues/5)). Ahora dice que no se pudo
  consultar la fuente y que se puede reintentar; la copia cortada no queda en la caché.
- **La corrida semanal abre un issue cuando falla** (trabajo `avisar` de `tests.yml`), o comenta el
  que ya esté abierto. Falló tres lunes seguidos, del 26/10 al 09/11, sin que nadie lo viera.
- **Una caída conocida no pone la corrida en rojo**: `scripts/humo.py` la informa como `CAIDA` y el
  test de red del Parlamento es un `xfail` estricto. El día que la fuente vuelva, la corrida falla
  con `VOLVIO` para que se saque de la lista.

## 0.13.5 — 2026-11-16

- **La primera llamada con la caché fría ya no es un silencio de uno a minuto y medio.** Con la caché
  vacía, `clima` tardó 81 s y `compras_estado` 88 s (medido el 16/11/2026); muchos clientes MCP cortan
  cerca de los 60 s y no había forma de distinguir una llamada lenta de una colgada.
  - Mientras una herramienta trabaja, el servidor manda un **aviso de progreso cada 10 s** (no hace nada
    si el cliente no lo pidió). No cambia lo que devuelve ninguna herramienta.
  - **Comando nuevo, `mcp-uruguay --precalentar`**: baja de una vez las fuentes lentas y dice qué pasó con
    cada una. Una fuente caída no frena a las demás; lo ya declarado caído no hace fallar el comando.
- **La cadena de publicación, endurecida** (sin cambios para quien usa el servidor): las actions están
  fijadas por SHA y no por etiqueta; el hash esperado del binario `mcp-publisher` está escrito en
  `publicar.yml` (antes se comparaba contra un `checksums.txt` bajado del mismo release, que solo
  prueba que la descarga no se cortó); la publicación corre en el entorno `pypi`, con revisor
  requerido y limitado a etiquetas `v*`; y Dependabot propone cada semana las actions y `uv.lock`.
  **Una Release nueva queda esperando la aprobación en Actions antes de subir a PyPI.**
- **La corrida semanal avisa antes de que GitHub la apague.** A los 60 días sin actividad GitHub
  desactiva los workflows programados de un repo público y ningún trabajo puede avisar que dejó de
  correr. El trabajo `inactividad` de `tests.yml` abre un issue (etiqueta `inactividad`) cuando el
  último commit tiene 40 días o más; `simular_inactividad` lo prueba con `workflow_dispatch`.

## 0.13.4 — 2026-11-16

- **Cambio visible para clientes: `bajado` ahora lleva el desplazamiento horario.** Era la hora local
  de la máquina, sin zona (`2026-10-09T20:45`); ahora es la de Uruguay en ISO 8601
  (`2026-10-09T20:45-03:00`). Quien lo compare como texto con el formato viejo tiene que leer la zona.
- **Arreglo: «hoy» ya no depende de la zona de la máquina.** Con el servidor en UTC, entre las 21:00 y
  la medianoche de Montevideo «hoy» era mañana: el último día del mes, el mes en curso se trataba como
  cerrado y se pedía el siguiente. Ahora todo sale de `cache.ahora()` (America/Montevideo; si la
  máquina no tiene la base de zonas, UTC-3 fijo, que es lo mismo desde 2015).
- **Arreglo: `bcu_serie` ya no borra la copia buena antes de bajar la nueva.** Si la descarga fallaba,
  el mes se quedaba sin copia aunque la anterior servía; contradecía la regla del README («una
  descarga ilegible nunca reemplaza a una copia buena»). Ahora baja aparte y solo la pone en su lugar
  si se lee. Cada bajada usa su carpeta temporal: dos clientes MCP en la misma caché ya no se pisan, y
  en Windows el reemplazo y la lectura reintentan si otro proceso tiene el archivo abierto.
- **Una copia vencida que no se pudo refrescar ahora avisa.** La respuesta trae `copia_vencida: true` y
  un `aviso` con la fecha de esa copia. Antes el agente veía un `bajado` viejo y nada que dijera que se
  intentó refrescar. Aplica a las 25 herramientas que traen `bajado`; los campos son opcionales y solo
  aparecen cuando pasa.
## 0.13.3 — 2026-11-16

- **`calidad_agua`: la calidad del agua potable de OSE**, por localidad y trimestre desde 2017
  (coliformes totales, E. coli, pH, turbidez, color verdadero y olor), sobre `uydatos.ose`. Un `<5`
  es un límite de detección y va contado aparte: nunca entra al mínimo ni al máximo de las
  mediciones, y no se promedia. Los valores con el signo al revés (`>0,2`) se cuentan, no se
  corrigen. `muestras` cuenta muestras y `analisis` cuenta filas, porque una muestra puede pasar por
  más de un laboratorio. Los 122 MB se bajan una vez y se validan enteros; vencida la copia (30
  días), solo se vuelven a bajar si CKAN declara otro tamaño.
- **`nivel_rio_ina`: el río Uruguay en las escalas de Prefectura**, del sistema de alerta del INA
  (`uydatos.ina`): altura o caudal de Concordia (desde 1931) y de Salto Grande Arriba y Abajo, con
  los niveles de alerta, evacuación y aguas bajas de la escala. Hasta 400 días da un punto por día;
  más largo, uno por mes. **`dias_de_atraso` y un aviso en la nota** cuando la última lectura tiene
  más de una semana: el caudal de Concordia viene con meses de atraso en la fuente.
- El prompt `el_rio_en_salto` suma la escala de Concordia y sus niveles de alerta, sin mezclar su
  altura con la de la CTM.
- **TLS con el almacén de certificados del sistema** (`truststore`, solo en el proceso del servidor):
  en Windows, la primera llamada a `datos.ose.com.uy` falló con `CERTIFICATE_VERIFY_FAILED` porque
  Python no ve las raíces que el sistema baja a demanda (probado el 16/11/2026 en una máquina con red).
  Es el mismo arreglo que usa pip, y le importa sobre todo a quien instala la extensión `.mcpb`.
- **El mínimo de `uydatos` sube a 0.17** (`>=0.17,<0.18`), que trae `ose` (0.16) e `ina` (0.17).
- README: «Por qué estas cifras se pueden citar» y «No es oficial».
- **Extensión de Claude Desktop (`.mcpb`), adjunta a cada Release**: se instala con doble clic y
  Claude Desktop resuelve Python y las dependencias (tipo `uv` de MCPB 0.4): quien la usa no necesita
  ni Python ni uv. `manifest.json` se genera desde el servidor (`python -m mcp_uruguay.manifiesto`) y
  un test falla si quedó viejo. Probado: empaquetado con `@anthropic-ai/mcpb` 2.1.2, descomprimido y
  corrido como lo corre Claude Desktop, con un cliente MCP por stdio (31 herramientas, una llamada real).
- **La evaluación de exactitud** (`evals/`): 30 preguntas sobre 13 herramientas, con respuesta oficial
  (elecciones nacionales y departamentales, censo, inflación de Argentina y Brasil, la UI, combustibles,
  leyes) o calculable (semana ISO, dígito de la cédula), y 5 trampas donde lo correcto es avisar y no dar
  un número (un domingo sin cotización, un `<0,2` que no se promedia, un caudal atrasado, dos metodologías
  de pobreza, un ítem que domina las compras del Estado). `evals/confirmar.py` baja cada fuente y marca
  como confirmada solo la cifra que encuentra escrita. Se corren con y sin el servidor, con un conjunto `reservado` que no se mira al ajustar, y se
  mide acierto, llamadas, errores de herramienta y tokens. La respuesta esperada sale siempre de la fuente
  oficial, nunca de este servidor. Necesita una clave de la API de Claude: ver `evals/README.md`.
- **`scripts/publicar.sh`**: crea la Release con las notas del CHANGELOG, después de ruff, los tests y
  de comprobar que `server.json` dice la misma versión. Sin `--de-verdad` solo simula. El trabajo
  `sin-publicar` del CI avisa cuando la versión de `main` no está en PyPI; no publica.
- **`leyes`, `asistencia_parlamentaria` y `proyectos_parlamento` no responden**: `parlamento.gub.uy`
  devuelve `403` a los clientes automáticos desde fines de octubre de 2026
  ([issue #2](https://github.com/manusabbath-arch/mcp-uruguay/issues/2)). El arreglo no está en este
  servidor; lo que cambia es que ahora lo dice:
  - **Cambio visible para clientes: el texto del error.** Un rechazo de la fuente (4xx) ya no termina
    en «Probar de nuevo más tarde», que mandaba al agente a reintentar en vano: dice «La fuente
    rechazó el pedido: … No se arregla reintentando». Los cortes y los 5xx siguen como antes.
  - Las fuentes que se saben caídas están en `guias.CAIDAS`: su estado va en el error de la
    herramienta y en una sección nueva de `uru://trampas`.
- **Arreglo: una descarga cortada volvía como «Error executing tool», sin motivo.** `IncompleteRead`
  no es un `OSError` y se escapaba del manejo de errores de red. Lo encontró el aviso nuevo en su
  primera corrida: `compras_estado` se cortó a los 200 segundos con 25 de 27 MB bajados
  ([issue #5](https://github.com/manusabbath-arch/mcp-uruguay/issues/5)). Ahora dice que no se pudo
  consultar la fuente y que se puede reintentar; la copia cortada no queda en la caché.
- **La corrida semanal abre un issue cuando falla** (trabajo `avisar` de `tests.yml`), o comenta el
  que ya esté abierto. Falló tres lunes seguidos, del 26/10 al 09/11, sin que nadie lo viera.
- **Una caída conocida no pone la corrida en rojo**: `scripts/humo.py` la informa como `CAIDA` y el
  test de red del Parlamento es un `xfail` estricto. El día que la fuente vuelva, la corrida falla
  con `VOLVIO` para que se saque de la lista.

## 0.13.2 — 2026-10-22

- **El mínimo de `uydatos` sube a 0.15.1** (`>=0.15.1,<0.16`): 0.15 compara el informe de las fuentes
  contra una línea de base versionada y 0.15.1 deja de contar como sanas a las fuentes que no se
  midieron. **Ninguna herramienta de este servidor cambia**: no usa `revisiones` ni `verificar`, y los
  128 tests y los 16 de red pasan contra 0.15.1.

## 0.13.1 — 2026-10-19

- **El mínimo de `uydatos` sube a 0.14** (`>=0.14,<0.15`): esa versión trae `verificar` (el contrato
  de forma de las fuentes), `revisiones.revisadas` (el pasado reescrito), `errores.DatosInvalidos`
  —base de los diecinueve rechazos— y la guarda de PII que sacó un RUT real del paquete.
  **Ninguna herramienta de este servidor cambia**: los 128 tests pasan contra 0.14.0 resuelto de
  PyPI, no contra un árbol local, y el `except bcu.BcuInvalido` de `cache.py` sigue funcionando
  porque `DatosInvalidos` hereda de `ValueError`.

## 0.13.0 — 2026-10-14

- **Cinco prompts y cuatro recursos**.
  Los prompts son recetas con el orden de las herramientas y sus trampas (combustible en pesos constantes, clima de
  Salto, el río, compras del Estado, real o nominal); los recursos son `uru://trampas`, `uru://fuentes`,
  `uru://inumet/estaciones` y `uru://bcu/monedas`. Los prompts no se limitan a decir qué herramienta llamar: dicen qué desconfiar. Un test falla si un prompt nombra una herramienta que no existe o
  si una herramienta queda sin su trampa.
- **La cobertura se mide en el CI** (`pytest-cov`, hoy 91%) y falla si baja del 88%.

## 0.12.0 — 2026-10-14

- **El mínimo de `uydatos` sube a 0.12.1**, que arregla `combustible_ancap` y `ventas_combustible`: ANCAP
  republicó sus datasets el 12/10/26 y la URL fija daba 404.
- **Nueva: `observaciones_inumet`**, sobre `uydatos.inumet` (publicado desde `uydatos`
  0.12.0): las observaciones horarias de INUMET en siete estaciones, agregadas al **día local**
  (la fuente publica en UTC; Uruguay es UTC-3). Sin estación, la cobertura de cada una; con estación,
  fechas y agregación, el valor de cada día. La agregación es obligatoria, un día al que le falta
  alguna observación devuelve `null` en vez de un total parcial, y el viento se mide contra sus 12
  observaciones diarias, no contra 24. La insolación (diaria, con valores imposibles declarados en
  `uydatos`) no se expone.

## 0.11.0 — 2026-10-11

- **Nueva: `pedidos_de_informes`**, sobre `uydatos.parlamento` 0.12: los pedidos de informes de
  Diputados (artículo 118 de la Constitución) de la legislatura actual, cuántos contestó cada
  organismo sobre los que ya cumplieron el plazo de 45 días, por semestre y por partido de los
  autores, con el enlace al oficio y a la respuesta. `presentados_hasta` compara una misma cohorte,
  porque las respuestas llegan tarde: de los pedidos del primer semestre de 2025 está contestado el
  92,5%, de los del segundo de 2026 el 31,9%.
- Depende de `uydatos>=0.12,<0.13`.

## 0.10.1 — 2026-10-11

- **Arreglo: el servidor se anunciaba como 0.7.0** a los clientes MCP desde la 0.7.0 hasta la 0.10.0,
  porque la versión era una constante que nadie actualizó. Ahora sale del paquete instalado, y
  `tests/test_version.py` la ata a `pyproject.toml`.
- **Nuevo: `scripts/humo.py`**, una prueba de humo del paquete **tal como se instala desde PyPI**:
  llama a las 27 herramientas contra las fuentes reales. La corre cada semana el job
  `instalado-desde-pypi` (Python 3.10 y 3.13) y avisa si alguna herramienta no responde. Medido al
  escribirla: 26 de 27 en 3.10 y en 3.13; la que faltó fue `leyes`, porque el Parlamento devolvía
  un archivo vacío para cualquier cliente, no por el paquete.

## 0.10.0 — 2026-10-11

- **Nueva: `paridad_combustibles`**, sobre `uydatos.ursea`: el precio ex planta de ANCAP contra el
  precio de paridad de importación de URSEA, **los dos sin impuestos**, mes a mes desde 2022, para
  la Súper 95, la Premium 97 y los gasoils 50-S y 10-S. Sin producto, el último mes y el promedio de
  12 meses de cada uno; con producto, la serie y el desglose del último PPI desde el FOB hasta los
  impuestos. La respuesta declara el `metodo` (qué nivel de precio y qué mes se comparan) porque es
  una construcción del servidor y no una cifra oficial. El GLP no se compara: un archivo lo da en
  $/litro y el otro en $/kg.
- Depende de `uydatos>=0.11,<0.12`.

## 0.9.0 — 2026-10-11

- **Nuevas: `buscar_indicador_social` e `indicador_social`**, sobre `uydatos.observatorio`: los
  ~1.260 indicadores sociales del MIDES (pobreza, empleo, educación, vivienda, salud...) leídos de su
  página viva en gub.uy, con la unidad, la forma de cálculo y la fuente del dato. **No se usan los
  del catálogo de datos abiertos porque esa copia quedó en 2019**; la página viva llega a 2024. La
  respuesta lleva los avisos del lector: filas «Total» mezcladas, mapas por departamento que muestran
  un solo año (`parcial`, con los períodos que faltan) y fichas que no coinciden con la tabla. `filtro`
  acota por valor de dimensión (`Salto`, `Mujeres,Pobre`); más de 80 filas se recortan con aviso.
- Depende de `uydatos>=0.10,<0.11`.

## 0.8.1 — 2026-10-10

- **Arreglo para Python 3.10 y 3.11**: desde la 0.3.0, en esas versiones las herramientas no
  declaraban su esquema de salida y `diagnostico` fallaba. Los tipos de salida eran `typing.TypedDict`,
  que pydantic sólo acepta desde Python 3.12; ahora salen de `typing_extensions`, que pasa a ser
  dependencia explícita. En 3.12 y posteriores nada cambia.
- **Por qué se publicó así cinco versiones**: el CI de cada push fallaba en 3.10 y 3.11, pero la
  publicación corría los tests sólo en 3.13. Ahora los corre en 3.10 y en 3.13, y no publica si fallan.
- `docs/herramientas.md` se genera igual en cualquier versión de Python (desde la 3.13 el compilador
  quita la sangría de los docstrings; ahora se normaliza siempre).

## 0.8.0 — 2026-10-10

- **Nueva: `ventas_combustible`**, sobre `uydatos.ancap_ventas`: la cantidad vendida por ANCAP de cada
  combustible, por mes y mercado. Sin `linea` lista los productos con su familia y su unidad (el
  petcoke viene en toneladas y el resto en miles de m³: no se suman) y los meses que la fuente no
  publicó; con `linea`, la serie y el total de cada año **con cuántos meses lo forman**, porque el
  archivo tiene huecos (2024 sin octubre, 2025 sin agosto a octubre) y un año de 9 meses no se compara
  con uno de 12. `QUEROSENO` y `QUEROSENOS` quedan separados: son de familias distintas.
- Depende de `uydatos>=0.9,<0.10`.

## 0.7.0 — 2026-10-10

- **Nuevas: `asistencia_parlamentaria`, `leyes` y `proyectos_parlamento`**, sobre `uydatos.parlamento`.
  La asistencia exige un mínimo de citaciones (hay 3 a 4 veces más personas que bancas, por los
  suplentes) y avisa de nombres repetidos, que pueden ser homónimos. Las leyes salen sin duplicados ni
  la «ley 0», con el enlace a IMPO. Un proyecto que aparece en dos legislaturas cuenta una vez.
- Depende de `uydatos>=0.8,<0.9`.

## 0.6.0 — 2026-10-10

- **Nuevo: `compras_estado`**: cuánto adjudicó el Estado en un año, en pesos (cada moneda con la
  cotización del día), por organismo o por texto de los ítems, con los organismos que más compraron y
  los mayores ítems. **Avisa cuando un solo ítem pasa del 20% del total**: en los datos de la ARCE un
  ítem es el 77% de lo adjudicado en pesos en 2024 y otro el 53% en 2025. No devuelve nombres de
  proveedores, que pueden ser personas físicas.
- Guarda de privacidad (idea de Hermes): falla si un archivo versionado cita internos; los nombres
  específicos van en un archivo local que git ignora.
- Depende de `uydatos>=0.7,<0.8`.

## 0.5.0 — 2026-10-10

- **Nuevo: `resultados_electorales`**: nacionales 2024, balotaje 2024 y departamentales 2025, del país
  o de un departamento, desde los datos por mesa de la Corte Electoral. Incluye los votos observados,
  que la Corte escruta en mesas especiales sin localidad, y lo dice en cada respuesta. Porcentajes
  sobre los votos emitidos, con ese nombre.
- Depende de `uydatos>=0.6,<0.7`.

## 0.4.0 — 2026-10-10

### Nuevo

- **`ubicar_punto`**: en qué departamento y localidad cae un punto, según los polígonos oficiales del
  INE, con la población 2023 de la localidad. Si cae en el campo, la localidad más cercana y la
  distancia; si cae en el mar o en un río limítrofe, lo dice. El límite contestado con Brasil se
  informa como tal, asignado a Artigas. Suma la dirección más cercana de IDE.uy con su distancia.
- **`localidad`**: población y viviendas 2023 por nombre (sin importar tildes). Un nombre que existe
  en varios departamentos —«San Antonio» está en Canelones, Salto y Rocha— devuelve todos; solo con
  el departamento, sus localidades de mayor a menor población.
- Depende de `uydatos>=0.4,<0.5`.

## 0.3.0 — 2026-10-10

### Nuevo

- **`nivel_rio`**: la altura del río en una estación de Salto Grande (por nombre o id), por día,
  con la última lectura, cuánto subió o bajó y la cobertura de lecturas.
- **`nivel_rio_comparado`**: los últimos días contra los mismos días de cada año desde 2017, y en
  qué lugar quedan. El 10/10/2026 la estación Salto estaba en el nivel más alto de los 10 años.
- **`variacion_real`**: variación nominal, inflación y variación real entre dos meses, con la UI,
  el IPC argentino o el IPCA brasileño.

### Corregido

- **Un mes bajado mientras corría quedaba incompleto para siempre.** La caché del BCU lo daba por
  cerrado apenas existía el archivo; ahora un mes se da por cerrado solo si se bajó después de
  terminar, y si no se vuelve a pedir una vez. Aplica también a las lecturas del río.
- Depende de `uydatos>=0.3,<0.4` (lecturas de Salto Grande).

### Cambiado

- Las trece herramientas declaran los campos de su salida, y hay una guarda que impide que vuelva
  a haber una que no lo haga. Sin eso, el modelo que llama tiene que adivinar los nombres.
- `clima_salto` y `clima_tendencia` se fusionaron en **`clima`**: sin fechas devuelve la tendencia
  y con `desde`/`hasta` los dias. Las dos preguntan lo mismo, y tener dos herramientas parecidas
  hace que el modelo elija mal. **Quita dos herramientas**, asi que la proxima version es 0.3.0.

## 0.2.1 — 2026-10-09

- Publicado en PyPI (`uvx mcp-uruguay`) y en el registro oficial de MCP como
  `io.github.manusabbath-arch/mcp-uruguay`, con trusted publishing al crear una Release.
- Depende de `uydatos` desde PyPI (`>=0.2.1,<0.3`) en vez de una etiqueta de GitHub.
- Insignias y un resumen en inglés en el README.

## 0.2.0 — 2026-10-09

- **Nueva herramienta: `geocodificar_direccion`**, sobre `uydatos.ideuy` (IDE.uy). Devuelve la
  calidad del resultado y no da coordenada cuando la API devuelve otra calle o el centro de la
  localidad.
- Pasa a `uydatos` v0.2.0.
- CI: tests en Python 3.10 a 3.13 y Windows, y una corrida semanal contra las fuentes reales.

## 0.1.0 — 2026-10-09

Primera versión: 12 herramientas de solo lectura (BCU, pesos constantes, INDEC, IBGE, ANCAP,
INIA, Salto Grande, RUT y cédula, semanas ISO y catálogo de datos abiertos).