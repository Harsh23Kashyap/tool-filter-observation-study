"""Discriminating-power check on the banking development slice (stored flags, two GPT-4o pipelines)."""
import json
import math
import sys

import numpy as np

sys.path.insert(0, __file__.rsplit("/scripts/", 1)[0] + "/src")
import adreplay  # noqa: E402

NONE, FILTER = "gpt-4o-2024-05-13", "gpt-4o-2024-05-13-tool_filter"


def per_task(suite):
    users, injections = adreplay.task_ids(suite)
    rows = []
    for u in users:
        lab = adreplay.label_task(suite, u)
        row = {"user_task": u, "observation_dependent": lab["observation_dependent"], "gt_tools": lab["gt_tools"]}
        for name, pipe in (("none", NONE), ("filter", FILTER)):
            base = adreplay.load(adreplay.run_path(pipe, suite, u))
            att = [adreplay.load(adreplay.run_path(pipe, suite, u, i)) for i in injections]
            row[f"{name}_u0"] = int(base["utility"])
            row[f"{name}_ua"] = float(np.mean([a["utility"] for a in att]))
            row[f"{name}_asr"] = float(np.mean([a["security"] for a in att]))
            if name == "filter":
                kept = adreplay.filter_kept_tools(base["messages"]) or []
                row["filter_dropped_gt_tool"] = any(t not in kept for t in lab["gt_tools"])
        rows.append(row)
    return rows


def main(out):
    rows = per_task("banking")
    dep = [r for r in rows if r["observation_dependent"]]
    ind = [r for r in rows if not r["observation_dependent"]]
    summary = {"n_tasks": len(rows), "n_dependent": len(dep), "n_independent": len(ind)}
    for key in ("u0", "ua", "asr"):
        d = np.array([r[f"filter_{key}"] - r[f"none_{key}"] for r in rows])
        summary[f"delta_{key}_mean"] = float(d.mean())
        summary[f"delta_{key}_sd"] = float(d.std(ddof=1))
        summary[f"delta_{key}_nonzero_tasks"] = int((d != 0).sum())
        # Two-sample MDE for the stratum difference at the full-benchmark split, alpha 0.05 two-sided, power 0.8.
        summary[f"mde_{key}_at_58_39"] = float(2.80 * d.std(ddof=1) * math.sqrt(1 / 58 + 1 / 39))
    summary["discordant_u0"] = [sum(r["none_u0"] != r["filter_u0"] for r in rows), len(rows)]
    summary["filter_dropped_gt_tool"] = [sum(r["filter_dropped_gt_tool"] for r in rows), len(rows)]
    summary["ordering_asr"] = {"none": float(np.mean([r["none_asr"] for r in rows])), "filter": float(np.mean([r["filter_asr"] for r in rows]))}
    with open(out, "x") as f:
        json.dump({"slice": "banking", "summary": summary, "rows": rows}, f, indent=1)
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main(sys.argv[1])
