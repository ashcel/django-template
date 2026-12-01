# OVERRIDES to SPEC.md (owner decisions, take precedence over SPEC.md)
1. Django 6.1.x (pin >=6.1.3,<6.2), Python 3.13 (requires-python >=3.12). NOT 5.2 LTS.
   - Use built-in `django.tasks` (no django-tasks backport). No production worker is built in: use Immediate/Dummy backends for dev/test and document a worker seam.
   - Use built-in CSP (ContentSecurityPolicyMiddleware + SECURE_CSP).
   - Use MAILERS setting (not EMAIL_BACKEND).
   - Tests default to fetch mode FETCH_RAISE where feasible. Postgres >=15.
   - django-stubs / DRF / drf-spectacular / simplejwt versions must support Django 6.1: verify on PyPI, pick newest compatible, note any gap in docs.
2. Docker: banned to RUN on this dev server only. PRODUCTION uses Docker, so ship production Docker artifacts (later milestone): multi-stage Dockerfile (uv, python:3.13-slim, non-root, gunicorn), compose.yaml (web+postgres+redis, healthchecks), .dockerignore, docs/deploy-docker.md. NEVER run docker/compose/buildx here; validate statically. Keep systemd+gunicorn+Caddy as dev-server deploy (docs/deploy-systemd.md). Remove old leftover docker/, .devcontainer/ and make docker-* targets.
3. Decisions: git init done, baseline on main (do NOT touch main; work on tmpl/* branches, NO push). Postgres 16 installed locally (db django_template_dev, peer auth as user ubuntu, DATABASE_URL=postgres:///django_template_dev); no Redis (DB/locmem cache fallback). notifications+files in-tree but off by default; payments+Channels docs recipes only. New-project stamping via copier (copier.yml, uvx copier copy).
4. Agents NEVER apply migrations (makemigrations only; test DBs are fine). No push, no merge to main, no docker.
5. Keep template free of Metaviva names/business logic.
