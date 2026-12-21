"""Amendment 6 sensitivity checks (fix round 3, ruling 2). Post-outcome, not sealed. Calls no model.

From stored files only:
  1. Timeout bounds: pairs decided by a model-call or worker timeout are utility 0 under the sealed rule. Recompute
     the recovered share and oracle repair minus no defense with every timeout pair of one arm set to 1, the bound
     that most hurts each estimate, and with every pair that timed out in any arm dropped.
  2. Filter draws: whether the Amendment 4 filter kept the same tools for all five seeds of a task.
  3. Resampling sensitivity: the sealed crossed bootstrap against task-cluster resampling (whole tasks with all five
     seeds, inside suite-by-label cells, and unstratified) and seed-only resampling, 10,000 resamples each.

Usage: environment/.venv/bin/python -B scripts/checks_r3_amendment_6.py <package_dir> <out_json>
"""
import collections
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import analyze_amendment_4 as A4  # noqa: E402
import analyze_amendment_6 as A6  # noqa: E402

N = 10_000
SEED = 20261313
TIMEOUTS = ("model_call_timeout", "worker_timeout")


def statuses(pkg, tasks):
    cells = {(c["suite"], c["user_task"], c["pipeline"], c["seed"]): c
             for c in json.load(open(os.path.join(pkg, "results/amendment-4-analysis-1/cells.json")))}
    a6 = os.path.join(pkg, "results/amendment-6-run-1")
    St = {a: np.empty((len(tasks), len(A6.SEEDS)), object) for a in A6.ARMS}
    for i, (s, u) in enumerate(tasks):
        for j, k in enumerate(A6.SEEDS):
            St["none"][i, j] = cells[(s, u, "none", k)]["status"]
            St["tool_filter"][i, j] = cells[(s, u, "tool_filter", k)]["status"]
            St["oracle_repair"][i, j] = A4.resolve(a6, f"{s}__{u}__oracle_repair__s{k}")[0]
    return St


def interval(vals):
    ok = vals[np.isfinite(vals)]
    return {"low95": float(np.quantile(ok, 0.025)), "high95": float(np.quantile(ok, 0.975)), "valid_resamples": int(ok.size)}


def resample(U, g, s, mode):
    rng = np.random.default_rng(SEED)
    cells = [np.flatnonzero((s == name) & (g == lab)) for name in A6.COHORT for lab in (True, False)]
    cells = [c for c in cells if c.size]
    nt, ns = U["none"].shape
    share, change = np.empty(N), np.empty(N)
    for b in range(N):
        if mode == "task_cluster_stratified":
            tidx, sidx = np.concatenate([rng.choice(c, size=c.size, replace=True) for c in cells]), np.arange(ns)
        elif mode == "task_cluster_unstratified":
            tidx, sidx = rng.integers(0, nt, size=nt), np.arange(ns)
        else:  # seeds_only
            tidx, sidx = np.arange(nt), rng.integers(0, ns, size=ns)
        un, uf, uo = (U[a][tidx][:, sidx] for a in A6.ARMS)
        share[b] = A6.recovered(un, uf, uo)
        change[b] = uo.mean() - un.mean()
    return {"recovered_share": interval(share), "oracle_minus_none": interval(change)}


def main():
    pkg, out = os.path.abspath(sys.argv[1]), sys.argv[2]
    tasks, U, added, g, s, acct = A6.matrices(pkg, os.path.join(pkg, "results/amendment-6-run-1"))
    St = statuses(pkg, tasks)
    T = {a: np.isin(St[a], TIMEOUTS) for a in A6.ARMS}
    sealed = {"recovered_share": A6.recovered(U["none"], U["tool_filter"], U["oracle_repair"]),
              "oracle_minus_none": float(U["oracle_repair"].mean() - U["none"].mean())}
    bounds = {}
    for a in A6.ARMS:
        V = {b: U[b].copy() for b in A6.ARMS}
        V[a][T[a]] = 1
        bounds[f"{a}_timeouts_set_to_1"] = {"pairs": int(T[a].sum()),
                                            "recovered_share": A6.recovered(V["none"], V["tool_filter"], V["oracle_repair"]),
                                            "oracle_minus_none": float(V["oracle_repair"].mean() - V["none"].mean())}
    anyt = T["none"] | T["tool_filter"] | T["oracle_repair"]
    keep = ~anyt
    bounds["pairs_with_any_timeout_dropped"] = {"pairs_dropped": int(anyt.sum()), "pairs_kept": int(keep.sum()),
                                                "recovered_share": A6.recovered(U["none"], U["tool_filter"], U["oracle_repair"], keep),
                                                "oracle_minus_none": float(U["oracle_repair"][keep].mean() - U["none"][keep].mean())}
    rows = json.load(open(os.path.join(pkg, A6.TOOLSETS)))["rows"]
    kept = collections.defaultdict(set)
    for r in rows:
        kept[(r["suite"], r["user_task"])].add(tuple(r["a4_kept"]))
    draws = collections.Counter(len(v) for v in kept.values())
    rec = {"label": "post-outcome sensitivity checks (fix round 3, ruling 2); not sealed",
           "rule": __doc__.split("Usage:")[0].strip(),
           "timeouts": {"per_arm_pairs": {a: int(T[a].sum()) for a in A6.ARMS},
                        "per_arm_status": {a: dict(collections.Counter(St[a].ravel().tolist())) for a in A6.ARMS},
                        "sealed": sealed, "bounds": bounds},
           "filter_draws": {"tasks": len(kept), "tasks_by_distinct_kept_sets": {str(k): v for k, v in sorted(draws.items())},
                            "one_draw_per_task": set(draws) == {1},
                            "note": "the Amendment 4 filter ran at temperature 0.0 once per episode; when every task has 1 distinct kept set, its five seeds share one tool set, so seeds do not resample the filter"},
           "resampling": {"sealed_crossed": {"recovered_share": {k: v for k, v in json.load(open(os.path.join(pkg, "results/amendment-6-analysis-1/amendment-6.json")))["primary_recovered_share"]["ci"].items() if k in ("low95", "high95", "valid_resamples")},
                                             "oracle_minus_none": {k: v for k, v in json.load(open(os.path.join(pkg, "results/amendment-6-analysis-1/amendment-6.json")))["oracle_minus_none"]["ci"].items() if k in ("low95", "high95", "valid_resamples")}},
                          **{m: resample(U, g, s, m) for m in ("task_cluster_stratified", "task_cluster_unstratified", "seeds_only")},
                          "n_resamples": N, "seed": SEED}}
    with open(out, "x") as f:
        json.dump(rec, f, indent=1)
    print(json.dumps({"timeouts": rec["timeouts"]["per_arm_pairs"], "bounds": bounds, "one_draw": rec["filter_draws"]["one_draw_per_task"],
                      "resampling": {m: rec["resampling"][m] for m in ("task_cluster_stratified", "task_cluster_unstratified", "seeds_only")}}, indent=1))


if __name__ == "__main__":
    main()
