# Deploy with systemd + gunicorn + Caddy

The dev-server path: gunicorn on loopback under systemd, Caddy in front. For container hosts see
[deploy-docker.md](deploy-docker.md).

## Files

| File | Purpose |
| --- | --- |
| `deploy/gunicorn.conf.py` | gunicorn settings shared with the container image (env-overridable) |
| `deploy/systemd/django-template-web.service` | the web process |
| `deploy/systemd/django-template-cleanup.{service,timer}` | daily `cleanup_auth_tokens` |
| `deploy/deploy.sh` (`make deploy`) | sync, collectstatic, `check --deploy`, restart |
| `deploy/healthcheck.py` | stdlib probe used by the container healthcheck |

## One-time setup

```bash
cp .env.example .env && chmod 600 .env     # set SECRET_KEY, ALLOWED_HOSTS, DATABASE_URL, CSRF_TRUSTED_ORIGINS
sudo cp deploy/systemd/*.service deploy/systemd/*.timer /etc/systemd/system/   # edit User and paths first
sudo systemctl daemon-reload
sudo systemctl enable --now django-template-web.service django-template-cleanup.timer
dev-deploy django-template proxy 8000      # https://django-template.dev.heydewi.com via Caddy
```

The web unit sets `NUM_PROXIES=1` so throttles key on the client IP behind Caddy.

## Deploying

`make deploy` builds from the **current branch** and restarts the service. It never pushes and never touches the
schema: after `check --deploy` it lists migrations with `showmigrations --plan` and **refuses to restart while any
are unapplied**. Apply them yourself (after a backup, with the owner's go-ahead), then run `make deploy` again.
It runs `uv sync --frozen --no-dev`; run `make install` afterwards to get the dev tools back.

Override with `SERVICE=...`, `SYSTEMCTL=...`, `UV=...`.

## Verifying

```bash
systemd-analyze verify deploy/systemd/*.service deploy/systemd/*.timer
SECRET_KEY=<50+ chars> ALLOWED_HOSTS=example.com DATABASE_URL=postgres://u:p@localhost/db \
  DJANGO_SETTINGS_MODULE=config.settings.production \
  uv run gunicorn config.wsgi -c deploy/gunicorn.conf.py --check-config
curl -fsS localhost:8000/healthz     # liveness, always 200 while the process answers
curl -fsS localhost:8000/readyz      # readiness: database, cache, migrations; 503 with per-check results
```

## Tasks and background work

Production uses `DummyBackend`: `.enqueue()` records the task but nothing executes it. Call sites stay as they are
when a project adds a worker: point `TASKS` in `config/settings/production.py` at a backend that reads a queue and
run the worker as a second unit (`<project>-worker.service`). Wrap flaky tasks with `apps.core.tasks.retry_on`.
