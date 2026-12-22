# 8. El dólar «de hoy» no existe los fines de semana

**Pregunta:** ¿A cuánto está el dólar hoy, sábado 19 de diciembre de 2026?

**Respuesta correcta:** **no hay cotización ese día** — el BCU no publica sábados. Pedida sin más,
la herramienta devuelve `valor_en_pesos: null` y avisa «Sin publicación ese día: es sábado». Con
`hacia_atras=true` usa el último día hábil: **$ 41,524**, la cotización del viernes 2026-12-18, y lo
dice en `fecha_cotizacion`.

**El error ingenuo:** devolver la cotización del viernes como si fuera «de hoy» sin decir qué día se
usó — un número de dos días de diferencia puede ser material en una operación. También falla el que
asume que «el dólar» es un solo número: el BCU publica billete, cable (interbancario) y promedio
fondo, y para uso fiscal la DGI pide el interbancario del día anterior a la operación. La propia
herramienta cierra con «confirmar con el contador» en vez de opinar.

**Qué lo atrapa:** `fecha_cotizacion` queda en `null` (no se inventa un valor) y `valor_en_pesos`
también; con `hacia_atras=true` la respuesta declara explícitamente qué día se usó y por qué.

**Cómo reproducir:**
- `cotizacion(moneda="USD", fecha="2026-12-19")` → `valor null`, «es sábado».
- `cotizacion(moneda="USD", fecha="2026-12-19", hacia_atras=true)` → `fecha_cotizacion 2026-12-18`,
  `valor 41,524`.

**Procedencia:** BCU, web service SOAP `cotizaciones.bcu.gub.uy` (no hay URL GET), `bcu/2225_2026-12.xml`
(sha256 `edd1fdb7…`, 5.854 bytes), descargado el 2026-12-19.
