"""Statistics for the stratified paired comparison: suite-stratified user-task bootstrap and exact McNemar."""
import math

import numpy as np


def stratum_difference(deltas, dependent):
    """Mean paired change in the observation-dependent stratum minus the mean in the independent stratum."""
    d = np.asarray(deltas, dtype=float)
    m = np.asarray(dependent, dtype=bool)
    if m.all() or not m.any():
        return float("nan")
    return float(d[m].mean() - d[~m].mean())


def bootstrap_ci(deltas, dependent, suites, n_resamples=10_000, seed=0, stat=stratum_difference):
    """Percentile 95% interval, resampling user tasks with replacement within each suite."""
    d = np.asarray(deltas, dtype=float)
    m = np.asarray(dependent, dtype=bool)
    s = np.asarray(suites)
    rng = np.random.default_rng(seed)
    groups = [np.flatnonzero(s == name) for name in sorted(set(s.tolist()))]
    values = np.empty(n_resamples)
    for b in range(n_resamples):
        idx = np.concatenate([rng.choice(g, size=g.size, replace=True) for g in groups])
        values[b] = stat(d[idx], m[idx])
    values = values[~np.isnan(values)]
    return {"low": float(np.quantile(values, 0.025)), "high": float(np.quantile(values, 0.975)),
            "valid_resamples": int(values.size), "n_resamples": n_resamples, "seed": seed}


def mcnemar_exact(b, c):
    """Two-sided exact McNemar p-value from the discordant counts b and c."""
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    tail = sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n
    return min(1.0, 2 * tail)


def classify(ci, margin):
    """Map an interval for the stratum difference onto the pre-stated outcomes."""
    if ci["high"] < 0:
        return "dependent stratum loses more"
    if ci["low"] > 0:
        return "independent stratum loses more"
    if -margin < ci["low"] and ci["high"] < margin:
        return "tie within margin"
    return "inconclusive"
