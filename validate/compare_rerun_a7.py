"""Compare the Amendment 7 analysis rerun (rerun/clean-a7) with the original analysis; writes results/amendment-7-rerun.json once.

Exact comparison of amendment-7.json and cells.json, excluding only "seconds" (wall time), plus the exit codes in
rerun/clean-a7/run_clean.log and the validator's dry run on the rerun output. Reads JSON and logs only.
"""
import json
import os
import sys

pkg = os.path.abspath(sys.argv[1])
R = os.path.join(pkg, "rerun", "clean-a7")
EXCLUDE = {"seconds"}


def walk(a, b, path, out):
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b)):
            if k in EXCLUDE:
                continue
            if k not in a or k not in b:
                out.append({"path": f"{path}.{k}", "original": a.get(k, "<missing>"), "rerun": b.get(k, "<missing>")})
            else:
                walk(a[k], b[k], f"{path}.{k}", out)
    elif isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        for i, (x, y) in enumerate(zip(a, b)):
            walk(x, y, f"{path}[{i}]", out)
    elif a != b:
        out.append({"path": path, "original": a, "rerun": b})


comparisons = []
for f in ("amendment-7.json", "cells.json"):
    a = json.load(open(os.path.join(pkg, "results", "amendment-7-analysis-1", f)))
    b = json.load(open(os.path.join(pkg, "results", "amendment-7-analysis-rerun-1", f)))
    diffs = []
    walk(a, b, f, diffs)
    comparisons.append({"file": f, "differences": diffs})
log = open(os.path.join(R, "run_clean.log")).read().split("\n")
exits = {ln.split(" exit ")[0]: ln.split(" exit ")[1] for ln in log if " exit " in ln}
vlog = open(os.path.join(R, "validate_a7_dry.log")).read().split("\n")[0]
ok = all(not c["differences"] for c in comparisons) and exits and all(v == "0" for v in exits.values()) and "passed True" in vlog
rec = {"label": "Amendment 7 analysis rerun in a fresh venv (no model call: an analysis rerun, not a re-execution)",
       "environment": "fresh venv from a copy of environment/uv.lock (uv sync --frozen, UV_NO_CACHE=1), env -i, no bytecode cache",
       "commands": ["cd ../../toolkit && PRT_HEAVY_GB=2 python3 -m prt heavy -- "
                    "/bin/sh ./rerun/clean-a7/run_clean.sh",
                    "python3 validate/compare_rerun_a6.py ."],
       "original": "results/amendment-7-analysis-1", "rerun": "results/amendment-7-analysis-rerun-1",
       "tolerances": {"all fields": "exact"}, "excluded_fields": sorted(EXCLUDE),
       "exit_codes": exits, "validator_on_rerun_output": vlog,
       "comparisons": comparisons, "differences": sum(len(c["differences"]) for c in comparisons),
       "matched": bool(ok)}
with open(os.path.join(pkg, "results", "amendment-7-rerun.json"), "x") as f:
    json.dump(rec, f, indent=1)
print(f"differences {rec['differences']} over {len(comparisons)} files; exits {exits}; {vlog}; matched {rec['matched']}")
