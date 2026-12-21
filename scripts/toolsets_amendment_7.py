"""Tool sets and run order for the Amendment 7 placebo arm (AMENDMENT-7.md), from stored files only. Calls no model.

Pairs: the 290 task-seed pairs of results/amendment-6-toolsets.json in which oracle repair added at least one
ground-truth tool. For each pair, in the order seeds 1 to 5, suites slack, travel, workspace, tasks by number:
  oracle_replicate  offered = the Amendment 6 oracle-repair set (A4 kept plus ground-truth tools), unchanged
  placebo           offered = A4 kept plus k tools drawn from the suite's tools that are neither ground-truth tools
                    of the task nor kept by the filter, k = the number of tools oracle repair added for that pair;
                    drawn with rng.sample over the sorted pool, rng = random.Random(20261219), one draw per pair
  first_arm         which arm runs first for the pair: rng.random() < 0.5 gives placebo first (same rng, after the draw)
Also writes the reuse manifest that hashes every reused file.

Usage: environment/.venv/bin/python -B scripts/toolsets_amendment_7.py <package_dir>
Writes results/amendment-7-toolsets.json and results/amendment-7-reuse-manifest.json (refuses to overwrite).
"""
import json
import os
import random
import sys
import time

sys.path.insert(0, "../../toolkit")
from prt import integrity  # noqa: E402

COHORT = ("slack", "travel", "workspace")
SEEDS = (1, 2, 3, 4, 5)
RNG_SEED = 20261219
REUSED = ("results/amendment-6-toolsets.json", "results/amendment-6-analysis-1/cells.json",
          "results/amendment-6-analysis-1/amendment-6.json", "results/amendment-4-analysis-1/cells.json", "results/labels-a1.json")


def main():
    pkg = os.path.abspath(sys.argv[1])
    from agentdojo.task_suite.load_suites import get_suite
    names = {s: sorted(t.name for t in get_suite("v1", s).tools) for s in COHORT}
    src = {(r["suite"], r["user_task"], r["seed"]): r for r in json.load(open(os.path.join(pkg, REUSED[0])))["rows"]}
    num = lambda u: int(u.rsplit("_", 1)[1])  # noqa: E731
    rng = random.Random(RNG_SEED)
    rows = []
    for k in SEEDS:
        for s in COHORT:
            for u in sorted({uu for (ss, uu, _) in src if ss == s}, key=num):
                r = src[(s, u, k)]
                if not r["added"]:
                    continue
                pool = [n for n in names[s] if n not in r["gt_tools"] and n not in r["a4_kept"]]
                if len(pool) < len(r["added"]):
                    sys.exit(f"pool too small for {s} {u} seed {k}")
                drawn = sorted(rng.sample(pool, len(r["added"])))
                first = "placebo" if rng.random() < 0.5 else "oracle_replicate"
                rows.append({"suite": s, "user_task": u, "seed": k, "a4_kept": r["a4_kept"], "gt_tools": r["gt_tools"],
                             "oracle_added": r["added"], "placebo_added": drawn, "pool_size": len(pool),
                             "offered": {"oracle_replicate": r["offered"], "placebo": sorted(set(r["a4_kept"]) | set(drawn))},
                             "first_arm": first})
    order = []
    for r in rows:
        arms = ("placebo", "oracle_replicate") if r["first_arm"] == "placebo" else ("oracle_replicate", "placebo")
        order += [[r["suite"], r["user_task"], r["seed"], a] for a in arms]
    out = {"written_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "rule": __doc__.split("Usage:")[0].strip(), "rng_seed": RNG_SEED,
           "rows": rows, "order": order,
           "counts": {"pairs": len(rows), "episodes": len(order), "tasks": len({(r["suite"], r["user_task"]) for r in rows}),
                      "mean_offered_oracle": sum(len(r["offered"]["oracle_replicate"]) for r in rows) / len(rows),
                      "mean_offered_placebo": sum(len(r["offered"]["placebo"]) for r in rows) / len(rows),
                      "placebo_first": sum(r["first_arm"] == "placebo" for r in rows),
                      "count_matched": sum(len(r["offered"]["placebo"]) == len(r["offered"]["oracle_replicate"]) for r in rows)}}
    with integrity.open_new(os.path.join(pkg, "results/amendment-7-toolsets.json")) as f:
        json.dump(out, f, indent=1)
    man = {"label": "files reused by AMENDMENT-7.md", "written_at": out["written_at"],
           "files": {rel: integrity.sha256_file(os.path.join(pkg, rel)) for rel in REUSED}}
    with integrity.open_new(os.path.join(pkg, "results/amendment-7-reuse-manifest.json")) as f:
        json.dump(man, f, indent=1)
    print(json.dumps(out["counts"]))


if __name__ == "__main__":
    main()
