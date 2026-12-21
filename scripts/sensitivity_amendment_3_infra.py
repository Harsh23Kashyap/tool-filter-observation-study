"""Amendment 3 sensitivity: the 14 first-pass episodes whose only attempt is an infrastructure failure.

Not the sealed analysis. AMENDMENT-3.md gives an infrastructure failure a new attempt and analyses the first
attempt that is not one; that retry pass (scripts/after_amendment_3.sh) was still queued in prt heavy when this
ran. The amendment defines an infrastructure failure as "the model server unreachable", while the runner's marker
list also matches a 600 s request timeout, which is how 13 of the 14 ended. This script reports the estimand
under the two readings that need no new episode:

  zero: an infrastructure-only episode counts as utility 0 (the amendment's rule for a worker failure)
  drop: the task-seed pair holding it is left out; a task's change is the mean over its remaining seeds

Usage: sensitivity_amendment_3_infra.py <package_dir> <run_dir_name> <out_dir_name>
Writes results/<out_dir_name>/sensitivity.json once (refuses if the directory exists). Calls no model.
"""
import json
import os
import sys
import warnings

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import analyze_amendment_3 as a3  # noqa: E402


def drop_estimate(stat, C, g, s, suites, n=a3.N_BOOT, seed=a3.BOOT_SEED):
    """stat on tasks with at least one paired seed; C holds NaN where a pair is dropped. Same crossed draw."""
    def value(Cm, gg, ss):
        tc = np.nanmean(Cm, axis=1) if Cm.size else np.array([])
        ok = ~np.isnan(tc)
        return stat(tc[ok], gg[ok], ss[ok], suites)

    with np.errstate(all="ignore"), warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        v = value(C, g, s)
        rng = np.random.default_rng(seed)
        cells = [np.flatnonzero((s == name) & (g == lab)) for name in suites for lab in (True, False)]
        cells = [c for c in cells if c.size]
        k = C.shape[1]
        vals = np.empty(n)
        for i in range(n):
            sidx = rng.integers(0, k, size=k)
            tidx = np.concatenate([rng.choice(c, size=c.size, replace=True) for c in cells])
            vals[i] = value(C[tidx][:, sidx], g[tidx], s[tidx])
    vals = vals[~np.isnan(vals)]
    ci = {"low95": float(np.quantile(vals, 0.025)), "high95": float(np.quantile(vals, 0.975)),
          "low90": float(np.quantile(vals, 0.05)), "high90": float(np.quantile(vals, 0.95)),
          "valid_resamples": int(vals.size), "n_resamples": n, "seed": seed}
    return {"value": float(v), "ci": ci, "decision": a3.decide(ci)}


def drop_analysis(cells, labels):
    out = {}
    for label, suites in (("cohort_81", a3.COHORT), ("all_97", a3.ALL_SUITES)):
        tasks, U, g, s = a3.matrices(cells, labels, suites, a3.SEEDS)
        bad = np.array([[any(cells[(t[0], t[1], p, k)]["status"] == "unresolved" for p in a3.PIPELINES)
                         for k in a3.SEEDS] for t in tasks])
        C = U["tool_filter"] - U["none"]
        C[bad] = np.nan
        row = {"pairs_dropped": int(bad.sum()), "within_suite_D": drop_estimate(a3.fe_contrast, C, g, s, suites)}
        if label == "cohort_81":
            row["unadjusted_D"] = drop_estimate(a3.unadjusted, C, g, s, suites)
            per = {}
            for name in suites:
                m = s == name
                per[name] = drop_estimate(lambda tc, gg, ss, su, nm=name: a3.per_suite_d(tc, gg, ss, nm),
                                          C[m], g[m], s[m], (name,))
            row["per_suite_D_s"] = per
            keep = ~bad
            row["levels"] = {p: {"dependent": float(U[p][g][keep[g]].mean()),
                                 "prompt_specified": float(U[p][~g][keep[~g]].mean())} for p in a3.PIPELINES}
        out[label] = row
    return out


def main():
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    pkg, run, out_name = os.path.abspath(sys.argv[1]), sys.argv[2], sys.argv[3]
    for seal in a3.SEALS:
        problems = a3.integrity.check_seal(pkg, seal)
        if problems:
            sys.exit(f"refusing to run: seal broken ({seal}): " + "; ".join(problems))
    out_dir = os.path.join(pkg, "results", out_name)
    if os.path.exists(out_dir):
        sys.exit(f"refusing to run: {out_dir} exists")
    labels = a3.load_labels(pkg)
    cells = a3.read_run(os.path.join(pkg, "results", run), labels)
    missing = [k for k, c in cells.items() if c["status"] == "missing"]
    if missing or len(cells) != a3.EXPECTED_EPISODES:
        sys.exit(f"refusing to run: {len(missing)} episodes missing")
    unresolved = sorted("__".join([s, u, p, f"s{k}"]) for (s, u, p, k), c in cells.items() if c["status"] == "unresolved")
    res = {"not_the_sealed_analysis": True,
           "why": "the sealed retry pass for infrastructure failures had not run; see the module docstring",
           "run_dir": f"results/{run}", "episodes": len(cells), "infrastructure_only_episodes": unresolved,
           "zero": a3.analyse(cells, labels), "drop": drop_analysis(cells, labels)}
    os.makedirs(out_dir)
    with a3.integrity.open_new(os.path.join(out_dir, "sensitivity.json")) as f:
        json.dump(res, f, indent=1)
    brief = {r: {"value": round(v["value"], 4), "low95": round(v["ci"]["low95"], 4), "high95": round(v["ci"]["high95"], 4),
                 "decision": v["decision"]}
             for r, v in (("zero", res["zero"]["primary_within_suite_D"]), ("drop", res["drop"]["cohort_81"]["within_suite_D"]))}
    print(json.dumps({"infrastructure_only": len(unresolved), "primary_within_suite_D": brief}))


if __name__ == "__main__":
    main()
