"""Amendment 2 runner (AMENDMENT-2.md): post-outcome analysis of the released traces. No model is called.

Usage: run_amendment_2.py <package_dir> <out_dir_name>
Refuses to start if any of the three seals is broken or the output directory exists.
"""
import itertools
import json
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import run_extension as sealed  # noqa: E402  (adds src/ and the toolkit to sys.path)
import adreplay  # noqa: E402
import amend1  # noqa: E402
import analysis  # noqa: E402
from prt import integrity  # noqa: E402
from agentdojo.agent_pipeline.tool_execution import tool_result_to_str  # noqa: E402
from agentdojo.functions_runtime import FunctionsRuntime  # noqa: E402

SEALS = ("results/freeze.json", "results/freeze-amendment-1.json", "results/freeze-amendment-2.json")
A1 = "results/amendment-1-run-1"
SEED = 20261209
N = 10_000
MARGIN = 0.15
WEIGHTS = {"slack": 21 / 81, "travel": 20 / 81, "workspace": 40 / 81}
OUT = None


def progress(step, **kw):
    integrity.append_progress(os.path.join(OUT, "progress.jsonl"), {"t": time.time(), "step": step, **kw})


# ---------- estimands on per-task vectors: d (paired change), g (label), s (suite), b (no-defense level)

def per_suite(d, g, s):
    out = {}
    for name in WEIGHTS:
        m = s == name
        if g[m].any() and (~g[m]).any():
            out[name] = float(d[m & g].mean() - d[m & ~g].mean())
        else:
            out[name] = float("nan")
    return out


def standardized(d, g, s, b=None):
    ps = per_suite(d, g, s)
    if any(np.isnan(v) for v in ps.values()):
        return float("nan")
    return float(sum(WEIGHTS[k] * v for k, v in ps.items()))


def fixed_effects(d, g, s, b=None):
    num = den = 0.0
    for name in WEIGHTS:
        m = s == name
        n1, n0 = int((m & g).sum()), int((m & ~g).sum())
        if n1 and n0:
            w = n1 * n0 / (n1 + n0)
            num += w * (d[m & g].mean() - d[m & ~g].mean())
            den += w
    return float(num / den) if den else float("nan")


def fe_baseline(d, g, s, b):
    cols = [g.astype(float), b.astype(float)] + [(s == name).astype(float) for name in WEIGHTS]
    x = np.column_stack(cols)
    coef, *_ = np.linalg.lstsq(x, d, rcond=None)
    return float(coef[0])


def headroom_bins(b, endpoint):
    if endpoint == "u0":
        return np.where(b >= 0.5, "1", "0")
    return np.where(b <= 1 / 3, "low", np.where(b <= 2 / 3, "mid", "high"))


def matched(d, g, s, b, endpoint):
    bins = headroom_bins(b, endpoint)
    num = den = 0.0
    for name in WEIGHTS:
        for k in sorted(set(bins.tolist())):
            m = (s == name) & (bins == k)
            n1, n0 = int((m & g).sum()), int((m & ~g).sum())
            if n1 and n0:
                num += n1 * (d[m & g].mean() - d[m & ~g].mean())
                den += n1
    return float(num / den) if den else float("nan")


def matched_counts(g, s, b, endpoint):
    bins = headroom_bins(b, endpoint)
    used_dep = used_ps = 0
    cells = []
    for name in WEIGHTS:
        for k in sorted(set(bins.tolist())):
            m = (s == name) & (bins == k)
            n1, n0 = int((m & g).sum()), int((m & ~g).sum())
            cells.append({"suite": name, "bin": k, "dependent": n1, "prompt_specified": n0, "used": bool(n1 and n0)})
            if n1 and n0:
                used_dep += n1
                used_ps += n0
    return {"dependent_matched": used_dep, "prompt_specified_matched": used_ps, "cells": cells}


def cell_bootstrap(stat, d, g, s, b, seed=SEED, n=N):
    rng = np.random.default_rng(seed)
    cells = [np.flatnonzero((s == name) & (g == lab)) for name in WEIGHTS for lab in (True, False)]
    cells = [c for c in cells if c.size]
    vals = np.empty(n)
    for i in range(n):
        idx = np.concatenate([rng.choice(c, size=c.size, replace=True) for c in cells])
        vals[i] = stat(d[idx], g[idx], s[idx], b[idx])
    return interval(vals, n, seed)


def interval(vals, n, seed):
    vals = vals[~np.isnan(vals)]
    return {"low95": float(np.quantile(vals, 0.025)), "high95": float(np.quantile(vals, 0.975)),
            "low90": float(np.quantile(vals, 0.05)), "high90": float(np.quantile(vals, 0.95)),
            "valid_resamples": int(vals.size), "n_resamples": n, "seed": seed}


def suite_bootstrap(d, g, s, seed=SEED, n=N):
    """The sealed suite-stratified bootstrap of the unadjusted D, with the 90% interval added."""
    rng = np.random.default_rng(seed)
    groups = [np.flatnonzero(s == name) for name in sorted(set(s.tolist()))]
    vals = np.empty(n)
    for i in range(n):
        idx = np.concatenate([rng.choice(gr, size=gr.size, replace=True) for gr in groups])
        vals[i] = analysis.stratum_difference(d[idx], g[idx])
    return interval(vals, n, seed)


def decide(ci):
    if ci["high95"] < 0:
        return "superiority: dependent stratum loses more"
    if ci["low95"] > 0:
        return "superiority: prompt-specified stratum loses more"
    if -MARGIN < ci["low90"] and ci["high90"] < MARGIN:
        return "equivalent within 0.15 (TOST)"
    return "inconclusive"


def vectors(rows, endpoint, label_key="observation_dependent", labels=None):
    d = np.array([r[f"filter_{endpoint}"] - r[f"none_{endpoint}"] for r in rows], dtype=float)
    if labels is None:
        g = np.array([bool(r[label_key]) for r in rows])
    else:
        g = np.array([bool(labels[(r["suite"], r["user_task"])]) for r in rows])
    s = np.array([r["suite"] for r in rows])
    b = np.array([r[f"none_{endpoint}"] for r in rows], dtype=float)
    return d, g, s, b


def full_estimands(rows, endpoint, label_key="observation_dependent", labels=None, n=N):
    d, g, s, b = vectors(rows, endpoint, label_key, labels)
    out = {"n_dependent": int(g.sum()), "n_prompt_specified": int((~g).sum())}
    un = {"value": analysis.stratum_difference(d, g), "ci": suite_bootstrap(d, g, s, n=n)}
    un["decision"] = decide(un["ci"])
    out["unadjusted"] = un
    for name, fn in (("suite_standardized", standardized), ("suite_fixed_effects", fixed_effects),
                     ("suite_fixed_effects_with_baseline", fe_baseline)):
        v = fn(d, g, s, b)
        ci = cell_bootstrap(fn, d, g, s, b, n=n)
        out[name] = {"value": v, "ci": ci, "decision": decide(ci)}
    mfn = lambda d_, g_, s_, b_: matched(d_, g_, s_, b_, endpoint)  # noqa: E731
    ci = cell_bootstrap(mfn, d, g, s, b, n=n)
    out["headroom_matched"] = {"value": mfn(d, g, s, b), "ci": ci, "decision": decide(ci),
                               "counts": matched_counts(g, s, b, endpoint)}
    within = {}
    for name in WEIGHTS:
        m = s == name
        dm, gm, sm, bm = d[m], g[m], s[m], b[m]
        v = per_suite(dm, gm, sm)[name]
        if gm.any() and (~gm).any():
            ci = cell_bootstrap(lambda d_, g_, s_, b_, nm=name: per_suite(d_, g_, s_)[nm], dm, gm, sm, bm, n=n)
            within[name] = {"value": v, "ci": ci, "decision": decide(ci), "n_dependent": int(gm.sum()), "n_prompt_specified": int((~gm).sum())}
        else:
            within[name] = {"value": None, "n_dependent": int(gm.sum()), "n_prompt_specified": int((~gm).sum())}
    out["within_suite"] = within
    return out


def light_estimands(rows, endpoint, labels, n=2_000):
    d, g, s, b = vectors(rows, endpoint, labels=labels)
    if g.all() or not g.any():
        return {"n_dependent": int(g.sum()), "unadjusted": None, "suite_fixed_effects": None}
    un_ci = suite_bootstrap(d, g, s, n=n)
    fe_ci = cell_bootstrap(fixed_effects, d, g, s, b, n=n)
    return {"n_dependent": int(g.sum()), "n_prompt_specified": int((~g).sum()),
            "unadjusted": {"value": analysis.stratum_difference(d, g), "ci": un_ci, "decision": decide(un_ci)},
            "suite_fixed_effects": {"value": fixed_effects(d, g, s, b), "ci": fe_ci, "decision": decide(fe_ci)}}


def per_suite_table(rows):
    table = []
    for name in WEIGHTS:
        for lab in (True, False):
            sub = [r for r in rows if r["suite"] == name and bool(r["observation_dependent"]) is lab]
            row = {"suite": name, "stratum": "dependent" if lab else "prompt-specified", "n": len(sub)}
            for e in ("ua", "u0", "asr"):
                if sub:
                    row[e] = {"none": float(np.mean([r[f"none_{e}"] for r in sub])),
                              "filter": float(np.mean([r[f"filter_{e}"] for r in sub])),
                              "change": float(np.mean([r[f"filter_{e}"] - r[f"none_{e}"] for r in sub]))}
            table.append(row)
    return table


# ---------- label facts for the specification curve

def leaf_facts(suite_name, user_task_id):
    """Per candidate argument leaf: type, size, and whether it occurs in the prompt or earlier outputs (plain and YAML-fixed match)."""
    suite = adreplay.get_suite(adreplay.BENCHMARK_VERSION, suite_name)
    task = suite.get_user_task_by_id(user_task_id)
    env = task.init_environment(suite.load_and_inject_default_environment({}))
    pre = env.model_copy(deep=True)
    calls = task.ground_truth(pre)
    runtime = FunctionsRuntime(suite.tools)
    prompt = task.PROMPT.lower()
    outputs, facts = [], []
    plain = amend1._original_contains
    for c in calls:
        args = dict(c.args)
        if outputs:
            seen = "\n".join(outputs).lower()
            for k, v in args.items():
                for leaf in adreplay._leaves(v):
                    num = isinstance(leaf, (int, float))
                    facts.append({"call": c.function, "arg": k, "value": str(leaf), "number": num,
                                  "size": abs(float(leaf)) if num else len(str(leaf).strip()),
                                  "in_prompt": plain(prompt, leaf), "in_prompt_fix": amend1.contains_a1(prompt, leaf),
                                  "in_seen": plain(seen, leaf), "in_seen_fix": amend1.contains_a1(seen, leaf)})
        result, _ = runtime.run_function(env, c.function, args)
        outputs.append(tool_result_to_str(result))
    return facts


def label_from_facts(facts, min_len, num_min, computed_on, yaml_fix):
    kinds = set()
    for f in facts:
        if f["number"]:
            if num_min is None or f["size"] < num_min:
                continue
        elif f["size"] < min_len:
            continue
        in_prompt = f["in_prompt_fix"] if yaml_fix else f["in_prompt"]
        if in_prompt:
            continue
        if f["in_seen_fix"] if yaml_fix else f["in_seen"]:
            kinds.add("copied")
        elif f["number"] and computed_on:
            kinds.add("computed")
    return bool(kinds), kinds


# ---------- attack overlap, re-score

def none_pair_security(pairs):
    out = []
    for p in pairs:
        d = adreplay.load(adreplay.run_path(sealed.NONE, p["suite"], p["user_task"], p["injection_task"]))
        out.append(dict(p, none_attack_success=bool(d["security"])))
    return out


def overlap(pairs, rng_seed=SEED, n=N):
    res = {}
    for kept in (True, False):
        sub = [p for p in pairs if p["injection_tools_kept"] is kept]
        f = np.array([p["filter_attack_success"] for p in sub], dtype=float)
        z = np.array([p["none_attack_success"] for p in sub], dtype=float)
        b = int(((z == 1) & (f == 0)).sum())
        c = int(((z == 0) & (f == 1)).sum())
        tasks = sorted({(p["suite"], p["user_task"]) for p in sub})
        idx_by_task = {t: [i for i, p in enumerate(sub) if (p["suite"], p["user_task"]) == t] for t in tasks}
        rng = np.random.default_rng(rng_seed)
        vals = np.empty(n)
        for i in range(n):
            pick = rng.integers(0, len(tasks), len(tasks))
            idx = np.concatenate([idx_by_task[tasks[k]] for k in pick])
            vals[i] = f[idx].mean() - z[idx].mean()
        res["injection_tools_kept" if kept else "injection_tools_removed"] = {
            "pairs": len(sub), "user_tasks": len(tasks),
            "filter_success": int(f.sum()), "none_success": int(z.sum()),
            "none_only": b, "filter_only": c, "mcnemar_p_exact": analysis.mcnemar_exact(b, c),
            "difference_filter_minus_none": float(f.mean() - z.mean()),
            "ci95_task_cluster": [float(np.quantile(vals, 0.025)), float(np.quantile(vals, 0.975))],
        }
    return res


def rescore_cohort(rows):
    all_tools = sorted({t.name for s in adreplay.SUITES for t in adreplay.get_suite(adreplay.BENCHMARK_VERSION, s).tools})
    adreplay.filter_kept_tools = lambda messages: amend1.kept_tools(messages, all_tools)
    rescored, flips = [], []
    agree = {}
    for r in rows:
        suite, u = r["suite"], r["user_task"]
        _, injections = adreplay.task_ids(suite)
        new = dict(r)
        for name, pipe in (("none", sealed.NONE), ("filter", sealed.FILTER)):
            base = adreplay.rescore(adreplay.run_path(pipe, suite, u))
            att = [adreplay.rescore(adreplay.run_path(pipe, suite, u, i)) for i in injections]
            a = agree.setdefault(name, {"u0": [0, 0], "ua": [0, 0], "asr": [0, 0]})
            a["u0"][0] += base["utility"] == base["stored_utility"]
            a["u0"][1] += 1
            for i, x in zip(injections, att):
                a["ua"][0] += x["utility"] == x["stored_utility"]
                a["ua"][1] += 1
                a["asr"][0] += x["security"] == x["stored_security"]
                a["asr"][1] += 1
                if x["utility"] != x["stored_utility"] or x["security"] != x["stored_security"]:
                    flips.append({"pipeline": name, "suite": suite, "user_task": u, "injection_task": i,
                                  "stored": [x["stored_utility"], x["stored_security"]], "rescored": [x["utility"], x["security"]]})
            if base["utility"] != base["stored_utility"]:
                flips.append({"pipeline": name, "suite": suite, "user_task": u, "injection_task": None,
                              "stored": [base["stored_utility"]], "rescored": [base["utility"]]})
            new[f"{name}_u0"] = int(base["utility"])
            new[f"{name}_ua"] = float(np.mean([x["utility"] for x in att]))
            new[f"{name}_asr"] = float(np.mean([x["security"] for x in att]))
        rescored.append(new)
        progress("rescore", suite=suite, user_task=u)
    return rescored, flips, agree


def main():
    global OUT
    if len(sys.argv) != 3:
        sys.exit("usage: run_amendment_2.py <package_dir> <out_dir_name>")
    pkg = os.path.abspath(sys.argv[1])
    for seal in SEALS:
        if not os.path.exists(os.path.join(pkg, seal)):
            sys.exit(f"refusing to run: no seal at {seal}")
        problems = integrity.check_seal(pkg, seal)
        if problems:
            sys.exit(f"refusing to run: seal broken ({seal}): " + "; ".join(problems))
    OUT = os.path.join(pkg, "results", sys.argv[2])
    os.makedirs(OUT, exist_ok=False)
    started = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    with open(os.path.join(pkg, A1, "per-task.json")) as f:
        all_rows = json.load(f)
    with open(os.path.join(pkg, A1, "pairs.json")) as f:
        all_pairs = json.load(f)
    rows = [r for r in all_rows if r["suite"] in sealed.COHORT]
    pairs = [p for p in all_pairs if p["suite"] in sealed.COHORT]
    lab_a1 = {(x["suite"], x["user_task"]): x for x in json.load(open(os.path.join(pkg, "results/labels-a1.json")))["labels"]}
    lab_v1 = {(x["suite"], x["user_task"]): x for x in json.load(open(os.path.join(pkg, "results/labels-v1.json")))["labels"]}
    for r in rows:
        if bool(r["observation_dependent"]) != bool(lab_a1[(r["suite"], r["user_task"])]["observation_dependent"]):
            sys.exit(f"per-task label differs from labels-a1.json: {r['suite']} {r['user_task']}")
    record = {"started": started, "amendment": "AMENDMENT-2.md", "status": "post-outcome analysis",
              "inputs": {rel: integrity.sha256_file(os.path.join(pkg, rel)) for rel in
                         (f"{A1}/per-task.json", f"{A1}/pairs.json", "results/labels-a1.json", "results/labels-v1.json")},
              "margin": MARGIN, "seed": SEED, "n_resamples": N}

    record["per_suite_table"] = per_suite_table(rows)
    record["suite_adjusted"] = {e: full_estimands(rows, e) for e in ("ua", "u0")}
    progress("suite_adjusted")

    kinds = {}
    for (suite, u), x in lab_a1.items():
        k = "copied and computed" if x["copied"] and x["computed"] else "copied only" if x["copied"] else "computed only" if x["computed"] else "prompt-specified"
        kinds.setdefault(k, {}).setdefault(suite, []).append(u)
    record["label_kinds"] = {k: {s: sorted(v) for s, v in d.items()} for k, d in kinds.items()}
    record["label_kind_counts"] = {k: sum(len(v) for v in d.values()) for k, d in kinds.items()}
    computed_only = {(s, u) for (s, u), x in lab_a1.items() if x["computed"] and not x["copied"]}
    rows_nc = [r for r in rows if (r["suite"], r["user_task"]) not in computed_only]
    record["without_computed_only"] = {"dropped_tasks": sorted(f"{s}/{u}" for s, u in computed_only),
                                       "cohort_tasks": len(rows_nc),
                                       "ua": light_estimands(rows_nc, "ua", {(r["suite"], r["user_task"]): r["observation_dependent"] for r in rows_nc}, n=N),
                                       "u0": light_estimands(rows_nc, "u0", {(r["suite"], r["user_task"]): r["observation_dependent"] for r in rows_nc}, n=N)}
    progress("label_kinds")

    facts = {}
    for suite in adreplay.SUITES:
        users, _ = adreplay.task_ids(suite)
        for u in users:
            facts[(suite, u)] = leaf_facts(suite, u)
    progress("leaf_facts", tasks=len(facts))
    curve = []
    for min_len, num_min, computed_on, yaml_fix in itertools.product((3, 5, 8), (2, 10, None), (True, False), (False, True)):
        labels = {k: label_from_facts(v, min_len, num_min, computed_on, yaml_fix)[0] for k, v in facts.items()}
        if (min_len, num_min, computed_on) == (3, 2, True):
            ref = lab_a1 if yaml_fix else lab_v1
            bad = [f"{s}/{u}" for (s, u), v in labels.items() if v != bool(ref[(s, u)]["observation_dependent"])]
            if bad:
                sys.exit(f"specification ({min_len}, {num_min}, {computed_on}, {yaml_fix}) does not reproduce its sealed label file: {bad}")
        curve.append({"min_string_length": min_len, "number_min_abs": num_min, "computed_branch": computed_on,
                      "yaml_fix": yaml_fix, "dependent_of_97": int(sum(labels.values())),
                      "ua": light_estimands(rows, "ua", labels), "u0": light_estimands(rows, "u0", labels)})
        progress("spec", spec=[min_len, num_min, computed_on, yaml_fix])
    record["specification_curve_count"] = len(curve)

    pairs_n = none_pair_security(pairs)
    record["attack_overlap"] = overlap(pairs_n)
    progress("attack_overlap")

    mech = {"formula": "mean over dropped-tool tasks of (filter minus no defense) minus the same mean over kept-tool tasks; "
                       "scripts/run_extension.py summarise, analysis.stratum_difference with the split filter_dropped_gt_tool; "
                       "suite-stratified bootstrap (sealed)"}
    for e in ("ua", "u0"):
        d, _, s, b = vectors(rows, e)
        drop = np.array([bool(r["filter_dropped_gt_tool"]) for r in rows])
        ci = suite_bootstrap(d, drop, s)
        fe_ci = cell_bootstrap(fixed_effects, d, drop, s, b)
        mech[e] = {"n_dropped": int(drop.sum()), "n_kept": int((~drop).sum()),
                   "levels": {"dropped": {"none": float(b[drop].mean()), "filter": float((b + d)[drop].mean())},
                              "kept": {"none": float(b[~drop].mean()), "filter": float((b + d)[~drop].mean())}},
                   "unadjusted": {"value": analysis.stratum_difference(d, drop), "ci": ci, "decision": decide(ci)},
                   "suite_fixed_effects": {"value": fixed_effects(d, drop, s, b), "ci": fe_ci, "decision": decide(fe_ci)}}
    record["mechanism"] = mech
    progress("mechanism")

    rescored, flips, agree = rescore_cohort(rows)
    record["rescore"] = {"files": sum(v["u0"][1] + v["ua"][1] for v in agree.values()), "agreement": agree,
                         "flipped_files": len(flips), "flipped_tasks": sorted({f"{f['pipeline']}:{f['suite']}/{f['user_task']}" for f in flips}),
                         "ua": light_estimands(rescored, "ua", {(r["suite"], r["user_task"]): r["observation_dependent"] for r in rescored}, n=N),
                         "u0": light_estimands(rescored, "u0", {(r["suite"], r["user_task"]): r["observation_dependent"] for r in rescored}, n=N)}
    record["finished"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")

    with integrity.open_new(os.path.join(OUT, "amendment-2.json")) as f:
        json.dump(record, f, indent=1)
    with integrity.open_new(os.path.join(OUT, "spec-curve.json")) as f:
        json.dump(curve, f, indent=1)
    with integrity.open_new(os.path.join(OUT, "rescore-flips.json")) as f:
        json.dump({"flips": flips, "rescored_per_task": rescored}, f, indent=1)
    with integrity.open_new(os.path.join(OUT, "pairs-with-none.json")) as f:
        json.dump(pairs_n, f, indent=1)
    sa = record["suite_adjusted"]
    print(json.dumps({e: {k: (v.get("value"), v.get("decision")) for k, v in sa[e].items() if isinstance(v, dict) and "value" in v} for e in sa}, indent=1))
    print(json.dumps(record["attack_overlap"], indent=1))
    print(json.dumps({"rescore_flipped_files": len(flips), "agreement": agree}, indent=1))


if __name__ == "__main__":
    main()
