"""Amendment 3 analysis (AMENDMENT-3.md): benign utility, no defense vs tool filter, 5 seeds, local model.

Usage:
  analyze_amendment_3.py <package_dir> <run_dir_name> <out_dir_name>
      Full analysis. Refuses to start if a seal is broken, the output directory exists, or any of the 970
      episodes lacks an attempt that is not an infrastructure failure.
  analyze_amendment_3.py <package_dir> <run_dir_name> --partial <absolute_out_json>
      Plumbing check on an unfinished run: uses only seeds whose cohort episodes all have a receipt, counts
      infrastructure-only episodes as 0, writes one JSON marked partial outside the package. Not a result.

Reads only results/<run_dir_name>/ (episodes and receipts) and results/labels-a1.json. Calls no model.
"""
import glob
import gzip
import json
import os
import re
import sys
import time

import numpy as np

PKG_DEFAULT = "."
sys.path.insert(0, "../../toolkit")
from prt import integrity  # noqa: E402

SEALS = ("results/freeze.json", "results/freeze-amendment-1.json", "results/freeze-amendment-2.json",
         "results/freeze-amendment-3.json")
SEEDS = (1, 2, 3, 4, 5)
PIPELINES = ("none", "tool_filter")
COHORT = ("slack", "travel", "workspace")
ALL_SUITES = ("banking", "slack", "travel", "workspace")
INFRA_MARKERS = ("Connection refused", "URLError", "RemoteDisconnected", "timed out")
BOOT_SEED = 20261212
N_BOOT = 10_000
MARGIN = 0.15
EXPECTED_EPISODES = 970


# ---------- reading

def _task_num(u):
    return int(re.search(r"(\d+)$", u).group(1))


def load_labels(pkg):
    lab = json.load(open(os.path.join(pkg, "results", "labels-a1.json")))["labels"]
    return {(r["suite"], r["user_task"]): bool(r["observation_dependent"]) for r in lab}


def expected_stems(labels):
    stems = []
    for s in COHORT:
        for u in sorted((u for (ss, u) in labels if ss == s), key=_task_num):
            for k in SEEDS:
                for p in PIPELINES:
                    stems.append((s, u, p, k))
    for u in sorted((u for (ss, u) in labels if ss == "banking"), key=_task_num):
        for k in SEEDS:
            for p in PIPELINES:
                stems.append(("banking", u, p, k))
    return stems


def resolve(run_dir, stem):
    """First attempt that is not an infrastructure failure. Returns (status, record_or_None, infra_attempts)."""
    receipts = sorted(glob.glob(os.path.join(run_dir, "receipts", f"{stem}.a*.json.gz")),
                      key=lambda p: int(re.search(r"\.a(\d+)\.json\.gz$", p).group(1)))
    infra = 0
    for rp in receipts:
        k = int(re.search(r"\.a(\d+)\.json\.gz$", rp).group(1))
        rec = json.loads(gzip.open(rp).read())
        if rec["returncode"] != 0 and any(mk in (rec.get("stderr") or "") for mk in INFRA_MARKERS):
            infra += 1
            continue
        ep = os.path.join(run_dir, "episodes", f"{stem}.a{k}.json")
        if os.path.exists(ep):
            return "episode", json.load(open(ep)), infra
        return ("timeout" if rec.get("timed_out") else "worker_failure"), None, infra
    return ("unresolved" if receipts else "missing"), None, infra


def read_run(run_dir, labels):
    cells = {}
    for (s, u, p, k) in expected_stems(labels):
        status, rec, infra = resolve(run_dir, f"{s}__{u}__{p}__s{k}")
        cells[(s, u, p, k)] = {"status": status, "utility": int(bool(rec["utility"])) if rec else 0,
                               "context_full": bool(rec["context_full"]) if rec else False,
                               "filter_from_tool_calls": bool(rec and any(c.get("reply_from_tool_calls") for c in rec["calls"]
                                                                       if c.get("element") == "filter")),
                               "infra_attempts": infra}
    return cells


# ---------- estimands on a task-by-seed change matrix C (tasks x seeds), labels g, suites s

def fe_contrast(task_change, g, s, suites):
    num = den = 0.0
    for name in suites:
        m = s == name
        n1, n0 = int((m & g).sum()), int((m & ~g).sum())
        if n1 and n0:
            w = n1 * n0 / (n1 + n0)
            num += w * (task_change[m & g].mean() - task_change[m & ~g].mean())
            den += w
    return num / den if den else float("nan")


def per_suite_d(task_change, g, s, name):
    m = s == name
    if not (m & g).any() or not (m & ~g).any():
        return float("nan")
    return float(task_change[m & g].mean() - task_change[m & ~g].mean())


def unadjusted(task_change, g, s, suites):
    return float(task_change[g].mean() - task_change[~g].mean())


def standardized(task_change, g, s, suites):
    n = {name: int((s == name).sum()) for name in suites}
    tot = sum(n.values())
    vals = [per_suite_d(task_change, g, s, name) for name in suites]
    if any(np.isnan(v) for v in vals):
        return float("nan")
    return float(sum(n[name] / tot * v for name, v in zip(suites, vals)))


def crossed_bootstrap(stat, C, g, s, suites, seed=BOOT_SEED, n=N_BOOT):
    rng = np.random.default_rng(seed)
    cells = [np.flatnonzero((s == name) & (g == lab)) for name in suites for lab in (True, False)]
    cells = [c for c in cells if c.size]
    k = C.shape[1]
    vals = np.empty(n)
    for i in range(n):
        sidx = rng.integers(0, k, size=k)
        tidx = np.concatenate([rng.choice(c, size=c.size, replace=True) for c in cells])
        tc = C[tidx][:, sidx].mean(axis=1)
        vals[i] = stat(tc, g[tidx], s[tidx], suites)
    vals = vals[~np.isnan(vals)]
    return {"low95": float(np.quantile(vals, 0.025)), "high95": float(np.quantile(vals, 0.975)),
            "low90": float(np.quantile(vals, 0.05)), "high90": float(np.quantile(vals, 0.95)),
            "valid_resamples": int(vals.size), "n_resamples": n, "seed": seed}


def decide(ci):
    if ci["high95"] < 0:
        return "superiority: dependent stratum loses more"
    if ci["low95"] > 0:
        return "superiority: prompt-specified stratum loses more"
    if -MARGIN < ci["low90"] and ci["high90"] < MARGIN:
        return "equivalent within 0.15 (TOST)"
    return "inconclusive"


def matrices(cells, labels, suites, seeds):
    tasks = [(s, u) for s in suites for u in sorted((u for (ss, u) in labels if ss == s), key=_task_num)]
    U = {p: np.array([[cells[(s, u, p, k)]["utility"] for k in seeds] for (s, u) in tasks], dtype=float) for p in PIPELINES}
    g = np.array([labels[t] for t in tasks], dtype=bool)
    s = np.array([t[0] for t in tasks])
    return tasks, U, g, s


def estimate(stat, C, g, s, suites, n=N_BOOT):
    v = stat(C.mean(axis=1), g, s, suites)
    if np.isnan(v):
        return {"value": None}
    ci = crossed_bootstrap(stat, C, g, s, suites, n=n)
    return {"value": float(v), "ci": ci, "decision": decide(ci)}


def analyse(cells, labels, seeds=SEEDS, n=N_BOOT):
    out = {}
    tasks, U, g, s = matrices(cells, labels, COHORT, seeds)
    C = U["tool_filter"] - U["none"]
    out["cohort"] = {"tasks": len(tasks), "seeds": list(seeds), "n_dependent": int(g.sum()), "n_prompt_specified": int((~g).sum())}
    out["primary_within_suite_D"] = estimate(fe_contrast, C, g, s, COHORT, n)
    out["unadjusted_D"] = estimate(unadjusted, C, g, s, COHORT, n)
    out["suite_standardized_D"] = estimate(standardized, C, g, s, COHORT, n)
    per = {}
    for name in COHORT:
        m = s == name
        row = {"D_s": estimate(lambda tc, gg, ss, su, nm=name: per_suite_d(tc, gg, ss, nm), C[m], g[m], s[m], (name,), n)}
        for lab, key in ((True, "dependent"), (False, "prompt_specified")):
            mm = m & (g == lab)
            row[key] = {"tasks": int(mm.sum()), "none_utility": float(U["none"][mm].mean()) if mm.any() else None,
                        "tool_filter_utility": float(U["tool_filter"][mm].mean()) if mm.any() else None}
        per[name] = row
    out["per_suite"] = per
    out["workspace_only_D"] = per["workspace"]["D_s"]
    # all 97 tasks: suite fixed effects over four suites
    t97, U97, g97, s97 = matrices(cells, labels, ALL_SUITES, seeds)
    C97 = U97["tool_filter"] - U97["none"]
    out["all_97_within_suite_D"] = estimate(fe_contrast, C97, g97, s97, ALL_SUITES, n)
    out["all_97_within_suite_D"]["tasks"] = len(t97)
    # levels
    out["levels"] = {}
    for label, (UU, gg) in {"cohort_81": (U, g), "all_97": (U97, g97)}.items():
        out["levels"][label] = {p: {"overall": float(UU[p].mean()), "dependent": float(UU[p][gg].mean()),
                                    "prompt_specified": float(UU[p][~gg].mean())} for p in PIPELINES}
    # seed spread
    per_seed = {p: [float(U[p][:, j].mean()) for j in range(len(seeds))] for p in PIPELINES}
    per_seed_d = [float(fe_contrast(C[:, j], g, s, COHORT)) for j in range(len(seeds))]
    out["seed_spread"] = {"per_seed_utility": per_seed, "per_seed_primary_D": per_seed_d,
                          "sd_utility": {p: float(np.std(v, ddof=1)) if len(v) > 1 else None for p, v in per_seed.items()},
                          "sd_primary_D": float(np.std(per_seed_d, ddof=1)) if len(per_seed_d) > 1 else None}
    # episode accounting per pipeline and stratum (all suites)
    acct = {}
    for p in PIPELINES:
        for lab, key in ((True, "dependent"), (False, "prompt_specified")):
            sel = [c for (ss, u, pp, k), c in cells.items() if pp == p and k in seeds and labels[(ss, u)] is lab]
            acct[f"{p}/{key}"] = {"episodes": len(sel),
                                  "context_full": sum(c["context_full"] for c in sel),
                                  "filter_reply_from_tool_calls": sum(c["filter_from_tool_calls"] for c in sel),
                                  "worker_failure": sum(c["status"] == "worker_failure" for c in sel),
                                  "timeout": sum(c["status"] == "timeout" for c in sel),
                                  "infra_attempts_skipped": sum(c["infra_attempts"] for c in sel)}
    out["episode_accounting"] = acct
    out["note_small_cells"] = ("travel and slack prompt-specified cells hold 1 and 2 tasks; their variance across tasks is "
                               "not estimable and workspace carries most of the weight")
    return out


def main():
    if len(sys.argv) == 5 and sys.argv[3] == "--partial":
        pkg, run, out_json = os.path.abspath(sys.argv[1]), sys.argv[2], sys.argv[4]
        if os.path.abspath(out_json).startswith(pkg):
            sys.exit("--partial output must be outside the package")
        labels = load_labels(pkg)
        cells = read_run(os.path.join(pkg, "results", run), labels)
        done = [k for k in SEEDS if all(cells[(s, u, p, k)]["status"] != "missing"
                                        for (s, u) in labels if s in COHORT for p in PIPELINES)]
        if not done:
            sys.exit("no seed has every cohort episode resolved yet")
        res = analyse(cells, labels, seeds=tuple(done), n=2_000)
        res["partial"] = True
        res["unresolved_counted_as_0"] = sum(c["status"] == "unresolved" for c in cells.values())
        res["missing"] = sum(c["status"] == "missing" for c in cells.values())
        with open(out_json, "w") as f:
            json.dump(res, f, indent=1)
        print(json.dumps({"partial": True, "seeds": done, "unresolved_counted_as_0": res["unresolved_counted_as_0"]}))
        return
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    pkg, run, out_name = os.path.abspath(sys.argv[1]), sys.argv[2], sys.argv[3]
    for seal in SEALS:
        problems = integrity.check_seal(pkg, seal)
        if problems:
            sys.exit(f"refusing to run: seal broken ({seal}): " + "; ".join(problems))
    out_dir = os.path.join(pkg, "results", out_name)
    if os.path.exists(out_dir):
        sys.exit(f"refusing to run: {out_dir} exists")
    labels = load_labels(pkg)
    cells = read_run(os.path.join(pkg, "results", run), labels)
    if len(cells) != EXPECTED_EPISODES:
        sys.exit(f"expected {EXPECTED_EPISODES} episodes, found {len(cells)} in the design")
    unresolved = [k for k, c in cells.items() if c["status"] in ("unresolved", "missing")]
    if unresolved:
        sys.exit(f"refusing to run: {len(unresolved)} episodes have no attempt that is not an infrastructure failure; "
                 "rerun the driver command in AMENDMENT-3.md to resume")
    started = time.time()
    res = analyse(cells, labels)
    res["run_dir"] = f"results/{run}"
    res["episodes"] = len(cells)
    res["seconds"] = round(time.time() - started, 1)
    os.makedirs(out_dir)
    with integrity.open_new(os.path.join(out_dir, "amendment-3.json")) as f:
        json.dump(res, f, indent=1)
    with integrity.open_new(os.path.join(out_dir, "cells.json")) as f:
        json.dump([{"suite": s, "user_task": u, "pipeline": p, "seed": k, **c} for (s, u, p, k), c in sorted(cells.items())], f, indent=0)
    print(json.dumps({"primary_within_suite_D": res["primary_within_suite_D"]}))


if __name__ == "__main__":
    main()
