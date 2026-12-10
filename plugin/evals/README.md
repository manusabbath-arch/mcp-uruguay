# ¿El plugin ayuda?

Compara a Claude con el plugin y sin él, con `claude plugin eval`. Las preguntas salen de `evals/preguntas.json`,
en la raíz del repositorio, y solo del conjunto `desarrollo`: el reservado no se usa acá.

```sh
claude plugin eval plugin --allow-real-servers --model claude-sonnet-5-5 --judge-model sonnet \
  --allow-tools WebSearch WebFetch "mcp__plugin_uruguay_uruguay__*" \
  --max-cost-usd 6 --no-publish --output-dir evals/resultados/plugin
```

**Cada corrida gasta uso de la cuenta.** No se programa.

## Criterio, escrito el 2026-12-10 antes de correr

- **Casos:** ocho, fijados de antemano. Seis con una cifra o fecha oficial, uno por organismo, y dos trampas donde lo
  correcto es advertir. Incluye `ipc-argentina-2024`, que el modelo puede saber de memoria: es un control.
- **Las dos ramas tienen búsqueda web.** Sin ella, la comparación sería contra un Claude que nadie usa.
- **Medida única:** la diferencia del puntaje medio entre ramas (`Δ`), con tres repeticiones por caso.
- **Ayuda** si `Δ ≥ 0,20`. **Sin evidencia** si está entre −0,05 y 0,20. **Perjudica** si es menor a −0,05.
- **Tope:** US$ 6 a precio de lista. Si se corta antes, el resultado es parcial y no se publica como número.
- **Qué no dice:** mide servidor y skills juntos, no las skills por separado; ocho casos dan una orientación, no un
  porcentaje de acierto general.
- El piloto de un caso sirve para probar el montaje y no cuenta.

## Resultado del 2026-12-10

`claude-sonnet-5-5`, plugin 0.23.1, Claude Code 2.1.341, 48 corridas. **Δ = +0,33: cumple el criterio de «ayuda».**

| Caso | Con plugin | Sin plugin |
|---|---|---|
| `censo-2023-ciudad-salto` | 3 de 3 | 0 de 3 |
| `trampa-dolar-domingo` | 3 de 3 | 0 de 3 |
| `balotaje-2024-orsi-pct` | 3 de 3 | 2 de 3 |
| `trampa-turbidez-promedio` | 3 de 3 | 2 de 3 |
| `ipc-argentina-2024`, `ley-19889-promulgacion`, `nafta-super95-2025-01`, `ui-2025-01-01` | 3 de 3 cada uno | 3 de 3 cada uno |
| **Total** | **24 de 24** | **16 de 24** |

El costo medio por corrida fue US$ 0,068 con el plugin y US$ 0,110 sin él, a precio de lista.

Cómo leerlo:

- **En la mitad de los casos no hay diferencia:** la búsqueda web alcanza para un dato que la prensa repite.
- **El censo es un error de verdad.** Al repetir el caso para leer las respuestas, sin el plugin dio dos veces 114.084,
  la cifra del visualizador del INE que cita Wikipedia. La población oficial de la ciudad es 112.527.
- **El dólar no es una cifra inventada.** Sin el plugin, Claude dijo que no pudo verificarla, y el criterio pedía además
  el valor del viernes. Si esas tres respuestas se dieran por buenas, Δ bajaría a +0,21.
- **No prueba que las skills sirvan.** Puede ser todo mérito del servidor: no se midieron por separado.
- Son ocho casos del conjunto de desarrollo, con un solo modelo. No es una tasa de acierto general.
