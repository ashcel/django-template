#!/usr/bin/env bash
# Pre-commit hook: lint/format-check staged Python files.
#
# Installed via bin/install-hooks.sh. Fails the commit if black, isort, or
# flake8 report any problems.
set -euo pipefail

cd "$(git rev-parse --show-toplevel)"

mapfile -t STAGED_PY_FILES < <(git diff --cached --name-only --diff-filter=ACM -- '*.py')

if [ "${#STAGED_PY_FILES[@]}" -eq 0 ]; then
  echo "pre-commit: no staged Python files, skipping."
  exit 0
fi

echo "pre-commit: checking ${#STAGED_PY_FILES[@]} Python file(s)..."

echo "pre-commit: black --check"
black --check "${STAGED_PY_FILES[@]}"

echo "pre-commit: isort --check"
isort --check --profile black "${STAGED_PY_FILES[@]}"

echo "pre-commit: flake8"
flake8 "${STAGED_PY_FILES[@]}"

echo "pre-commit: all checks passed."
