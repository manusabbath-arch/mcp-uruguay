---
name: de-una-direccion-a-sus-datos
description: "De una dirección a su localidad y estaciones. De una dirección a su departamento, su localidad y las estaciones cercanas."
---

# De una dirección a su localidad y estaciones

> Archivo generado por `scripts/generar_skills.py` desde `src/mcp_uruguay/guias.py`. No editar a mano: se regenera y `--check` falla si difiere.

Ubicá la dirección «<direccion>» y decime en qué localidad y departamento cae y qué estaciones tiene cerca.

1. `geocodificar_direccion` con direccion `<direccion>`, localidad `<localidad>`, departamento `<departamento>`. Pasar localidad y departamento mejora mucho el resultado. Mirá `calidad`: solo `puerta_exacta`, `puerta_aproximada`, `esquina` y `calle_sin_numero` traen coordenada. Si viene `calle_distinta`, `localidad_descartada`, `esquina_ambigua` o `no_encontrado`, pará acá y decilo.
2. `ubicar_punto` con la `lat` y la `lon` del paso 1, en ese orden. Rechaza un punto a más de 400 km de Uruguay y, si latitud y longitud vienen cruzadas, lo sugiere en el error: la latitud de Uruguay está cerca de -30 a -35 y la longitud cerca de -53 a -58.
3. `estaciones_cercanas` con las mismas coordenadas. Son estaciones de la cuenca del río Uruguay: para un punto del sur o del este del país la más cercana puede estar a cientos de kilómetros. Mirá `distancia_km` antes de usarla.

No conviertas la distancia a una estación en una afirmación sobre el clima o el río del lugar si la estación está lejos: decí a cuántos kilómetros queda.

Entregá: (a) el resultado en una tabla o una frase, con su unidad; (b) `fuente` y `bajado` junto a cada número; (c) lo que no se pudo obtener y por qué, con el motivo que dio la herramienta. Un null es «sin dato», nunca cero. Si una herramienta rechaza, contá el motivo: no lo reemplaces con una estimación.

## Trampas de las herramientas que nombra

- `geocodificar_direccion`: ante lo que no encuentra devuelve el centro de la localidad, una puerta vecina u otra calle, sin error: mirar la calidad y `direccion_devuelta`, e indicar la localidad
- `ubicar_punto`: sin srsName=EPSG:4326 la capa llega en metros y ningún punto cae adentro; poblacion_2023 es la de la capa: la cifra que se cita es poblacion_oficial_2023
- `estaciones_cercanas`: buscar por el nombre del campo del servicio da lista vacía sin error
