# Escribanías y estudios: datos públicos, no verificación registral

Qué se puede afirmar con estas herramientas en una escritura o un expediente, y qué sigue requiriendo los controles del escribano y las fuentes registrales.

- Citar `fuente`, el período efectivamente usado y `bajado` o `procedencia[].descargado`.
  Una fecha de descarga no es la fecha de la cotización ni demuestra vigencia jurídica.
  Un cálculo local puede tener `descargado: null`, con el motivo en `faltantes`.
  Si aparecen `copia_vencida` o un error, se deben informar, no ocultar ni reemplazar por cero.
- `validar_documento` (solo instalación local) comprueba el dígito verificador; no identifica a una persona, no consulta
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

[← Volver al README](../README.md)
