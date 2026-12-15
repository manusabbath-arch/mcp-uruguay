# Proveedores: qué se expone hoy y qué falta decidir

Documento para la decisión pendiente sobre **personas físicas que le venden al Estado**. No la tomo yo: la
fija quien responde por el proyecto. Lo que sigue separa lo que ya está construido y es seguro por
construcción de lo que sigue bloqueado, para que la decisión se tome sobre algo concreto.

## Lo que el repo ya decidió

De `evals/fuentes/uy-datos-abiertos-compras.md`, «Datos personales»:

> El registro de proveedores (RUPE) incluye **personas físicas con nombre, RUT y domicilio fiscal**, que en
> una empresa unipersonal es muchas veces la casa. […] **Qué se puede exponer de una persona física
> proveedora del Estado** —su nombre junto a lo que le vendió al Estado— es otra pregunta **a confirmar con
> un asesor**. Lo prudente para empezar: agregados por organismo, rubro y año, y proveedores solo cuando son
> personas jurídicas.

Y de `CHANGELOG.md` 0.6.0: «No devuelve nombres de proveedores, que pueden ser personas físicas».

## Lo que hay hoy

| herramienta | qué devuelve | nombres | identificaciones |
|---|---|---|---|
| `compras_estado` | importes por organismo, mayores ítems, precios unitarios, `senales` | no | no |
| `compras_proveedor` | lo adjudicado **a un documento que aporta quien pregunta** | no | la que el usuario escribió |
| `debida_diligencia` | si un documento figura como PEP, proveedor del Estado o sancionado | no | la que el usuario escribió |

Ninguna de las tres permite recorrer el gasto y salir con nombres. La dirección es siempre
**documento → agregados**, nunca **gasto → personas**.

## Por qué `compras_proveedor` no necesita la decisión

La respuesta lleva importes, procesos y `ocid`; no lleva el nombre, y no se puede descubrir desde el gasto:
para usarla hay que tener ya el documento. Es la misma exposición que `debida_diligencia`, que desde la 0.29
responde «este RUT figura en el registro de proveedores del Estado», y que el propio proyecto aceptó con una
advertencia («son datos personales: consultá solo a las partes de la operación»).

Lo que **sí** cambia con esta herramienta es el costo: antes, saber cuánto se le adjudicó a un RUT obligaba a
bajar 27 MB y cruzar el ZIP a mano. Es una diferencia de esfuerzo, no de capacidad.

Además, el documento no separa personas de empresas: una unipersonal tiene RUT de doce dígitos igual que una
S.A., y el archivo no dice cuál es cuál. Por eso la herramienta no intenta distinguir y avisa en `nota` que
si el documento es de una persona física, lo que le vendió al Estado es un dato personal.

## Las tres opciones, con lo que cuesta cada una

1. **Dejarlo como está** (recomendado para empezar). Documento → agregados, sin nombres, con advertencia. No
   habilita publicar «Fulano se llevó el 40 % de la intendencia», pero sí permite verificarlo quien ya tiene
   el nombre y el RUT.
2. **Agregar los nombres de proveedores jurídicos.** Requiere una fuente que diga qué RUT es persona jurídica
   (el RUPE la tiene, con razón social y naturaleza jurídica) y un criterio de actualización. Habilita el
   ranking con nombre y apellido de empresas; deja afuera a las unipersonales, que es donde está el riesgo.
3. **Exponer también personas físicas.** Es la decisión que el repo dejó abierta. Consecuencia concreta: un
   nombre y un RUT de una persona, junto con lo que le vendió al Estado, en una respuesta que se puede citar.
   Si se elige, conviene que sea con las mismas reglas que `debida_diligencia` (consultar solo a las partes,
   decir `copia_del`, no presentarlo como certificado) y con la advertencia en la respuesta.

Mi recomendación es la 1 ahora y la 3 solo con una razón escrita: la 2 suena más prudente de lo que es,
porque el umbral entre «empresa» y «persona» no es la forma jurídica sino el tamaño, y una unipersonal grande
es exactamente el caso que interesa.

## Lo que queda bloqueado hasta entonces

- El **cruce automático** `senales.por_organismo` → `debida_diligencia`: sin nombres ni documentos en la
  salida, el servidor no puede pasar de «los cinco mayores proveedores concentran el 96 %» a «y dos de ellos
  son PEP». Hoy eso lo hace la persona, con el `ocid` a la vista.
- El **ranking de proveedores con nombre** para prensa y control interno.

Ninguno de los dos es un requisito para lo que ya está publicado: la ficha citable de precios y
concentración funciona sin ellos.
