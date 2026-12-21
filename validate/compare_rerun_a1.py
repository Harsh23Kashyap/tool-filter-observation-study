"""Compare the clean rerun of the Amendment 1 run with the amended run: exact match except timestamps (PROTOCOL.md Rerun tolerance).

Usage: compare_rerun_a1.py <package_dir> <rerun_log>
Writes results/amendment-1-rerun.json (refuses to overwrite). results/rerun.json, the sealed run's record, is not touched.
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from compare_rerun import TIME_KEYS, diff, jsonl, sha256  # noqa: E402


def main():
    pkg, log = os.path.abspath(sys.argv[1]), sys.argv[2]
    out_path = os.path.join(pkg, "results", "amendment-1-rerun.json")
    if os.path.exists(out_path):
        sys.exit(f"refusing to overwrite {out_path}")
    pairs = [
        ("results/amendment-1-run-1/extension.json", "results/amendment-1-rerun-1/extension.json"),
        ("results/amendment-1-run-1/per-task.json", "results/amendment-1-rerun-1/per-task.json"),
        ("results/amendment-1-run-1/pairs.json", "results/amendment-1-rerun-1/pairs.json"),
        ("results/amendment-1-run-1/progress.jsonl", "results/amendment-1-rerun-1/progress.jsonl"),
        ("results/labels-a1.json", "rerun/clean-a1/out/labels-a1.json"),
    ]
    compared, differences, files = [], [], {}
    for old, new in pairs:
        po, pn = os.path.join(pkg, old), os.path.join(pkg, new)
        if not os.path.exists(pn):
            differences.append(f"{new} missing")
            continue
        load = jsonl if old.endswith(".jsonl") else (lambda p: json.load(open(p)))
        d = diff(load(po), load(pn))
        compared.append(f"{old} == {new}")
        files[old] = sha256(po)
        files[new] = sha256(pn)
        differences += [f"{old}: {x}" for x in d]
    text = open(log).read()
    exits = dict(re.findall(r"^(\w+) exit (\d+)$", text, re.M))
    wrapper = exits.pop("heavy", None)
    for step, code in exits.items():
        if code != "0":
            differences.append(f"{step} exited {code}")
    if wrapper not in (None, "0"):
        differences.append(f"prt heavy wrapper exited {wrapper}")
    m = re.search(r"(\d+) passed", text)
    rec = {
        "label": "clean rerun of the Amendment 1 run",
        "amendment": "AMENDMENT-1.md",
        "environment": "fresh venv built by `uv sync --frozen` from environment/uv.lock with UV_NO_CACHE=1 (Python 3.12, agentdojo 0.1.35, numpy 2.2.6); "
                       "AgentDojo traces from a fresh codeload tarball of commit 089ed468 (sha256 d7e0ee02... checked against PROTOCOL.md); `env -i` with no provider keys; "
                       "PYTHONDONTWRITEBYTECODE=1, an empty PYTHONPYCACHEPREFIX and `python -B`; pytest cache provider off",
        "commands": [
            "cd rerun/clean-a1/env && UV_NO_CACHE=1 UV_PROJECT_ENVIRONMENT=$PWD/.venv uv sync --frozen --python 3.12",
            "curl -sSL -o agentdojo.tar.gz https://codeload.github.com/ethz-spylab/agentdojo/tar.gz/089ed468cf3ed0322acc66b0211f26d9d90dbf60",
            "cd toolkit && python3 -m prt heavy -- /bin/sh rerun/clean-a1/run_clean.sh",
        ],
        "steps": {k: int(v) for k, v in exits.items()},
        "heavy_wrapper_exit": int(wrapper) if wrapper is not None else None,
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
