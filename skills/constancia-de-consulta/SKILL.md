---
name: constancia-de-consulta
description: "Constancia de una consulta para un expediente. La constancia de una consulta ya hecha, para adjuntar a un expediente o a un informe."
---

# Constancia de una consulta para un expediente

> Archivo generado por `scripts/generar_skills.py` desde `src/mcp_uruguay/guias.py`. No editar a mano: se regenera y `--check` falla si difiere.

Armá la constancia de una consulta ya hecha, para adjuntarla a un expediente o a un informe.

1. De la llamada, textuales: la herramienta y los argumentos. Si no los tenés a mano, repetí la consulta igual antes de escribir la constancia; dos cifras parecidas no sirven.
2. De la respuesta, sin redondear: el valor con su unidad y el período del dato; `fuente`; `bajado` (cuándo se obtuvo la copia, que no es la fecha del dato); y `procedencia` (archivo, `sha256` y bytes) cuando venga.
3. Copiá tal cual cada advertencia de esa respuesta: `copia_vencida`, `dias_de_atraso`, `pocos_dias`, `completo: false`, `cobertura.huecos`, `avisos`, y lo que quedó afuera en `sin_moneda`, `sin_convertir` o `excluidas_por_estado`. Una constancia sin sus advertencias no defiende la cifra: la deja expuesta.
4. Decí si el número es una lectura de la fuente o un cálculo del servidor. Si es un cálculo (pesos constantes, variación real, paridad de importación, promedios de una serie), nombrá el método que da la propia respuesta: no es una cifra oficial.
5. El nombre y la versión del servidor están en sus instrucciones y en `diagnostico` (`version`): copialos de ahí, con la fecha de la constancia.

Cerrá siempre con estas dos líneas: los datos son del organismo que figura en `fuente` y este servidor no es oficial, así que ante una diferencia vale la cifra del organismo; y la constancia no reemplaza un aviso oficial de emergencia ni un precio de referencia de compras.

No inventes ningún campo: si falta `bajado`, la `procedencia` o una advertencia, decí que falta y por qué en vez de completarlo.

## Trampas de las herramientas que nombra

- `diagnostico`: es la caché de esta máquina: una fuente que no aparece nunca se pidió
