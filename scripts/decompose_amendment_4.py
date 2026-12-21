"""Contribution of each suite to the sealed Amendment 4 within-suite D, and D without travel.

Authored diagnostic, post-outcome, arithmetic on the stored per-suite values only (no resampling).
Usage: python3 scripts/decompose_amendment_4.py <package dir>
"""
import json
import os
import sys

pkg = sys.argv[1]
src = os.path.join(pkg, "results/amendment-4-analysis-1/amendment-4.json")
a4 = json.load(open(src))
rows = {}
for suite, cell in a4["per_suite"].items():
    n_dep = cell["dependent"]["tasks"]
    n_ps = cell["prompt_specified"]["tasks"]
    rows[suite] = {"n_dependent": n_dep, "n_prompt_specified": n_ps,
                   "weight": n_dep * n_ps / (n_dep + n_ps), "D_s": cell["D_s"]["value"]}
total = sum(r["weight"] for r in rows.values())
for r in rows.values():
    r["weight_share"] = r["weight"] / total
    r["contribution"] = r["weight"] * r["D_s"] / total
recomputed = sum(r["contribution"] for r in rows.values())
rest = {s: r for s, r in rows.items() if s != "travel"}
w_rest = sum(r["weight"] for r in rest.values())
out = {
    "label": "authored diagnostic, post-outcome; point values only, no interval",
    "source": "results/amendment-4-analysis-1/amendment-4.json",
    "per_suite": rows,
    "primary_D_recomputed": recomputed,
    "primary_D_stored": a4["primary_within_suite_D"]["value"],
    "travel_share_of_primary": rows["travel"]["contribution"] / recomputed,
    "leave_travel_out_D": sum(r["weight"] * r["D_s"] for r in rest.values()) / w_rest,
}
dst = os.path.join(pkg, "results/amendment-4-decomposition-1/decomposition.json")
json.dump(out, open(dst, "w"), indent=1)
print(json.dumps({k: out[k] for k in ("primary_D_recomputed", "primary_D_stored", "travel_share_of_primary", "leave_travel_out_D")}))
print({s: (round(r["weight"], 3), round(r["weight_share"], 3), round(r["contribution"], 4)) for s, r in rows.items()})
