"""Compare the clean rerun of the Amendment 2 analysis with the original Amendment 2 run.

Exact match on every field except timestamps (PROTOCOL.md Rerun tolerance; the bootstrap seed is fixed, so the
intervals must also match exactly). Usage: compare_rerun_a2.py <package_dir> <rerun_log>
Writes results/amendment-2-rerun.json (refuses to overwrite). results/rerun.json and results/amendment-1-rerun.json
are not touched.
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from compare_rerun import TIME_KEYS, diff, jsonl, sha256  # noqa: E402

NAMES = ("amendment-2.json", "spec-curve.json", "rescore-flips.json", "pairs-with-none.json", "progress.jsonl")


def main():
    pkg, log = os.path.abspath(sys.argv[1]), sys.argv[2]
    out_path = os.path.join(pkg, "results", "amendment-2-rerun.json")
    if os.path.exists(out_path):
        sys.exit(f"refusing to overwrite {out_path}")
    compared, differences, files = [], [], {}
    for n in NAMES:
        old, new = f"results/amendment-2-run-1/{n}", f"results/amendment-2-rerun-1/{n}"
        po, pn = os.path.join(pkg, old), os.path.join(pkg, new)
        if not os.path.exists(pn):
            differences.append(f"{new} missing")
            continue
        load = jsonl if n.endswith(".jsonl") else (lambda p: json.load(open(p)))
        compared.append(f"{old} == {new}")
        files[old], files[new] = sha256(po), sha256(pn)
        differences += [f"{old}: {x}" for x in diff(load(po), load(pn))]
    text = open(log).read()
    exits = dict(re.findall(r"^([\w ]+?) exit (\d+)$", text, re.M))
    for step, code in exits.items():
        if code != "0":
            differences.append(f"{step} exited {code}")
    if "run_amendment_2" not in exits:
        differences.append("run_amendment_2 did not report an exit code")
    tar = re.search(r"tarball sha256 (\w+)", text)
    pyt = open(os.path.join(pkg, "rerun/clean-a2/pytest.log")).read() if os.path.exists(os.path.join(pkg, "rerun/clean-a2/pytest.log")) else ""
    m = re.search(r"(\d+) passed", pyt)
    rec = {
        "label": "clean rerun of the Amendment 2 analysis",
        "amendment": "AMENDMENT-2.md",
        "environment": "fresh venv built by `uv sync --frozen` from a copy of environment/uv.lock with UV_NO_CACHE=1 (Python 3.12); "
                       "AgentDojo traces from a fresh codeload tarball of commit 089ed468 (sha256 checked against PROTOCOL.md before use); "
                       "`env -i` with no provider keys; PYTHONDONTWRITEBYTECODE=1, an empty PYTHONPYCACHEPREFIX and `python -B`; pytest cache provider off",
        "commands": [
            "cd toolkit && PRT_HEAVY_GB=2 python3 -m prt heavy -- /bin/sh rerun/clean-a2/run_clean.sh",
            "environment/.venv/bin/python -B validate/compare_rerun_a2.py . rerun/clean-a2/run_clean.log",
        ],
        "tarball_sha256": tar.group(1) if tar else None,
        "steps": {k: int(v) for k, v in exits.items()},
        "pytest_passed": int(m.group(1)) if m else None,
        "compared": compared,
        "excluded_fields": sorted(TIME_KEYS),
        "tolerances": {"all other fields": "exact (PROTOCOL.md Rerun tolerance)"},
        "files": files,
        "matched": not differences,
        "differences": differences,
    }
    with open(out_path, "x") as f:
        json.dump(rec, f, indent=1)
    print(json.dumps({"matched": rec["matched"], "n_differences": len(differences), "first": differences[:10],
                      "steps": rec["steps"], "pytest_passed": rec["pytest_passed"]}, indent=1))


if __name__ == "__main__":
    main()
