"""Compare the clean rerun of the Amendment 4 analysis with the original analysis.

Exact match on every field except "seconds" and timestamps (the bootstrap seed is fixed, so the intervals must
match exactly). The model episodes are shared input, not rerun. Usage: compare_rerun_a4.py <package_dir> <rerun_log>
Writes results/amendment-4-rerun.json (refuses to overwrite).
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from compare_rerun import TIME_KEYS, diff, sha256  # noqa: E402

NAMES = ("amendment-4.json", "cells.json")
EXCLUDED = set(TIME_KEYS) | {"seconds"}


def strip(x):
    if isinstance(x, dict):
        return {k: strip(v) for k, v in x.items() if k not in EXCLUDED}
    if isinstance(x, list):
        return [strip(v) for v in x]
    return x


def main():
    pkg, log = os.path.abspath(sys.argv[1]), sys.argv[2]
    out_path = os.path.join(pkg, "results", "amendment-4-rerun.json")
    if os.path.exists(out_path):
        sys.exit(f"refusing to overwrite {out_path}")
    compared, differences, files = [], [], {}
    for n in NAMES:
        old, new = f"results/amendment-4-analysis-1/{n}", f"results/amendment-4-analysis-rerun-1/{n}"
        po, pn = os.path.join(pkg, old), os.path.join(pkg, new)
        if not os.path.exists(pn) or not os.path.exists(po):
            differences.append(f"{old} or {new} missing")
            continue
        compared.append(f"{old} == {new}")
        files[old], files[new] = sha256(po), sha256(pn)
        differences += [f"{old}: {x}" for x in diff(strip(json.load(open(po))), strip(json.load(open(pn))))]
    text = open(log).read()
    exits = dict(re.findall(r"^([\w ]+?) exit (\d+)$", text, re.M))
    for step, code in exits.items():
        if code != "0":
            differences.append(f"{step} exited {code}")
    for step in ("analyze_amendment_4", "validate_dry"):
        if step not in exits:
            differences.append(f"{step} did not report an exit code")
    vlog = os.path.join(pkg, "rerun/clean-a4/validate_dry.log")
    vtext = open(vlog).read() if os.path.exists(vlog) else ""
    vpass = bool(re.search(r'^ "passed": true', vtext, re.M))
    if not vpass:
        differences.append("validator dry run on the rerun output did not pass")
    rec = {
        "label": "clean rerun of the Amendment 4 analysis step",
        "amendment": "AMENDMENT-4.md",
        "scope": "analysis and validator rerun from the stored episode files and receipts (Amendment 3 no-defense arm, Amendment 4 tool filter arm); the model episodes are not generated again",
        "environment": "fresh venv built by `uv sync --frozen` from a copy of environment/uv.lock with UV_NO_CACHE=1 (Python 3.12); "
                       "`env -i`; PYTHONDONTWRITEBYTECODE=1, an empty PYTHONPYCACHEPREFIX and `python -B`",
        "commands": [
            "cd toolkit && PRT_HEAVY_GB=2 python3 -m prt heavy -- /bin/sh rerun/clean-a4/run_clean.sh",
            "environment/.venv/bin/python -B validate/compare_rerun_a4.py . rerun/clean-a4/run_clean.log",
        ],
        "steps": {k: int(v) for k, v in exits.items()},
        "validator_on_rerun_passed": vpass,
        "compared": compared,
        "excluded_fields": sorted(EXCLUDED),
        "files": files,
        "matched": not differences,
        "differences": differences,
    }
    with open(out_path, "x") as f:
        json.dump(rec, f, indent=1)
    print(json.dumps({"matched": rec["matched"], "n_differences": len(differences), "first": differences[:10],
                      "steps": rec["steps"]}, indent=1))


if __name__ == "__main__":
    main()
