---
name: ficha-de-un-departamento
description: "Ficha de un departamento con datos oficiales. Población, indicadores sociales, resultado electoral y agua de un departamento."
---

# Ficha de un departamento con datos oficiales

> Archivo generado por `scripts/generar_skills.py` desde `src/mcp_uruguay/guias.py`. No editar a mano: se regenera y `--check` falla si difiere.

Armá una ficha del departamento de <departamento> con datos oficiales.

1. `localidad` con departamento `<departamento>` y sin nombre: lista sus localidades por población y da la población oficial del departamento. La cifra que se cita es `poblacion_oficial_2023`; `poblacion_2023` es la de la capa cartográfica y difiere. Las localidades no suman el departamento. El campo `capital` marca las capitales departamentales: usalo para nombrarla.
2. `buscar_indicador_social` con el tema y la palabra `departamento` (por ejemplo `pobreza departamento`), y después `indicador_social` con ese nombre y filtro `<departamento>`. Leé `avisos`: hay filas Total mezcladas y los datos llegan hasta 2023 o 2024, no hasta hoy.
3. `resultados_electorales` con la elección y departamento `<departamento>`. Los porcentajes son sobre votos emitidos. Los emitidos no cierran exactamente con la suma de opciones, anulados y en blanco: la diferencia viene del archivo de la Corte.
4. `calidad_agua` con la capital u otra localidad, y `desde`/`hasta` acotados a uno o dos años. Un `<5` es un límite de detección, no una medición. La herramienta informa lo que OSE publicó: no dice si el agua cumple la norma. La primera consulta baja unos 122 MB y tarda: avisá antes de llamarla.

Cada bloque tiene su propio año de referencia (Censo 2023, encuesta 2023-2024, elección 2024 o 2025): ponelo al lado de cada cifra y no las presentes como si fueran del mismo momento.

Entregá: (a) el resultado en una tabla o una frase, con su unidad; (b) `fuente` y `bajado` junto a cada número; (c) lo que no se pudo obtener y por qué, con el motivo que dio la herramienta. Un null es «sin dato», nunca cero. Si una herramienta rechaza, contá el motivo: no lo reemplaces con una estimación.

## Trampas de las herramientas que nombra

- `localidad`: el año sale del nombre del campo; el centro aproximado es el del rectángulo, no un centroide; pob_tot_23 no es la cifra oficial, y las localidades no suman el departamento ni el país
- `buscar_indicador_social`: los nombres salen del título sin tildes; la copia del catálogo abierto es vieja
- `indicador_social`: trae filas Total mezcladas, puede venir parcial y los mapas pueden traer un solo año
- `resultados_electorales`: los porcentajes van sobre emitidos con observados incluidos, así que los porcentajes de partido no suman 100 %; los observados no se reparten por partido ni localidad
- `calidad_agua`: un `<5` es un límite de detección, no una medición, y no se promedia; el separador decimal cambia por localidad; una muestra puede tener varios laboratorios
