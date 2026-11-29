#!/usr/bin/env bash
# Re-generate example netlists and render every example into examples/out/<name>/.
set -euo pipefail
cd "$(dirname "$0")/.."
PY=.venv/bin/python
$PY scripts/make_examples.py
for net in examples/*.net; do
  name=$(basename "$net" .net)
  $PY -m perfboard layout "$net" --inference heuristic -o "examples/out/$name" --title "$name"
done
