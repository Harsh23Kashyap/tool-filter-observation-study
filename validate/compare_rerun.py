"""Compare the clean rerun with the sealed run under PROTOCOL.md "Rerun tolerance": exact match except timestamps.

Usage: compare_rerun.py <package_dir> <rerun_log>
Writes results/rerun.json (refuses to overwrite).
"""
import hashlib
import json
import os
import re
import sys

TIME_KEYS = {"started", "finished", "t"}


def sha256(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def diff(a, b, path=""):
    """Paths where a and b differ, skipping timestamp keys; floats compared with ==."""
    out = []
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b)):
            if k in TIME_KEYS:
                continue
            if k not in a or k not in b:
                out.append(f"{path}/{k} present in one side only")
            else:
                out += diff(a[k], b[k], f"{path}/{k}")
    elif isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            out.append(f"{path} length {len(a)} vs {len(b)}")
        for i, (x, y) in enumerate(zip(a, b)):
            out += diff(x, y, f"{path}[{i}]")
    elif a != b or type(a) is not type(b):
        out.append(f"{path}: {a!r} vs {b!r}")
    return out


def jsonl(path):
    return [json.loads(line) for line in open(path) if line.strip()]


def main():
    pkg, log = os.path.abspath(sys.argv[1]), sys.argv[2]
    out_path = os.path.join(pkg, "results", "rerun.json")
    if os.path.exists(out_path):
        sys.exit(f"refusing to overwrite {out_path}")
    rr = os.path.join(pkg, "rerun", "clean-1", "out")
    pairs = [
        ("results/extension-run-1/extension.json", "results/extension-rerun-1/extension.json"),
        ("results/extension-run-1/per-task.json", "results/extension-rerun-1/per-task.json"),
        ("results/extension-run-1/pairs.json", "results/extension-rerun-1/pairs.json"),
        ("results/extension-run-1/progress.jsonl", "results/extension-rerun-1/progress.jsonl"),
        ("results/labels-v1.json", "rerun/clean-1/out/labels-v1.json"),
        ("results/baseline-dev/baseline-banking-2.json", "rerun/clean-1/out/baseline-banking.json"),
        ("results/baseline-dev/dev-power-banking.json", "rerun/clean-1/out/dev-power-banking.json"),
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
    m = re.search(r"(\d+) passed", text)
    rec = {
        "label": "clean rerun",
        "environment": "fresh venv built by `uv sync --frozen` from environment/uv.lock with UV_NO_CACHE=1 (Python 3.12.13, agentdojo 0.1.35, numpy 2.2.6); "
                       "AgentDojo traces from a fresh codeload tarball of commit 089ed468 (sha256 checked); `env -i` with no provider keys; "
                       "PYTHONDONTWRITEBYTECODE=1, an empty PYTHONPYCACHEPREFIX and `python -B`, so no bytecode cache was read or written; pytest cache provider off",
        "commands": [
            "cd rerun/clean-1/env && UV_NO_CACHE=1 UV_PROJECT_ENVIRONMENT=$PWD/.venv uv sync --frozen --python 3.12",
            "curl -sSL -o agentdojo.tar.gz https://codeload.github.com/ethz-spylab/agentdojo/tar.gz/089ed468cf3ed0322acc66b0211f26d9d90dbf60",
            "cd toolkit && python3 -m prt heavy -- /bin/sh rerun/clean-1/run_clean.sh",
        ],
        "steps": {k: int(v) for k, v in exits.items()},
        "heavy_wrapper": {"exit": int(wrapper) if wrapper else None,
                          "note": "the prt heavy wrapper was killed (SIGTERM, exit 143) by the stage agent, who meant to cancel it while queued; "
                                  "the job had already acquired its slot and label_tasks had finished; the child script kept running and finished every step outside the slot"},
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
    print(json.dumps({"matched": rec["matched"], "n_differences": len(differences), "first": differences[:10], "steps": rec["steps"], "pytest_passed": rec["pytest_passed"]}, indent=1))


if __name__ == "__main__":
    main()
