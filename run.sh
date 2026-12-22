#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
PORT="${PORT:-8787}"
if [ ! -d ".venv" ]; then
  python3 -m venv .venv
fi
.venv/bin/pip install -q -r requirements.txt
echo "Starting MANDATE Independent AI Marketing Agency on http://127.0.0.1:${PORT}"
exec .venv/bin/uvicorn backend.main:app --host 127.0.0.1 --port "${PORT}"
