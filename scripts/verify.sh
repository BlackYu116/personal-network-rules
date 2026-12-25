#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

if [ -x "$ROOT/.venv/bin/python" ]; then
  PY="$ROOT/.venv/bin/python"
else
  PY="${PYTHON:-python3}"
fi

# Auto-detect Mihomo binary for real kernel config validation (-t).
if [ -z "${MIHOMO_BIN:-}" ]; then
  if command -v mihomo >/dev/null 2>&1; then
    MIHOMO_BIN="$(command -v mihomo)"
  elif [ -d "$HOME/Library/Application Support/ClashMac/core/versions" ]; then
    MIHOMO_BIN="$(find "$HOME/Library/Application Support/ClashMac/core/versions" -mindepth 2 -maxdepth 2 -type f -name mihomo -perm -u+x | sort -V | tail -n 1 || true)"
  fi
fi

"$PY" scripts/gen_financial_rules.py --check
"$PY" scripts/gen_overwrites.py --check
"$PY" scripts/purge_jsdelivr.py --dry-run
if [ -n "${MIHOMO_BIN:-}" ] && [ -x "$MIHOMO_BIN" ]; then
  echo "Using Mihomo kernel check: $MIHOMO_BIN"
  "$PY" scripts/validate.py --mihomo-bin "$MIHOMO_BIN"
else
  "$PY" scripts/validate.py
fi
node scripts/build_qx_parser.js --check
node scripts/test_qx_parser.js
node scripts/test_exit_check.js
