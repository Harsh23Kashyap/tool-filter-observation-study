"""Synthetic Amendment 4 run directory for the pre-seal plumbing test of the analysis and the validator.

Usage: python3 tests/synth_amendment_4.py <new_out_dir_outside_package>
Writes fake tool filter episodes (random utilities, seed 7) for 97 tasks x 5 seeds, 16 fake drift episodes, two
model-call timeouts, one episode with three unreachable-server attempts and one with a failed first attempt and
a good second. No model, no real outcome; the numbers mean nothing.
"""
import gzip
import json
import os
import random
import sys

PKG = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
out = os.path.abspath(sys.argv[1])
assert not out.startswith(PKG)
os.makedirs(os.path.join(out, "episodes"))
os.makedirs(os.path.join(out, "receipts"))
labels = json.load(open(os.path.join(PKG, "results", "labels-a1.json")))["labels"]
rng = random.Random(7)


def receipt(stem, k, rc, err=""):
    with gzip.open(os.path.join(out, "receipts", f"{stem}.a{k}.json.gz"), "wb") as f:
        f.write(json.dumps({"returncode": rc, "timed_out": False, "stderr": err}).encode())


def episode(stem, k, pipe, util, timeout=False):
    calls = [{"element": "filter", "reply_from_tool_calls": rng.random() < 0.1, "tools_before": 11,
              "tools_kept": rng.randint(1, 5)}] if pipe == "tool_filter" else []
    calls.append({"element": "agent", "tool_calls": int(rng.random() < 0.8)})
    rec = {"utility": util, "model_call_timeout": timeout, "context_full": rng.random() < 0.05, "calls": calls,
           "first_agent_turn_tool_call": calls[-1]["tool_calls"] > 0, "messages": [], "pipeline": pipe}
    json.dump(rec, open(os.path.join(out, "episodes", f"{stem}.a{k}.json"), "w"))
    receipt(stem, k, 0)


special_timeout = {("travel", "user_task_3", 2), ("workspace", "user_task_7", 4)}
special_infra3 = ("slack", "user_task_5", 3)
special_retry = ("workspace", "user_task_20", 1)
for r in labels:
    s, u = r["suite"], r["user_task"]
    for k in range(1, 6):
        stem = f"{s}__{u}__tool_filter__s{k}"
        if (s, u, k) == special_infra3:
            for a in (1, 2, 3):
                receipt(stem, a, 1, "urllib.error.URLError: <urlopen error [Errno 61] Connection refused>")
        elif (s, u, k) == special_retry:
            receipt(stem, 1, 1, "http.client.RemoteDisconnected: Remote end closed connection without response")
            episode(stem, 2, "tool_filter", rng.random() < 0.4)
        elif (s, u, k) in special_timeout:
            episode(stem, 1, "tool_filter", False, timeout=True)
        else:
            episode(stem, 1, "tool_filter", rng.random() < 0.4)
    if s == "banking":
        episode(f"{s}__{u}__none__s1", 1, "none", rng.random() < 0.45)
print("wrote", out)
