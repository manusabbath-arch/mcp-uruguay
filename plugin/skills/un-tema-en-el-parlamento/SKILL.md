---
name: un-tema-en-el-parlamento
description: "Proyectos, leyes y pedidos sobre un tema. Proyectos, leyes y pedidos de informes sobre un mismo tema."
---

# Proyectos, leyes y pedidos sobre un tema

> Archivo generado por `scripts/generar_skills.py` desde `src/mcp_uruguay/guias.py`. No editar a mano: se regenera y `--check` falla si difiere.

¿Qué pasó en el Parlamento con «<tema>» desde <desde>?

1. `proyectos_parlamento` con buscar `<tema>`. Busca en el título, sin tildes. Un proyecto puede aparecer en dos legislaturas y cuenta una vez. Sin legislatura baja nueve archivos y tarda: avisá.
2. `leyes` con buscar `<tema>` y desde `<desde>`. Devuelve el enlace al texto en IMPO. La fuente es intermitente: si rechaza o avisa `copia_vencida`, decí de qué fecha es la copia y no presentes la lista como completa.
3. `pedidos_de_informes` con tema `<tema>`. Solo cubre la legislatura actual y solo Diputados. Las respuestas llegan tarde: para comparar tasas de respuesta usá `presentados_hasta` y leé `nota`.

La búsqueda es por palabras del título: probá sinónimos, singular y plural. Cero resultados no prueba que no exista: decí qué palabras buscaste. No infieras que un proyecto se aprobó porque existe una ley con título parecido: relacionalos solo si el número o el texto coinciden.

Entregá: (a) el resultado en una tabla o una frase, con su unidad; (b) `fuente` y `bajado` junto a cada número; (c) lo que no se pudo obtener y por qué, con el motivo que dio la herramienta. Un null es «sin dato», nunca cero. Si una herramienta rechaza, contá el motivo: no lo reemplaces con una estimación.

## Trampas de las herramientas que nombra

- `proyectos_parlamento`: un proyecto puede aparecer en dos legislaturas: las filas no son proyectos
- `leyes`: las filas no son leyes: hay duplicadas y una ley 0
- `pedidos_de_informes`: las respuestas llegan tarde: se compara la misma cohorte, no el total
