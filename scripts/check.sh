#!/usr/bin/env bash

set -euo pipefail

echo "==> Running tests"
uv run pytest

echo "==> Running Ruff"
uv run ruff check .

echo "==> Running mypy"
uv run mypy app tests

echo "==> Validating Docker Compose"
docker compose config --quiet

echo "==> All checks passed"