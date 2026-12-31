# Portal nacional de datos: plan de implementación P1 a P4

> **Para quien ejecute:** SUB-SKILL REQUERIDA: superpowers:executing-plans o superpowers:subagent-driven-development. Los pasos usan casillas `- [ ]`.

**Objetivo:** una ficha web citable de Salto (P1) y, si la prueba con asesores agropecuarios sale bien, comparador (P2), cobertura nacional (P3) y distribución (P4).

**Arquitectura:** un generador en Python arma páginas estáticas a partir de las respuestas de las herramientas MCP. No hay servidor nuevo, ni JavaScript que calcule, ni dependencias. Cada versión publicable es una carpeta congelada con `index.html` y `datos.json`.

**Tecnología:** Python ≥3.10 de biblioteca estándar, pytest, SVG en línea, Playwright solo para la revisión visual.

**Especificación:** [`docs/2026-12-29-plan-portal-nacional.md` en 3ea9ab5](https://github.com/manusabbath-arch/mcp-uruguay/blob/3ea9ab54f5613f14456c1965c8a6856fb0c24c7e/docs/2026-12-29-plan-portal-nacional.md). Está en la rama `agente/portal-nacional-roi`, no en `main`, y no tiene PR abierto. Se enlaza por SHA; no se integra la rama ajena.

## Contexto

El plan maestro prioriza reutilizar lo que ya existe y probar el valor antes de escalar. Decidiste cubrir P1 a P4 y validar primero con **asesores agropecuarios**. P1 va en detalle; P2 a P4 quedan como tareas gruesas, porque su forma depende de esa prueba.

Lo que comprobé hoy y cambia el trabajo:

| Hallazgo | Consecuencia |
| --- | --- |
| `scripts/demo_salto.py` ya tiene `llamadas`, `recoger` y `armar`, con tests sin red | La ficha los reutiliza; no se recalcula nada |
| `tests/fixtures/demo_salto_respuestas.json` no trae `procedencia` (URL, licencia y sha256 completo); las respuestas vivas sí | Los tests usan el fixture; una versión publicable exige respuestas nuevas con procedencia |
| Los hallazgos A1 a A3 de la auditoría figuran resueltos en el CHANGELOG 0.37.0 | P1 solo confirma con los tests existentes |
| `precio_tierra` informa `con_semestre` y `sin_semestre`, pero no cuáles semestres hay. En compraventas hay años con uno solo: Montevideo 2007 y 2008, Canelones, Colonia y Maldonado 2006 | El comparador no puede detectar un año incompleto sin un campo nuevo (P2.1) |
| Arrendamientos: 18 departamentos tienen ambos semestres de 2007 a 2025; Montevideo no tiene ninguno | Es el indicador con el que empieza P3 |
| GitHub Pages está apagado en el repo | Versionar fichas en `docs/` no las publica |

## Restricciones globales

- Un faltante se escribe "sin dato"; nunca es cero ni se interpola. El total parcial de INUMET se rotula "piso", no total.
- No se relaciona la lluvia con el precio. Las estaciones INIA e INUMET no se promedian.
- El balance hídrico se rotula como modelo de una celda de unos 30 km, no como medición predial.
- El precio es monto total sobre superficie total, en USD corrientes. No es una tasación.
- La fecha de referencia del dato y la de descarga van separadas.
- Sin rutas locales, credenciales ni datos de las personas entrevistadas en el repo.
- Fuera de alcance: publicar, desplegar, contratar alojamiento, programar actualizaciones, tag, Release y merge. Cada uno requiere tu autorización.
- Trabajo en `claude/brave-shannon-4bo5pv`, con `git add` por ruta explícita. Aprobar este plan autoriza el push a esa rama y un PR en borrador.

## Foco de revisión

1. Respuesta de error de una fuente: no se escribe ninguna ficha y el motivo nombra la herramienta (Tarea 1).
2. Año sin precio o sin lluvia: "sin dato" en tabla y gráfico, sin barra de altura cero (Tarea 2).
3. Texto de la fuente con `<` o `&`: sale escapado (Tarea 2).
4. Regenerar sobre una versión existente: se rechaza y la anterior queda intacta (Tarea 3).
5. Respuesta con `desactualizado: true`: la ficha muestra el aviso de copia vencida (Tarea 1 y 2).

## Archivos de P1

| Archivo | Responsabilidad |
| --- | --- |
| `scripts/ficha_salto.py` (nuevo) | Datos de la ficha, HTML y escritura de versiones |
| `tests/test_ficha_salto.py` (nuevo) | Tests sin red sobre el fixture existente |
| `docs/fichas/salto/2023-2025/<AAAA-MM-DD>/` (generado) | Versión congelada: `index.html` y `datos.json` |
| `docs/prueba-ficha-salto.md` (nuevo) | Guion y planilla de la prueba con asesores |
| `docs/2026-12-29-plan-portal-p1-p4.md` (nuevo) | Copia versionada de este plan |

---

## P1. Ficha citable de Salto

### Tarea 0: Base

- [ ] `git fetch origin main`, `git status --short --branch`, `git worktree list` y `uv run --no-project python scripts/sesiones.py comprobar`. Si `main` avanzó, actualizar la rama propia.
- [ ] `uv run --extra test pytest -q tests/test_demo_salto.py tests/test_precio_tierra.py tests/test_balance_hidrico.py`. Esperado: todo verde. Si no, parar e informar.
- [ ] Copiar este plan a `docs/2026-12-29-plan-portal-p1-p4.md` y commitear.

### Tarea 1: Datos de la ficha

**Interfaces**
- Consume: `demo_salto.armar(respuestas, anios) -> dict`; `mcp_uruguay.comercial.NOTAS`.
- Produce: `datos(respuestas: dict[str, dict], version: str) -> dict`, con claves `titulo`, `periodo`, `version`, `caso`, `fuentes`, `avisos`.

Cada elemento de `fuentes` lleva `herramienta`, `proveedor`, `conjunto_url`, `licencia`, `cambios`, `periodo`, `descargado`, `sha256` y `cita`. `conjunto_url` es `https://catalogodatos.gub.uy/dataset/<nombre>`; de `NOTAS` se elige solo el conjunto usado (precipitación en INUMET, `pad` en balance, arrendamientos en tierra).

- [ ] Escribir los tests, cargando `scripts/` con `sys.path.insert` como hace `tests/test_linea_base.py`:

```python
def test_la_ficha_conserva_las_cifras_de_la_demo(respuestas):
    d = ficha.datos(respuestas, "2026-12-29")
    assert d["caso"]["tierra"][-1]["precio_usd_ha"] == 85.45
    assert d["caso"]["lluvia_inia"][-1]["lluvia_mm"] == 1444.3
    assert d["caso"]["lluvia_inumet"][-1]["total_mm"] is None

def test_sin_procedencia_la_huella_queda_vacia_y_no_inventada(respuestas):
    assert all(f["sha256"] is None for f in ficha.datos(respuestas, "2026-12-29")["fuentes"])

def test_una_copia_vencida_genera_aviso(respuestas):
    respuestas["clima"]["desactualizado"] = True
    assert any("clima" in a for a in ficha.datos(respuestas, "2026-12-29")["avisos"])

def test_una_fuente_caida_se_rechaza(respuestas):
    respuestas["tierra"] = {"codigo": "FUENTE_CAIDA", "mensaje": "simulado"}
    with pytest.raises(ValueError, match="precio_tierra"):
        ficha.datos(respuestas, "2026-12-29")
```

- [ ] Correr `uv run --extra test pytest -q tests/test_ficha_salto.py`. Esperado: falla por módulo inexistente.
- [ ] Implementar `datos`. `version` se valida como fecha ISO; otro formato da `ValueError`.
- [ ] Verde y commit.

### Tarea 2: Página

**Interfaces**
- Consume: el resultado de `datos`.
- Produce: `pagina(d: dict) -> str`, un documento HTML completo.

Orden de la página: título y período; respuesta corta; arrendamiento (gráfico y tabla); lluvia INIA (gráfico y tabla); lluvia INUMET (solo tabla con piso y días con dato); agua en el suelo (tabla); qué no dice; fuentes; cómo citar, con la versión; enlace a `datos.json`.

Decisiones: un gráfico de barras por serie, cada uno con su unidad y eje desde cero, nunca doble eje. Colores y tipografía de `docs/vitrina.html`, con fuentes del sistema y sin recursos externos. Tablas con `<caption>` y `<th scope>`, dentro de un contenedor con desplazamiento propio. Cada sección tiene `id` estable para compartir el enlace. Números con `demo_salto._numero(..., "es")`.

- [ ] Escribir los tests:

```python
def test_la_pagina_muestra_cifras_unidad_y_alcance(html):
    for t in ("85,45", "USD corrientes por hectárea y por año", "1.444,3", "Salto G3", "celda 54", "modelo"):
        assert t in html

def test_el_piso_de_inumet_no_se_llama_total(html):
    s = html.split('id="lluvia-inumet"', 1)[1].split("</section>", 1)[0]
    assert "sin dato" in s and "1.080,2" in s and "piso" in s and "<svg" not in s

def test_un_anio_sin_precio_no_dibuja_barra(respuestas):
    respuestas["tierra"]["anios"] = [a for a in respuestas["tierra"]["anios"] if a["anio"] != 2024]
    s = ficha.pagina(ficha.datos(respuestas, "2026-12-29")).split('id="arrendamiento"', 1)[1].split("</section>", 1)[0]
    assert s.count('class="barra"') == 2 and "sin dato" in s

def test_el_texto_de_la_fuente_sale_escapado(respuestas):
    respuestas["clima"]["estacion"] = "<script>x</script>"
    assert "<script>x" not in ficha.pagina(ficha.datos(respuestas, "2026-12-29"))

def test_es_autonoma_y_no_afirma_causas(html):
    assert "<script" not in html and 'src="http' not in html and "@import" not in html
    assert "correlaci" not in html.lower() and "no se relacionan" in html
```

- [ ] Verificar el rojo, implementar `pagina` y verificar el verde.
- [ ] Agregar y pasar un test que compruebe que cada `cita`, enlace de conjunto, licencia, fecha de descarga y aviso aparece en la página.
- [ ] Commit.

### Tarea 3: Versiones congeladas

**Interfaces**
- Produce: `escribir(respuestas: dict[str, dict], destino: Path, version: str, publicable: bool) -> Path` y `main()`.
- Uso: `uv run python scripts/ficha_salto.py --version 2026-12-29 [--respuestas archivo.json] [--destino carpeta]`.

Con `--respuestas` genera una vista local marcada "Vista de prueba: no citar" y exige `--destino`. Sin esa opción llama a `demo_salto.recoger()`, usa `docs/fichas/salto/2023-2025/` y trata la versión como publicable.

- [ ] Escribir los tests: `datos.json` leído de vuelta es igual a `datos(...)`; dos corridas con igual entrada dan los mismos bytes; una versión existente se rechaza con `FileExistsError` y no cambia; `publicable=True` sin sha256 se rechaza con `ValueError`; un fallo no deja carpeta a medias.
- [ ] Rojo, implementación y verde. Se escribe en una carpeta temporal hermana y se renombra al final.
- [ ] Commit.

### Tarea 4: Primera versión y revisión visual

- [ ] Generar la vista de prueba con el fixture en el directorio temporal de la sesión.
- [ ] Revisarla con Playwright a 390 y 1440 px, en claro y oscuro: sin desborde horizontal, foco visible con teclado, tabla legible y `#arrendamiento` conservado al recargar. Enviarte las capturas.
- [ ] Generar la versión real contra las fuentes. Si una falla, no versionar nada e informar cuál.
- [ ] Comparar sus cifras con `docs/demo-salto.md`. Si alguna cambió, informar el cambio y las dos huellas antes de commitear.
- [ ] Commitear la versión con rutas explícitas.

### Tarea 5: Prueba con asesores

- [ ] Escribir `docs/prueba-ficha-salto.md` con la pregunta del plan maestro, el pedido del último informe y el tiempo que llevó, cinco sesiones con orden alternado y una planilla anónima: minutos hasta la respuesta con fuente, errores de escala, faltante leído como cero, descarga útil y repetición a dos semanas.
- [ ] Incluir el registro de horas de preparación y mantenimiento, y la fórmula del valor mensual: informes al mes × horas ahorradas × costo horario declarado.
- [ ] Commit. Las sesiones las hacés vos; los resultados entran al repo solo agregados.

### Tarea 6: Verificación y entrega

- [ ] Con el árbol limpio: `uv run --no-project python scripts/sesiones.py verificar`.
- [ ] Push a `claude/brave-shannon-4bo5pv` y PR en borrador, con SHA, pruebas, versión de las fuentes y lo que queda sin probar.

**Condición para pasar a P2:** al menos 4 de 5 personas completan la tarea sin ayuda, la mediana de tiempo baja 30 % o más y nadie lee un faltante como cero. Si falla la comprensión, se corrige la ficha.

---

## P2. Comparador, CSV y enlace permanente

Depende de la condición de P1. Antes de ejecutarlo se escribe su plan detallado.

| Tarea | Entrega | Se acepta cuando |
| --- | --- | --- |
| P2.1 Semestres | Campo `semestres: list[int]` en `AnioTierra` (`src/mcp_uruguay/herramientas/impuestos.py`), tomado de `diea_tierra.por_anio` | Compraventas de Montevideo 2007 da `[1]`; se regenera la documentación, pasa el presupuesto de definiciones y se prueba el paquete por stdio |
| P2.2 Cálculo | `scripts/comparar_tierra.py`: `comparar(a: dict, b: dict) -> dict`, sobre dos respuestas de `precio_tierra` | Salto y Paysandú 2025 dan 85,45 y 127,28 USD/ha/año, diferencia 41,83; rechaza tipos distintos y períodos sin intersección |
| P2.3 Exclusiones | Lista de años excluidos con motivo | Excluye un año en curso, uno con un solo semestre y uno ausente; Montevideo muestra el rechazo de la fuente; no interpola |
| P2.4 Página y CSV | Comparación congelada con `datos.json` y `datos.csv` | El CSV tiene las mismas filas que la tabla y lleva unidad, geografía, fuente, descarga, sha256, versión del cálculo y advertencias |
| P2.5 Paridad | Test web = JSON = MCP sobre la misma respuesta | Coinciden todos los valores; no se compara una versión congelada con una consulta viva |

La plantilla común de `ficha_salto.py` se extrae a un módulo recién acá, cuando existe el segundo uso.

**Condición para pasar a P3:** un informe real se reproduce más rápido que con el método actual, sin perder advertencias.

## P3. Índice nacional y mapa

| Tarea | Entrega | Se acepta cuando |
| --- | --- | --- |
| P3.1 Territorios | Directorio de los 19 departamentos: identificador, tipo, vigencia y equivalencias por fuente | Cada código de `diea_tierra.DEPARTAMENTOS` se corresponde con uno solo; el departamento y la ciudad de Salto no se confunden |
| P3.2 Cobertura | Matriz departamento × año de arrendamientos | 18 departamentos con dato 2007 a 2025 y Montevideo "la fuente no publica"; se genera antes que las páginas |
| P3.3 Fichas | Fichas departamentales solo de arrendamiento | No hay páginas vacías; la lluvia de Salto Grande no aparece fuera de Salto |
| P3.4 Lista y buscador | Índice por nombre y preguntas curadas | Funciona sin mapa ni JavaScript; con JavaScript solo filtra |
| P3.5 Mapa | SVG departamental equivalente a la lista | Leyenda estable, trama propia para "sin dato" y filtros conservados en la URL |

P3.5 necesita un contorno departamental oficial con licencia verificada; todavía no está elegido. Si no aparece, P3 sale con la lista.

**Condición para pasar a P4:** quienes prueban encuentran otro territorio y no confunden ausencia con cero.

## P4. Distribución

| Tarea | Entrega | Se acepta cuando |
| --- | --- | --- |
| P4.1 Enlaces | URL de última versión y URL congelada | La última identifica a cuál apunta; si falla una actualización, sigue la anterior con aviso de antigüedad |
| P4.2 Insertable | Vista reducida para `iframe` con código de cita | Fuente, versión y advertencias legibles a 320 px |
| P4.3 Preguntas MCP | Pregunta lista para copiar en cada ficha | Usa `precio_tierra` y repite las cifras; indica si está en la URL pública o solo en la instalación local |
| P4.4 Vitrina | Enlace cruzado entre portal y `docs/vitrina.html` | `tests/test_vitrina.py` sigue verde |

P4 requiere decidir antes alojamiento, dominio y marca. La propuesta del plan maestro es Cloudflare Workers Static Assets; se mide con la misma ficha antes de contratar.

## Verificación de punta a punta

1. `uv run --extra test pytest -q tests/test_ficha_salto.py tests/test_demo_salto.py`.
2. `uvx ruff check scripts src tests` y `uvx ruff format --check scripts src tests`.
3. Abrir la versión generada sin red: se ven gráficos, tablas y fuentes.
4. Contrastar 85,45 USD/ha/año y 1.444,3 mm de 2025 con `docs/demo-salto.md`, y el sha256 de cada fuente con `datos.json`.
5. `scripts/sesiones.py verificar` completo antes del PR.
