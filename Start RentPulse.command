#!/bin/zsh
cd -- "${0:A:h}" || exit 1
if curl -fsS --max-time 2 http://127.0.0.1:8765/health 2>/dev/null | grep -q 'RentPulse ready'; then
  echo 'RentPulse 已在运行。'
  exit 0
fi
exec .venv/bin/python -m rentpulse
