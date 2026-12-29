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

La puerta está en `scripts/publicar.sh`, porque la 0.31.0 salió desde una línea que no tenía cuatro sesiones
de trabajo y con «56 herramientas» en la portada cuando el paquete tenía 61:

```sh
bash scripts/publicar.sh                # revisa todo y muestra lo que haría
bash scripts/publicar.sh --de-verdad    # crea la Release v<versión>
```

Sin `--de-verdad` no toca nada. Con la bandera, crea la Release en GitHub, y eso dispara
`publicar.yml`: tests en 3.10 y 3.13, build, atestaciones PEP 740, PyPI por OIDC y el registro de MCP. La corrida espera la
aprobación del entorno `pypi` en Actions, que es el último candado antes de PyPI.

El script exige estar en `main`, árbol limpio, `HEAD` **igual** a `origin/main`, la etiqueta sin crear,
`server.json` con la misma versión y sin URL de ejemplo, y notas en el CHANGELOG para la versión. Después
corre lint, formato y la suite. Los conteos de la portada tienen test propio (`tests/test_portada.py`), así
que un número viejo en el README se ve antes de publicar.

[← Volver al README](../README.md)
