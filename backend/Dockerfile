# syntax=docker/dockerfile:1

# ---- builder: install deps + the app package into an isolated venv ----------
# Multi-stage so the runtime image carries only the venv, not build tooling.
FROM python:3.12-slim AS builder

ENV PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

# Copy only what the build needs. `pip install .` builds a wheel from pyproject
# and installs it plus its runtime dependencies into the venv.
COPY pyproject.toml ./
COPY app ./app
RUN pip install .

# ---- runtime: slim image with just the venv and a non-root user -------------
FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:$PATH" \
    # SQLite lives on a mounted volume so data survives container restarts.
    # Four slashes = an absolute path (sqlite:////data/...).
    APP_DATABASE_URL="sqlite:////data/call_analytics.db" \
    APP_ENABLE_SIMULATOR="true" \
    APP_SEED_ON_START="true"

# Non-root user (best practice: never run app processes as root). Owns /data.
RUN useradd --create-home --uid 1000 appuser \
    && mkdir -p /data \
    && chown appuser:appuser /data

COPY --from=builder /opt/venv /opt/venv
COPY docker-entrypoint.sh /usr/local/bin/docker-entrypoint.sh
RUN chmod +x /usr/local/bin/docker-entrypoint.sh

USER appuser
WORKDIR /app
VOLUME ["/data"]
EXPOSE 8000

# Liveness for compose `depends_on: service_healthy` and orchestrators.
HEALTHCHECK --interval=10s --timeout=3s --start-period=10s --retries=5 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://localhost:8000/health').read()"]

# Entrypoint seeds (idempotent) then exec's the CMD so signals reach uvicorn —
# a clean SIGTERM lets the lifespan cancel the background simulator on shutdown.
ENTRYPOINT ["docker-entrypoint.sh"]
# --workers 1 is deliberate: the SSE broadcaster is in-memory / per-process
# (CLAUDE.md §8, §15). A second worker wouldn't see events published in the
# first, so the live feed would intermittently miss calls. Scaling out = move
# the broadcaster behind Redis Pub/Sub, then add workers/replicas.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]
