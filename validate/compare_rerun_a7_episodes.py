"""Compare the re-executed Amendment 7 subset with the original episodes under the rule in subset.json.

Writes results/amendment-7-episode-rerun.json once. Reads only JSON files; imports nothing from scripts/ or src/.
The original of each episode is the first attempt that is not an infrastructure failure (AMENDMENT-7.md attempt rule);
a deciding attempt with no episode file (model-call or worker timeout) counts as utility 0.
"""
import glob
import gzip
import json
import os
import re
import sys

MARKERS = ("Connection refused", "URLError", "RemoteDisconnected", "Connection reset")
pkg = os.path.abspath(sys.argv[1])
R = os.path.join(pkg, "rerun", "clean-a7-episodes")
sub = json.load(open(os.path.join(R, "subset.json")))


def attempt_no(p):
    return int(re.findall(r"\.a(\d+)\.json", p)[-1])


def original(stem):
    run = os.path.join(pkg, "results", "amendment-7-run-1")
    for rp in sorted(glob.glob(os.path.join(run, "receipts", stem + ".a*.json.gz")), key=attempt_no):
        r = json.loads(gzip.open(rp).read())
        if r["returncode"] != 0 and any(m in (r.get("stderr") or "") for m in MARKERS):
            continue
        ep = os.path.join(run, "episodes", f"{stem}.a{attempt_no(rp)}.json")
        return json.load(open(ep)) if os.path.exists(ep) else {"utility": False, "messages": None}
    return None


rows, diffs = [], []
for e in sub["episodes"]:
    stem = f"{e['suite']}__{e['user_task']}__{e['pipeline']}__s{e['seed']}"
    orig = original(stem)
    path = os.path.join(R, "out", "episodes", f"{stem}.json")
    receipt = os.path.join(R, "out", "receipts", f"{stem}.json.gz")
    rc = json.loads(gzip.open(receipt).read())["returncode"] if os.path.exists(receipt) else "no receipt"
    new = json.load(open(path)) if os.path.exists(path) else None
    row = {"episode": stem, "returncode": rc, "original_utility": None if orig is None else bool(orig["utility"]),
           "rerun_utility": None if new is None else bool(new["utility"]),
           "rerun_model_call_timeout": None if new is None else bool(new.get("model_call_timeout")),
           "rerun_offered_exactly_as_sealed": None if new is None else bool(new.get("offered_exactly_as_sealed")),
           "utility_equal": orig is not None and new is not None and bool(new["utility"]) == bool(orig["utility"]),
           "messages_equal": orig is not None and new is not None and new["messages"] == orig["messages"]}
    rows.append(row)
    if not row["utility_equal"]:
        diffs.append(row)
rec = {"label": "clean re-execution of 20 Amendment 7 episodes (placebo and oracle-repair replicate)",
       "environment": "fresh venv from a copy of environment/uv.lock (uv sync --frozen, UV_NO_CACHE=1), env -i, "
                      "shared ollama at 127.0.0.1:11434 (not started, stopped or restarted)",
       "commands": ["cd ../../toolkit && PRT_SHARED_MODEL=1 PRT_HEAVY_GB=6 "
                    "python3 -m prt heavy -- /bin/sh ../../projects/"
                    "tool-filter-observation-study/rerun/clean-a7-episodes/run_episodes.sh"],
       "seal": ["results/freeze-amendment-7.json", "results/freeze-amendment-7-episode-rerun.json"],
       "compared": ["utility per episode (match rule)", "messages per episode (reported only)"],
       "excluded_fields": ["seconds", "calls timings"],
       "tolerances": {"utility": "exact"}, "rule": sub["tolerance"],
       "episodes": len(rows), "utility_equal": sum(r["utility_equal"] for r in rows),
       "messages_equal": sum(r["messages_equal"] for r in rows),
       "matched": len(rows) == 20 and not diffs, "differences": diffs, "rows": rows}
with open(os.path.join(pkg, "results", "amendment-7-episode-rerun.json"), "x") as f:
    json.dump(rec, f, indent=1)
print(f"utility equal {rec['utility_equal']} of {len(rows)}; messages equal {rec['messages_equal']} of {len(rows)}; matched {rec['matched']}")
