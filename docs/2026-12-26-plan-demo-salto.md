# Demostración agrícola de Salto: plan de implementación

> **Para quien ejecute:** seguir las tareas en orden, test primero. Los pasos usan casillas
> (`- [ ]`) para llevar el avance.

**Objetivo:** un caso resuelto y reproducible que cruza arrendamiento de tierra, lluvia y agua en el
suelo en Salto para 2023 a 2025, más la receta para que un agente lo repita.

**Arquitectura:** un script (`scripts/demo_salto.py`) con tres piezas separadas: la lista de
llamadas, una función pura que arma el caso a partir de las respuestas y una función pura que lo
redacta en español o en inglés. Solo `main` toca el servidor. La receta es un prompt más en
`src/mcp_uruguay/guias.py`.

**Tecnología:** Python, cliente MCP en proceso (`mcp.Client(servidor)`), pytest con anyio.

**Diseño:** `docs/2026-12-25-diseno-demo-salto.md`.

## Restricciones globales

- No cambia herramientas, definiciones ni el piloto remoto.
- Un período sin dato se muestra como sin dato, nunca como cero.
- Cada cifra lleva su alcance: departamento, estación o celda modelada.
- La lluvia y el precio no se correlacionan. Los precios son dólares corrientes, sin deflactar.
- Las dos estaciones de lluvia se muestran por separado, sin promediarlas.
- Tests sin red. Sin push, sin versión.
- Documentos en español neutro; código y commits según la convención del repo.

## Lo que mostró la prueba del 2026-12-26

- `observaciones_inumet` acepta hasta 400 días por consulta: va una llamada por año.
- La estación Salto G3 tiene días sin dato en los tres años (17, 8 y 22). Su total anual es, por la
  regla del caso, sin dato; se muestra la suma de los días con dato como piso, con el conteo de días.
- `balance_hidrico` pide un año por llamada: van tres llamadas de `pad`. `ibh` queda en la receta
  como paso opcional y fuera del caso resuelto.

## Foco de revisión

1. Año pedido que la respuesta de tierra o de clima no trae: fila con "sin dato", no cero ni error.
2. Día de INUMET en `null`: el total del año es `None`; el piso y los días con dato se informan.
3. INUMET devuelve menos días que el calendario: `dias_del_periodo` sale del calendario, no de la
   respuesta.
4. Mes de `pad` ausente: `None` en esa posición y el mínimo se calcula sobre los presentes.
5. Respuesta con forma de error (sin la clave de datos): `ValueError` que nombra la herramienta.

---

### Tarea 1: armar el caso a partir de las respuestas

**Archivos:**
- Crear: `scripts/demo_salto.py`
- Crear: `tests/fixtures/demo_salto_respuestas.json` (respuestas reales del 2026-12-26, sin
  `contrato_datos`)
- Test: `tests/test_demo_salto.py`

**Interfaces que produce:**
- `ANIOS = (2023, 2024, 2025)`, `DEPARTAMENTO = "Salto"`, `PUNTO = (-31.38, -57.96)`.
- `llamadas(anios=ANIOS) -> list[tuple[str, str, dict]]`: `(clave, herramienta, argumentos)`. Claves:
  `tierra`, `clima`, `pad_<anio>`, `inumet_<anio>`.
- `armar(respuestas: dict[str, dict], anios=ANIOS) -> dict` con:
  - `tierra`: `[{anio, precio_usd_ha, contratos, hectareas}]`
  - `lluvia_inia`: `[{anio, lluvia_mm, dias_con_dato, dias_del_periodo}]`
  - `lluvia_inumet`: `[{anio, total_mm, piso_mm, dias_con_dato, dias_del_periodo}]`
  - `pad`: `[{anio, meses: [12 valores o None], minimo: {mes, valor} | None}]`
  - `estaciones`: `{inia, inumet}`; `celda`: `{id, lat, lon, distancia_km}`
  - `fuentes`: `[{clave, fuente, bajado, cita}]`

- [ ] **Paso 1: guardar el fixture** desde las respuestas reales ya recogidas.
- [ ] **Paso 2: tests en rojo**, con los valores del fixture:
  - `test_las_llamadas_cubren_las_cuatro_fuentes_y_un_anio_por_consulta`: 8 llamadas; cada rango de
    `inumet_<anio>` va del 1 de enero al 31 de diciembre de ese año.
  - `test_la_tierra_sale_por_anio_con_sus_contratos`: 2023 → 91.13 y 136; 2024 → 85.1 y 180;
    2025 → 85.45 y 161.
  - `test_la_lluvia_de_inia_trae_sus_dias`: 1430.9, 1355.7, 1444.3; 365, 366, 365 días.
  - `test_inumet_con_dias_sin_dato_no_da_total_pero_si_piso`: `total_mm is None` en los tres;
    pisos 1197.0, 1191.6, 1080.2; días con dato 348, 358, 343.
  - `test_inumet_con_todos_los_dias_da_total` (fixture alterado en el test).
  - `test_el_pad_trae_doce_meses_y_su_minimo`: 2025 → mínimo `2025-01`, 19.4.
  - Los cinco casos del foco de revisión, cada uno alterando una copia del fixture.
- [ ] **Paso 3: ver el rojo.** `uv run --extra test pytest tests/test_demo_salto.py -q`
- [ ] **Paso 4: implementar `llamadas` y `armar`.**
- [ ] **Paso 5: ver el verde** y commitear.

### Tarea 2: redactar el caso y generar los documentos

**Archivos:**
- Modificar: `scripts/demo_salto.py`
- Crear: `docs/demo-salto.md`, `docs/demo-salto.en.md` (los escribe el script)
- Test: `tests/test_demo_salto.py`

**Interfaces:**
- Consume: `armar`.
- Produce: `redactar(caso: dict, idioma: str) -> str` (`"es"` o `"en"`; otro valor, `ValueError`);
  `main()` que recoge con `mcp.Client(servidor)` y escribe los dos archivos.

- [ ] **Paso 1: tests en rojo:**
  - `test_el_caso_en_espanol_muestra_sin_dato_y_no_cero`: la fila de INUMET dice `sin dato` en el
    total y trae el piso con sus días.
  - `test_el_caso_dice_el_alcance_de_cada_cifra`: aparecen departamento, las dos estaciones por
    nombre y la celda con su distancia.
  - `test_el_caso_no_afirma_relacion_entre_lluvia_y_precio`: contiene la advertencia y no contiene
    `correlaci`.
  - `test_el_caso_cita_fuente_y_descarga_de_cada_llamada`: cada `cita` del caso está en el texto.
  - `test_los_numeros_siguen_el_idioma`: `91,13` en español y `91.13` en inglés.
  - `test_los_documentos_versionados_tienen_la_forma_que_escribe_el_script`: los dos archivos de
    `docs/` existen y sus encabezados coinciden con los de `redactar` sobre el fixture (las cifras y
    fechas pueden diferir: son de otra descarga).
- [ ] **Paso 2: ver el rojo.**
- [ ] **Paso 3: implementar `redactar` y `main`.**
- [ ] **Paso 4: generar** con `uv run python scripts/demo_salto.py` y leer los dos documentos.
- [ ] **Paso 5: ver el verde** y commitear.

### Tarea 3: la receta `campo_en_salto`

**Archivos:**
- Modificar: `src/mcp_uruguay/guias.py` (función y entrada en `PROMPTS`)
- Modificar: `tests/test_guias.py` (entrada en `FLUJOS`)
- Modificar: `docs/flujos.md`, `README.md`, `README.en.md` y lo que cuente prompts (17 → 18)
- Regenerar: `plugin/skills/` con `scripts/generar_skills.py`

**Interfaz:** `campo_en_salto(desde: int = 2023, hasta: int = 2025) -> str`, título
"Tierra, lluvia y agua en el suelo en Salto".

- [ ] **Paso 1: test en rojo:** `"campo_en_salto": ({}, {"precio_tierra", "clima",
  "balance_hidrico", "observaciones_inumet"})` en `FLUJOS`, más
  `test_campo_en_salto_advierte_los_limites`: el texto nombra el límite de 400 días, dice que el
  balance es un modelo y que el promedio departamental no es una tasación.
- [ ] **Paso 2: ver el rojo.** `uv run --extra test pytest tests/test_guias.py -q`
- [ ] **Paso 3: escribir la receta** y registrarla.
- [ ] **Paso 4: correr** `tests/test_guias.py tests/test_portada.py tests/test_skills.py
  tests/test_plugin.py` y corregir cada conteo que señalen; regenerar las skills.
- [ ] **Paso 5: ver el verde** y commitear.

### Tarea 4: verificación de la rama

- [ ] `uv run --no-project python scripts/sesiones.py verificar` sobre el árbol limpio.
- [ ] Informar el resultado real. No se integra ni se publica sin pedido.
