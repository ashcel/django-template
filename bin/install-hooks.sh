#!/usr/bin/env bash
# Symlinks bin/pre-commit.sh and bin/pre-push.sh into .git/hooks.
#
# Usage: ./bin/install-hooks.sh
set -euo pipefail

REPO_ROOT="$(git rev-parse --show-toplevel)"
HOOKS_DIR="$REPO_ROOT/.git/hooks"
BIN_DIR="$REPO_ROOT/bin"

mkdir -p "$HOOKS_DIR"

ln -sf "$BIN_DIR/pre-commit.sh" "$HOOKS_DIR/pre-commit"
ln -sf "$BIN_DIR/pre-push.sh" "$HOOKS_DIR/pre-push"

echo "Installed hooks:"
echo "  $HOOKS_DIR/pre-commit -> $BIN_DIR/pre-commit.sh"
echo "  $HOOKS_DIR/pre-push   -> $BIN_DIR/pre-push.sh"
