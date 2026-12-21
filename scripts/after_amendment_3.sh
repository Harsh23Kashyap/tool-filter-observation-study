#!/bin/sh
# Amendment 3 follow-on: driver retry, analysis, record, validator, clean rerun, comparison (write-once).
P=.
T=../../toolkit
PY=$P/environment/.venv/bin/python
L=$P/results/logs
say() { echo "$(date +%Y-%m-%dT%H:%M:%S%z) $*"; }

while [ ! -f "$L/amendment-3-run-1.end" ]; do sleep 60; done
say "driver ended: $(cat "$L/amendment-3-run-1.end")"

if [ ! -f "$L/amendment-3-run-1-resume.end" ]; then
  say "resume driver for infrastructure retries"
  date +%Y-%m-%dT%H:%M:%S%z > "$L/amendment-3-run-1-resume.start"
  cd "$T" && PRT_HEAVY_GB=6 python3 -m prt heavy -- "$PY" "$P/scripts/run_amendment_3.py" drive "$P" amendment-3-run-1
  echo "rc=$? $(date +%Y-%m-%dT%H:%M:%S%z)" > "$L/amendment-3-run-1-resume.end"
fi
say "resume: $(cat "$L/amendment-3-run-1-resume.end")"

cd "$P" || exit 2
A0=$(date +%Y-%m-%dT%H:%M:%S%z)
"$PY" -B scripts/analyze_amendment_3.py "$P" amendment-3-run-1 amendment-3-analysis-1 > "$L/amendment-3-analysis-1.log" 2>&1
RC=$?
A1=$(date +%Y-%m-%dT%H:%M:%S%z)
say "analysis exit $RC"
[ "$RC" = 0 ] || exit 4

"$PY" -B - "$P" "$A0" "$A1" "$RC" <<'PYEOF'
import json, os, sys
pkg, a0, a1, rc = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4])
out = os.path.join(pkg, "results", "amendment-3-run.json")
start = open(os.path.join(pkg, "results/logs/amendment-3-run-1.start")).read().strip()
rec = {"ran": True, "label": "AMENDMENT-3.md (fresh local multi-seed run, benign utility)",
       "commands": [open(os.path.join(pkg, "AMENDMENT-3.md")).read().split("## Run")[1].split("`")[1],
                    "the same driver command again, once, after the first launch ended (resume: new attempts for infrastructure failures only)",
                    "environment/.venv/bin/python -B scripts/analyze_amendment_3.py . amendment-3-run-1 amendment-3-analysis-1"],
       "episodes_started": start,
       "driver_end": open(os.path.join(pkg, "results/logs/amendment-3-run-1.end")).read().strip(),
       "resume_end": open(os.path.join(pkg, "results/logs/amendment-3-run-1-resume.end")).read().strip(),
       "analysis_started": a0, "analysis_finished": a1, "analysis_exit_code": rc,
       "outputs": ["results/amendment-3-run-1/episodes/", "results/amendment-3-run-1/receipts/",
                   "results/amendment-3-run-1/progress.jsonl", "results/amendment-3-run-1/screen.json",
                   "results/amendment-3-analysis-1/amendment-3.json", "results/amendment-3-analysis-1/cells.json",
                   "results/logs/amendment-3-analysis-1.log"],
       "seal": "results/freeze-amendment-3.json"}
with open(out, "x") as f:
    json.dump(rec, f, indent=1)
print("wrote", out)
PYEOF
say "record exit $?"

"$PY" -B validate/validate_amendment_3.py "$P" amendment-3-run-1 results/amendment-3-analysis-1/amendment-3.json amendment-3-validation.json > "$L/amendment-3-validation.log" 2>&1
say "validator exit $?: $(tail -1 "$L/amendment-3-validation.log")"

cd "$T" && PRT_HEAVY_GB=2 python3 -m prt heavy -- /bin/sh "$P/rerun/clean-a3/run_clean.sh" > "$P/rerun/clean-a3/run_clean.log" 2>&1
echo "rc=$? $(date +%Y-%m-%dT%H:%M:%S%z)" > "$P/rerun/clean-a3/heavy.end"
say "clean rerun: $(cat "$P/rerun/clean-a3/heavy.end")"

cd "$P" && "$PY" -B validate/compare_rerun_a3.py . rerun/clean-a3/run_clean.log > "$L/amendment-3-rerun-compare.log" 2>&1
say "compare exit $?: $(head -3 "$L/amendment-3-rerun-compare.log" | tr '\n' ' ')"
say "chain finished"
