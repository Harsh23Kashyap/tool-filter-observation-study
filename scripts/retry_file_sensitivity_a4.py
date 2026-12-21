"""Amendment 4 primary D with the one post-seal deciding file's utility set to 0 and to 1 (PANEL_FIXES-2.md ruling 2).

workspace user_task_15, no defense, seed 4: attempt 1 was a refused connection (before the seal), attempt 2 decides
and was written at 18:13:59, after the 17:56:55 seal, so it is not in the reuse manifest. Post-outcome; no model call.
Usage: environment/.venv/bin/python scripts/retry_file_sensitivity_a4.py <package_dir> <out_json_relpath>
"""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__))))
import analyze_amendment_4 as A  # noqa: E402

pkg, rel = os.path.abspath(sys.argv[1]), sys.argv[2]
cells = {(c["suite"], c["user_task"], c["pipeline"], c["seed"]): c
         for c in json.load(open(os.path.join(pkg, "results/amendment-4-analysis-1/cells.json")))}
labels = A.load_labels(os.path.join(pkg, "results/labels-a1.json"))
key = ("workspace", "user_task_15", "none", 4)
out = {"cell": "/".join(map(str, key)), "stored_utility": cells[key]["utility"], "primary_D": {}}
for v in (0, 1):
    c2 = {k: dict(x) for k, x in cells.items()}
    c2[key]["utility"] = v
    _, _, C, g, s = A.matrices(c2, labels, A.COHORT)
    out["primary_D"][f"utility_{v}"] = A.fe_contrast(A.task_means(C), g, s, A.COHORT)
with open(os.path.join(pkg, rel), "x") as f:
    json.dump(out, f, indent=1)
print(json.dumps(out))
