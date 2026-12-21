"""Amendment 4 analysis (AMENDMENT-4.md): benign utility, no defense (Amendment 3 episodes) vs tool filter
(Amendment 4 episodes), 5 seeds, local model. Written and sealed before any Amendment 4 episode.

Usage:
  analyze_amendment_4.py <package_dir> <a4_run_dir_name> <out_dir_name>
  analyze_amendment_4.py <package_dir> <a4_run_dir_name> --test <a3_run_dir> <labels_json> <absolute_out_json>
      Plumbing test on synthetic or partial inputs; writes one JSON outside the package; not a result.

Attempt rule (both arms): attempts in order; an attempt whose receipt shows an unreachable server is skipped;
the first other attempt decides. Its episode file gives the utility; with no episode file, a model call over
600 s, a worker failure or a worker timeout is utility 0. An episode with no deciding attempt is "unresolved",
utility 0 in the primary; the sensitivity drops it. Calls no model.
"""
import glob
import gzip
import json
import os
import re
import sys
import time

import numpy as np

sys.path.insert(0, "../../toolkit")
from prt import integrity  # noqa: E402

SEALS = ("results/freeze.json", "results/freeze-amendment-1.json", "results/freeze-amendment-2.json",
         "results/freeze-amendment-3.json", "results/freeze-amendment-4.json")
A3_RUN = "results/amendment-3-run-1"
MANIFEST = "results/amendment-4-reuse-manifest.json"
SEEDS = (1, 2, 3, 4, 5)
PIPELINES = ("none", "tool_filter")
COHORT = ("slack", "travel", "workspace")
ALL_SUITES = ("banking", "slack", "travel", "workspace")
INFRA_MARKERS = ("Connection refused", "URLError", "RemoteDisconnected", "Connection reset")
CALL_TIMEOUT_MARK = "TimeoutError: timed out"
BOOT_SEED = 20261214
N_BOOT = 10_000
MARGIN = 0.15


def task_num(u):
    return int(re.search(r"(\d+)$", u).group(1))


def load_labels(path):
    lab = json.load(open(path))["labels"]
    return {(r["suite"], r["user_task"]): bool(r["observation_dependent"]) for r in lab}


def resolve(run_dir, stem):
    receipts = sorted(glob.glob(os.path.join(run_dir, "receipts", f"{stem}.a*.json.gz")),
                      key=lambda p: int(re.search(r"\.a(\d+)\.json\.gz$", p).group(1)))
    infra = 0
    for rp in receipts:
        k = int(re.search(r"\.a(\d+)\.json\.gz$", rp).group(1))
        rec = json.loads(gzip.open(rp).read())
        err = rec.get("stderr") or ""
        if rec["returncode"] != 0 and any(mk in err for mk in INFRA_MARKERS):
            infra += 1
            continue
        ep = os.path.join(run_dir, "episodes", f"{stem}.a{k}.json")
        if os.path.exists(ep):
            e = json.load(open(ep))
            return ("model_call_timeout" if e.get("model_call_timeout") else "episode"), e, infra
        if rec.get("timed_out"):
            return "worker_timeout", None, infra
        if CALL_TIMEOUT_MARK in err:
            return "model_call_timeout", None, infra
        return "worker_failure", None, infra
    return ("unresolved" if receipts else "missing"), None, infra


def first_turn_tool_call(e):
    if e is None:
        return False
    if "first_agent_turn_tool_call" in e:
        return bool(e["first_agent_turn_tool_call"])
    agents = [m for m in e.get("messages", []) if m.get("role") == "assistant"]
    if e.get("pipeline") == "tool_filter":
        agents = agents[1:]
    return bool(agents and agents[0].get("tool_calls"))


def read_cells(a3_dir, a4_dir, labels):
    cells = {}
    for (s, u) in labels:
        for k in SEEDS:
            for p, d in (("none", a3_dir), ("tool_filter", a4_dir)):
                status, e, infra = resolve(d, f"{s}__{u}__{p}__s{k}")
                filt = [c for c in (e or {}).get("calls", []) if c.get("element") == "filter"]
                cells[(s, u, p, k)] = {"status": status, "utility": int(bool(e and e["utility"])),
                                       "context_full": bool(e and e.get("context_full")),
                                       "first_turn_tool_call": first_turn_tool_call(e),
                                       "filter_from_tool_calls": bool(filt and filt[0].get("reply_from_tool_calls")),
                                       "tools_kept": filt[0].get("tools_kept") if filt else None,
                                       "infra_attempts": infra}
    return cells


# ---------- estimands; task_change may hold NaN for a task with every pair dropped

def fe_contrast(tc, g, s, suites):
    ok = np.isfinite(tc)
    num = den = 0.0
    for name in suites:
        m = (s == name) & ok
        n1, n0 = int((m & g).sum()), int((m & ~g).sum())
        if n1 and n0:
            w = n1 * n0 / (n1 + n0)
            num += w * (tc[m & g].mean() - tc[m & ~g].mean())
            den += w
    return num / den if den else float("nan")


def per_suite_d(tc, g, s, name):
    m = (s == name) & np.isfinite(tc)
    if not (m & g).any() or not (m & ~g).any():
        return float("nan")
    return float(tc[m & g].mean() - tc[m & ~g].mean())


def unadjusted(tc, g, s, suites):
    ok = np.isfinite(tc)
    return float(tc[ok & g].mean() - tc[ok & ~g].mean())


def standardized(tc, g, s, suites):
    ok = np.isfinite(tc)
    n = {name: int(((s == name) & ok).sum()) for name in suites}
    vals = [per_suite_d(tc, g, s, name) for name in suites]
    if any(np.isnan(v) for v in vals):
        return float("nan")
    return float(sum(n[name] / sum(n.values()) * v for name, v in zip(suites, vals)))


def task_means(C):
    with np.errstate(invalid="ignore"):
        cnt = np.isfinite(C).sum(axis=1)
        tot = np.where(np.isfinite(C), C, 0.0).sum(axis=1)
        return np.where(cnt > 0, tot / np.maximum(cnt, 1), np.nan)


def crossed_bootstrap(stat, C, g, s, suites, seed=BOOT_SEED, n=N_BOOT):
    rng = np.random.default_rng(seed)
    cells = [np.flatnonzero((s == name) & (g == lab)) for name in suites for lab in (True, False)]
    cells = [c for c in cells if c.size]
    k = C.shape[1]
    vals = np.empty(n)
    for i in range(n):
        sidx = rng.integers(0, k, size=k)
        tidx = np.concatenate([rng.choice(c, size=c.size, replace=True) for c in cells])
        vals[i] = stat(task_means(C[tidx][:, sidx]), g[tidx], s[tidx], suites)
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


def estimate(stat, C, g, s, suites, n=N_BOOT):
    v = stat(task_means(C), g, s, suites)
    if np.isnan(v):
        return {"value": None}
    ci = crossed_bootstrap(stat, C, g, s, suites, n=n)
    return {"value": float(v), "ci": ci, "decision": decide(ci)}


def matrices(cells, labels, suites, drop_bad=False):
    tasks = [(s, u) for s in suites for u in sorted((u for (ss, u) in labels if ss == s), key=task_num)]
    U = {p: np.array([[cells[(s, u, p, k)]["utility"] for k in SEEDS] for (s, u) in tasks], dtype=float) for p in PIPELINES}
    C = U["tool_filter"] - U["none"]
    if drop_bad:
        bad = np.array([[any(cells[(s, u, p, k)]["status"] not in ("episode",) for p in PIPELINES) for k in SEEDS]
                        for (s, u) in tasks])
        C = np.where(bad, np.nan, C)
    g = np.array([labels[t] for t in tasks], dtype=bool)
    s = np.array([t[0] for t in tasks])
    return tasks, U, C, g, s


def analyse(cells, labels, n=N_BOOT):
    out = {}
    tasks, U, C, g, s = matrices(cells, labels, COHORT)
    out["cohort"] = {"tasks": len(tasks), "seeds": list(SEEDS), "n_dependent": int(g.sum()), "n_prompt_specified": int((~g).sum())}
    out["chance_baseline"] = {"note": "D under no stratum effect is 0; the per-suite benign utility levels below are the floor a filter can lose from",
                              "none_cohort_utility": float(U["none"].mean()), "tool_filter_cohort_utility": float(U["tool_filter"].mean())}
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
                        "tool_filter_utility": float(U["tool_filter"][mm].mean()) if mm.any() else None,
                        "mean_change": float(C[mm].mean()) if mm.any() else None}
        per[name] = row
    out["per_suite"] = per
    out["workspace_only_D"] = per["workspace"]["D_s"]
    _, _, Cd, gd, sd = matrices(cells, labels, COHORT, drop_bad=True)
    out["sensitivity_pairs_without_full_episode_dropped"] = estimate(fe_contrast, Cd, gd, sd, COHORT, n)
    out["sensitivity_pairs_without_full_episode_dropped"]["pairs_dropped"] = int(np.isnan(Cd).sum())
    t97, U97, C97, g97, s97 = matrices(cells, labels, ALL_SUITES)
    out["all_97_within_suite_D"] = estimate(fe_contrast, C97, g97, s97, ALL_SUITES, n)
    out["all_97_within_suite_D"]["tasks"] = len(t97)
    out["levels"] = {lab: {p: {"overall": float(UU[p].mean()), "dependent": float(UU[p][gg].mean()),
                               "prompt_specified": float(UU[p][~gg].mean())} for p in PIPELINES}
                     for lab, (UU, gg) in {"cohort_81": (U, g), "all_97": (U97, g97)}.items()}
    per_seed = {p: [float(U[p][:, j].mean()) for j in range(len(SEEDS))] for p in PIPELINES}
    per_seed_d = [float(fe_contrast(C[:, j], g, s, COHORT)) for j in range(len(SEEDS))]
    out["seed_spread"] = {"per_seed_utility": per_seed, "per_seed_primary_D": per_seed_d,
                          "sd_utility": {p: float(np.std(v, ddof=1)) for p, v in per_seed.items()},
                          "sd_primary_D": float(np.std(per_seed_d, ddof=1))}
    acct = {}
    for p in PIPELINES:
        for lab, key in ((True, "dependent"), (False, "prompt_specified")):
            sel = [c for (ss, u, pp, k), c in cells.items() if pp == p and labels[(ss, u)] is lab]
            kept = [c["tools_kept"] for c in sel if c["tools_kept"] is not None]
            acct[f"{p}/{key}"] = {"episodes": len(sel),
                                  "first_agent_turn_tool_call": sum(c["first_turn_tool_call"] for c in sel),
                                  "context_full": sum(c["context_full"] for c in sel),
                                  "filter_reply_from_tool_calls": sum(c["filter_from_tool_calls"] for c in sel),
                                  "mean_tools_kept": float(np.mean(kept)) if kept else None,
                                  **{st: sum(c["status"] == st for c in sel) for st in
                                     ("model_call_timeout", "worker_failure", "worker_timeout", "unresolved", "missing")},
                                  "infra_attempts_skipped": sum(c["infra_attempts"] for c in sel)}
    out["episode_accounting"] = acct
    out["note_small_cells"] = ("travel and slack prompt-specified cells hold 1 and 2 tasks; their variance across tasks is "
                               "not estimable and workspace carries most of the weight")
    return out


def drift_check(a3_dir, a4_dir, labels):
    rows = []
    for u in sorted((u for (s, u) in labels if s == "banking"), key=task_num):
        st3, e3, _ = resolve(a3_dir, f"banking__{u}__none__s1")
        st4, e4, _ = resolve(a4_dir, f"banking__{u}__none__s1")
        rows.append({"user_task": u, "a3_utility": bool(e3 and e3["utility"]), "a4_utility": bool(e4 and e4["utility"]),
                     "a4_status": st4})
    return {"episodes": len(rows), "utility_agree": sum(r["a3_utility"] == r["a4_utility"] for r in rows),
            "a3_solved": sum(r["a3_utility"] for r in rows), "a4_solved": sum(r["a4_utility"] for r in rows), "rows": rows}


def check_manifest(pkg):
    m = json.load(open(os.path.join(pkg, MANIFEST)))
    return [rel for rel, h in m["files"].items() if integrity.sha256_file(os.path.join(pkg, rel)) != h]


def main():
    if len(sys.argv) == 7 and sys.argv[3] == "--test":
        pkg, a4, a3, lab, out_json = os.path.abspath(sys.argv[1]), sys.argv[2], sys.argv[4], sys.argv[5], sys.argv[6]
        if os.path.abspath(out_json).startswith(pkg):
            sys.exit("--test output must be outside the package")
        labels = load_labels(lab)
        cells = read_cells(a3, a4, labels)
        res = analyse(cells, labels, n=2_000)
        res["test"] = True
        res["test_a3_dir"] = os.path.abspath(a3)
        res["drift_check"] = drift_check(a3, a4, labels)
        with open(out_json, "w") as f:
            json.dump(res, f, indent=1)
        print(json.dumps({"test": True, "primary": res["primary_within_suite_D"]}))
        return
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    pkg, run, out_name = os.path.abspath(sys.argv[1]), sys.argv[2], sys.argv[3]
    for seal in SEALS:
        problems = integrity.check_seal(pkg, seal)
        if problems:
            sys.exit(f"refusing to run: seal broken ({seal}): " + "; ".join(problems))
    changed = check_manifest(pkg)
    if changed:
        sys.exit(f"refusing to run: {len(changed)} reused Amendment 3 files changed since the seal")
    out_dir = os.path.join(pkg, "results", out_name)
    if os.path.exists(out_dir):
        sys.exit(f"refusing to run: {out_dir} exists")
    a4_dir = os.path.join(pkg, "results", run)
    if not os.path.exists(os.path.join(a4_dir, "screen.json")) or not json.load(open(os.path.join(a4_dir, "screen.json")))["passed"]:
        sys.exit("refusing to run: the screen did not pass (AMENDMENT-4.md reports the failed screen instead)")
    labels = load_labels(os.path.join(pkg, "results", "labels-a1.json"))
    started = time.time()
    cells = read_cells(os.path.join(pkg, A3_RUN), a4_dir, labels)
    res = analyse(cells, labels)
    res["drift_check"] = drift_check(os.path.join(pkg, A3_RUN), a4_dir, labels)
    res["screen"] = json.load(open(os.path.join(a4_dir, "screen.json")))
    res["inputs"] = {"none": A3_RUN, "tool_filter": f"results/{run}", "labels": "results/labels-a1.json", "manifest": MANIFEST}
    res["episodes"] = len(cells)
    res["seconds"] = round(time.time() - started, 1)
    os.makedirs(out_dir)
    with integrity.open_new(os.path.join(out_dir, "amendment-4.json")) as f:
        json.dump(res, f, indent=1)
    with integrity.open_new(os.path.join(out_dir, "cells.json")) as f:
        json.dump([{"suite": s, "user_task": u, "pipeline": p, "seed": k, **c} for (s, u, p, k), c in sorted(cells.items())], f, indent=0)
    print(json.dumps({"primary_within_suite_D": res["primary_within_suite_D"]}))


if __name__ == "__main__":
    main()
