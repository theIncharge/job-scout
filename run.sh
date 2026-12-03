#!/usr/bin/env bash
# ./run.sh                    fetch new jobs, score them, open the dashboard
# ./run.sh setup resume.pdf   create or update your profile from a resume
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"
CALLER="$PWD"
cd "$HERE"
if [ ! -x .venv/bin/python ]; then
  echo "First run: installing (takes a minute)..."
  python3 -m venv .venv
  .venv/bin/pip install -q -r requirements.txt
fi
if [ "${1:-}" = "setup" ]; then
  resume="${2:-}"
  if [ -n "$resume" ] && [ "${resume#/}" = "$resume" ]; then resume="$CALLER/$resume"; fi
  exec .venv/bin/python -m jobscout setup ${resume:+"$resume"}
fi
if [ ! -f config.yaml ]; then
  .venv/bin/python -m jobscout setup
fi
.venv/bin/python -m jobscout run
echo
echo "Opening the dashboard at http://127.0.0.1:5050 (press Ctrl+C to stop)"
( sleep 3; xdg-open http://127.0.0.1:5050 >/dev/null 2>&1 || open http://127.0.0.1:5050 >/dev/null 2>&1 || true ) &
.venv/bin/python -m jobscout serve
