"""Amendment 5 analysis (AMENDMENT-5.md): benign D on the plan-dependence label. Calls no model.

Usage:
  analyze_amendment_5.py run <package_dir> <out_dir_name>
      Checks every seal, computes results/<out>/labels-a5.json with scripts/label_plan_a5.py, then the analysis.
  analyze_amendment_5.py --test <package_dir> <labels_json> <absolute_out_json>
      Plumbing test with a given label file (synthetic labels); writes outside the package; not a result.

Sources: released GPT-4o benign utility per task (results/amendment-1-run-1/per-task.json, none_u0 and filter_u0)
and the local Amendment 4 episodes (results/amendment-4-analysis-1/cells.json, five seeds per task and arm).
D = mean change (tool filter minus no defense) in the plan-dependent stratum minus the plan-fixed stratum.
"""
import json
import os
import subprocess
import sys
import time

import numpy as np

PKG_TOOLKIT = "../../toolkit"
sys.path.insert(0, PKG_TOOLKIT)
from prt import integrity  # noqa: E402

SEALS = ("results/freeze.json", "results/freeze-amendment-1.json", "results/freeze-amendment-2.json",
         "results/freeze-amendment-3.json", "results/freeze-amendment-4.json", "results/freeze-amendment-5.json")
COHORT = ("slack", "travel", "workspace")
ALL = ("banking", "slack", "travel", "workspace")
SEEDS = (1, 2, 3, 4, 5)
MIN_CELL = 5
MARGIN = 0.15
BOOT_SEED = 20261216
CHANCE_SEED = 20261217
N = 10_000
MDD_Z = 2.80
INPUTS = ("results/amendment-1-run-1/per-task.json", "results/amendment-4-analysis-1/cells.json", "results/labels-a1.json")


def decide(ci):
    if ci is None:
        return "not estimable"
    if ci["high95"] < 0:
        return "superiority: plan-dependent stratum loses more"
    if ci["low95"] > 0:
        return "superiority: plan-fixed stratum loses more"
    if -MARGIN < ci["low90"] and ci["high90"] < MARGIN:
        return "inside the preregistered 0.15 band"
    return "inconclusive"


def within(tc, g, s, suites):
    num = den = 0.0
    for name in suites:
        m = s == name
        n1, n0 = int((m & g).sum()), int((m & ~g).sum())
        if n1 and n0:
            w = n1 * n0 / (n1 + n0)
            num += w * (tc[m & g].mean() - tc[m & ~g].mean())
            den += w
    return num / den if den else float("nan")


def pooled(tc, g, s, suites):
    return float(tc[g].mean() - tc[~g].mean()) if g.any() and (~g).any() else float("nan")


def interval(vals):
    vals = vals[np.isfinite(vals)]
    return {"low95": float(np.quantile(vals, 0.025)), "high95": float(np.quantile(vals, 0.975)),
            "low90": float(np.quantile(vals, 0.05)), "high90": float(np.quantile(vals, 0.95)),
            "valid_resamples": int(vals.size), "n_resamples": N, "seed": BOOT_SEED}


def boot(stat, C, g, s, suites, n=N):
    """C is tasks x seeds (released: one column). Tasks drawn inside suite-by-label cells; seeds drawn with
    replacement, the same seed draw for every task (no seed draw with one column)."""
    rng = np.random.default_rng(BOOT_SEED)
    cells = [np.flatnonzero((s == name) & (g == lab)) for name in suites for lab in (True, False)]
    cells = [c for c in cells if c.size]
    k = C.shape[1]
    vals = np.empty(n)
    for i in range(n):
        sidx = rng.integers(0, k, size=k) if k > 1 else np.zeros(1, int)
        tidx = np.concatenate([rng.choice(c, size=c.size, replace=True) for c in cells])
        vals[i] = stat(C[tidx][:, sidx].mean(axis=1), g[tidx], s[tidx], suites)
    return interval(vals)


def chance(tc, g, s, suites, n=N):
    rng = np.random.default_rng(CHANCE_SEED)
    obs = within(tc, g, s, suites)
    null = np.empty(n)
    for i in range(n):
        lab = g.copy()
        for name in suites:
            idx = np.flatnonzero(s == name)
            lab[idx] = rng.permutation(g[idx])
        null[i] = within(tc, lab, s, suites)
    return {"observed_D": float(obs), "null_low95": float(np.quantile(null, 0.025)), "null_high95": float(np.quantile(null, 0.975)),
            "two_sided_p": float((np.sum(np.abs(null) >= abs(obs) - 1e-12) + 1) / (n + 1)), "permutations": n, "seed": CHANCE_SEED}


def mdd(tc, g):
    n1, n0 = int(g.sum()), int((~g).sum())
    sd = float(np.std(tc, ddof=1))
    return {"formula": "2.80 x SD(task change) x sqrt(1/n_plan_dependent + 1/n_plan_fixed), on the estimable suites' tasks",
            "sd_task_change": sd, "n_plan_dependent": n1, "n_plan_fixed": n0, "mdd": MDD_Z * sd * float(np.sqrt(1 / n1 + 1 / n0))}


def source_block(C, none, filt, g, s, suites):
    """Every estimand for one data source and scope. C, none, filt: tasks x seeds."""
    tc = C.mean(axis=1)
    counts = {name: {"plan_dependent": int(((s == name) & g).sum()), "plan_fixed": int(((s == name) & ~g).sum())} for name in suites}
    est = tuple(name for name in suites if counts[name]["plan_dependent"] >= MIN_CELL and counts[name]["plan_fixed"] >= MIN_CELL)
    out = {"counts": counts, "estimable_suites": list(est), "min_cell": MIN_CELL}
    levels = {}
    for name in suites:
        for lab, key in ((True, "plan_dependent"), (False, "plan_fixed")):
            m = (s == name) & (g == lab)
            levels[f"{name}/{key}"] = {"tasks": int(m.sum()), "none_utility": float(none[m].mean()) if m.any() else None,
                                       "tool_filter_utility": float(filt[m].mean()) if m.any() else None,
                                       "mean_change": float(tc[m].mean()) if m.any() else None,
                                       "estimable": name in est}
    out["levels"] = levels
    if not est:
        out["primary_within_suite_D"] = {"value": None, "decision": "not estimable"}
        return out
    m = np.isin(s, est)
    Cm, gm, sm, tcm = C[m], g[m], s[m], tc[m]
    ci = boot(within, Cm, gm, sm, est)
    out["primary_within_suite_D"] = {"value": float(within(tcm, gm, sm, est)), "ci": ci, "decision": decide(ci),
                                     "tasks": int(m.sum())}
    ci = boot(pooled, Cm, gm, sm, est)
    out["unadjusted_D_estimable_suites"] = {"value": pooled(tcm, gm, sm, est), "ci": ci, "decision": decide(ci)}
    per = {}
    for name in est:
        mm = sm == name
        ci = boot(lambda t, gg, ss, su, nm=name: within(t, gg, ss, (nm,)), Cm[mm], gm[mm], sm[mm], (name,))
        per[name] = {"value": float(within(tcm[mm], gm[mm], sm[mm], (name,))), "ci": ci, "decision": decide(ci)}
    out["per_suite_D"] = per
    out["chance_baseline"] = chance(tcm, gm, sm, est)
    out["mdd"] = mdd(tcm, gm)
    return out


def released_matrices(rows, lab, suites):
    rows = [r for r in rows if r["suite"] in suites]
    none = np.array([[r["none_u0"]] for r in rows], float)
    filt = np.array([[r["filter_u0"]] for r in rows], float)
    g = np.array([bool(lab[(r["suite"], r["user_task"])]) for r in rows])
    s = np.array([r["suite"] for r in rows])
    return filt - none, none, filt, g, s


def local_matrices(cells, lab, suites):
    util = {(c["suite"], c["user_task"], c["pipeline"], c["seed"]): c["utility"] for c in cells}
    tasks = sorted({(c["suite"], c["user_task"]) for c in cells if c["suite"] in suites},
                   key=lambda t: (ALL.index(t[0]), int(t[1].rsplit("_", 1)[1])))
    none = np.array([[util[(su, u, "none", k)] for k in SEEDS] for su, u in tasks], float)
    filt = np.array([[util[(su, u, "tool_filter", k)] for k in SEEDS] for su, u in tasks], float)
    g = np.array([bool(lab[t]) for t in tasks])
    s = np.array([t[0] for t in tasks])
    return filt - none, none, filt, g, s


def analyse(pkg, labels_rec):
    rows = json.load(open(os.path.join(pkg, INPUTS[0])))
    cells = json.load(open(os.path.join(pkg, INPUTS[1])))
    a1 = {(r["suite"], r["user_task"]): bool(r["observation_dependent"]) for r in json.load(open(os.path.join(pkg, INPUTS[2])))["labels"]}
    out = {"amendment": "AMENDMENT-5.md", "inputs": {rel: integrity.sha256_file(os.path.join(pkg, rel)) for rel in INPUTS}}
    for key in ("plan_dependent", "set_dependent"):
        lab = {(r["suite"], r["user_task"]): bool(r[key]) for r in labels_rec["labels"]}
        block = {}
        for src, fn, data in (("released_gpt4o", released_matrices, rows), ("local_amendment_4", local_matrices, cells)):
            for scope, suites in (("cohort_81", COHORT), ("all_97", ALL)):
                block[f"{src}/{scope}"] = source_block(*fn(data, lab, suites), suites)
        named = sorted(f"{s}/{u}" for (s, u), v in lab.items() if v)
        cross = {f"{'plan' if p else 'fixed'}/{'argument_dependent' if a else 'prompt_specified'}":
                 sum(1 for t in lab if lab[t] is p and a1[t] is a) for p in (True, False) for a in (True, False)}
        out[key] = {"named_count": len(named), "tasks": len(lab), "named": named,
                    "cross_tab_with_labels_a1": cross, "estimates": block}
    out["primary"] = {"label": "plan_dependent", "released": out["plan_dependent"]["estimates"]["released_gpt4o/cohort_81"]["primary_within_suite_D"],
                      "local": out["plan_dependent"]["estimates"]["local_amendment_4/cohort_81"]["primary_within_suite_D"]}
    return out


def main():
    if len(sys.argv) == 5 and sys.argv[1] == "--test":
        pkg, lab_path, out_json = os.path.abspath(sys.argv[2]), sys.argv[3], sys.argv[4]
        if os.path.abspath(out_json).startswith(pkg):
            sys.exit("--test output must be outside the package")
        res = analyse(pkg, json.load(open(lab_path)))
        res["test"] = True
        with open(out_json, "w") as f:
            json.dump(res, f, indent=1)
        print(json.dumps({"test": True, "primary": res["primary"]}))
        return
    if len(sys.argv) != 4 or sys.argv[1] != "run":
        sys.exit(__doc__)
    pkg, name = os.path.abspath(sys.argv[2]), sys.argv[3]
    for seal in SEALS:
        if not os.path.exists(os.path.join(pkg, seal)):
            sys.exit(f"refusing to run: no seal at {seal}")
        problems = integrity.check_seal(pkg, seal)
        if problems:
            sys.exit(f"refusing to run: seal broken ({seal}): " + "; ".join(problems))
    out_dir = os.path.join(pkg, "results", name)
    if os.path.exists(out_dir):
        sys.exit(f"refusing to run: {out_dir} exists")
    os.makedirs(out_dir)
    prog = os.path.join(out_dir, "progress.jsonl")
    integrity.append_progress(prog, {"t": time.time(), "event": "start", "pid": os.getpid()})
    t0 = time.time()
    lab_path = os.path.join(out_dir, "labels-a5.json")
    subprocess.run([sys.executable, "-B", os.path.join(pkg, "scripts", "label_plan_a5.py"), lab_path], check=True, cwd=pkg)
    integrity.append_progress(prog, {"t": time.time(), "event": "labels written", "seconds": round(time.time() - t0, 1)})
    res = analyse(pkg, json.load(open(lab_path)))
    res["labels_file"] = os.path.relpath(lab_path, pkg)
    res["labels_sha256"] = integrity.sha256_file(lab_path)
    res["seconds"] = round(time.time() - t0, 1)
    with integrity.open_new(os.path.join(out_dir, "amendment-5.json")) as f:
        json.dump(res, f, indent=1)
    integrity.append_progress(prog, {"t": time.time(), "event": "finished", "seconds": res["seconds"]})
    print(json.dumps({"named": res["plan_dependent"]["named_count"], "primary": res["primary"]}, indent=1))


if __name__ == "__main__":
    main()
