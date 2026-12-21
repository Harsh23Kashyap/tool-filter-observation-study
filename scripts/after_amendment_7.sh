#!/bin/sh
# Amendment 7 chain: driver through prt heavy on the shared ollama, then analysis and run record. RESUME=1 resumes.
P=.
T=../../toolkit
PY=$P/environment/.venv/bin/python
L=$P/results/logs
say() { echo "$(date +%Y-%m-%dT%H:%M:%S%z) $*"; }

if [ "${RESUME:-0}" = 1 ] && [ -f "$L/amendment-7-run-1.end" ]; then
  mv "$L/amendment-7-run-1.end" "$L/amendment-7-run-1.end.prev-$(date +%Y%m%dT%H%M%S)"
fi
if [ ! -f "$L/amendment-7-run-1.end" ]; then
  [ -f "$L/amendment-7-run-1.start" ] || date +%Y-%m-%dT%H:%M:%S%z > "$L/amendment-7-run-1.start"
  say "driver start"
  cd "$T" && PRT_SHARED_MODEL=1 PRT_HEAVY_GB=6 python3 -m prt heavy -- "$PY" "$P/scripts/run_amendment_7.py" drive "$P" amendment-7-run-1 >> "$L/amendment-7-run-1.log" 2>&1
  echo "rc=$? $(date +%Y-%m-%dT%H:%M:%S%z)" > "$L/amendment-7-run-1.end"
fi
say "driver: $(cat "$L/amendment-7-run-1.end")"
cd "$P" || exit 2
A0=$(date +%Y-%m-%dT%H:%M:%S%z)
case "$(cat "$L/amendment-7-run-1.end")" in
  rc=0*) "$PY" -B scripts/analyze_amendment_7.py "$P" amendment-7-run-1 amendment-7-analysis-1 > "$L/amendment-7-analysis-1.log" 2>&1
         RC=$?;;
  *) say "driver did not finish with exit 0 (rc=4 is a failed screen); no analysis"; RC=-1;;
esac
A1=$(date +%Y-%m-%dT%H:%M:%S%z)
say "analysis exit $RC"

"$PY" -B - "$P" "$A0" "$A1" "$RC" <<'PYEOF'
import glob, json, os, sys
pkg, a0, a1, rc = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4])
run = os.path.join(pkg, "results", "amendment-7-run-1")
end = open(os.path.join(pkg, "results/logs/amendment-7-run-1.end")).read().strip()
outs = ["results/amendment-7-run-1/episodes/", "results/amendment-7-run-1/progress.jsonl", "results/logs/amendment-7-run-1.log"]
if os.path.exists(os.path.join(run, "screen.json")):
    outs.append("results/amendment-7-run-1/screen.json")
if rc == 0:
    outs += ["results/amendment-7-analysis-1/amendment-7.json", "results/amendment-7-analysis-1/cells.json", "results/logs/amendment-7-analysis-1.log"]
rec = {"ran": True, "label": "AMENDMENT-7.md (count-matched placebo arm interleaved with a fresh oracle-repair replicate on the 290 pairs)",
       "command": open(os.path.join(pkg, "AMENDMENT-7.md")).read().split("## Run")[1].split("`")[1],
       "analysis_command": "environment/.venv/bin/python -B scripts/analyze_amendment_7.py <pkg> amendment-7-run-1 amendment-7-analysis-1",
       "started": open(os.path.join(pkg, "results/logs/amendment-7-run-1.start")).read().strip(),
       "finished": end.split(" ", 1)[1], "exit_code": int(end.split()[0][3:]),
       "failure_kept": int(end.split()[0][3:]) != 0,
       "analysis_started": a0 if rc >= 0 else None, "analysis_finished": a1 if rc >= 0 else None,
       "analysis_exit_code": rc if rc >= 0 else "not run: driver exit was not 0",
       "outputs": outs,
       "receipts": len(glob.glob(os.path.join(run, "receipts", "*.json.gz"))),
       "reused_arms": "results/amendment-4-analysis-1/cells.json and results/amendment-6-analysis-1/cells.json (hashes in results/amendment-7-reuse-manifest.json)",
       "seal": "results/freeze-amendment-7.json"}
with open(os.path.join(pkg, "results", "amendment-7-run.json"), "x") as f:
    json.dump(rec, f, indent=1)
print("wrote amendment-7-run.json,", rec["receipts"], "receipts")
PYEOF
say "record exit $?"
say "chain finished"
