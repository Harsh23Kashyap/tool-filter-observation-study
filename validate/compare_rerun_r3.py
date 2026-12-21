"""Compare the clean rerun of the fix round 3 ruling 2 checks (results/r3-checks-rerun-1/) with results/r3-checks-1/.

Exact on every value except keys named "seconds" or "written_at". named-tasks.json has no producing script and is
copied by the rerun, so it is compared but counted apart. Also reads the exit codes in rerun/clean-r3/run_clean.log.
Writes results/r3-checks-rerun.json once.

Usage: compare_rerun_r3.py <package_dir>
"""
import json
import os
import re
import sys

SKIP = {"seconds", "written_at"}
FILES = ("content-walk.json", "content-walk-toy.json", "amendment-6-sensitivity.json")


def diff(a, b, path=""):
    if isinstance(a, dict) and isinstance(b, dict):
        out = [f"{path}/{k}: key only on one side" for k in set(a) ^ set(b) if k not in SKIP]
        for k in sorted(set(a) & set(b)):
            if k not in SKIP:
                out += diff(a[k], b[k], f"{path}/{k}")
        return out
    if isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            return [f"{path}: length {len(a)} vs {len(b)}"]
        return [d for i, (x, y) in enumerate(zip(a, b)) for d in diff(x, y, f"{path}[{i}]")]
    return [] if a == b else [f"{path}: {a!r} vs {b!r}"[:300]]


def main():
    pkg = os.path.abspath(sys.argv[1])
    first, again = os.path.join(pkg, "results/r3-checks-1"), os.path.join(pkg, "results/r3-checks-rerun-1")
    per_file = {}
    for f in FILES + ("named-tasks.json",):
        a, b = json.load(open(os.path.join(first, f))), json.load(open(os.path.join(again, f)))
        per_file[f] = diff(a, b)
    log = open(os.path.join(pkg, "rerun/clean-r3/run_clean.log")).read()
    exits = {m.group(1): int(m.group(2)) for m in re.finditer(r"^(\S+) exit (\d+)$", log, re.M)}
    want = ("uv sync", "content_walk", "content_walk_toy", "checks_a6", "validate_dry")
    sync = re.search(r"^uv sync exit (\d+)$", log, re.M)
    if sync:
        exits["uv sync"] = int(sync.group(1))
    missing = [k for k in want if k not in exits]
    vdry = open(os.path.join(pkg, "rerun/clean-r3/validate_dry.log")).read()
    vsum = json.loads(vdry[vdry.index("{"):vdry.rindex("}") + 1])
    differences = sum(len(per_file[f]) for f in FILES)
    matched = differences == 0 and not missing and all(v == 0 for v in exits.values()) and vsum.get("passed") is True
    rec = {"label": "clean rerun of the fix round 3 ruling 2 checks (analysis rerun from stored files; no model call)",
           "compared": "results/r3-checks-rerun-1/ against results/r3-checks-1/, exact except 'seconds' and 'written_at'",
           "environment": "fresh venv from a copy of environment/uv.lock (UV_NO_CACHE=1), env -i, no bytecode cache; rerun/clean-r3/run_clean.sh through prt heavy",
           "matched": matched, "differences": differences, "files_compared": list(FILES),
           "per_file_differences": {f: per_file[f][:20] for f in per_file},
           "named_tasks_note": "named-tasks.json has no producing script; the rerun copies it, so its equality is not evidence",
           "exit_codes": exits, "missing_steps": missing,
           "validator_dry_on_rerun_output": vsum}
    out = os.path.join(pkg, "results/r3-checks-rerun.json")
    with open(out, "x") as f:
        json.dump(rec, f, indent=1)
    print(json.dumps({"matched": matched, "differences": differences, "exit_codes": exits, "validator": vsum.get("checks"),
                      "rejected": vsum.get("rejected")}))
    sys.exit(0 if matched else 1)


if __name__ == "__main__":
    main()
