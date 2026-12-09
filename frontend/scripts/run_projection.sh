#!/usr/bin/env bash
# Creates an isolated venv inside frontend/ (reusing system numpy/pandas/sklearn) and runs the projection.
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1
if [ ! -x .prep-venv/bin/python ]; then
  python3 -m venv --system-site-packages .prep-venv
  .prep-venv/bin/pip install --quiet "umap-learn>=0.5,<0.6"
fi
.prep-venv/bin/python -B scripts/project_embeddings.py
