#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

if [ -x "$ROOT/.venv/bin/python" ]; then
  PY="$ROOT/.venv/bin/python"
else
  PY="${PYTHON:-python3}"
fi

"$PY" scripts/gen_financial_rules.py --check
"$PY" scripts/validate.py
node scripts/build_qx_parser.js --check
node scripts/test_qx_parser.js
node scripts/test_exit_check.js
