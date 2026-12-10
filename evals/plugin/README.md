# ¿El plugin ayuda?

Compara a Claude con el plugin y sin él, con `claude plugin eval`. Las preguntas salen de `../preguntas.json`,
solo del conjunto `desarrollo`: el reservado no se usa acá.

```sh
claude plugin eval . --eval-dir evals/plugin --allow-real-servers --model claude-sonnet-5-5 --judge-model sonnet \
  --allow-tools WebSearch WebFetch "mcp__plugin_uruguay_uruguay__*" \
  --max-cost-usd 6 --no-publish --output-dir evals/resultados/plugin
```

Correrla desde un clon limpio (`git clone --no-hardlinks`): en un árbol con `.venv`, la herramienta rechaza los
enlaces duros que crea `uv`.

**Estado al 2026-12-10: sin correr.** No hay resultado todavía.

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
