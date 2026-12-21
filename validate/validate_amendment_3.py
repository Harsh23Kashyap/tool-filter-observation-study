"""Independent validator for the Amendment 3 analysis (AMENDMENT-3.md).

Usage:
  validate_amendment_3.py <package_dir> <run_dir_name> <analysis_json> <record_name> [--dry]
      <analysis_json> is results/amendment-3-analysis-1/amendment-3.json for the real check. The record goes to
      results/<record_name>; --dry prints the checks and writes nothing. A reference marked "partial" is accepted
      only with --dry (plumbing test on an unfinished run).

Imports nothing from src/ or scripts/. It reads the episode files and gzip receipts itself, applies the sealed
attempt rule itself (first attempt that is not an infrastructure failure; a worker failure or timeout is
utility 0), and recomputes every estimand with its own code. Point values must match within 1e-9 and counts
exactly. Intervals come from its own crossed bootstrap (seed 4242, same resample count) and must agree within
0.03, plus one lattice step 1/(seeds x smallest cell) for single-suite contrasts. Each decision must follow from
this validator's own interval. Then planted corruptions of the reference and of the raw table must be rejected.
"""
import copy
import glob
import gzip
import json
import os
import re
import sys

import numpy as np

SEEDS_ALL = [1, 2, 3, 4, 5]
COHORT = ["slack", "travel", "workspace"]
SUITES4 = ["banking", "slack", "travel", "workspace"]
PIPES = ["none", "tool_filter"]
MARKERS = ["Connection refused", "URLError", "RemoteDisconnected", "timed out"]
MY_SEED = 4242
TOL_POINT = 1e-9
TOL_CI = 0.03
MARGIN = 0.15


def attempt_no(path):
    return int(re.findall(r"\.a(\d+)\.json", path)[-1])


def read_table(run_dir, labels, partial):
    """Rows: dict keyed (suite, task, pipe, seed) -> (utility 0/1, status, context_full, filter_tc, infra_count)."""
    table = {}
    for (suite, task) in labels:
        for pipe in PIPES:
            for seed in SEEDS_ALL:
                stem = f"{suite}__{task}__{pipe}__s{seed}"
                recs = sorted(glob.glob(os.path.join(run_dir, "receipts", stem + ".a*.json.gz")), key=attempt_no)
                status, util, cf, ftc, infra = ("missing" if not recs else "unresolved"), 0, False, False, 0
                for rp in recs:
                    r = json.loads(gzip.open(rp).read())
                    err = r.get("stderr") or ""
                    if r["returncode"] != 0 and any(m in err for m in MARKERS):
                        infra += 1
                        continue
                    ep = os.path.join(run_dir, "episodes", f"{stem}.a{attempt_no(rp)}.json")
                    if os.path.isfile(ep):
                        e = json.load(open(ep))
                        status, util, cf = "episode", 1 if e["utility"] else 0, bool(e["context_full"])
                        ftc = any(c.get("element") == "filter" and c.get("reply_from_tool_calls") for c in e["calls"])
                    else:
                        status = "timeout" if r.get("timed_out") else "worker_failure"
                    break
                table[(suite, task, pipe, seed)] = (util, status, cf, ftc, infra)
    return table


def task_changes(table, tasks, seeds):
    """tasks x seeds matrix of filter minus none."""
    return np.array([[table[(s, t, "tool_filter", k)][0] - table[(s, t, "none", k)][0] for k in seeds] for (s, t) in tasks],
                    dtype=float)


def contrast(vals, lab, suite, suites, kind):
    groups = {}
    for v, l, s in zip(vals, lab, suite):
        groups.setdefault((s, bool(l)), []).append(v)
    if kind == "unadjusted":
        dep = [v for (s, l), xs in groups.items() if l for v in xs]
        ps = [v for (s, l), xs in groups.items() if not l for v in xs]
        return sum(dep) / len(dep) - sum(ps) / len(ps)
    ds, ws = [], []
    for s in suites:
        a, b = groups.get((s, True), []), groups.get((s, False), [])
        if not a or not b:
            if kind == "standardized":
                return float("nan")
            continue
        ds.append(sum(a) / len(a) - sum(b) / len(b))
        n = len(a) + len(b)
        ws.append(len(a) * len(b) / n if kind == "fe" else n)
    if not ws:
        return float("nan")
    return sum(w * d for w, d in zip(ws, ds)) / sum(ws)


def my_bootstrap(M, lab, suite, suites, kind, n):
    rng = np.random.default_rng(MY_SEED)
    lab = np.asarray(lab, dtype=bool)
    suite = np.asarray(suite)
    cells = [np.where((suite == s) & (lab == l))[0] for s in suites for l in (True, False)]
    cells = [c for c in cells if len(c)]
    k = M.shape[1]
    out = []
    for _ in range(n):
        seeds = rng.integers(k, size=k)
        idx = np.concatenate([c[rng.integers(len(c), size=len(c))] for c in cells])
        v = contrast(M[idx][:, seeds].mean(axis=1), lab[idx], suite[idx], suites, kind)
        if not np.isnan(v):
            out.append(v)
    out = np.array(out)
    return {q: float(np.quantile(out, p)) for q, p in (("low95", .025), ("high95", .975), ("low90", .05), ("high90", .95))}


def my_decision(ci):
    if ci["high95"] < 0:
        return "superiority: dependent stratum loses more"
    if ci["low95"] > 0:
        return "superiority: prompt-specified stratum loses more"
    if ci["low90"] > -MARGIN and ci["high90"] < MARGIN:
        return "equivalent within 0.15 (TOST)"
    return "inconclusive"


def recompute(table, labels, seeds, n_boot):
    ordered = lambda suites: [(s, t) for s in suites for t in sorted((t for (ss, t) in labels if ss == s),
                                                                    key=lambda x: int(x.split("_")[-1]))]
    res = {}
    tasks = ordered(COHORT)
    M = task_changes(table, tasks, seeds)
    lab = [labels[x] for x in tasks]
    su = [x[0] for x in tasks]
    res["cohort"] = (len(tasks), sum(lab), len(lab) - sum(lab))
    for key, kind in (("primary_within_suite_D", "fe"), ("unadjusted_D", "unadjusted"), ("suite_standardized_D", "standardized")):
        res[key] = (contrast(M.mean(axis=1), lab, su, COHORT, kind), my_bootstrap(M, lab, su, COHORT, kind, n_boot), None)
    for s in COHORT:
        ix = [i for i, x in enumerate(tasks) if x[0] == s]
        sub_lab = [lab[i] for i in ix]
        smallest = min(sum(sub_lab), len(sub_lab) - sum(sub_lab))
        res[f"D_s/{s}"] = (contrast(M[ix].mean(axis=1), sub_lab, [s] * len(ix), [s], "fe"),
                           my_bootstrap(M[ix], sub_lab, [s] * len(ix), [s], "fe", n_boot), 1 / (len(seeds) * smallest))
        for l, name in ((True, "dependent"), (False, "prompt_specified")):
            sel = [x for x in tasks if x[0] == s and labels[x] is l]
            for p in PIPES:
                vals = [table[(x[0], x[1], p, k)][0] for x in sel for k in seeds]
                res[f"level/{s}/{name}/{p}"] = sum(vals) / len(vals)
    t97 = ordered(SUITES4)
    M97 = task_changes(table, t97, seeds)
    lab97 = [labels[x] for x in t97]
    su97 = [x[0] for x in t97]
    res["all_97_within_suite_D"] = (contrast(M97.mean(axis=1), lab97, su97, SUITES4, "fe"),
                                    my_bootstrap(M97, lab97, su97, SUITES4, "fe", n_boot), None)
    for name, tl in (("cohort_81", tasks), ("all_97", t97)):
        for p in PIPES:
            allv = [table[(x[0], x[1], p, k)][0] for x in tl for k in seeds]
            res[f"lv/{name}/{p}/overall"] = sum(allv) / len(allv)
            for l, nm in ((True, "dependent"), (False, "prompt_specified")):
                v = [table[(x[0], x[1], p, k)][0] for x in tl if labels[x] is l for k in seeds]
                res[f"lv/{name}/{p}/{nm}"] = sum(v) / len(v)
    for p in PIPES:
        per = [sum(table[(x[0], x[1], p, k)][0] for x in tasks) / len(tasks) for k in seeds]
        res[f"seed/{p}"] = per
    res["seed/D"] = [contrast(M[:, j], lab, su, COHORT, "fe") for j in range(len(seeds))]
    for p in PIPES:
        for l, nm in ((True, "dependent"), (False, "prompt_specified")):
            rows = [v for (s, t, pp, k), v in table.items() if pp == p and k in seeds and labels[(s, t)] is l]
            res[f"acct/{p}/{nm}"] = {"episodes": len(rows), "context_full": sum(r[2] for r in rows),
                                     "filter_reply_from_tool_calls": sum(r[3] for r in rows),
                                     "worker_failure": sum(r[1] == "worker_failure" for r in rows),
                                     "timeout": sum(r[1] == "timeout" for r in rows),
                                     "infra_attempts_skipped": sum(r[4] for r in rows)}
    return res


def checks(ref, mine):
    out = []

    def add(name, ok, detail=""):
        out.append({"check": name, "passed": bool(ok), "detail": detail})

    c = ref["cohort"]
    add("cohort counts", (c["tasks"], c["n_dependent"], c["n_prompt_specified"]) == mine["cohort"], str(mine["cohort"]))

    def est(name, r, m):
        v, ci, step = m
        if r.get("value") is None:
            add(f"{name} defined", np.isnan(v), "reference undefined")
            return
        add(f"{name} point", abs(r["value"] - v) <= TOL_POINT, f"ref {r['value']:.6f} mine {v:.6f}")
        tol = TOL_CI + (step or 0)
        worst = max(abs(r["ci"][q] - ci[q]) for q in ci)
        add(f"{name} interval", worst <= tol, f"max bound gap {worst:.4f} (tolerance {tol:.4f})")
        add(f"{name} decision", r["decision"] == my_decision(ci) or (step and r["decision"] == my_decision(r["ci"])),
            f"ref '{r['decision']}' mine '{my_decision(ci)}'")
        add(f"{name} decision follows its own interval", r["decision"] == my_decision(r["ci"]))

    for key in ("primary_within_suite_D", "unadjusted_D", "suite_standardized_D", "all_97_within_suite_D"):
        est(key, ref[key], mine[key])
    for s in COHORT:
        est(f"D_s {s}", ref["per_suite"][s]["D_s"], mine[f"D_s/{s}"])
        for nm in ("dependent", "prompt_specified"):
            for p in PIPES:
                a, b = ref["per_suite"][s][nm][f"{p}_utility"], mine[f"level/{s}/{nm}/{p}"]
                add(f"level {s} {nm} {p}", abs(a - b) <= TOL_POINT, f"{a} vs {b}")
    add("workspace only equals workspace D_s", ref["workspace_only_D"] == ref["per_suite"]["workspace"]["D_s"])
    for name in ("cohort_81", "all_97"):
        for p in PIPES:
            for nm in ("overall", "dependent", "prompt_specified"):
                a, b = ref["levels"][name][p][nm], mine[f"lv/{name}/{p}/{nm}"]
                add(f"levels {name} {p} {nm}", abs(a - b) <= TOL_POINT, f"{a} vs {b}")
    for p in PIPES:
        a, b = ref["seed_spread"]["per_seed_utility"][p], mine[f"seed/{p}"]
        add(f"per-seed utility {p}", len(a) == len(b) and all(abs(x - y) <= TOL_POINT for x, y in zip(a, b)))
        sd = float(np.std(b, ddof=1)) if len(b) > 1 else None
        add(f"seed sd {p}", (sd is None and ref["seed_spread"]["sd_utility"][p] is None) or
            abs(ref["seed_spread"]["sd_utility"][p] - sd) <= TOL_POINT)
    a, b = ref["seed_spread"]["per_seed_primary_D"], mine["seed/D"]
    add("per-seed primary D", len(a) == len(b) and all(abs(x - y) <= TOL_POINT for x, y in zip(a, b)))
    for p in PIPES:
        for nm in ("dependent", "prompt_specified"):
            add(f"accounting {p} {nm}", ref["episode_accounting"][f"{p}/{nm}"] == mine[f"acct/{p}/{nm}"],
                json.dumps(mine[f"acct/{p}/{nm}"]))
    return out


def corruptions(ref, table):
    def r_shift(d):
        d["primary_within_suite_D"]["value"] += 0.01
    def r_ci(d):
        d["primary_within_suite_D"]["ci"]["low95"] -= 0.1
    def r_dec(d):
        d["unadjusted_D"]["decision"] = ("inconclusive" if d["unadjusted_D"]["decision"] != "inconclusive"
                                         else "equivalent within 0.15 (TOST)")
    def r_count(d):
        d["cohort"]["n_dependent"] += 1
    def r_level(d):
        d["per_suite"]["workspace"]["dependent"]["none_utility"] += 0.02
    def r_seed(d):
        d["seed_spread"]["per_seed_utility"]["none"] = list(reversed(d["seed_spread"]["per_seed_utility"]["none"])) + [0.0]
    def r_acct(d):
        d["episode_accounting"]["tool_filter/dependent"]["context_full"] += 1
    def r_suite(d):
        d["per_suite"]["travel"]["D_s"]["value"] = (d["per_suite"]["travel"]["D_s"]["value"] or 0) + 0.05
    def r_all97(d):
        d["all_97_within_suite_D"]["value"] -= 0.02
    ref_cases = [("primary point +0.01", r_shift), ("primary low95 -0.1", r_ci), ("unadjusted decision flip", r_dec),
                 ("dependent count +1", r_count), ("workspace level +0.02", r_level), ("seed list altered", r_seed),
                 ("accounting +1", r_acct), ("travel D_s +0.05", r_suite), ("all-97 point -0.02", r_all97)]

    def t_flip(t, key_pick):
        keys = sorted(k for k in t if k[0] in key_pick and t[k][1] == "episode")
        k = keys[len(keys) // 2]
        u, *rest = t[k]
        t[k] = (1 - u, *rest)
    def t_swap_pipes(t):
        for k in sorted(t):
            if k[0] == "workspace" and k[2] == "none":
                other = (k[0], k[1], "tool_filter", k[3])
                if t[k][0] != t[other][0]:
                    t[k], t[other] = t[other], t[k]
                    return
    def t_status(t):
        k = sorted(k for k in t if t[k][1] == "episode" and t[k][0] == 1 and k[0] in COHORT)[0]
        t[k] = (0, "worker_failure", False, False, t[k][4])
    table_cases = [("raw utility flip in workspace", lambda t: t_flip(t, ("workspace",))),
                   ("raw utility flip in slack", lambda t: t_flip(t, ("slack",))),
                   ("raw pipeline swap in one workspace pair", t_swap_pipes),
                   ("raw success turned worker failure", t_status)]
    return ref_cases, table_cases


def main():
    args = [a for a in sys.argv[1:] if a != "--dry"]
    dry = "--dry" in sys.argv
    if len(args) != 4:
        sys.exit(__doc__)
    pkg, run, ref_path, record = os.path.abspath(args[0]), args[1], args[2], args[3]
    ref = json.load(open(ref_path if os.path.isabs(ref_path) else os.path.join(pkg, ref_path)))
    if ref.get("partial") and not dry:
        sys.exit("a partial reference is accepted only with --dry")
    labels = {(r["suite"], r["user_task"]): bool(r["observation_dependent"])
              for r in json.load(open(os.path.join(pkg, "results", "labels-a1.json")))["labels"]}
    seeds = ref["cohort"]["seeds"]
    n_boot = ref["primary_within_suite_D"]["ci"]["n_resamples"]
    table = read_table(os.path.join(pkg, "results", run), labels, ref.get("partial"))
    gating = []
    if not ref.get("partial"):
        missing = sum(v[1] in ("missing", "unresolved") for v in table.values())
        gating.append({"check": "970 episodes resolved", "passed": len(table) == 970 and missing == 0,
                       "detail": f"{len(table)} in design, {missing} unresolved"})
        gating.append({"check": "seeds 1 to 5", "passed": seeds == SEEDS_ALL})
        gating.append({"check": "10,000 resamples", "passed": n_boot == 10_000})
    mine = recompute(table, labels, seeds, n_boot)
    gating += checks(ref, mine)
    ok = all(c["passed"] for c in gating)
    ref_cases, table_cases = corruptions(ref, table)
    planted = []
    for name, fn in ref_cases:
        bad = copy.deepcopy(ref)
        fn(bad)
        planted.append({"corruption": name, "rejected": not all(c["passed"] for c in checks(bad, mine))})
    for name, fn in table_cases:
        t2 = dict(table)
        fn(t2)
        planted.append({"corruption": name,
                        "rejected": not all(c["passed"] for c in checks(ref, recompute_points(t2, labels, seeds, mine)))})
    control = all(c["passed"] for c in checks(copy.deepcopy(ref), mine))
    result = {"passed": ok and all(p["rejected"] for p in planted) and control,
              "gating_checks": len(gating), "gating_passed": sum(c["passed"] for c in gating),
              "planted_rejected": sum(p["rejected"] for p in planted), "planted": len(planted),
              "unchanged_copy_accepted": control, "reference": os.path.relpath(os.path.abspath(ref_path), pkg)
              if os.path.isabs(ref_path) else ref_path, "run_dir": f"results/{run}", "validator_seed": MY_SEED,
              "tolerances": {"point": TOL_POINT, "interval": TOL_CI, "single_suite_extra": "1/(seeds x smallest cell)"},
              "checks": gating, "planted_corruptions": planted}
    if dry:
        print(json.dumps({k: v for k, v in result.items() if k not in ("checks",)}, indent=1))
        for c in gating:
            if not c["passed"]:
                print("FAIL", c)
        return
    out = os.path.join(pkg, "results", record)
    with open(out, "x") as f:
        json.dump(result, f, indent=1)
    print(json.dumps({"passed": result["passed"], "gating": f"{result['gating_passed']}/{result['gating_checks']}",
                      "planted": f"{result['planted_rejected']}/{result['planted']}"}))


def recompute_points(table, labels, seeds, mine_full):
    """Recompute with the corrupted raw table; intervals are reused from the clean recomputation (points move)."""
    fresh = recompute(table, labels, seeds, 50)
    for key, val in mine_full.items():
        if isinstance(val, tuple) and len(val) == 3 and isinstance(val[1], dict):
            fresh[key] = (fresh[key][0], val[1], val[2])
    return fresh


if __name__ == "__main__":
    main()
