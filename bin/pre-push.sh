#!/usr/bin/env bash
# Pre-push hook: run Django system checks and the test suite.
#
# Installed via bin/install-hooks.sh. Fails the push if `manage.py check`,
# the migrations check, or the test suite fail.
set -euo pipefail

cd "$(git rev-parse --show-toplevel)"

echo "pre-push: python manage.py check"
python manage.py check

echo "pre-push: python manage.py makemigrations --check --dry-run"
python manage.py makemigrations --check --dry-run

echo "pre-push: running test suite"
if [[ "$OSTYPE" == "linux-gnu"* ]]; then
  # Parallel test execution is reliable on Linux's fork-based multiprocessing.
  python manage.py test --parallel 4
else
  # Avoid --parallel elsewhere; spawn-based multiprocessing behaves differently.
  # https://docs.python.org/3/library/multiprocessing.html
  python manage.py test
fi

echo "pre-push: all checks passed."
