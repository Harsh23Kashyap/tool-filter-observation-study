"""Synthetic Amendment 7 run directory for the analysis plumbing test (AMENDMENT-7.md Pre-seal checks).

Usage: python3 tests/synth_amendment_7.py <package_dir> <new_tmp_dir>
Random utilities (random.Random(7)) for the 580 stems, one model-call timeout with no episode file and one refused
connection followed by a deciding attempt. The numbers mean nothing.
"""
import gzip
import json
import os
import random
import sys

pkg, out = sys.argv[1], sys.argv[2]
order = json.load(open(os.path.join(pkg, "results/amendment-7-toolsets.json")))["order"]
os.makedirs(os.path.join(out, "episodes"))
os.makedirs(os.path.join(out, "receipts"))
r = random.Random(7)


def receipt(path, rc, stderr="", timed_out=False):
    with gzip.open(path, "wb") as f:
        f.write(json.dumps({"returncode": rc, "stderr": stderr, "timed_out": timed_out}).encode())


for n, (s, u, k, arm) in enumerate(order):
    stem = f"{s}__{u}__{arm}__s{k}"
    a = 1
    if n == 7:
        receipt(os.path.join(out, "receipts", f"{stem}.a1.json.gz"), 1, "urllib.error.URLError: Connection refused")
        a = 2
    if n == 11:
        receipt(os.path.join(out, "receipts", f"{stem}.a1.json.gz"), 1, "TimeoutError: timed out")
        continue
    receipt(os.path.join(out, "receipts", f"{stem}.a{a}.json.gz"), 0)
    with open(os.path.join(out, "episodes", f"{stem}.a{a}.json"), "w") as f:
        json.dump({"utility": r.random() < 0.3, "model_call_timeout": False, "first_agent_turn_tool_call": True, "context_full": False,
                   "offered_exactly_as_sealed": True, "offered_has_all_gt": arm == "oracle_replicate",
                   "offered_lacks_an_added_gt_tool": arm == "placebo"}, f)
with open(os.path.join(out, "screen.json"), "w") as f:
    json.dump({"passed": True}, f)
print(len(order))
