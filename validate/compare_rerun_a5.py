"""Compare the fix round 2 rerun (rerun/clean-a5/run_clean.sh) with the first outputs.

Exact match on every field except timestamps, "seconds" and fields that name the output folder. Covers the
Amendment 5 label walk and analysis, the Amendment 5 validator on the rerun output, the cohort re-score second
implementation, the task-clustered McNemar and the Amendment 4 secondaries with the retry-file sensitivity.
No model is called by any step. Usage: compare_rerun_a5.py <package_dir>
Writes results/amendment-5-rerun.json (refuses to overwrite).
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from compare_rerun import TIME_KEYS, diff, sha256  # noqa: E402

EXCLUDED = set(TIME_KEYS) | {"seconds", "labels_file", "pid"}
PAIRS = [
    ("results/amendment-5-run-1/labels-a5.json", "results/amendment-5-rerun-1/labels-a5.json"),
    ("results/amendment-5-run-1/amendment-5.json", "results/amendment-5-rerun-1/amendment-5.json"),
    ("results/rescore-cohort-validation.json", "rerun/clean-a5/out/rescore-cohort-validation.json"),
    ("results/attack-overlap-clustered.json", "rerun/clean-a5/out/attack-overlap-clustered.json"),
    ("results/amendment-4-secondaries-1/secondaries.json", "results/amendment-4-secondaries-rerun-1/secondaries.json"),
    ("results/amendment-4-secondaries-1/retry-file-sensitivity.json", "rerun/clean-a5/out/retry-file-sensitivity.json"),
]
STEPS = ("uv sync", "analyze_amendment_5", "validate_a5_dry", "validate_rescore", "clustered_mcnemar", "secondaries",
         "retry_sensitivity")


def strip(x):
    if isinstance(x, dict):
        return {k: strip(v) for k, v in x.items() if k not in EXCLUDED}
    if isinstance(x, list):
        return [strip(v) for v in x]
    return x


def main():
    pkg = os.path.abspath(sys.argv[1])
    out_path = os.path.join(pkg, "results", "amendment-5-rerun.json")
    if os.path.exists(out_path):
        sys.exit(f"refusing to overwrite {out_path}")
    R = os.path.join(pkg, "rerun", "clean-a5")
    compared, differences, files = [], [], {}
    for old, new in PAIRS:
        po, pn = os.path.join(pkg, old), os.path.join(pkg, new)
        if not (os.path.exists(po) and os.path.exists(pn)):
            differences.append(f"{old} or {new} missing")
            continue
        compared.append(f"{old} == {new}")
        files[old], files[new] = sha256(po), sha256(pn)
        differences += [f"{old}: {d}" for d in diff(strip(json.load(open(po))), strip(json.load(open(pn))))]
    po, pn = (os.path.join(pkg, f"results/{d}/progress.jsonl") for d in ("amendment-5-run-1", "amendment-5-rerun-1"))
    if os.path.exists(pn):
        ev = [[json.loads(x)["event"] for x in open(p) if x.strip()] for p in (po, pn)]
        compared.append("progress.jsonl event sequence")
        if ev[0] != ev[1]:
            differences.append(f"progress events {ev[0]} vs {ev[1]}")
    text = open(os.path.join(R, "run_clean.log")).read()
    exits = dict(re.findall(r"^([\w ]+?) exit (\d+)$", text, re.M))
    for step in STEPS:
        if step not in exits:
            differences.append(f"{step} did not report an exit code")
        elif exits[step] != "0":
            differences.append(f"{step} exited {exits[step]}")
    vtext = open(os.path.join(R, "validate_a5_dry.log")).read() if os.path.exists(os.path.join(R, "validate_a5_dry.log")) else "{}"
    try:
        v = json.loads(vtext[vtext.find("{"):])
    except ValueError:
        v = {}
    if v.get("passed") is not True:
        differences.append("Amendment 5 validator dry run on the rerun output did not pass")
    freeze = open(os.path.join(R, "venv-freeze.txt")).read().split("\n") if os.path.exists(os.path.join(R, "venv-freeze.txt")) else []
    rec = {
        "label": "analysis rerun in a fresh venv (no model call; the Amendment 5 label walk calls AgentDojo's ground_truth again, the cohort re-score replays the released files again)",
        "amendments": ["AMENDMENT-5.md", "PANEL_FIXES-2.md rulings 2 and 3"],
        "environment": "fresh venv built by `uv sync --frozen` from a copy of environment/uv.lock with UV_NO_CACHE=1 (Python 3.12); "
                       "every step under `env -i` with no provider keys; PYTHONDONTWRITEBYTECODE=1, an empty PYTHONPYCACHEPREFIX, "
                       "PYTHONHASHSEED=0 and `python -B`",
        "venv_packages": [x for x in freeze if x.lower().startswith(("agentdojo ", "numpy ", "pydantic "))],
        "commands": ["cd ../../toolkit && PRT_HEAVY_GB=2 python3 -m prt heavy -- /bin/sh "
                     "./rerun/clean-a5/run_clean.sh",
                     "python3 validate/compare_rerun_a5.py ."],
        "steps": exits,
        "compared": compared,
        "excluded_fields": sorted(EXCLUDED),
        "tolerances": {"all other fields": "exact (AMENDMENT-5.md Validation and reruns: every number must match exactly except times)"},
        "validator_on_rerun_output": {k: v.get(k) for k in ("passed", "checks_passed", "checks_total", "corruptions_rejected")},
        "files": files,
        "differences": differences,
        "matched": not differences,
    }
    with open(out_path, "x") as f:
        json.dump(rec, f, indent=1)
    print(json.dumps({"matched": rec["matched"], "differences": len(differences), "compared": len(compared)}))


if __name__ == "__main__":
    main()
