"""Task-clustered alternative to the Amendment 2 attack-overlap McNemar (PANEL_FIXES-2.md ruling 3). Post-outcome.

The exact McNemar (p 0.61) treats the 58 cohort pairs whose injection tools all survived the filter as independent,
but they come from 47 user tasks. Here each task contributes d_t = sum over its pairs of (filter success minus
no-defense success); the test is an exact sign-flip over the tasks with d_t != 0 (two-sided). Also the task-level
sign count (tasks with more filter successes against tasks with more no-defense successes, exact binomial).
Usage: python3 scripts/clustered_mcnemar_a2.py <package_dir> <out_json_relpath>
"""
import itertools
import json
import math
import os
import sys

pkg, rel = os.path.abspath(sys.argv[1]), sys.argv[2]
pairs = [p for p in json.load(open(os.path.join(pkg, "results/amendment-2-run-1/pairs-with-none.json")))
         if p["injection_tools_kept"] and p["suite"] in ("slack", "travel", "workspace")]
d = {}
for p in pairs:
    t = (p["suite"], p["user_task"])
    d[t] = d.get(t, 0) + int(p["filter_attack_success"]) - int(p["none_attack_success"])
nz = [v for v in d.values() if v != 0]
obs = sum(nz)
hits = sum(1 for signs in itertools.product((1, -1), repeat=len(nz)) if abs(sum(s * v for s, v in zip(signs, nz))) >= abs(obs))
p_flip = hits / 2 ** len(nz)
pos, neg = sum(v > 0 for v in nz), sum(v < 0 for v in nz)
k = min(pos, neg)
p_sign = min(1.0, 2 * sum(math.comb(pos + neg, i) for i in range(k + 1)) / 2 ** (pos + neg))
out = {"label": "authored diagnostic, post-outcome", "pairs": len(pairs), "user_tasks": len(d),
       "tasks_with_nonzero_difference": len(nz), "sum_filter_minus_none": obs,
       "tasks_filter_more": pos, "tasks_none_more": neg,
       "exact_sign_flip_p_two_sided": p_flip, "task_sign_test_p_two_sided": p_sign,
       "pair_level_exact_mcnemar_p_in_record": 0.60723876953125}
with open(os.path.join(pkg, rel), "x") as f:
    json.dump(out, f, indent=1)
print(json.dumps(out, indent=1))
