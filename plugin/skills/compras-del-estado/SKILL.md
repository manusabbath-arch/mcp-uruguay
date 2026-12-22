---
name: compras-del-estado
description: "Lo que el Estado adjudicó de un producto en un año. Cuánto adjudicó el Estado de un producto en un año, sin dejar que un solo ítem engañe."
---

# Lo que el Estado adjudicó de un producto en un año

> Archivo generado por `scripts/generar_skills.py` desde `src/mcp_uruguay/guias.py`. No editar a mano: se regenera y `--check` falla si difiere.

¿Cuánto adjudicó el Estado de «<producto>» en <anio>?

1. `compras_estado` con anio `<anio>` y buscar `<producto>`. Cuenta solo adjudicaciones activas; el importe es cantidad por precio unitario; llamados y anulaciones no son compras.
2. Antes de citar un total, mirá `aviso` y `mayores_items`: un solo ítem puede ser la mitad del total y a veces es un registro imposible (el monto en la cantidad y precio 1). Si domina, decilo y citá `total_depurado` junto con `total_pesos`, no en lugar del primero: el depurado saca los avisos `registro_imposible`, no una obra grande que solo pasa el 20 %; `veces_la_mediana` dice si el precio del ítem se aparta del mismo catálogo y unidad. `posibles_duplicados` lista compras publicadas dos veces con otro ocid, que `total_depurado` cuenta una sola vez.
3. Las monedas se suman aparte; lo que no se pudo convertir a pesos viene en `sin_convertir` y los ítems sin moneda en `sin_moneda`: no los descartes en silencio.
4. La búsqueda es por texto de la descripción: probá singular y plural y la palabra sin tilde, y revisá que lo que coincidió sea el producto y no otra cosa con el mismo nombre.
5. Para revisar quién se lleva el gasto, `senales.concentracion` da el importe de los 1, 5 y 10 mayores proveedores, y `senales.modalidad` cuántos procesos no traen modalidad. Citá siempre la base: `importe_pesos`, `proveedores`, `cobertura` y `procesos`. Un 80 % con cobertura del 60 % no es lo mismo que con cobertura del 100 %. No hay nombres de proveedores: `dominantes[].ocids` es el expediente donde está el nombre, y es lo que se cita. Sin filtro de organismo, `senales.por_organismo` trae las mismas dos señales para cada uno de los mayores compradores: ese es el ranking para elegir por dónde empezar, y va por importe, no por concentración.
6. La falta de modalidad es «no se sabe», no «compra directa». `avisos` trae el mismo aviso que la prosa con un código estable; usá el código y el `ocid` de `evidencia`, no una conclusión propia.

## Trampas de las herramientas que nombra

- `compras_estado`: el importe es cantidad por precio unitario; un solo ítem puede dominar el total; hasta nueve de cada diez adjudicaciones pueden no traer modalidad (sin_modalidad), nunca como compra directa; revisar los atípicos antes de citar un total; `senales` no aplica el filtro `modalidad` y sus porcentajes de proveedores son sobre el importe con proveedor, con la cobertura aparte; la falta de modalidad por proceso no es la cifra por adjudicación; el ranking de `por_organismo` va por importe, no por concentración
