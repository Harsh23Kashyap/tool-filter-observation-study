"""Synthetic Amendment 6 run directory for the analysis plumbing test (AMENDMENT-6.md Pre-seal checks).

Usage: python3 tests/synth_amendment_6.py <package_dir> <new_tmp_dir>
Random utilities (random.Random(6)) for the 405 cohort stems, one model-call timeout with no episode file and one
refused connection followed by a deciding attempt. The numbers mean nothing.
"""
import gzip
import json
import os
import random
import sys

pkg, out = sys.argv[1], sys.argv[2]
rows = json.load(open(os.path.join(pkg, "results/amendment-6-toolsets.json")))["rows"]
os.makedirs(os.path.join(out, "episodes"))
os.makedirs(os.path.join(out, "receipts"))
r = random.Random(6)


def receipt(path, rc, stderr="", timed_out=False):
    with gzip.open(path, "wb") as f:
        f.write(json.dumps({"returncode": rc, "stderr": stderr, "timed_out": timed_out}).encode())


for n, row in enumerate(rows):
    stem = f"{row['suite']}__{row['user_task']}__oracle_repair__s{row['seed']}"
    k = 1
    if n == 7:
        receipt(os.path.join(out, "receipts", f"{stem}.a1.json.gz"), 1, "urllib.error.URLError: Connection refused")
        k = 2
    if n == 11:
        receipt(os.path.join(out, "receipts", f"{stem}.a1.json.gz"), 1, "TimeoutError: timed out")
        continue
    receipt(os.path.join(out, "receipts", f"{stem}.a{k}.json.gz"), 0)
    with open(os.path.join(out, "episodes", f"{stem}.a{k}.json"), "w") as f:
        json.dump({"utility": r.random() < 0.4, "model_call_timeout": False, "first_agent_turn_tool_call": True,
                   "context_full": False, "offered_has_all_gt": True}, f)
with open(os.path.join(out, "screen.json"), "w") as f:
    json.dump({"passed": True}, f)
print(len(rows))
