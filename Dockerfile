FROM node:22-slim AS web-builder
WORKDIR /build/web
COPY web/package.json web/package-lock.json ./
RUN npm ci
COPY web/ ./
RUN npm run build

FROM python:3.12-slim AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_LINK_MODE=copy \
    PATH="/app/.venv/bin:${PATH}" \
    AXION_DB_PATH=/app/instance/axion.db \
    AXION_EXPORT_DIR=/app/reports \
    AXION_WEB_DIST=/app/web/dist \
    AUTO_SEED_DEMO=1

RUN pip install --no-cache-dir uv && useradd --create-home --shell /bin/bash appuser
WORKDIR /app

COPY pyproject.toml uv.lock README.md ./
COPY src/ ./src/
COPY --from=web-builder /build/web/dist ./web/dist
RUN uv sync --frozen --no-dev && mkdir -p /app/instance /app/reports /app/data/samples && chown -R appuser:appuser /app

USER appuser
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD python -c "import os, urllib.request; urllib.request.urlopen(f'http://127.0.0.1:{os.environ.get(\"PORT\", \"8000\")}/health', timeout=4)"

CMD ["sh", "-c", "axion seed && exec axion serve --host 0.0.0.0 --port ${PORT:-8000}"]
