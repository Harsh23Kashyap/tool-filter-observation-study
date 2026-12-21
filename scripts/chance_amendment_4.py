"""Chance baseline for the Amendment 4 primary estimand (authored diagnostic, written after the result).

Shuffles the observation-dependence labels inside each cohort suite, keeping each suite's label counts, and
recomputes the within-suite D (weights n_dep n_ps / n) on the task means of results/amendment-4-analysis-1/cells.json.
Reports the null 95% range and a two-sided p. Calls no model.

Usage: chance_amendment_4.py <package_dir> <out_dir_name>
"""
import json
import os
import sys

import numpy as np

COHORT = ("slack", "travel", "workspace")
SEEDS = (1, 2, 3, 4, 5)
N_PERM = 10_000
PERM_SEED = 4244


def main():
    pkg, out_name = sys.argv[1], sys.argv[2]
    cells = json.load(open(os.path.join(pkg, "results/amendment-4-analysis-1/cells.json")))
    labels = {(r["suite"], r["user_task"]): bool(r["observation_dependent"])
              for r in json.load(open(os.path.join(pkg, "results/labels-a1.json")))["labels"]}
    util = {(c["suite"], c["user_task"], c["pipeline"], c["seed"]): c["utility"] for c in cells}
    tasks = sorted({(s, u) for (s, u) in labels if s in COHORT})
    change = np.array([np.mean([util[(s, u, "tool_filter", k)] - util[(s, u, "none", k)] for k in SEEDS])
                       for (s, u) in tasks])
    suite = np.array([s for s, _ in tasks])
    g = np.array([labels[t] for t in tasks])

    def within_suite_d(lab):
        num = den = 0.0
        for name in COHORT:
            m = suite == name
            n1, n0 = int((m & lab).sum()), int((m & ~lab).sum())
            w = n1 * n0 / (n1 + n0)
            num += w * (change[m & lab].mean() - change[m & ~lab].mean())
            den += w
        return num / den

    observed = within_suite_d(g)
    rng = np.random.default_rng(PERM_SEED)
    null = np.empty(N_PERM)
    for i in range(N_PERM):
        lab = g.copy()
        for name in COHORT:
            idx = np.flatnonzero(suite == name)
            lab[idx] = rng.permutation(g[idx])
        null[i] = within_suite_d(lab)
    p = float((np.sum(np.abs(null) >= abs(observed) - 1e-12) + 1) / (N_PERM + 1))
    out = {"label": "authored diagnostic, written after the Amendment 4 result was known",
           "estimand": "within-suite D, weights n_dep n_ps / n, task means over seeds 1 to 5",
           "tasks": len(tasks), "dependent": int(g.sum()), "prompt_specified": int((~g).sum()),
           "observed_D": float(observed), "permutations": N_PERM, "seed": PERM_SEED,
           "null_low95": float(np.quantile(null, 0.025)), "null_high95": float(np.quantile(null, 0.975)),
           "null_mean": float(null.mean()), "two_sided_p": p,
           "distinct_null_values": int(np.unique(np.round(null, 12)).size)}
    os.makedirs(os.path.join(pkg, "results", out_name), exist_ok=True)
    with open(os.path.join(pkg, "results", out_name, "chance.json"), "w") as f:
        json.dump(out, f, indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
