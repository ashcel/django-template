# Deploy with containers (production)

The repo ships a production image and a compose stack. **They are never built or run on the dev server**
(container tooling is banned there). They are validated statically only: YAML parse and review. Build and
run them on the production host or in CI. For the dev server use [deploy-systemd.md](deploy-systemd.md).

## Files

- `Dockerfile`: multi-stage. The builder uses uv (`uv sync --frozen --no-dev`) on `python:3.13-slim`. The
  runtime stage is non-root (uid 10001), runs `collectstatic` at build time (WhiteNoise serves the result) and
  starts gunicorn through `deploy/gunicorn.conf.py` on `0.0.0.0:8000`.
- `compose.yaml`: `web` + `postgres:16` + `redis:7`, with healthchecks, `depends_on: service_healthy`, a
  read-only root filesystem for `web`, dropped capabilities and named volumes for data and uploads.
- `.dockerignore`: keeps `.env`, `.git`, tests, docs and caches out of the build context.

## Configuration

Create `.env` beside `compose.yaml` (chmod 600, never commit):

```
SECRET_KEY=<50+ random characters>
ALLOWED_HOSTS=app.example.com
CSRF_TRUSTED_ORIGINS=https://app.example.com
POSTGRES_PASSWORD=<strong password>
# optional: NUM_PROXIES (default 1), CORS_ALLOWED_ORIGINS, MAILER_URL, SENTRY_DSN, WEB_CONCURRENCY
```

Compose builds `DATABASE_URL` and `CACHE_URL` itself. Port 8000 is published on `127.0.0.1` only: put a TLS
reverse proxy in front. The app redirects plain HTTP to HTTPS and trusts `X-Forwarded-Proto`, except for
`/healthz` and `/readyz`.

## First deploy

```bash
docker compose config -q                 # validate the file and required variables
docker compose build
docker compose up -d postgres redis
docker compose run --rm web python manage.py migrate     # explicit step, the image never migrates on start
docker compose up -d
docker compose ps                        # web becomes "healthy" once /healthz answers
```

Run `migrate` (and any `createcachetable`, not needed with Redis) as a deliberate step before starting a new
version that changes the schema; take a database backup first.

## Health

The image healthcheck runs `python deploy/healthcheck.py` (GET `/healthz` on the container's own port, with
the first `ALLOWED_HOSTS` entry as `Host`). Use `/readyz` for a load balancer: it also checks the database,
cache and unapplied migrations, and returns 503 with per-check results.

## Tasks

Same as systemd: `DummyBackend` records tasks without running them. To run tasks, add a worker service that
reuses the `web` image with a different command, and switch `TASKS` to a queue-backed backend.

## Static validation done in this repo

`compose.yaml` parses as YAML and every `${VAR:?}` is documented above; the Dockerfile was reviewed by hand and
has not been built here.
