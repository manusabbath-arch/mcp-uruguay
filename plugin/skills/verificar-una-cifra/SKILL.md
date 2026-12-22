---
name: verificar-una-cifra
description: "Contrastar una cifra con la fuente oficial. Contrastar un número que alguien cita con el dato oficial."
---

# Contrastar una cifra con la fuente oficial

> Archivo generado por `scripts/generar_skills.py` desde `src/mcp_uruguay/guias.py`. No editar a mano: se regenera y `--check` falla si difiere.

Alguien afirma: «<afirmacion>». Verificalo contra la fuente oficial.

1. Separá la afirmación en sus partes: qué magnitud, de qué lugar, de qué fecha o período y en qué unidad. Si falta alguna, decilo antes de buscar.
2. Elegí la herramienta leyendo el recurso `uru://elegir`. Si ninguna herramienta de dominio cubre el dato, usá `buscar_datasets_catalogo` para ubicar la fuente y decí que el servidor no lo calcula.
3. Traé el dato con el rango más corto que alcance. Mirá `copia_vencida`, `dias_de_atraso`, `cobertura` y `avisos` según la herramienta: una cifra con la fuente atrasada no desmiente una afirmación sobre hoy.
4. Compará en la misma unidad y la misma definición. Diferencias frecuentes que no son errores: pesos corrientes contra constantes, precio al público contra ex planta, población oficial contra la de la capa, porcentaje sobre emitidos contra sobre válidos, promedio mensual contra valor de un día.

Respondé con una de cuatro salidas: coincide, no coincide (con las dos cifras), no comparable (y por qué), o no se pudo verificar. No redondees para que coincida.

Entregá: (a) el resultado en una tabla o una frase, con su unidad; (b) `fuente` y `bajado` junto a cada número; (c) lo que no se pudo obtener y por qué, con el motivo que dio la herramienta. Un null es «sin dato», nunca cero. Si una herramienta rechaza, contá el motivo: no lo reemplaces con una estimación.

## Trampas de las herramientas que nombra

- `buscar_datasets_catalogo`: cero coincidencias para una consulta no demuestra que no existan datos
