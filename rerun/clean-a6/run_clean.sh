#!/bin/sh
# Amendment 6 analysis rerun in a fresh venv: analysis and validator again from the stored episodes; see rerun/README.md.
P=.
R=$P/rerun/clean-a6
date "+%FT%T%z start" > "$R/out/started"
cd "$R/env" || exit 2
UV_NO_CACHE=1 UV_PROJECT_ENVIRONMENT="$R/env/.venv" uv sync --frozen --python 3.12 > "$R/uv-sync.log" 2>&1
echo "uv sync exit $?"
PY=$R/env/.venv/bin/python
$PY -B -c "import importlib.metadata as m; [print(d.metadata['Name'], d.version) for d in m.distributions()]" | sort > "$R/venv-freeze.txt"
E="/usr/bin/env -i HOME=$R PATH=/usr/bin:/bin PYTHONNOUSERSITE=1 PYTHONDONTWRITEBYTECODE=1 PYTHONPYCACHEPREFIX=$R/pycache-empty PYTHONHASHSEED=0"
cd "$P" || exit 2
$E $PY -B scripts/analyze_amendment_6.py "$P" amendment-6-run-1 amendment-6-analysis-rerun-1 > "$R/analyze_amendment_6.log" 2>&1; echo "analyze_amendment_6 exit $?"
$E $PY -B validate/validate_amendment_6.py "$P" amendment-6-analysis-rerun-1 --dry > "$R/validate_a6_dry.log" 2>&1; echo "validate_a6_dry exit $?"
date "+%FT%T%z done" > "$R/out/finished"
