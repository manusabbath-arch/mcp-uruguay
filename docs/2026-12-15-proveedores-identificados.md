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

## Lo que hay que contestar

Para que esto se resuelva en una conversación y no en un debate abierto, las preguntas concretas son cinco:

1. **¿Un nombre de persona jurídica junto a sus importes adjudicados tiene régimen distinto del de una persona
   física?** Si sí, la opción 1 se aprueba sola y el resto sigue pendiente.
2. **El nombre, el RUT y los montos ya están publicados** en `comprasestatales.gub.uy` y en el RUPE, un
   expediente por vez. ¿Cambia algo que un servidor los *encuentre* en agregado, sin publicar nada nuevo?
   Es la pregunta central: la decisión es sobre facilitar la re-publicación, no sobre revelar.
3. **¿La finalidad importa?** Una herramienta que devuelve agregados para control interno o periodismo,
   ¿queda amparada por interés público, o hay que declarar una finalidad y limitarla?
4. **¿Hay que prever el derecho de oposición del titular** (Ley 18.331) y, si lo ejerciera, qué se apaga: el
   nombre, el índice inverso, o los dos?
5. **¿En qué se distingue de `debida_diligencia`**, que ya responde «este RUT figura como proveedor del
   Estado»? Si esa respuesta se aceptó, ¿qué hace distinta a esta?

No es mi opinión legal: es la lista de lo que un asesor necesita oír para decidir, con el artefacto al lado.

## Qué es público hoy, sin esta herramienta

- `comprasestatales.gub.uy` muestra, por `ocid`, el detalle de la adjudicación: proveedor, documento, ítems,
  precios. Requiere saber el `ocid` o navegar.
- El RUPE publica el registro de proveedores del Estado, con razón social, RUT y domicilio fiscal.
- Las adjudicaciones OCDS que lee este servidor traen `suppliers[].name` y `suppliers[].id`.

Lo que no existe es un camino **de un monto a una persona en un paso**. Eso es lo que la decisión habilita o
no.

## Ejemplo de lo que devolvería cada opción

Con datos reales de 2025 (los importes son los medidos; el nombre es el que hoy no se devuelve):

```
Opción 1 y 2 — nombres en el ranking de compras_estado
  Administración Nacional de Usinas y Trasmisiones Eléctricas
    5 mayores proveedores: 96,8 % del importe, 380 proveedores en 1.011 procesos
    1. [NOMBRE], el 80,9 % del importe del organismo, ocds-yfs5dr-…

Opción 3 — el índice inverso completo
  compras_proveedor(anio=2025, ocid="…")   — hoy devuelve todo esto, sin la última línea
    importe: 304.746.611,78 | procesos: 1.629 | organismos: 10
    proveedor: [NOMBRE], RUT […]
```

La opción 1 es una tabla que se lee sin tener ningún dato previo; la 3 agrega una línea a una respuesta que
hoy ya existe. La diferencia de riesgo está en eso: la 1 se puede leer sin saber de quién se trata.

## Lo que ya se puede hacer sin decidir: el pivote

`compras_proveedor` acepta **un `ocid` en lugar de un documento**. Con el `ocid` de uno de los proveedores
dominantes —que `compras_estado` ya devuelve— dice en qué otros organismos aparece ese mismo proveedor,
cuánto y con qué expedientes, **sin nombre ni documento**:

```
compras_proveedor(anio=2025, ocid="ocds-yfs5dr-i455643")
  importe: 304.746.611,78 | procesos: 1.629 | organismos: 10
```

No identifica a nadie: es el mismo dato que ya se da en `dominantes`, cruzado entre organismos. Y responde
la pregunta que hoy no tiene respuesta: «el proveedor que concentra en esta intendencia, ¿es el mismo que
aparece en ASSE y en la Armada?». Un test exige que las dos entradas —documento y `ocid`— devuelvan los
mismos números para el mismo proveedor.

## La propuesta, en una línea

Aprobar la **1** con una condición escrita (nombres solo cuando una fuente declare la naturaleza jurídica, no
por heurística del nombre), dejar **2** y **3** abiertas con fecha de revisión, y **usar el pivote mientras
tanto**, que no necesita permiso de nadie.

## Lo que queda bloqueado hasta entonces

- El **cruce automático** `senales.por_organismo` → `debida_diligencia`: sin nombres ni documentos en la
  salida, el servidor no puede pasar de «los cinco mayores proveedores concentran el 96 %» a «y dos de ellos
  son PEP». Hoy eso lo hace la persona, con el `ocid` a la vista.
- El **ranking de proveedores con nombre** para prensa y control interno.

Ninguno de los dos es un requisito para lo que ya está publicado: la ficha citable de precios y
concentración funciona sin ellos.
