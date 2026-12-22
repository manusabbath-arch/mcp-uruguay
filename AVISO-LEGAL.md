# Aviso legal

`mcp-uruguay` es un proyecto independiente y de código abierto (licencia MIT). Este aviso dice qué es y
qué no es, para quien lo usa en su trabajo.

## No es un servicio oficial

- No pertenece a Agesic ni a ningún organismo público, y ningún organismo lo respalda ni lo revisa.
- Los datos son de los organismos que los publican. El servidor los lee de la fuente primaria y los
  devuelve con su procedencia; no los produce ni los certifica.
- Si una cifra no coincide con la que publica el organismo, vale la del organismo. La diferencia es un
  error del servidor y se puede
  [reportar](https://github.com/manusabbath-arch/mcp-uruguay/issues/new).

## No es asesoramiento

Las respuestas no son asesoramiento notarial, contable, fiscal, jurídico ni financiero. El servidor
calcula con los datos publicados y dice de dónde salen, pero no decide qué índice, cotización o criterio
corresponde a un caso concreto: eso lo decide la persona profesional.

Antes de usar un valor en una escritura, una declaración, una liquidación o cualquier documento con
efectos fiscales o notariales, verificalo en la fuente. Cada respuesta trae `fuente`, `bajado` y un
bloque de `procedencia` con la URL para repetir la consulta (ver [procedencia](docs/procedencia.md)).

## Sin garantía

El software se entrega «tal cual», sin garantía de ningún tipo, según la [licencia MIT](LICENSE).
En particular:

- Una fuente puede cambiar de formato, atrasarse o dejar de responder. Ante datos que no cumplen lo
  esperado, el servidor rechaza con un motivo en vez de devolver un número; aun así, puede haber errores
  que no detecta.
- La instancia remota es gratuita y se mantiene a título personal: puede no estar disponible, cambiar o
  dejar de funcionar sin aviso.

## Datos y licencias de las fuentes

Cada fuente tiene su propia licencia o términos de uso, que siguen valiendo para los datos que devuelve
el servidor. La lista, con el organismo, la URL y la frecuencia de actualización de cada una, está en
[FUENTES.md](FUENTES.md). Las fuentes que no declaran licencia figuran así.

## Privacidad

Qué registra la instancia remota y qué no, en
[privacidad del servidor remoto](docs/privacidad-servidor-remoto.md).
