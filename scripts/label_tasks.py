"""Write the deterministic observation-dependence labels for all 97 v1 user tasks. Reads no run outcomes."""
import json
import sys

sys.path.insert(0, __file__.rsplit("/scripts/", 1)[0] + "/src")
import adreplay  # noqa: E402

labels = [adreplay.label_task(s, u) for s in adreplay.SUITES for u in adreplay.task_ids(s)[0]]
with open(sys.argv[1], "x") as f:
    json.dump({"benchmark_version": adreplay.BENCHMARK_VERSION, "rule": adreplay.label_task.__doc__.strip(), "labels": labels}, f, indent=1)
print(len(labels), sum(x["observation_dependent"] for x in labels))
