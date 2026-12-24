#!/usr/bin/env bash
# Create a local Python 3.11 environment and install dependencies.
# Run from the repository root.
set -e

rm -rf .venv

# Install uv if missing
command -v uv >/dev/null 2>&1 || curl -LsSf https://astral.sh/uv/install.sh | sh
export PATH="$HOME/.local/bin:$PATH"

uv venv --python 3.11
source .venv/bin/activate
uv pip install -r requirements/base.txt

# Quick import check
python -c "import pandas, sqlalchemy, google.cloud.storage, dbt, great_expectations; print('OK')"

echo "DONE"
