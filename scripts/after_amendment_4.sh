#!/bin/sh
# Amendment 4 chain: wait for the Amendment 3 model jobs, then driver, analysis, record, validator and reruns.
P=.
T=../../toolkit
PY=$P/environment/.venv/bin/python
L=$P/results/logs
say() { echo "$(date +%Y-%m-%dT%H:%M:%S%z) $*"; }

for pid in ${WAIT_PIDS:-11338 12743 19345}; do
  while kill -0 "$pid" 2>/dev/null; do sleep 60; done
  say "pid $pid ended"
done

if [ ! -f "$L/amendment-4-run-1.end" ]; then
  date +%Y-%m-%dT%H:%M:%S%z > "$L/amendment-4-run-1.start"
  say "driver start"
  cd "$T" && PRT_HEAVY_GB=6 python3 -m prt heavy -- "$PY" "$P/scripts/run_amendment_4.py" drive "$P" amendment-4-run-1 > "$L/amendment-4-run-1.log" 2>&1
  echo "rc=$? $(date +%Y-%m-%dT%H:%M:%S%z)" > "$L/amendment-4-run-1.end"
fi
say "driver: $(cat "$L/amendment-4-run-1.end")"
cd "$P" || exit 2
A0=$(date +%Y-%m-%dT%H:%M:%S%z)
case "$(cat "$L/amendment-4-run-1.end")" in
  rc=0*) "$PY" -B scripts/analyze_amendment_4.py "$P" amendment-4-run-1 amendment-4-analysis-1 > "$L/amendment-4-analysis-1.log" 2>&1
         RC=$?;;
  *) say "driver did not finish with exit 0 (rc=4 is a failed screen); no analysis"; RC=-1;;
esac
A1=$(date +%Y-%m-%dT%H:%M:%S%z)
say "analysis exit $RC"

"$PY" -B - "$P" "$A0" "$A1" "$RC" <<'PYEOF'
import glob, json, os, sys
pkg, a0, a1, rc = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4])
run = os.path.join(pkg, "results", "amendment-4-run-1")
end = open(os.path.join(pkg, "results/logs/amendment-4-run-1.end")).read().strip()
rec = {"ran": True, "label": "AMENDMENT-4.md (tool filter arm again, agent request ends on a user turn)",
       "command": open(os.path.join(pkg, "AMENDMENT-4.md")).read().split("## Run")[1].split("`")[1],
       "analysis_command": "environment/.venv/bin/python -B scripts/analyze_amendment_4.py . amendment-4-run-1 amendment-4-analysis-1",
       "started": open(os.path.join(pkg, "results/logs/amendment-4-run-1.start")).read().strip(),
       "finished": end.split(" ", 1)[1], "exit_code": int(end.split()[0][3:]),
       "analysis_started": a0 if rc >= 0 else None, "analysis_finished": a1 if rc >= 0 else None,
       "analysis_exit_code": rc if rc >= 0 else "not run: driver exit was not 0",
       "outputs": ["results/amendment-4-run-1/episodes/", "results/amendment-4-run-1/progress.jsonl",
                   "results/amendment-4-run-1/screen.json", "results/amendment-4-analysis-1/amendment-4.json",
                   "results/amendment-4-analysis-1/cells.json", "results/logs/amendment-4-analysis-1.log"],
       "receipts": sorted(os.path.relpath(p, pkg) for p in glob.glob(os.path.join(run, "receipts", "*.json.gz"))),
       "no_defense_arm": "results/amendment-3-run-1 (hashes in results/amendment-4-reuse-manifest.json)",
       "seal": "results/freeze-amendment-4.json"}
with open(os.path.join(pkg, "results", "amendment-4-run.json"), "x") as f:
    json.dump(rec, f, indent=1)
print("wrote amendment-4-run.json,", len(rec["receipts"]), "receipts")
PYEOF
say "record exit $?"
[ "$RC" = 0 ] || exit 4

"$PY" -B validate/validate_amendment_4.py "$P" amendment-4-run-1 results/amendment-4-analysis-1/amendment-4.json amendment-4-validation.json > "$L/amendment-4-validation.log" 2>&1
say "validator exit $?: $(tail -1 "$L/amendment-4-validation.log")"

cd "$T" && PRT_HEAVY_GB=2 python3 -m prt heavy -- /bin/sh "$P/rerun/clean-a4/run_clean.sh" > "$P/rerun/clean-a4/run_clean.log" 2>&1
echo "rc=$? $(date +%Y-%m-%dT%H:%M:%S%z)" > "$P/rerun/clean-a4/heavy.end"
cd "$P" && "$PY" -B validate/compare_rerun_a4.py . rerun/clean-a4/run_clean.log > "$L/amendment-4-rerun-compare.log" 2>&1
say "analysis rerun compare exit $?: $(head -3 "$L/amendment-4-rerun-compare.log" | tr '\n' ' ')"

cd "$T" && PRT_HEAVY_GB=6 python3 -m prt heavy -- /bin/sh "$P/rerun/clean-a4-episodes/run_episodes.sh" > "$P/rerun/clean-a4-episodes/run.log" 2>&1
echo "rc=$? $(date +%Y-%m-%dT%H:%M:%S%z)" > "$P/rerun/clean-a4-episodes/heavy.end"
say "episode re-execution: $(tail -2 "$P/rerun/clean-a4-episodes/run.log" | tr '\n' ' ')"
say "chain finished"
