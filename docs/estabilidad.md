# Estabilidad entre versiones

Qué promete este servidor a quien lo integra a un proceso, a un tablero o a una constancia, y qué
cambios rompen esa promesa. Es la parte que un área de informática pide antes de instalar software de
terceros: no que nada cambie, sino saber qué cambia y cuándo.

## Qué se considera el contrato

Lo que el cliente ve, no lo que hay adentro:

- el **nombre** de cada herramienta, prompt y recurso;
- su **descripción** y su **esquema de entrada** (`inputSchema`);
- los **campos de la respuesta** con su tipo y su unidad (`total_pesos`, `dias_de_atraso`, `niveles`);
- los **mensajes de error** en cuanto a qué hacer: un argumento inválido se puede corregir, una fuente
  caída se reintenta más tarde;
- el **código de estado** del transporte HTTP y los encabezados `Allow` y `Retry-After`.

No son contrato: el texto de las descripciones, el orden de las listas, los campos nuevos, los
mensajes exactos de un error que ya decía qué hacer, ni el contenido de los recursos.

## Qué cambia la versión

El paquete sigue versionado semántico, aplicado **por herramienta** y no solo por conjunto:

| Cambio | Versión |
| --- | --- |
| Quitar o renombrar una herramienta, un recurso o un prompt; quitar un parámetro o un campo; cambiar la unidad, el tipo o el significado de un campo; empezar a rechazar un argumento que se aceptaba | **mayor** |
| Agregar una herramienta, un recurso, un prompt o un campo nuevo; agregar un parámetro opcional cuyo valor por defecto deja los resultados anteriores iguales; corregir un cálculo que estaba mal (se anota en el CHANGELOG) | **menor** |
| Cambiar descripciones, mensajes, documentación, o arreglar un error sin tocar valores ni campos | **menor** o **menor con parche**, según lo que pida el CHANGELOG |

Un cambio de la fuente que obliga a cambiar un campo (una columna que desaparece, una unidad que
cambia) es un cambio **mayor** aunque el número de la versión parezca chico.

Mientras el paquete esté en `0.x`, el número que hace de mayor es el segundo: de la 0.20 a la 0.21 va
un cambio mayor, y de la 0.21.0 a la 0.21.1 un parche. Cuando llegue la 1.0 este párrafo se borra y
la tabla se lee tal cual.

## Margen antes de quitar

Un parámetro o un campo no se quita de golpe: primero se deja de recomendar en la descripción y el
CHANGELOG, y sigue funcionando **una versión menor completa**. Se quita en la siguiente. Si un
parámetro cambia de nombre, la versión de margen acepta los dos nombres y el CHANGELOG dice cuál es
el nuevo.

Las correcciones de un cálculo no llevan margen: se publican y se explican. La respuesta vieja era
incorrecta; mantenerla para no romper a nadie sería sostener el error.

## `bajado` cuando la respuesta combina varias copias

`nivel_rio` con su rango por defecto cruza el fin de mes; `cotizacion` con un rango de dos meses;
`calidad_agua` lee tres archivos de OSE. En esos casos una sola respuesta se arma con copias bajadas
en días distintos, y `bajado` —un solo texto— tiene que decir cuál.

La regla, desde la 0.27.0:

- `bajado` es el de la copia que **aportó el dato más nuevo** de la respuesta. No es el sello más
  reciente del disco: un mes viejo que se vuelve a bajar por un fallo tiene la fecha de hoy y no es el
  que da la última cifra.
- Cada copia conserva su propia fecha y su sha256 en `procedencia`. La más vieja de esa lista es el
  límite de frescura de la respuesta, y se lee ahí.
- Si ninguna copia aportó datos (el mes en curso todavía no publicó), `bajado` es el de la copia
  leída más nueva, para no dejar el campo vacío.

Hasta la 0.26.0 se usaba la copia **más vieja**. Era una decisión deliberada y no estaba escrita acá:
con un rango que cruzaba el fin de mes, `nivel_rio` devolvía la lectura del 13/12 con la fecha de la
copia de noviembre, y quien la citaba escribía una fecha que no era la del archivo del que salió el
número. El arreglo cambia el valor de un campo existente sin cambiar su tipo, y por eso va como
versión **menor** con entrada en el CHANGELOG: es la corrección de un valor incorrecto, no un cambio
de forma (ver «Margen antes de quitar»).

Quien usaba `bajado` como cota inferior de antigüedad tiene que leer `procedencia`. La regla de
`copia_vencida` no cambia: si alguna copia se sirvió vencida, la respuesta lo dice con su propio
`aviso`, que nombra la fecha de esa copia.

## La superficie reducida

Sin configurar nada se publica `MCP_URUGUAY_SUPERFICIE=nucleo`: un subconjunto y dos herramientas de acceso
al resto (`buscar_herramientas`, `usar_herramienta`); `MCP_URUGUAY_SUPERFICIE=completa` publica las 73. Para
quien integra:

- **La superficie completa es la que se promete.** Se pide con `MCP_URUGUAY_SUPERFICIE=completa` y es lo que
  describe esta política; el núcleo es la lista acotada que se publica por defecto.
- **La lista del núcleo no es contrato.** Una herramienta puede entrar o salir del núcleo en una versión
  menor; si sale, sigue disponible por `usar_herramienta` con el mismo nombre y los mismos argumentos.
- **`usar_herramienta` y la herramienta directa dicen lo mismo:** misma validación, mismos campos, misma
  procedencia. Si alguna vez no fuera así, es un defecto y no una diferencia de diseño.
- **Los módulos** (`MCP_URUGUAY_MODULOS`) siguen el mismo criterio que los nombres de herramienta: quitar o
  renombrar uno es un cambio mayor.

## Argumentos desconocidos: un error, no un silencio

Desde la 0.20.0 un argumento que la herramienta no declara es un error que lo nombra, y el esquema de
entrada publica `additionalProperties: false`. Antes se ignoraba: una consulta escrita para una
versión más nueva devolvía la respuesta de los valores por defecto, que se lee igual que la respuesta
correcta. Es la razón principal por la que esta política existe.

## La versión se puede ver desde el cliente

- `serverInfo.version` en el saludo del protocolo MCP;
- las instrucciones del servidor, que dicen la versión al conectarse;
- `diagnostico`, en el campo `version`;
- el CHANGELOG del paquete, con una entrada por cambio y por herramienta afectada.

Quien corre una copia vieja tiene que poder notarlo sin abrir el repositorio.

## Dependencias

La lectura de las fuentes vive en `uydatos`, con un rango acotado en `pyproject.toml`
(`uydatos[hojas]>=0.22.24,<0.23`). Una versión nueva de `uydatos` que cambie la forma de una respuesta obliga
a revisar este servidor y a subir su versión con el cambio anotado: el rango acotado evita que una
instalación traiga, sin querer, un lector distinto al que se probó.

## Lo que esta política no cubre

- **Los datos.** No se promete que una fuente publique a tiempo ni que un valor no se corrija aguas
  arriba. Se promete decir cuándo se obtuvo la copia (`bajado`), si la fuente no respondió
  (`copia_vencida`) y hasta cuándo llega el dato cuando el disco lo puede afirmar (`diagnostico`).
- **Las fuentes.** Cambian de formato, de URL y de frecuencia sin avisar. El servidor rechaza lo
  ilegible en vez de arreglarlo, y el recurso `uru://trampas` dice qué desconfiar de cada una.
- **Los cálculos.** Pesos constantes, variación real, paridad y promedios son del servicio, no una
  cifra oficial; su método se declara en la propia respuesta y puede corregirse con un número menor.
