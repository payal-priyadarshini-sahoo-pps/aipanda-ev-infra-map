#!/usr/bin/env bash
# EV Infra Map: first run sets up a private Python environment (2-5 min, needs internet), later runs start at once.
set -e
cd "$(dirname "$0")"

if [ ! -x .venv/bin/python ]; then
  echo
  echo " EV Infra Map - first-time setup (2-5 minutes, needs internet)"
  PY=""
  for c in python3.12 python3.11 python3.10 python3; do
    if command -v "$c" >/dev/null 2>&1 && "$c" -c 'import sys; sys.exit(0 if (3,10) <= sys.version_info[:2] <= (3,12) else 1)'; then
      PY="$c"; break
    fi
  done
  if [ -z "$PY" ]; then
    echo " Python 3.10, 3.11 or 3.12 is needed. Install Python 3.11 from https://www.python.org/downloads/ and run this again."
    exit 1
  fi
  echo " Using: $PY"
  "$PY" -m venv .venv || { rm -rf .venv; echo " Setup failed."; exit 1; }
  .venv/bin/python -m pip install --upgrade pip --quiet
  .venv/bin/python -m pip install -r requirements.txt || { rm -rf .venv; echo " Setup failed. Check internet and retry."; exit 1; }
fi

echo
echo " Starting EV Infra Map at http://localhost:8501  (Ctrl+C to stop)"
( sleep 6; (command -v open >/dev/null && open http://localhost:8501) || (command -v xdg-open >/dev/null && xdg-open http://localhost:8501) ) >/dev/null 2>&1 &
exec .venv/bin/python -m streamlit run app/streamlit_app.py --server.port 8501
