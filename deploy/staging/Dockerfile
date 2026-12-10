ARG PILOT_PYTHON_IMAGE
FROM ${PILOT_PYTHON_IMAGE} AS installer

WORKDIR /build
ENV PIP_DISABLE_PIP_VERSION_CHECK=1
COPY requirements.txt wheel.SHA256 ./
COPY wheels/ ./wheels/
COPY app/ ./app/
RUN sha256sum -c wheel.SHA256 \
    && python -m venv /opt/mcp-uruguay \
    && /opt/mcp-uruguay/bin/pip install --no-index --find-links=/build/wheels --only-binary=:all \
       --require-hashes --no-deps -r requirements.txt \
    && /opt/mcp-uruguay/bin/pip install --no-index --no-deps app/mcp_uruguay-*.whl \
    && /opt/mcp-uruguay/bin/pip check

FROM ${PILOT_PYTHON_IMAGE}
COPY --from=installer /opt/mcp-uruguay /opt/mcp-uruguay
RUN install -d -m 0750 -o 10001 -g 10001 /var/cache/mcp-uruguay \
    && install -m 0640 -o 10001 -g 10001 /dev/null /var/cache/mcp-uruguay/.keep

ENV HOME=/tmp PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 \
    MCP_URUGUAY_CACHE=/var/cache/mcp-uruguay
USER 10001:10001
ENTRYPOINT ["/opt/mcp-uruguay/bin/mcp-uruguay"]
CMD ["--remoto"]
