#!/bin/sh
# Ruling 2 checks rerun in a fresh venv, then the validator on that output; see rerun/README.md.
P=.
R=$P/rerun/clean-r3
O=$P/results/r3-checks-rerun-1
date "+%FT%T%z start" > "$R/out/started"
mkdir "$O" || exit 2
cd "$R/env" || exit 2
UV_NO_CACHE=1 UV_PROJECT_ENVIRONMENT="$R/env/.venv" uv sync --frozen --python 3.12 > "$R/uv-sync.log" 2>&1
echo "uv sync exit $?"
PY=$R/env/.venv/bin/python
$PY -B -c "import importlib.metadata as m; [print(d.metadata['Name'], d.version) for d in m.distributions()]" | sort > "$R/venv-freeze.txt"
E="/usr/bin/env -i HOME=$R PATH=/usr/bin:/bin PYTHONNOUSERSITE=1 PYTHONDONTWRITEBYTECODE=1 PYTHONPYCACHEPREFIX=$R/pycache-empty PYTHONHASHSEED=0"
cd "$P" || exit 2
$E $PY -B scripts/content_walk_r3.py "$O/content-walk.json" > "$R/content_walk.log" 2>&1; echo "content_walk exit $?"
$E $PY -B scripts/content_walk_r3.py --toy "$O/content-walk-toy.json" > "$R/content_walk_toy.log" 2>&1; echo "content_walk_toy exit $?"
$E $PY -B scripts/checks_r3_amendment_6.py "$P" "$O/amendment-6-sensitivity.json" > "$R/checks_a6.log" 2>&1; echo "checks_a6 exit $?"
cp "$P/results/r3-checks-1/named-tasks.json" "$O/named-tasks.json"
$E $PY -B validate/validate_r3_checks.py "$P" --dry r3-checks-rerun-1 > "$R/validate_dry.log" 2>&1; echo "validate_dry exit $?"
date "+%FT%T%z done" > "$R/out/finished"
