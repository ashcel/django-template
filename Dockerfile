# syntax=docker/dockerfile:1
# Production image: gunicorn on config.settings.production. See docs/deploy-docker.md.
# Build and run it on a host that has a container runtime (not on the dev server).

ARG PYTHON_VERSION=3.13

# ---- builder: resolve and install locked dependencies into /app/.venv ----
FROM python:${PYTHON_VERSION}-slim AS builder

COPY --from=ghcr.io/astral-sh/uv:0.9 /uv /usr/local/bin/uv

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never

WORKDIR /app

# Dependencies first so this layer is cached until uv.lock changes.
RUN --mount=type=cache,target=/root/.cache/uv \
    --mount=type=bind,source=uv.lock,target=uv.lock \
    --mount=type=bind,source=pyproject.toml,target=pyproject.toml \
    uv sync --frozen --no-dev --no-install-project

# ---- runtime ----
FROM python:${PYTHON_VERSION}-slim AS runtime

# libmagic1: python-magic needs the shared library at import time.
RUN apt-get update \
    && apt-get install -y --no-install-recommends libmagic1 \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --system --gid 10001 app \
    && useradd --system --uid 10001 --gid app --home-dir /app --shell /usr/sbin/nologin app

ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    DJANGO_SETTINGS_MODULE=config.settings.production \
    GUNICORN_BIND=0.0.0.0:8000 \
    PORT=8000

WORKDIR /app

COPY --from=builder --chown=app:app /app/.venv /app/.venv
COPY --chown=app:app . .

# collectstatic needs the required production settings to import, but not real values: these
# placeholders exist only for this one command and are not stored in the image environment.
RUN SECRET_KEY=build-only-placeholder-not-a-secret-build-only-placeholder \
    ALLOWED_HOSTS=localhost \
    DATABASE_URL=postgres://build:build@localhost/build \
    python manage.py collectstatic --noinput \
    && mkdir -p /app/media \
    && chown -R app:app /app/staticfiles /app/media

USER app
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD ["python", "deploy/healthcheck.py"]

# The image never runs migrations. Apply them as an explicit one-off (docs/deploy-docker.md).
CMD ["gunicorn", "config.wsgi", "-c", "deploy/gunicorn.conf.py"]
