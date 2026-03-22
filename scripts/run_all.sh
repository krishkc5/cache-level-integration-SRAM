#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

PYTHON_BIN="python3"
if [[ -x ".venv/bin/python" ]]; then
  PYTHON_BIN=".venv/bin/python"
fi

"$PYTHON_BIN" scripts/generate_sv_config.py
"$PYTHON_BIN" -m pytest -q tests/test_basic_functionality.py tests/test_cache_metrics.py tests/test_workloads.py
"$PYTHON_BIN" scripts/run_sweeps.py "$@"
