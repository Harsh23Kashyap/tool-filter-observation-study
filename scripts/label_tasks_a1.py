"""Amendment 1 labels for all 97 v1 user tasks (corrected string match, AMENDMENT-1.md). Reads no run outcomes.

Usage: label_tasks_a1.py <output.json>
"""
import json
import sys

sys.path.insert(0, __file__.rsplit("/scripts/", 1)[0] + "/src")
import adreplay  # noqa: E402
import amend1  # noqa: E402

label_task = amend1.apply_label_fix()
labels = [label_task(s, u) for s in adreplay.SUITES for u in adreplay.task_ids(s)[0]]
rule = adreplay.label_task.__doc__.strip() + " Amendment 1: a string also matches the output text with YAML's doubled apostrophe read as one."
with open(sys.argv[1], "x") as f:
    json.dump({"benchmark_version": adreplay.BENCHMARK_VERSION, "amendment": "AMENDMENT-1.md", "rule": rule, "labels": labels}, f, indent=1)
print(len(labels), sum(x["observation_dependent"] for x in labels))
