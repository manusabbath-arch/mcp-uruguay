# Fuentes

Una fila por fuente: el organismo que publica el dato, la URL que consulta el servidor, la licencia o los
términos de uso que declara y cada cuánto se actualiza. Los datos siguen bajo la licencia de su fuente
(ver el [aviso legal](AVISO-LEGAL.md)).

Relevado el 2026-12-18. Reglas de la tabla:

- **Licencia:** la que declara la fuente en un metadato (campo `license_title` del catálogo CKAN,
  `AccessConstraints` de un WFS, metadatos de una API) o en sus términos de uso. Si no declara ninguna,
  dice «No declara licencia»: no se supone una.
- **Frecuencia:** la del campo `update_frequency` del catálogo, la de los metadatos de la API o la que
  documenta el lector. Si no se pudo comprobar, dice «Sin dato».
- **DAG** es la «Licencia de DAG de Uruguay» (`odc-uy` en el catálogo), cuyo texto publica
  [AGESIC](https://www.gub.uy/agencia-gobierno-electronico-sociedad-informacion-conocimiento/sites/agencia-gobierno-electronico-sociedad-informacion-conocimiento/files/documentos/publicaciones/licencia_de_datos_abiertos_0.pdf).

Cada respuesta del servidor trae además un bloque `procedencia` con un campo `licencia`: si no coincide
con esta tabla, vale lo que declara la fuente hoy.

## Para revisar

- **BCU:** sus [condiciones de uso](https://www.bcu.gub.uy/Paginas/Condiciones-de-uso.aspx) prohíben
  redistribuir el material del sitio «sin expresa autorización del Banco Central del Uruguay», salvo la
  información regulatoria. No aclaran si las cotizaciones del web service entran en esa excepción.
- **Sitio del Parlamento:** sus [condiciones](https://parlamento.gub.uy/condiciones) limitan el contenido a
  uso personal, informativo y no comercial. Afecta a `agenda_comisiones` y `comision_parlamentaria`; los
  datasets del Parlamento en el catálogo sí tienen licencia DAG.
- **IMPO:** las [Condiciones de Uso del Banco de Datos](https://www.impo.com.uy/politica-de-privacidad-y-seguridad/)
  dicen que el uso de la información «es personal e intransferible, quedando prohibida su copia, reproducción o
  cesión a terceros, así como su comercialización de cualquier forma». Alcanza a `norma_impo`, que no está en la
  instancia pública. No está claro si alcanza a la página de valores que usa `ajuste_alquiler`, que sí está.
- **INAC:** los [términos del portal](https://www.inac.uy/innovaportal/v/14571/37/innova.bs/terminos-y-condiciones-de-uso-del-portal-del-instituto-nacional-de-carnes-inac)
  prohíben «cualquier distribución, publicación o explotación comercial o promocional» del sitio y de sus datos
  sin «previo permiso expreso por escrito de INAC». Afecta a `precio_hacienda`, que no está en el modo remoto; la instancia
  desplegada (0.34.0) todavía la sirve.
- **IBGE e IDE.uy:** no se pudieron leer sus términos (respondieron 403 o no respondieron).

## Uruguay

| Fuente (organismo y dato) | URL de origen | Licencia o términos de uso | Frecuencia | Herramientas |
|---|---|---|---|---|
| ANCAP — precios máximos al público de combustibles | https://catalogodatos.gub.uy/dataset/ancap-precio-combustible-pe | Licencia de DAG de Uruguay | Mensual | `combustible_ancap` |
| ANCAP — cantidad de ventas de combustibles | https://catalogodatos.gub.uy/dataset/ancap-cantidad-ventas-combustibles | Licencia de DAG de Uruguay | Mensual | `ventas_combustible` |
| ANCAP — precios ex planta | https://catalogodatos.gub.uy/dataset/ancap-precio-combustible-ex-planta | Licencia de DAG de Uruguay | Mensual | `paridad_combustibles` |
| ARCE — datos históricos de compras (OCDS) | https://catalogodatos.gub.uy/dataset/arce-datos-historicos-de-compras | Licencia de DAG de Uruguay | Anual | `compras_estado`, `compras_proveedor` |
| ARCE — Registro Único de Proveedores del Estado (un dataset por año) | https://catalogodatos.gub.uy/dataset/arce-registro-unico-de-proveedores-del-estado-rupe-2026 | Licencia de DAG de Uruguay (comprobado en 2025 y 2026) | Mensual | `debida_diligencia` |
| ARCE — llamados (RSS) y adjudicaciones (consultas) | https://www.comprasestatales.gub.uy/consultas/rss y https://www.comprasestatales.gub.uy/consultas/ | No declara licencia | Sin dato | `llamados_abiertos`, `adjudicaciones_recientes`, `adjudicacion` |
| BCU — web service de cotizaciones (dólar, UI, UR, peso argentino, real) | https://cotizaciones.bcu.gub.uy/wscotizaciones/servlet/awsbcucotizaciones | Condiciones de uso del BCU: prohíben redistribuir sin autorización expresa, salvo «información regulatoria» (no aclara si incluye cotizaciones) | Sin dato | `cotizacion`, `cotizacion_mensual`, `pesos_constantes`, `variacion_real`, `compras_estado`, `compras_proveedor` |
| BPS — tablero «BPS en Cifras» (Observatorio) | https://observatorio.bps.gub.uy/DashboardNegocioWebRest/api/wsDashboardWeb | No declara licencia | Sin dato | `bps_menu`, `bps_paneles`, `bps_indicador` |
| BPS — valores históricos (SMN, BPC, BFC, UR) | https://www.bps.gub.uy/bps/uy.gub.bps.valores.ProcesoValores | No declara licencia | Sin dato | `valor_bps` |
| Catálogo de Datos Abiertos (AGESIC) — API CKAN | https://catalogodatos.gub.uy/api/3/action/ | Varía por dataset (campo `license_title` de cada uno) | Sin dato | `buscar_datasets_catalogo`, `recursos_catalogo`, `filas_catalogo` |
| Corte Electoral — nacionales 2024, balotaje 2024, departamentales 2025 | https://catalogodatos.gub.uy/dataset/corte-electoral-elecciones-nacionales-2024 (y `corte-electoral-balotaje_2024`, `corte-electoral-elecciones_departamentales_y_municipales_2025`) | Licencia de DAG de Uruguay | Publicación única | `resultados_electorales` |
| CTM Salto Grande — web service SOAP de estaciones telemétricas | https://www.saltogrande.org/ws.php | No declara licencia | Cada 15 a 60 minutos (según el lector) | `nivel_rio`, `nivel_rio_comparado`, `estaciones_cercanas` |
| Defensa del Consumidor — sanciones a empresas | https://catalogodatos.gub.uy/dataset/defensa-del-consumidor-sanciones-a-empresas | Licencia de DAG de Uruguay | Anual | `debida_diligencia` |
| DGI — tasas de interés mensual (mora, facilidades, reducida) | https://www.gub.uy/direccion-general-impositiva/datos-y-estadisticas/datos | No declara licencia | Sin dato | `tasas_dgi` |
| DGI — calendario general de vencimientos 2026 | https://www.gub.uy/direccion-general-impositiva/comunicacion/publicaciones/vencimientos-2026-calendario-general-actualizado | No declara licencia | Sin dato | `vencimientos_dgi` |
| IDE.uy — geocodificador de direcciones (directa e inversa) | https://direcciones.ide.uy/api/v1/geocode/direcUnica (también `v0/geocode/BusquedaDireccion` y `v1/geocode/reverse`) | No declara licencia | Sin dato | `geocodificar_direccion`, `ubicar_punto` |
| IDE.uy / INE — límites departamentales (WFS) | https://mapas.ide.uy/geoserver-vectorial/INE_NO_SEGURO/wfs (capa `ine_depto`) | Licencia de Datos Abiertos Uruguay (declarada en `AccessConstraints` del WFS) | Sin dato | `ubicar_punto` |
| IMPO — Banco de Datos de normas | https://www.impo.com.uy/bases | Condiciones del Banco de Datos de IMPO: uso personal e intransferible; prohíben copia, reproducción, cesión a terceros y comercialización (ver «Para revisar») | Se actualiza con el Diario Oficial (según el lector) | `norma_impo` |
| IMPO — valores de UR, URA y CRA | https://www.impo.com.uy/valores | No declara licencia propia; no está claro si la alcanzan las condiciones del Banco de Datos (ver «Para revisar») | Sin dato | `ajuste_alquiler` |
| INAC — serie mensual de precios de hacienda | https://www.inac.uy/innovaportal/v/5541/37/innova.bs/precios | Términos del portal de INAC: prohíben distribuir, publicar o explotar comercialmente sin permiso previo por escrito (ver «Para revisar») | Sin dato | `precio_hacienda` |
| INALE — remisión a planta y composición de la leche | https://www.inale.org/estadisticas/remision-a-planta/ | No declara licencia | Mensual (según el lector: el archivo se resube cada mes) | `remision_leche` |
| INALE — índice de poder de compra de la leche | https://www.inale.org/estadisticas/poder-de-compra-de-la-leche/ | No declara licencia | Mensual (según el lector: el archivo se resube cada mes) | `poder_compra_leche` |
| INALE — precio de venta de la industria por leche equivalente | https://www.inale.org/estadisticas/precio-al-productor-y-composicion-de-la-leche/ | No declara licencia | Mensual (según el lector: el archivo se resube cada mes) | `precio_industria_lactea` |
| INE — Censo 2023, cuadros 12 (departamentos) y 13 (localidades) | https://www5.ine.gub.uy/documents/CENSO%202023/Tabulados/Personas/ | No declara licencia | Sin dato | `localidad`, `ubicar_punto` |
| INE — Encuesta Continua de Hogares, desempleo (ECH0013) | https://www5.ine.gub.uy/documents/Demograf%C3%ADayEESS/SERIES%20Y%20OTROS/ECH/Series%20hist%C3%B3ricas/Actividad,%20empleo%20y%20desempleo/ECH0013.xlsx | No declara licencia | Sin dato | `desempleo_ine` |
| INE — Índice del Costo de la Construcción de Vivienda | https://www5.ine.gub.uy/documents/Estad%C3%ADsticasecon%C3%B3micas/SERIES%20Y%20OTROS/ICCV/Base%20Junio%202023=100/ICC%20C1%20B23%20M.xlsx | No declara licencia | Sin dato | `costo_construccion` |
| INE — Índice Medio de Salarios | https://www5.ine.gub.uy/documents/Estad%C3%ADsticasecon%C3%B3micas/SERIES%20Y%20OTROS/IMS/Base%20Julio%202008=100/IMS%20C1%20Gral%20emp%20M%20B08.xls | No declara licencia | Sin dato | `indice_salarios` |
| INE — Índice de Precios del Consumo | https://www5.ine.gub.uy/documents/Estad%C3%ADsticasecon%C3%B3micas/SERIES%20Y%20OTROS/IPC/Base%20Octubre%202022=100/IPC%20gral%20y%20variaciones_base%202022.xlsx | No declara licencia | Sin dato | `ipc_uruguay`, `ajuste_alquiler` |
| INE (publicado por MIDES) — localidades censales (WFS) | https://mapas.mides.gub.uy/geoserver/ows (capa `INECenso:Localidades_pg`) | No declara licencia | Sin dato | `ubicar_punto` |
| INIA — lluvia y temperaturas extremas de Salto Grande | https://catalogodatos.gub.uy/dataset/inia-precipitacion-temps-extremas-sg | Licencia de DAG de Uruguay | Quincenal | `clima` |
| INIA-GRAS — balance hídrico por grilla (IBH, ANR, PAD) | https://catalogodatos.gub.uy/dataset/inia-ibh-por-grilla (y `inia-anr-por-grilla`, `inia-pad-por-grilla`) | Licencia de DAG de Uruguay | Anual (IBH y ANR); publicación única (PAD) | `balance_hidrico` |
| Intendencia de Montevideo — espacios culturales | https://catalogodatos.gub.uy/dataset/intendencia-montevideo-espacios-culturales | No declara licencia | Sin dato | `cercania` |
| INUMET — avisos meteorológicos | https://www.inumet.gub.uy/tiempo/avisos | No declara licencia | Sin dato | `avisos_inumet` |
| INUMET — observaciones meteorológicas (temperatura, precipitación, humedad, viento, presión, insolación) | https://catalogodatos.gub.uy/dataset/inumet-observaciones-meteorologicas-temperatura-del-aire-en-el-uruguay (y los otros cinco `inumet-observaciones-meteorologicas-*`) | Licencia de DAG de Uruguay | Diario | `observaciones_inumet` |
| MGAP-DIEA — precio de la tierra (compraventas y arrendamientos) | https://catalogodatos.gub.uy/dataset/mgap-serie-precio-de-la-tierra-compraventas (y `mgap-serie-precio-de-la-tierra-arrendamientos`) | Licencia de DAG de Uruguay | Anual | `precio_tierra` |
| MGAP-DIEA — Anuario Estadístico Agropecuario 2026, existencias por departamento | https://descargas.mgap.gub.uy/DIEA/Anuarios/Anuario2026/Descargas/CAPII/226_2_010.xlsx | No declara licencia | Anual | `stock_ganadero` |
| MIDES — Observatorio Social, fichas de indicadores | https://www.gub.uy/ministerio-desarrollo-social/sitemap.xml (fichas bajo `/ministerio-desarrollo-social/`) | No declara licencia | Sin dato | `buscar_indicador_social`, `indicador_social` |
| Ministerio de Ambiente (DINAGUA) — observatorio hidrológico: alturas, caudales y reservas | https://www.ambiente.gub.uy/dinagua-obh/api/datos y https://www.ambiente.gub.uy/dinagua-obh/api/reservas | No declara licencia | Cada 15 minutos a cada hora, según el proveedor (según el lector) | `rios_del_pais` |
| Ministerio de Ambiente (DINAGUA) — cuencas, áreas protegidas y playas (WFS) | https://www.ambiente.gub.uy/geoserver/u19600217/ows | No declara licencia | Sin dato | `capa_geografica` |
| MTOP — balnearios, cursos navegables y lagunas públicas (WFS) | https://geoservicios.mtop.gub.uy/geoserver/ | No declara licencia | Sin dato | `capa_geografica` |
| OPP — tablero del Fondo de Desarrollo del Interior | https://www.opp.gub.uy/dashboard_fdi/ | No declara licencia | Sin dato | `proyectos_fdi` |
| OSE — calidad del agua potable | https://datos.ose.com.uy/dataset/calidad-de-agua | Licencia de Datos Abiertos - Uruguay (`dag-uy`) | Anual | `calidad_agua` |
| Parlamento — asistencias, proyectos, leyes, pedidos de informes y nómina | https://catalogodatos.gub.uy/dataset/parlamento-del-uruguay-asistencias-a-la-camara-de-senadores (y otros cinco: `...-representantes`, `...-proyectos-entrados-al-parlamento`, `...-leyes-promulgadas-del-poder-ejecutivo`, `crr-pedidos-de-informes`, `crr-nominarepresentanteslegactual2`) | Licencia de DAG de Uruguay | Sin dato | `asistencia_parlamentaria`, `pedidos_de_informes`, `leyes`, `proyectos_parlamento` |
| Parlamento — sitio web: comisiones y citaciones | https://parlamento.gub.uy | Términos del sitio: uso solo personal, informativo y no comercial; prohíben redistribuir sin consentimiento escrito | Sin dato | `agenda_comisiones`, `comision_parlamentaria` |
| PMB (publicado por MIDES) — asentamientos irregulares, capa 2014 (WFS) | https://mapas.mides.gub.uy/geoserver/ows (capa `IDE:ai_pmb_2014`) | No declara licencia | Sin dato | `capa_geografica` |
| SENACLAFT — personas expuestas políticamente | https://catalogodatos.gub.uy/dataset/senaclaft-personas_expuestas_politicamente | Licencia de DAG de Uruguay | Mensual | `debida_diligencia` |
| URSEA — precios de paridad de importación y sus componentes | https://catalogodatos.gub.uy/dataset/ursea-ppi_vs_pe_v2 (y `ursea-componentes_del_ppi_de_combustibles`) | Licencia de DAG de Uruguay | Mensual | `paridad_combustibles` |

## Región

| Fuente (organismo y dato) | URL de origen | Licencia o términos de uso | Frecuencia | Herramientas |
|---|---|---|---|---|
| IBGE (Brasil) — IPCA número-índice, tabla 1737 | https://apisidra.ibge.gov.br/values/t/1737/n1/all/v/2266/p/all | No declara licencia (sin verificar: ibge.gov.br respondió 403) | Mensual | `ipca_brasil`, `variacion_real` |
| INA (Argentina) — sistema de alerta, alturas y caudales del río Uruguay | https://alerta.ina.gob.ar/a5/obs/puntual | No declara licencia | Sin dato | `nivel_rio_ina` |
| INDEC (Argentina), vía API de series de tiempo de datos.gob.ar — IPC nacional base dic-2016 | https://apis.datos.gob.ar/series/api/series/?ids=148.3_INIVELNAL_DICI_M_26 | Creative Commons Attribution 4.0 | Mensual | `ipc_argentina`, `variacion_real` |

## Sin red

| Fuente | URL de origen | Licencia o términos de uso | Frecuencia | Herramientas |
|---|---|---|---|---|
| Cálculo local: dígito verificador de RUT y cédula | No consulta red | No aplica | No aplica | `validar_documento` |
| Cálculo local: semana ISO | No consulta red | No aplica | No aplica | `semana` |
| Tabla local de feriados; base legal en IMPO (Leyes 12.590, 14.977, 16.805 y 17.414) | No consulta red (normas en https://www.impo.com.uy/bases) | No aplica | Se revisa a mano cuando cambia la ley | `feriados` |
| Estado de la caché local | No consulta red | No aplica | No aplica | `diagnostico` |

## Evidencia

Consultas del 2026-12-18 desde la API CKAN de catalogodatos.gub.uy:
`https://catalogodatos.gub.uy/api/3/action/package_show?id=<dataset>`.

- **Licencia de DAG de Uruguay (`odc-uy`)**, `license_title` del `package_show` de:
  `ancap-precio-combustible-pe`, `ancap-cantidad-ventas-combustibles`, `ancap-precio-combustible-ex-planta`,
  `arce-datos-historicos-de-compras`, `arce-registro-unico-de-proveedores-del-estado-rupe-2025`,
  `arce-registro-unico-de-proveedores-del-estado-rupe-2026`, `corte-electoral-elecciones-nacionales-2024`,
  `corte-electoral-balotaje_2024`, `corte-electoral-elecciones_departamentales_y_municipales_2025`,
  `defensa-del-consumidor-sanciones-a-empresas`, `inia-precipitacion-temps-extremas-sg`, `inia-ibh-por-grilla`,
  `inia-anr-por-grilla`, `inia-pad-por-grilla`, los seis `inumet-observaciones-meteorologicas-*`,
  `mgap-serie-precio-de-la-tierra-compraventas`, `mgap-serie-precio-de-la-tierra-arrendamientos`,
  los seis datasets del Parlamento, `senaclaft-personas_expuestas_politicamente`, `ursea-ppi_vs_pe_v2`,
  `ursea-componentes_del_ppi_de_combustibles`.
- **Intendencia de Montevideo**: `package_show?id=intendencia-montevideo-espacios-culturales` devuelve
  `license_id` y `license_title` vacíos.
- **OSE**: `https://datos.ose.com.uy/api/3/action/package_show?id=calidad-de-agua` → `license_id` `dag-uy`,
  `license_title` «Licencia de Datos Abiertos - Uruguay»; frecuencia del extra «Frecuencia de actualización»: Anual.
- **Frecuencias CKAN**: campo `update_frequency`. Su etiqueta se leyó en la página de cada dataset
  (`https://catalogodatos.gub.uy/dataset/<id>`): `30` = Mensual, `365` = Anual, `15` = Quincenal, `1` = Diario,
  `-1` = Publicación única, `0` = «Enlace externo» (no es una frecuencia: se anotó «Sin dato»).
- **IDE.uy, límites**: `https://mapas.ide.uy/geoserver-vectorial/INE_NO_SEGURO/wfs?service=WFS&version=1.0.0&request=GetCapabilities`
  → `AccessConstraints`: «Licencia de Datos Abiertos Uruguay» con el enlace al PDF de AGESIC.
- **WFS sin licencia**: `GetCapabilities` de `www.ambiente.gub.uy/geoserver/u19600217/ows`,
  `geoservicios.mtop.gub.uy/geoserver/rec_hidrograficos/lagunas_publicas/ows` y `mapas.mides.gub.uy/geoserver/ows`
  → `Fees` NONE y `AccessConstraints` NONE.
- **INDEC**: `https://apis.datos.gob.ar/series/api/series/?ids=148.3_INIVELNAL_DICI_M_26&metadata=full` →
  `catalog.license` y `dataset.license` «Creative Commons Attribution 4.0»; `accrualPeriodicity` `R/P1M`;
  fuente declarada INDEC, publicador Subsecretaría de Programación Macroeconómica.
- **IBGE**: frecuencia de `https://servicodados.ibge.gov.br/api/v3/agregados/1737/metadados`
  (`periodicidade.frequencia`: mensal). Licencia: www.ibge.gov.br y sidra.ibge.gov.br respondieron 403; no se leyeron términos.
- **BCU**: https://www.bcu.gub.uy/Paginas/Condiciones-de-uso.aspx, cláusula que prohíbe la redistribución
  «sin expresa autorización del Banco Central del Uruguay», con la excepción de la información regulatoria.
- **Parlamento, sitio**: https://parlamento.gub.uy/condiciones (uso personal, informativo y no comercial).
- **Términos genéricos de gub.uy sin licencia de reutilización**: se leyeron
  https://www.gub.uy/direccion-general-impositiva/terminos-condiciones-uso,
  https://www.gub.uy/instituto-nacional-estadistica/terminos-y-condiciones-de-uso,
  https://www.gub.uy/agencia-reguladora-compras-estatales/terminos-y-condiciones-de-uso,
  https://www.gub.uy/ministerio-ambiente/terminos-y-condiciones-de-uso,
  https://www.gub.uy/ministerio-desarrollo-social/terminos-y-condiciones-de-uso,
  https://www.gub.uy/infraestructura-datos-espaciales/terminos-y-condiciones-de-uso y
  https://www.opp.gub.uy/terminos-de-uso. Tratan el uso del portal y la propiedad intelectual, sin licencia de los datos.
- **Sin enlace a términos o licencia en la portada** (se revisaron los enlaces de la página): www.bps.gub.uy,
  observatorio.bps.gub.uy, www.inale.org,
  www.saltogrande.org, www.inumet.gub.uy (solo privacidad), direcciones.ide.uy, www5.ine.gub.uy, alerta.ina.gob.ar,
  mapas.mides.gub.uy.
- **IMPO e INAC** (leídos el 2026-12-25): https://www.impo.com.uy/politica-de-privacidad-y-seguridad/, sección
  «Condiciones de Uso del Banco de Datos», y los términos del portal de INAC enlazados en «Para revisar»,
  cláusula 4.
- **INA**: www.ina.gob.ar redirige a argentina.gob.ar, que declara CC BY 4.0 para «los contenidos de Argentina.gob.ar»;
  no se tomó como licencia del sistema de alerta, que no declara una propia.
- **Frecuencias según el lector**: `salto_grande.py` (cada 15 a 60 minutos), `dinagua.py` (cada 15 minutos a cada
  hora según el proveedor), `impo_normas.py` (con el Diario Oficial), `inale_leche.py` (la URL cambia cada mes).
