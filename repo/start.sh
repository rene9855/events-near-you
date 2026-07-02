#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

if [ ! -d ".venv" ]; then
  echo "Opretter virtuelt Python-miljø..."
  python3 -m venv .venv
fi

source .venv/bin/activate
pip install -q -r requirements.txt

echo ""
echo "Starter Events Near You på http://127.0.0.1:8000"
echo "Tryk Ctrl+C for at stoppe."
echo ""

python -m uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
