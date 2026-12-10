# Imagen del servidor remoto (`mcp-uruguay --remoto`). Se construye desde la raíz del repo:
#
#     docker compose -f deploy/compose.yaml build
#
# Instala el paquete desde el código del checkout (no desde PyPI), así la imagen corresponde al SHA
# que se construyó. Ver docs/despliegue-docker.md antes de exponerlo.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    MCP_URUGUAY_CACHE=/cache

WORKDIR /src
COPY pyproject.toml README.md LICENSE ./
COPY src ./src
RUN pip install ".[remoto]" \
    && useradd --system --uid 10001 --home-dir /nonexistent --shell /usr/sbin/nologin mcp \
    && mkdir -p /cache && chown mcp /cache

USER mcp
WORKDIR /cache
VOLUME ["/cache"]

# /health no sale a la red ni gasta el límite de pedidos. Se consulta por 127.0.0.1, que siempre está
# entre los Host permitidos.
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import os, urllib.request; urllib.request.urlopen('http://127.0.0.1:' + os.environ.get('MCP_URUGUAY_HTTP_PORT', '8420') + '/health', timeout=4)"

CMD ["mcp-uruguay", "--remoto"]
