# syntax=docker/dockerfile:1.7

ARG PYTHON_IMAGE=python:3.14.10-slim-trixie
ARG UV_IMAGE=ghcr.io/astral-sh/uv:0.13.13

FROM ${UV_IMAGE} AS uv

# ---------------------------------------------------------------- base
FROM ${PYTHON_IMAGE} AS base
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    UV_PROJECT_ENVIRONMENT=/opt/venv \
    PATH="/opt/venv/bin:${PATH}" \
    HF_HOME=/models/huggingface
COPY --from=uv /uv /uvx /usr/local/bin/
RUN groupadd --system --gid 1000 app \
 && useradd --system --uid 1000 --gid app --create-home app \
 && mkdir -p /app /opt/venv /models /data \
 && chown -R app:app /app /opt/venv /models /data
WORKDIR /app

# ---------------------------------------------------------------- dev
# Source is bind-mounted; the venv lives in a named volume at /opt/venv.
FROM base AS dev
ENV UV_CACHE_DIR=/home/app/.cache/uv \
    WATCHFILES_FORCE_POLLING=true
USER app
COPY --chown=app:app pyproject.toml uv.lock* ./
RUN uv sync --no-install-project
EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=3s --start-period=20s --retries=5 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/api/v1/health', timeout=2).status == 200 else 1)"
CMD ["sh", "-c", "uv sync --frozen --no-install-project && uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload --reload-dir app"]

# ---------------------------------------------------------------- builder
FROM base AS builder
RUN --mount=type=cache,target=/root/.cache/uv \
    --mount=type=bind,source=pyproject.toml,target=pyproject.toml \
    --mount=type=bind,source=uv.lock,target=uv.lock \
    uv sync --locked --no-dev --no-install-project

# ---------------------------------------------------------------- prod
FROM ${PYTHON_IMAGE} AS prod
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:${PATH}" \
    HF_HOME=/models/huggingface
RUN groupadd --system --gid 1000 app \
 && useradd --system --uid 1000 --gid app --no-create-home app \
 && mkdir -p /models /data \
 && chown -R app:app /models /data
WORKDIR /app
COPY --from=builder /opt/venv /opt/venv
COPY --chown=app:app app ./app
COPY --chown=app:app data ./data
USER app
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s --start-period=30s --retries=3 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/api/v1/health', timeout=2).status == 200 else 1)"
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--no-server-header"]
