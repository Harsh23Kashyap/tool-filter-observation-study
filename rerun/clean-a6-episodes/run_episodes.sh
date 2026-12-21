#!/bin/sh
# Fresh venv from a copy of uv.lock (no uv cache), then the sealed Amendment 6 worker on the 20 drawn episodes.
R=./rerun/clean-a6-episodes
P=.
mkdir -p "$R/out/receipts" "$R/out/episodes"
date "+%FT%T%z" > "$R/out/started"
cd "$R/env" || exit 2
UV_NO_CACHE=1 UV_PROJECT_ENVIRONMENT="$R/env/.venv" uv sync --frozen --python 3.12 > "$R/uv-sync.log" 2>&1
echo "uv sync exit $?"
"$R/env/.venv/bin/python" -B -c "import importlib.metadata as m; [print(d.metadata['Name'], d.version) for d in m.distributions()]" | sort > "$R/venv-freeze.txt"
/usr/bin/env -i HOME="$R" PATH=/usr/bin:/bin PYTHONDONTWRITEBYTECODE=1 "$R/env/.venv/bin/python" -B "$R/drive.py"
echo "drive exit $?"
date "+%FT%T%z" > "$R/out/finished"
cd "$P" && "$R/env/.venv/bin/python" -B validate/compare_rerun_a6_episodes.py "$P"
echo "compare exit $?"
