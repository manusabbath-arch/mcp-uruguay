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

## La superficie reducida

`MCP_URUGUAY_SUPERFICIE=nucleo` publica un subconjunto y dos herramientas de acceso al resto
(`buscar_herramientas`, `usar_herramienta`). Para quien integra:

- **La superficie completa es la que se promete.** Es el valor por defecto y lo que describe esta política.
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
(`uydatos>=0.21.1,<0.22`). Una versión nueva de `uydatos` que cambie la forma de una respuesta obliga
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
