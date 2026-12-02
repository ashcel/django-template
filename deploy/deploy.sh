#!/usr/bin/env bash
# Build and restart from the CURRENT branch, on this machine. Never pushes, never touches the schema.
#   make deploy
# Steps: install runtime deps, collectstatic, deploy checks, refuse while the database is behind, restart.
# Overrides: UV (default uv), SYSTEMCTL (default "sudo systemctl"), SERVICE (default django-template-web).
set -euo pipefail

cd "$(dirname "$0")/.."
UV="${UV:-uv}"
SYSTEMCTL="${SYSTEMCTL:-sudo systemctl}"
SERVICE="${SERVICE:-django-template-web}"

export DJANGO_SETTINGS_MODULE=config.settings.production
manage() { "$UV" run --no-sync python manage.py "$@"; }

echo "==> branch: $(git rev-parse --abbrev-ref HEAD 2>/dev/null || echo unknown)"

echo "==> uv sync --frozen --no-dev (run 'make install' afterwards to get the dev tools back)"
"$UV" sync --frozen --no-dev

echo "==> collectstatic"
manage collectstatic --noinput

echo "==> check --deploy"
manage check --deploy --fail-level WARNING

echo "==> schema state"
pending="$(manage showmigrations --plan | grep -F '[ ]' || true)"
if [ -n "$pending" ]; then
    echo "$pending" >&2
    echo "Refusing to deploy: the migrations above are not applied to this database." >&2
    echo "Apply them yourself (back up first), then run 'make deploy' again." >&2
    exit 1
fi

echo "==> restart $SERVICE"
# shellcheck disable=SC2086
$SYSTEMCTL restart "$SERVICE"
echo "done"
