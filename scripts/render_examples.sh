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
# The same boards with placement constraints (examples/constraints/), for the README.
$PY -m perfboard layout examples/opamp_preamp.net --inference heuristic -o examples/out/opamp_preamp_pinned \
  --constraints examples/constraints/opamp_preamp.pinned.json --title "opamp_preamp (U1, J2 pinned)"
$PY -m perfboard layout examples/lm317_psu.net --inference heuristic -o examples/out/lm317_psu_edges \
  --constraints examples/constraints/lm317_psu.edges.json --title "lm317_psu (J1 left, J2 right)"
