---
name: participar-sobre-un-tema
description: "Del tema a la comisión y a cómo pedir audiencia. Del tema a la comisión que lo estudia y a cómo pedir que la escuchen."
---

# Del tema a la comisión y a cómo pedir audiencia

> Archivo generado por `scripts/generar_skills.py` desde `src/mcp_uruguay/guias.py`. No editar a mano: se regenera y `--check` falla si difiere.

Quiero participar en el Parlamento sobre «<tema>» en <camara>.

1. `proyectos_parlamento` con buscar `<tema>` y la legislatura actual: qué hay presentado. Probá sinónimos.
2. `agenda_comisiones` para ver qué comisiones se reúnen y elegir las que puedan tratarlo.
3. `comision_parlamentaria` con la comisión, su cámara y texto `<tema>`: si lo tiene a estudio, cuándo se reúne y con qué orden del día, y qué trató. Si no lo tiene, probá otra comisión; no lo des por tratado.
4. Respondé: proyecto y carpeta, comisión, próxima citación, correo para pedir audiencia y quién figura recibido en las actas. Que alguien no figure no prueba que no lo hayan recibido.

No redactes la opinión por mí ni digas que un proyecto se va a aprobar. Citá `fuente` y `bajado`.

Entregá: (a) el resultado en una tabla o una frase, con su unidad; (b) `fuente` y `bajado` junto a cada número; (c) lo que no se pudo obtener y por qué, con el motivo que dio la herramienta. Un null es «sin dato», nunca cero. Si una herramienta rechaza, contá el motivo: no lo reemplaces con una estimación.

## Trampas de las herramientas que nombra

- `proyectos_parlamento`: un proyecto puede aparecer en dos legislaturas: las filas no son proyectos
- `agenda_comisiones`: una citación anulada sigue en la lista; sin citación no quiere decir que no trabaje
- `comision_parlamentaria`: a quién recibió está en texto libre de las actas, no en un campo; `actas` sale de las 10 más recientes de la legislatura en curso
