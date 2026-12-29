# UyDatos: plan maestro del portal nacional de datos de Uruguay

29 de diciembre de 2026 · Base inspeccionada: `9a0c12128c34e81faff5a198d8f14d61c6114ddc`.
Documento de planificación. No acredita un despliegue, un acuerdo comercial ni una auditoría de producción.

**Decidido:** crear el plan de un portal nacional con buscador, indicadores, mapas, gráficos e IA,
dentro de un ecosistema de datos abiertos, API, MCP y productos derivados. Investigar el mercado
antes de elegir cómo cobrar. **Propuesto, no aprobado:** comenzar por Salto, con una ficha web
estática y un comparador de arrendamientos. El público inicial, la marca y el alojamiento siguen abiertos.

## Si se retoma en otra sesión

1. Leer [la demo de Salto](demo-salto.md), [su generador](../scripts/demo_salto.py) y
   [su prueba](../tests/test_demo_salto.py). Revisar cambios posteriores a la base y el protocolo
   de [sesiones paralelas](sesiones-paralelas.md). No trabajar en el checkout de integración.
2. Confirmar la primera pregunta con una persona que hoy elabore informes: «¿Cómo evolucionó
   el arrendamiento en Salto y qué dicen las estaciones cercanas sobre las lluvias?».
   Pedir el último informe, el tiempo empleado y qué necesitó verificar. No guardar datos privados.
3. Si se autoriza implementar, empezar por **P1**, sin contratar servicios ni cambiar el servidor.
   Usar [las respuestas de prueba](../tests/fixtures/demo_salto_respuestas.json) para el primer
   recorrido local. Son evidencia de regresión, no datos actuales para publicar.
4. Al terminar, registrar SHA, pruebas, versión de las fuentes y resultado de la prueba de uso.
   El siguiente paso depende de esos resultados. Publicar, desplegar y programar actualizaciones
   requieren decisiones separadas.

## Qué construiría una persona usuaria con el portal

Una asesora busca «Salto», abre la ficha de 2023–2025, compara arrendamientos con Paysandú
si hay cobertura común y comparte una URL con el período y la versión elegidos. Un periodista
puede citar la misma vista, descargar sus filas y reconstruir el cálculo. Un agente puede repetir
la consulta con los mismos parámetros. Ninguno necesita instalar MCP para leer el resultado.

| Superficie propuesta | Tarea principal | Qué debe quedar visible |
| --- | --- | --- |
| Inicio | Buscar por lugar, tema o pregunta frecuente | Ejemplos reales y cobertura disponible |
| Ficha territorial | Entender un lugar | Tendencia, tabla, unidad, escala, faltantes y fuente |
| Comparador | Contrastar dos lugares o años | Período común, definición, diferencia y exclusiones |
| Mapa y lista equivalente | Explorar los 19 departamentos | Leyenda estable, zonas sin dato y enlace a la ficha |
| Ficha del indicador | Auditar una cifra | Fórmula, versión, transformaciones, licencia y descarga |
| Para integrar | Repetir la consulta | Ejemplo API, pregunta MCP y disponibilidad por canal |

La primera versión no necesita cuentas, conversación libre, mapas de calles ni una base espacial.
Una búsqueda sobre nombres y preguntas curadas permite aprender qué falta. La IA puede explicar
una respuesta recuperada; no determina valores, inventa causas ni decide qué series son comparables.

## Priorización por retorno esperado

El retorno es una hipótesis, no una previsión de ingresos. Se prioriza lo que reutiliza activos,
reduce trabajo repetido y permite comprobar valor sin nuevas dependencias. Esfuerzo bajo = una
vista sobre evidencia existente; medio = integrar o validar varias vistas; alto = adquirir datos
o mantener modelos nuevos. Reordenar después de observar uso y costo de actualización.

| Orden | Apuesta | Retorno y esfuerzo relativos | Prueba que justifica seguir |
| --- | --- | --- | --- |
| P1 | Ficha citable de Salto | Alto / bajo: ya existe un caso completo | Alguien encuentra, interpreta y cita la cifra sin ayuda |
| P2 | Comparador + CSV + enlace permanente | Alto / medio: un cálculo sirve a tres canales | Se reproduce un informe real más rápido y sin perder advertencias |
| P3 | Índice nacional y mapa por indicador | Alto / medio: reutiliza la ficha y permite descubrir zonas | Usuarios encuentran otro territorio sin confundir ausencia con cero |
| P4 | Gráficos insertables y preguntas MCP | Medio / bajo tras P2: distribución por terceros | Un medio o analista reutiliza una vista con atribución y versión |
| P5 | Informes recurrentes y alertas de cambios | Incierto / medio: posible ingreso periódico | Dos equipos vuelven a pedir el informe y aceptan probarlo con un presupuesto |
| P6 | Selección de ubicaciones y simulación | Incierto / alto: redes, afluencia y validación local | Un socio aporta una decisión real, datos y criterio de éxito |

**Medición propuesta:** observar a cinco personas haciendo la misma tarea con su método actual
y con la ficha, alternando el orden. Medir minutos hasta una respuesta correcta con fuente,
errores de escala, descargas útiles y repetición a dos semanas. Avanzar si al menos cuatro
completan la tarea sin ayuda, la mediana de tiempo cae al menos 30 % y nadie interpreta un
faltante como cero. Si falla la comprensión, corregir la ficha antes de ampliar el mapa.
Es una señal exploratoria, no una muestra representativa del país.

Para cada piloto registrar horas de preparación y mantenimiento, costo de infraestructura y
tiempo ahorrado por informe. Valor mensual para el usuario = informes al mes × horas ahorradas
por informe × costo horario declarado. No confundir ese ahorro con ingresos del portal.
Probar disposición a pagar con una oferta concreta antes de construir suscripciones.

## Activos que evitan trabajo duplicado

- [Vitrina](vitrina.html) y [aprendizajes previos](2026-12-22-vitrina-aprendizajes.md):
  conservar la entrada para conectar clientes. El portal responde preguntas sin instalación.
  Enlazar ambas superficies y no anunciar una herramienta local como disponible en la URL pública.
- [API de agua y agro](api-agua-agro.md): la respuesta JSON conserva el contenido estructurado
  de MCP. Reutilizarlo; no implementar otro cálculo en JavaScript. La documentación no demuestra
  que una ruta esté desplegada. Comprobar la instancia autorizada antes de enlazarla.
- [Paquete inicial](aceptacion-comercial.md): calidad de agua, clima, observaciones de INUMET,
  balance hídrico y precio de tierra. No extender la cobertura comercial a ríos, hacienda,
  cotizaciones o compras por el solo hecho de que exista un lector.
- [Origen](origen-paquete-comercial.md) y [estado observado](estado-datos-comercial.md):
  enlazar atribución y condiciones por conjunto. El estado de la última respuesta no demuestra
  cobertura global, publicación reciente ni disponibilidad de todos los territorios.
- [Medición del 27/12](2026-12-27-linea-base-rendimiento.md): en aquella máquina, la primera
  consulta de agua tardó 71,4 s y la de clima 34 s. No son tiempos de producción. Justifican
  precalcular la ficha y medir de nuevo, no iniciar descargas pesadas por cada visita.
- [Snapshot](snapshot.md): útil para preparar la caché de trabajo. No distribuir el archivo
  de caché como descarga pública. Exportar solo campos revisados, sin rutas locales ni secretos.

## Entregas y comprobaciones propuestas

### P1. Una ficha que soporte una cita

- [ ] Reproducir primero la prueba de la demo en un entorno aislado. Revisar la
  [auditoría de contratos](2026-12-26-auditoria-contratos-comerciales.md) contra el SHA vigente;
  un hallazgo histórico no implica que siga abierto.
- [ ] Preparar una vista local con título, período fijo, resumen, tabla accesible sin mapa,
  gráfico y enlaces a las fuentes. Mostrar fecha de referencia y de descarga por separado.
- [ ] Para el ejemplo histórico de Salto 2025, comprobar **85,45 USD/ha/año** de arrendamiento
  departamental y **1.444,3 mm** en INIA Salto Grande contra la demo de esa versión. En INUMET
  Salto G3 no hay año completo en el ejemplo: mostrar el piso como parcial, no como total.
  El balance es una celda modelada, no una medición predial. No inferir causalidad entre series.
- [ ] Probar en móvil y teclado; recargar el enlace compartido y verificar que conserva la vista.
  Si cambia el archivo de origen, publicar una nueva versión solo tras validarla. Mantener la
  anterior identificada o indicar por qué no puede reproducirse.

### P2. Comparación auditable

- [ ] Reutilizar `precio_tierra` para dos departamentos con el mismo tipo y años cerrados.
  [MGAP-DIEA](https://www.gub.uy/ministerio-ganaderia-agricultura-pesca/tematica/precio-tierra)
  publica arrendamientos y compraventas: no mezclarlos. El promedio de arrendamiento es monto
  total dividido por superficie total, no la media simple de contratos. No es una tasación.
- [ ] Probar el rechazo de arrendamientos de Montevideo, un año incompleto y un período sin
  intersección. No interpolar. Un cero observado, un nulo, una medición censurada y una fuente
  caída deben tener textos diferentes. Si falla una actualización, identificar la copia anterior.
- [ ] El CSV debe coincidir con los filtros de la tabla. Acompañarlo con unidad, geografía,
  fuente, fecha, huella cuando exista, versión del cálculo y advertencias. Comparar la misma
  versión entre web, JSON y MCP; no comparar una instantánea histórica con una consulta viva.
- [ ] Ejecutar las pruebas de [aceptación](aceptacion-comercial.md) y de la demo. Si cambia
  la superficie de herramientas, verificar además el paquete instalado por stdio según AGENTS.md.

### P3–P4. Escala nacional y distribución

- [ ] Crear un directorio de territorios con identificador estable, tipo, vigencia y equivalencias.
  Un barrio, municipio, localidad y seccional no son intercambiables. Probar homónimos y cambios
  de límites. No asignar datos de Salto Grande a todo el país.
- [ ] Empezar por un indicador con cobertura departamental comprobada. Publicar una matriz
  de disponibilidad antes de generar páginas. Evitar páginas vacías para captar búsquedas.
- [ ] Navegar de lista a mapa y volver sin perder filtros. Ofrecer una URL de última versión
  y otra congelada, con código de cita y descarga. Antes de permitir incrustaciones, comprobar
  que las advertencias sigan legibles fuera del portal.

## Aprendizajes que cambian el diseño

| Referente | Aplicación concreta |
| --- | --- |
| [Atlas Uruguay: hurtos](https://atlas-uruguay.vercel.app/?mapa=hurtos) y [fuentes](https://atlas-uruguay.vercel.app/fuentes) | Mostrar tasa y total, fecha del hecho, tentativas y límites de la población residente. Atlas ya documenta MCP: conectar IA por sí solo no diferencia el portal. |
| [ONS Explore Local Statistics](https://www.ons.gov.uk/explore-local-statistics/) y [Census Reporter](https://censusreporter.org/) | Hacer de buscar, comparar y descargar una sola tarea. Ofrecer la tabla aunque no cargue el mapa. |
| [Our World in Data](https://ourworldindata.org/new-feature-embed-archived-charts) | Separar gráfico vivo y cita histórica; un informe publicado no debe cambiar retroactivamente. |
| [Data Commons](https://docs.datacommons.org/api/rest/v2/observation.html), [Base dos Dados](https://basedosdados.org/blog/como-usar-os-diretorios-brasileiros) y [CKAN](https://docs.ckan.org/en/latest/maintaining/datastore.html) | Identificar lugar, indicador, fecha y procedencia; conservar la diferencia entre fuente original y tabla consultable. |
| [OTU](https://otu.opp.gub.uy/) y [policía británica](https://data.police.uk/about/#location-anonymisation) | Contrastar fichas oficiales y respetar la precisión publicada. No convertir puntos anonimizados en domicilios. |

**Caso de control para seguridad:** en la consulta del 29/12/2026 Atlas mostraba 102.841
denuncias de hurto para 2025 y la [tabla 12 preliminar de AECA](https://www.gub.uy/ministerio-interior/sites/ministerio-interior/files/documentos/noticias/Informe%20AECA%20sobre%20indicadores%20de%20criminaldiad%20y%20violencia%20per%C3%ADodo%202025.pdf#page=16)
mostraba 100.337. La diferencia de 2.504 no prueba un error. Antes de reconciliar, recuperar
las versiones de [microdatos](https://catalogodatos.gub.uy/dataset/ministerio-del-interior-delitos_denunciados_en_el_uruguay),
igualar fechas de corte y definiciones y reproducir ambos recuentos. Si no se puede, mostrar
ambas fuentes sin atribuir una causa. No deducir riesgo individual de una tasa territorial.

## Tres mercados a validar antes de invertir

| Hipótesis | Referencia y experimento de bajo costo | Evidencia para abandonar o ajustar |
| --- | --- | --- |
| Agro: informe para asesores | [Auravant](https://www.auravant.com/pricing/). Entregar manualmente dos cortes de una ficha y preguntar qué cambió en su trabajo. | Si solo interesa un dato anual, probar informe puntual en vez de suscripción. |
| Inmobiliario: contexto de una zona | [Informes.com.uy](https://www.informes.com.uy/). Contrastar dos ubicaciones por servicios, sin datos personales ni tasaciones automáticas. | Si la decisión requiere ventas efectivas sin fuente autorizada, no prometer valoración. |
| Compras públicas: cambios relevantes | [Licita Ya](https://www.licitaya.uy/subscription.php). Comparar dos versiones de un llamado y enlazar los cambios a los documentos oficiales. | Si las alertas existentes resuelven la tarea, descartar otra bandeja de avisos. |

**Simulación futura:** [Atlas Acción](https://atlas-uruguay.vercel.app/accion) y
[Ipea](https://www.ipea.gov.br/acessooportunidades/) sugieren medir acceso a servicios.
Para dos ubicaciones en Canelones, calcular población adicional cubierta respecto de la red actual,
no sumar áreas superpuestas. [CARTO](https://docs.carto.com/data-and-analysis/analytics-toolbox-for-bigquery/sql-reference/retail)
ilustra el solapamiento; [Placer.ai](https://www.placer.ai/foot-traffic-analytics) muestra por qué
estimar visitas requiere otra evidencia. No traducir residentes en ventas.

Validar [marcos del INE](https://www.gub.uy/instituto-nacional-estadistica/comunicacion/noticias/marcos-censales-utilizados-censo-2023),
centros de [ANEP](https://sig.anep.edu.uy/SIGANEP) y horarios del [MTOP](https://catalogodatos.gub.uy/dataset/ministerio-de-transporte-y-obras-publicas-horarios-de-omnibus-en-lineas-interdepartamentales).
Con [Conveyal](https://docs.conveyal.com/analysis/configuration) como referencia, repetir a 15 y
30 minutos; separar zonas sin ruta calculable y probar que duplicar un centro no agrega cobertura.
Si cambia el ganador, explicar por qué. Dejar modelos de largo plazo como
[UrbanSim](https://cloud.urbansim.com/docs/general/documentation/urbansim.html) para cuando haya
datos de calibración. No se comprobó la cobertura local de las redes ni la disponibilidad de cupos.

## Alojamiento y decisiones pendientes

**Propuesta:** generar archivos públicos pequeños y servirlos con
[Cloudflare Workers Static Assets](https://developers.cloudflare.com/workers/platform/pricing/).
Revisar [límites por archivo y versión](https://developers.cloudflare.com/workers/platform/limits/),
costos de mapas, dominio y procesamiento. Evaluar [Vercel](https://vercel.com/pricing) si se
justifica renderizado dinámico; no presupuestar Hobby para uso comercial. Comparar latencia
desde Uruguay, costo total y operación con la misma ficha antes de contratar.

Mantener separadas generación y lectura. Validar el nuevo conjunto completo antes de cambiar
la versión visible; conservar la última válida con aviso de antigüedad. Confirmar permisos por
conjunto y proveedor de mapas. No exponer credenciales ni requerir acceso a datos privados.

**Primera decisión pendiente:** validar la ficha con asesores agropecuarios o con periodistas
de datos. La primera opción prueba recurrencia comercial; la segunda, citabilidad y difusión.
Antes de abrir otra vertical, documentar qué decisión cambió, cuánto tiempo se ahorró y quién
volvería a usar el resultado.
