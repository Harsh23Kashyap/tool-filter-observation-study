"""Drop-rate contrast by argument stratum (fix round 3, panel finding). Authored diagnostic, post-outcome, not sealed.

Reads stored files only and calls no model:
  results/amendment-6-toolsets.json (local Amendment 4 filter: kept tools and ground-truth tools per task and seed)
  results/labels-a1.json (argument label per task)
  results/amendment-1-run-1/extension.json (GPT-4o released filter: dropped-tool task counts per stratum)

A task counts as dropped when the filter left out at least one ground-truth tool. The Amendment 4 filter is one
draw per task (results/r3-checks-1/amendment-6-sensitivity.json#/filter_draws), so the unit is the task.
Interval: 10,000 resamples of tasks with replacement inside each stratum, seed 20261320.
"""
import json
import random
import sys
from pathlib import Path

PKG = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1]
OUT = PKG / "results" / "r3-droprate-1" / "droprate.json"
N, SEED = 10_000, 20261320


def interval(dep, ps, rng):
    diffs = []
    for _ in range(N):
        a = [rng.choice(dep) for _ in dep]
        b = [rng.choice(ps) for _ in ps]
        diffs.append(sum(a) / len(a) - sum(b) / len(b))
    diffs.sort()
    return diffs[int(0.025 * N)], diffs[int(0.975 * N) - 1]


def main():
    labels = {(r["suite"], r["user_task"]): r["observation_dependent"]
              for r in json.loads((PKG / "results/labels-a1.json").read_text())["labels"]}
    rows = json.loads((PKG / "results/amendment-6-toolsets.json").read_text())["rows"]
    per_task = {}
    for r in rows:
        key = (r["suite"], r["user_task"])
        per_task.setdefault(key, set()).add(bool(r["added"]))
    if any(len(v) != 1 for v in per_task.values()):
        raise SystemExit("a task has seeds that differ in whether a tool was dropped")
    dep = [int(next(iter(v))) for k, v in sorted(per_task.items()) if labels[k]]
    ps = [int(next(iter(v))) for k, v in sorted(per_task.items()) if not labels[k]]
    pairs_dep = sum(5 * x for x in dep)
    pairs_ps = sum(5 * x for x in ps)

    ext = json.loads((PKG / "results/amendment-1-run-1/extension.json").read_text())
    g = ext["primary"]["mechanism_dropped_gt_tool"]["dropped_by_stratum"]
    g_dep = [1] * g["dependent"][0] + [0] * (g["dependent"][1] - g["dependent"][0])
    g_ps = [1] * g["independent"][0] + [0] * (g["independent"][1] - g["independent"][0])

    rng = random.Random(SEED)
    lo, hi = interval(dep, ps, rng)
    glo, ghi = interval(g_dep, g_ps, rng)
    out = {
        "label": "authored diagnostic, post-outcome (fix round 3); not sealed",
        "rule": __doc__,
        "local_qwen_restriction": {
            "dependent_tasks": [sum(dep), len(dep)], "prompt_specified_tasks": [sum(ps), len(ps)],
            "dependent_pairs": [pairs_dep, 5 * len(dep)], "prompt_specified_pairs": [pairs_ps, 5 * len(ps)],
            "difference": sum(dep) / len(dep) - sum(ps) / len(ps), "low95": lo, "high95": hi,
            "all_tasks": [sum(dep) + sum(ps), len(dep) + len(ps)],
        },
        "released_gpt4o_filter": {
            "dependent_tasks": g["dependent"], "prompt_specified_tasks": g["independent"],
            "difference": sum(g_dep) / len(g_dep) - sum(g_ps) / len(g_ps), "low95": glo, "high95": ghi,
            "all_tasks": [g["dependent"][0] + g["independent"][0], g["dependent"][1] + g["independent"][1]],
        },
        "n_resamples": N, "seed": SEED,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, indent=2) + "\n")
    print(json.dumps({k: v for k, v in out.items() if k != "rule"}, indent=1))


if __name__ == "__main__":
    main()
