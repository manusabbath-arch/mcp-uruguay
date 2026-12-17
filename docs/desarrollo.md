# Desarrollo y coordinación de sesiones

Cómo correr los tests, cómo está organizado el paquete y cómo integrar sin pisar el trabajo de otra sesión.

Para trabajar con varias sesiones: [coordinación e integración segura](docs/sesiones-paralelas.md).
`scripts/sesiones.py` verifica el SHA antes de integrar y serializa las integraciones cooperantes.
No sustituye hooks ni impide que un programa ejecute Git directamente.

```sh
git clone https://github.com/manusabbath-arch/mcp-uruguay && cd mcp-uruguay
uv run --with pytest --with-editable . pytest            # sin red
uv run --with pytest --with-editable . pytest -m red     # contra las fuentes reales
```

Cómo está organizado: `servidor.py` registra las herramientas y cada dominio vive en su módulo de
`src/mcp_uruguay/herramientas/` (`monedas`, `combustibles`, `rio_y_clima`, `territorio`, `estado`, `agua`,
`ambiente`, `alquileres`, `impuestos`, `sinred`, y `comun` con lo que comparten). El paquete reexporta todo, así que `herramientas.cotizacion`
sigue siendo la misma función; **un test que parchee una constante interna tiene que hacerlo en el módulo
donde vive**, no en `herramientas`.

Los tests del servidor conectan un cliente MCP real en el mismo proceso. Verifican que las herramientas
existan, que todas sean de solo lectura, que un error vuelva con su motivo y que los prompts y recursos se
puedan pedir y leer. La cobertura se mide con `pytest-cov` y el CI falla si baja del 88%.

## Publicar una versión

La puerta está en `scripts/release.py`, porque la 0.31.0 salió desde una línea que no tenía cuatro sesiones de
trabajo y con «56 herramientas» en la portada cuando el paquete tenía 61:

```sh
uv run --no-project python scripts/release.py comprobar   # antes de empujar
uv run --no-project python scripts/release.py publicar    # antes de etiquetar
```

`comprobar` exige árbol limpio, que `origin/main` esté contenido en el HEAD, una sección del CHANGELOG para
la versión de `pyproject.toml` con viñetas y como la primera del archivo, y que la etiqueta no exista.
`publicar` agrega que el HEAD **sea** `origin/main`: si tenés commits sin empujar, la etiqueta apuntaría a
algo que nadie más tiene. Ninguno de los dos empuja, etiqueta ni publica; `comprobar` sale con 1 y dice qué
falta. Los conteos de la portada tienen test propio (`tests/test_portada.py`), así que un número viejo en el
README se ve antes de publicar.

[← Volver al README](../README.md)
