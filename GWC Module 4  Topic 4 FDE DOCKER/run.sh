#!/usr/bin/env bash
set -euo pipefail

HOST="${CALC_HOST:-127.0.0.1}"
PORT="${CALC_PORT:-8080}"

if [[ "${1:-}" == "--test" ]]; then
  echo "Running automated test suite..."
  python3 -m unittest discover -s tests -v
  exit $?
fi

export CALC_HOST="$HOST"
export CALC_PORT="$PORT"
echo "Starting CALK Precision Calculator on http://${HOST}:${PORT}"
exec python3 server.py
