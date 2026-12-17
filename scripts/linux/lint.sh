#!/bin/bash
set -euo pipefail

# Wildcards-gen Local Linting Script
# Runs formatting checks, linting, and type checking in the correct order.

echo "--- Running Ruff Format Check ---"
uv run --no-sync ruff format --check .

echo "--- Running Ruff Lint Check ---"
uv run --no-sync ruff check .

echo "--- Running Mypy Type Check ---"
uv run --no-sync mypy .

echo "--- All checks passed! ---"
