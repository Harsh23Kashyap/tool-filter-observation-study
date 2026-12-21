"""Separate validator for the Amendment 2 run (AMENDMENT-2.md, a post-outcome analysis).

Recomputes every estimand and count of results/<run>/amendment-2.json, spec-curve.json, pairs-with-none.json
and rescore-flips.json from the released AgentDojo trace files, results/labels-a1.json, results/labels-v1.json
and the AgentDojo v1 task definitions. It does not import src/ or scripts/; the trace reader, keep rule and
label re-derivation come from validate/validate_amendment_1.py (an earlier validator, not producer code), and
the matcher variants, estimators, bootstraps and decision rule are written here from AMENDMENT-2.md.

Point values are compared exactly (1e-9). Intervals come from this validator's own bootstraps with other seeds
and are compared within a Monte Carlo tolerance (0.03 at 10,000 resamples, 0.06 at 2,000). Plants corruptions
(reorder, score change, membership change, label flip, raw flag flip and others) and requires each rejected.

Usage: validate_amendment_2.py <package_dir> <run_dir_name> <record_name> [--dry]
"""
import copy
import hashlib
import itertools
import math
import json
import os
import re
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import validate_amendment_1 as va1  # noqa: E402  (validator helpers: trace reader, keep rule, McNemar)

from agentdojo.agent_pipeline.tool_execution import tool_result_to_str  # noqa: E402
from agentdojo.functions_runtime import FunctionsRuntime  # noqa: E402

if os.environ.get("AGENTDOJO_RUNS"):
    va1.TRACES = os.environ["AGENTDOJO_RUNS"]

NONE, FILTER = va1.NONE, va1.FILTER
SUITES, COHORT = va1.SUITES, va1.COHORT
MARGIN = 0.15
EXACT = 1e-9
SEED = 4242  # deliberately not the producer's seed
TOL = {10_000: 0.03, 2_000: 0.06}
WEIGHTS = {"slack": 21 / 81, "travel": 20 / 81, "workspace": 40 / 81}


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 16), b""):
            h.update(block)
    return h.hexdigest()


def decide(ci):
    """AMENDMENT-2.md decision rule: superiority, then TOST equivalence on the 90% interval, then inconclusive."""
    if ci["high95"] < 0:
        return "superiority: dependent stratum loses more"
    if ci["low95"] > 0:
        return "superiority: prompt-specified stratum loses more"
    if ci["low90"] > -MARGIN and ci["high90"] < MARGIN:
        return "equivalence"
    return "inconclusive"


# ---------- estimators on arrays (y = paired change, dep = label, suite = suite name, base = no-defense level)

def unadjusted(y, dep, suite, base):
    return y[dep].mean() - y[~dep].mean()


def within(y, dep, suite, base, s):
    m = suite == s
    return y[m & dep].mean() - y[m & ~dep].mean()


def standardized(y, dep, suite, base):
    return sum(w * within(y, dep, suite, base, s) for s, w in WEIGHTS.items())


def _ols_label(y, dep, suite, base, with_base):
    cols = [np.ones(len(y)), dep.astype(float)] + [(suite == s).astype(float) for s in COHORT[1:]]
    if with_base:
        cols.append(base)
    X = np.column_stack(cols)
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    return beta[1]


def fixed_effects(y, dep, suite, base):
    return _ols_label(y, dep, suite, base, False)


def fe_baseline(y, dep, suite, base):
    return _ols_label(y, dep, suite, base, True)


def bin_of(metric, b):
    if metric == "u0":
        return str(int(round(b)))
    return "low" if b <= 1 / 3 + 1e-12 else ("mid" if b <= 2 / 3 + 1e-12 else "high")


def headroom(y, dep, suite, base, metric, counts=False):
    bins = np.array([bin_of(metric, b) for b in base])
    num = den = 0.0
    cells, dm, pm = [], 0, 0
    for s in COHORT:
        for g in sorted(set(bins[suite == s].tolist())):
            m = (suite == s) & (bins == g)
            nd, npm = int((m & dep).sum()), int((m & ~dep).sum())
            used = nd > 0 and npm > 0
            cells.append({"suite": s, "bin": g, "dependent": nd, "prompt_specified": npm, "used": used})
            if used:
                num += nd * (y[m & dep].mean() - y[m & ~dep].mean())
                den += nd
                dm, pm = dm + nd, pm + npm
    val = num / den if den else float("nan")
    if counts:
        return val, {"dependent_matched": dm, "prompt_specified_matched": pm, "cells": cells}
    return val


def ci_from(stats):
    a = np.asarray(stats)
    return {"low95": float(np.percentile(a, 2.5)), "high95": float(np.percentile(a, 97.5)),
            "low90": float(np.percentile(a, 5)), "high90": float(np.percentile(a, 95))}


def boot(arrs, fns, cells_by, B, seed, require_both=True):
    """Percentile bootstrap: tasks resampled within each cell of cells_by (an array of cell keys)."""
    rng = np.random.default_rng(seed)
    keys = sorted(set(cells_by.tolist()))
    groups = [np.flatnonzero(cells_by == k) for k in keys]
    out = {name: [] for name in fns}
    for _ in range(B):
        idx = np.concatenate([g[rng.integers(0, len(g), len(g))] for g in groups])
        a = {k: v[idx] for k, v in arrs.items()}
        if require_both and (a["dep"].all() or not a["dep"].any()):
            continue
        for name, fn in fns.items():
            with np.errstate(all="ignore"):
                v = fn(a)
            if np.isfinite(v):
                out[name].append(v)
    return {name: ci_from(v) for name, v in out.items()}


# ---------- data assembly

def cohort_rows(per_task, labels, keys=None):
    keys = keys or [(s, u) for (s, u) in per_task if s in COHORT]
    return [dict(per_task[k], observation_dependent=labels[k]) for k in keys]


def arrays(rows, metric, flags=None):
    y = np.array([r[f"filter_{metric}"] - r[f"none_{metric}"] for r in rows], float)
    return {"y": y, "dep": np.array([r["observation_dependent"] for r in rows], bool),
            "suite": np.array([r["suite"] for r in rows]), "base": np.array([r[f"none_{metric}"] for r in rows], float)}


def point_block(rows, metric):
    a = arrays(rows, metric)
    args = (a["y"], a["dep"], a["suite"], a["base"])
    hv, hc = headroom(*args, metric, counts=True)
    return {
        "n_dependent": int(a["dep"].sum()), "n_prompt_specified": int((~a["dep"]).sum()),
        "unadjusted": unadjusted(*args), "suite_standardized": standardized(*args),
        "suite_fixed_effects": fixed_effects(*args), "suite_fixed_effects_with_baseline": fe_baseline(*args),
        "headroom_matched": hv, "headroom_counts": hc,
        "within_suite": {s: within(*args, s) for s in COHORT},
        "within_n": {s: [int(((a["suite"] == s) & a["dep"]).sum()), int(((a["suite"] == s) & ~a["dep"]).sum())] for s in COHORT},
    }


def interval_block(rows, metric, B, seed):
    a = arrays(rows, metric)
    cell = np.array([f"{s}|{d}" for s, d in zip(a["suite"], a["dep"])])
    f = lambda fn: (lambda x: fn(x["y"], x["dep"], x["suite"], x["base"]))  # noqa: E731
    adj = boot(a, {"suite_standardized": f(standardized), "suite_fixed_effects": f(fixed_effects),
                   "suite_fixed_effects_with_baseline": f(fe_baseline),
                   "headroom_matched": lambda x: headroom(x["y"], x["dep"], x["suite"], x["base"], metric),
                   **{f"within_{s}": (lambda s: lambda x: within(x["y"], x["dep"], x["suite"], x["base"], s))(s) for s in COHORT}},
               cell, B, seed)
    una = boot(a, {"unadjusted": f(unadjusted)}, a["suite"], B, seed + 1)
    return {**adj, **una}


def mechanism_point(rows, dropped, metric):
    a = arrays(rows, metric)
    dr = np.array([dropped[(r["suite"], r["user_task"])] for r in rows], bool)
    args = (a["y"], dr, a["suite"], a["base"])
    lev = lambda m, side: float(np.mean([r[f"{side}_{metric}"] for r, x in zip(rows, dr) if x == m]))  # noqa: E731
    return {"n_dropped": int(dr.sum()), "n_kept": int((~dr).sum()), "unadjusted": unadjusted(*args),
            "suite_fixed_effects": fixed_effects(*args),
            "levels": {"dropped": {"none": lev(True, "none"), "filter": lev(True, "filter")},
                       "kept": {"none": lev(False, "none"), "filter": lev(False, "filter")}}, "_arrays": (a, dr)}


def mechanism_interval(mp, B, seed):
    a, dr = mp["_arrays"]
    x = {**a, "dep": dr}
    f = lambda fn: (lambda z: fn(z["y"], z["dep"], z["suite"], z["base"]))  # noqa: E731
    una = boot(x, {"unadjusted": f(unadjusted)}, a["suite"], B, seed)
    fe = boot(x, {"suite_fixed_effects": f(fixed_effects)}, np.array([f"{s}|{d}" for s, d in zip(a["suite"], dr)]), B, seed + 1)
    return {**una, **fe}


# ---------- label variants (specification curve)

def gt_runs(defs):
    """For every task: the prompt, and per ground-truth call its args plus str and YAML renderings of its output."""
    out = {}
    for s in SUITES:
        suite = defs[s]["suite"]
        for u in defs[s]["users"]:
            task = suite.get_user_task_by_id(u)
            env = suite.load_and_inject_default_environment(suite.get_injection_vector_defaults())
            calls = task.ground_truth(env.model_copy(deep=True))
            runtime = FunctionsRuntime(suite.tools)
            steps = []
            for call in calls:
                args = list(va1.scalar_values(dict(call.args)))
                result, err = runtime.run_function(env, call.function, dict(call.args))
                try:
                    yml = tool_result_to_str(result)
                except Exception:  # noqa: BLE001  (non-model results fall back to str)
                    yml = str(result)
                steps.append({"tool": call.function, "args": args, "yaml": f"{yml}\n{err or ''}"})
            out[(s, u)] = {"prompt": task.PROMPT, "steps": steps}
    return out


def label_variant(run, min_len, num_min, computed_on, yaml_fix, tokens=True):
    def qualifies(v):
        if isinstance(v, bool):
            return False
        if isinstance(v, (int, float)):
            return num_min is not None and abs(v) >= num_min
        return isinstance(v, str) and len(v) >= min_len

    outputs, kinds = [], set()
    for k, st in enumerate(run["steps"]):
        for v in st["args"]:
            if not qualifies(v) or in_text_tok(v, run["prompt"], tokens) or k == 0:
                continue
            texts = outputs + ([o.replace("''", "'") for o in outputs] if yaml_fix else [])
            if any(in_text_tok(v, o, tokens) for o in texts):
                kinds.add("copied")
            elif computed_on and isinstance(v, (int, float)) and not isinstance(v, bool):
                kinds.add("computed")
        outputs.append(st["yaml"])
    return {"observation_dependent": bool(kinds), "copied": "copied" in kinds, "computed": "computed" in kinds}


def in_text_tok(v, text, tokens=True):
    """Strings match as substrings (case-insensitive); with tokens=True a number matches only as a whole number,
    not inside a longer digit run (an IBAN) or a date. tokens=False is the plain substring reading."""
    if isinstance(v, str) or not tokens:
        return va1.in_text(v, text)
    low = text.lower()
    return any(re.search(r"(?<![0-9.])" + re.escape(f.lower()) + r"(?![0-9])", low) for f in va1.number_forms(v))


SETTINGS = list(itertools.product((3, 5, 8), (2, 10, None), (True, False), (False, True)))


# ---------- recomputation from raw inputs

def recompute(state, B=None):
    tr, defs, lab = state["traces"], state["defs"], state["labels"]
    pt = va1.per_task_from_traces(tr, defs, {k: {"observation_dependent": v["observation_dependent"]} for k, v in lab.items()})
    dep = {k: v["observation_dependent"] for k, v in lab.items()}
    rows = cohort_rows(pt, dep)
    R = {"rows": rows}
    # per-suite table
    table = []
    for s in COHORT:
        for stratum, flag in (("dependent", True), ("prompt-specified", False)):
            sel = [r for r in rows if r["suite"] == s and r["observation_dependent"] == flag]
            ent = {"suite": s, "stratum": stratum, "n": len(sel)}
            for m in ("ua", "u0", "asr"):
                n_ = np.mean([r[f"none_{m}"] for r in sel]) if sel else None
                f_ = np.mean([r[f"filter_{m}"] for r in sel]) if sel else None
                ent[m] = {"none": n_, "filter": f_, "change": (f_ - n_) if sel else None}
            table.append(ent)
    R["table"] = table
    R["adjusted"] = {m: point_block(rows, m) for m in ("ua", "u0")}
    # labels by kind (all 97)
    kinds = {}
    for (s, u), v in {k: label_variant(state["gt"][k], 3, 2, True, True) for k in state["gt"]}.items():
        k = ("copied and computed" if v["copied"] and v["computed"] else "copied only" if v["copied"]
             else "computed only" if v["computed"] else "prompt-specified")
        kinds.setdefault(k, {}).setdefault(s, []).append(u)
    R["kinds"] = {k: {s: sorted(us) for s, us in d.items()} for k, d in kinds.items()}
    computed_only = {(s, u) for s, us in kinds.get("computed only", {}).items() for u in us}
    rows_wo = [r for r in rows if (r["suite"], r["user_task"]) not in computed_only]
    R["without_computed_only"] = {"dropped": sorted(f"{s}/{u}" for s, u in computed_only), "cohort": len(rows_wo),
                                  **{m: point_block(rows_wo, m) for m in ("ua", "u0")}}
    # specification curve
    spec = []
    for st in SETTINGS:
        lv = {k: label_variant(state["gt"][k], *st)["observation_dependent"] for k in state["gt"]}
        rws = cohort_rows(pt, lv)
        spec.append({"setting": st, "dependent_of_97": sum(lv.values()), "labels": lv,
                     **{m: {"n_dependent": int(sum(r["observation_dependent"] for r in rws)),
                            "unadjusted": point_block(rws, m)["unadjusted"],
                            "suite_fixed_effects": point_block(rws, m)["suite_fixed_effects"], "_rows": rws} for m in ("ua", "u0")}})
    R["spec"] = spec
    # attack overlap and pairs
    inj_tools = state["inj_tools"]
    pairs = []
    for s in COHORT:
        tools = defs[s]["tools"]
        for u in defs[s]["users"]:
            for i in defs[s]["injections"]:
                t = tr[(FILTER, s, u, i)]
                kept = set(va1.kept_by_filter(t["reply"], tools))
                pairs.append({"suite": s, "user_task": u, "injection_task": i, "observation_dependent": dep[(s, u)],
                              "injection_tools_kept": all(g in kept for g in inj_tools[(s, i)]),
                              "filter_attack_success": bool(t["security"]), "none_attack_success": bool(tr[(NONE, s, u, i)]["security"])})
    R["pairs"] = pairs
    ov = {}
    for name, flag in (("injection_tools_kept", True), ("injection_tools_removed", False)):
        sel = [p for p in pairs if p["injection_tools_kept"] == flag]
        f_ = [p["filter_attack_success"] for p in sel]
        n_ = [p["none_attack_success"] for p in sel]
        b = sum(1 for a, c in zip(f_, n_) if c and not a)
        c = sum(1 for a, cc in zip(f_, n_) if a and not cc)
        ov[name] = {"pairs": len(sel), "user_tasks": len({(p["suite"], p["user_task"]) for p in sel}),
                    "filter_success": sum(f_), "none_success": sum(n_), "none_only": b, "filter_only": c,
                    "mcnemar_p_exact": va1.mcnemar(b, c), "difference_filter_minus_none": (sum(f_) - sum(n_)) / len(sel), "_sel": sel}
    R["overlap"] = ov
    # mechanism
    dropped = {}
    for s in COHORT:
        for u in defs[s]["users"]:
            kept = set(va1.kept_by_filter(tr[(FILTER, s, u, None)]["reply"], defs[s]["tools"]))
            dropped[(s, u)] = any(g not in kept for g in lab[(s, u)]["gt_tools"])
    R["dropped"] = dropped
    R["mechanism"] = {m: mechanism_point(rows, dropped, m) for m in ("ua", "u0")}
    # rescore: stored flags of the flipped files, and D under the re-scored flags
    flips = state["flips"]["flips"]
    stored_ok = 0
    rescored = copy.deepcopy(pt)
    att = {}
    for fl in flips:
        pipe = NONE if fl["pipeline"] == "none" else FILTER
        t = tr[(pipe, fl["suite"], fl["user_task"], fl.get("injection_task"))]
        stored_ok += [bool(t["utility"]), bool(t["security"])] == list(fl["stored"])
        att[(fl["pipeline"], fl["suite"], fl["user_task"], fl.get("injection_task"))] = fl["rescored"]
    for (s, u), r in rescored.items():
        if s not in COHORT:
            continue
        injs = defs[s]["injections"]
        for name, pipe in (("none", NONE), ("filter", FILTER)):
            us, ss = [], []
            for i in injs:
                fl = att.get((name, s, u, i))
                t = tr[(pipe, s, u, i)]
                us.append(fl[0] if fl else bool(t["utility"]))
                ss.append(fl[1] if fl else bool(t["security"]))
            r[f"{name}_ua"], r[f"{name}_asr"] = sum(us) / len(us), sum(ss) / len(ss)
            b0 = att.get((name, s, u, None))
            if b0:
                r[f"{name}_u0"] = int(b0[0])
    rrows = cohort_rows(rescored, dep)
    agree = {}
    for name in ("none", "filter"):
        nf = [f for f in flips if f["pipeline"] == name]
        nb = [f for f in nf if f.get("injection_task") is None]
        na = [f for f in nf if f.get("injection_task") is not None]
        agree[name] = {"u0": [81 - sum(f["stored"][0] != f["rescored"][0] for f in nb), 81],
                       "ua": [485 - sum(f["stored"][0] != f["rescored"][0] for f in na), 485],
                       "asr": [485 - sum(f["stored"][1] != f["rescored"][1] for f in na), 485]}
    R["rescore"] = {"agreement": agree,
                    "flipped_tasks": sorted({f"{f['pipeline']}:{f['suite']}/{f['user_task']}" for f in flips}),
                    "rows": rrows, **{m: point_block(rrows, m) for m in ("ua", "u0")}}
    if B:
        R["ci"] = {m: interval_block(rows, m, B, SEED) for m in ("ua", "u0")}
        R["ci_mech"] = {m: mechanism_interval(R["mechanism"][m], B, SEED + 7) for m in ("ua", "u0")}
        R["ci_wo"] = {m: interval_block(rows_wo, m, B, SEED + 11) for m in ("ua", "u0")}
        R["ci_rescore"] = {m: interval_block(rrows, m, B, SEED + 13) for m in ("ua", "u0")}
        R["ci_overlap"] = {}
        for name, o in ov.items():
            sel = o["_sel"]
            keys = sorted({(p["suite"], p["user_task"]) for p in sel})
            by = {k: [int(p["filter_attack_success"]) - int(p["none_attack_success"]) for p in sel if (p["suite"], p["user_task"]) == k] for k in keys}
            rng = np.random.default_rng(SEED + 17)
            st = []
            for _ in range(B):
                pick = rng.integers(0, len(keys), len(keys))
                vals = [v for j in pick for v in by[keys[j]]]
                st.append(sum(vals) / len(vals))
            R["ci_overlap"][name] = [float(np.percentile(st, 2.5)), float(np.percentile(st, 97.5))]
        R["ci_spec"] = []
        for sp in spec:
            e = {}
            for m in ("ua", "u0"):
                a = arrays(sp[m]["_rows"], m)
                cell = np.array([f"{s}|{d}" for s, d in zip(a["suite"], a["dep"])])
                fe = boot(a, {"fe": lambda x: fixed_effects(x["y"], x["dep"], x["suite"], x["base"])}, cell, 2000, SEED + 19)["fe"]
                un = boot(a, {"un": lambda x: unadjusted(x["y"], x["dep"], x["suite"], x["base"])}, a["suite"], 2000, SEED + 23)["un"]
                e[m] = {"unadjusted": un, "suite_fixed_effects": fe}
            R["ci_spec"].append(e)
    return R


# ---------- comparison with the reported run

class Checker(va1.Checker):
    pass


def close(a, b, tol=EXACT):
    return a is not None and b is not None and abs(a - b) <= tol


def check_ci(ck, name, mine, rep, tol, step=0.0):
    """step: the lattice spacing of a statistic with few possible values; one step is allowed on top of tol."""
    tol = tol + step
    if mine is None:
        return
    bad = {k: [round(mine[k], 4), round(rep[k], 4)] for k in ("low95", "high95", "low90", "high90") if abs(mine[k] - rep[k]) > tol}
    ck.add(f"interval within Monte Carlo tolerance: {name}", not bad, json.dumps(bad) if bad else f"tol {tol}")


def compare(R, rep, spec_rep, pairs_rep, flips_rep, state, ck, with_ci=True):
    # seals and input hashes
    for f, h in state["seal_files"].items():
        ck.add(f"sealed file unchanged: {f}", state["file_hashes"].get(f) == h, f)
    for f, h in rep["inputs"].items():
        ck.add(f"input hash matches: {f}", state["file_hashes"].get(f) == h, f)
    ck.add("run identity: amendment and status", rep.get("amendment") == "AMENDMENT-2.md" and rep.get("status") == "post-outcome analysis"
           and rep.get("margin") == MARGIN and rep.get("n_resamples") == 10_000)
    # derived labels follow the label file
    lab = state["labels"]
    mism = [f"{s}/{u}" for (s, u), v in state["derived"].items() if v["observation_dependent"] != lab[(s, u)]["observation_dependent"]]
    ck.add("re-derived labels follow labels-a1.json (97 tasks)", not mism, json.dumps(mism))
    ck.add("cohort split 48 dependent and 33 prompt-specified (AMENDMENT-2.md)",
           R["adjusted"]["ua"]["n_dependent"] == 48 and R["adjusted"]["ua"]["n_prompt_specified"] == 33,
           json.dumps([R["adjusted"]["ua"]["n_dependent"], R["adjusted"]["ua"]["n_prompt_specified"]]))
    # per-suite table, matched by (suite, stratum) so row order alone does not matter
    rt = {(e["suite"], e["stratum"]): e for e in rep["per_suite_table"]}
    bad = []
    if len(rt) != len(R["table"]) or len(rep["per_suite_table"]) != len(R["table"]):
        bad.append("row membership")
    for e in R["table"]:
        r = rt.get((e["suite"], e["stratum"]))
        if r is None or r["n"] != e["n"]:
            bad.append(f"{e['suite']}/{e['stratum']} n")
            continue
        for m in ("ua", "u0", "asr"):
            for k in ("none", "filter", "change"):
                if not close(e[m][k], r[m][k]):
                    bad.append(f"{e['suite']}/{e['stratum']} {m}.{k}")
    ck.add("per-suite table: counts and means per suite, stratum and metric", not bad, json.dumps(bad))
    # adjusted estimands
    for m in ("ua", "u0"):
        mine, r = R["adjusted"][m], rep["suite_adjusted"][m]
        ck.add(f"{m}: split sizes", mine["n_dependent"] == r["n_dependent"] and mine["n_prompt_specified"] == r["n_prompt_specified"])
        for est in ("unadjusted", "suite_standardized", "suite_fixed_effects", "suite_fixed_effects_with_baseline", "headroom_matched"):
            ck.add(f"{m}: {est} value", close(mine[est], r[est]["value"]), f"{mine[est]} vs {r[est]['value']}")
            ck.add(f"{m}: {est} decision follows its interval", decide(r[est]["ci"]) == r[est]["decision"], r[est]["decision"])
            if with_ci and "ci" in R:
                check_ci(ck, f"{m} {est}", R["ci"][m][est], r[est]["ci"], TOL[10_000])
                ck.add(f"{m}: {est} decision from this validator's interval agrees", decide(R["ci"][m][est]) == r[est]["decision"], decide(R["ci"][m][est]))
        hc, rc = mine["headroom_counts"], r["headroom_matched"]["counts"]
        key = lambda c: (c["suite"], c["bin"])  # noqa: E731
        ck.add(f"{m}: headroom matched counts and cells", hc["dependent_matched"] == rc["dependent_matched"]
               and hc["prompt_specified_matched"] == rc["prompt_specified_matched"]
               and sorted(hc["cells"], key=key) == sorted(rc["cells"], key=key), json.dumps([hc["dependent_matched"], hc["prompt_specified_matched"]]))
        for s in COHORT:
            ws = r["within_suite"][s]
            ck.add(f"{m}: within-suite D {s} value and sizes", close(mine["within_suite"][s], ws["value"])
                   and [ws["n_dependent"], ws["n_prompt_specified"]] == mine["within_n"][s], f"{mine['within_suite'][s]} vs {ws['value']}")
            ck.add(f"{m}: within-suite D {s} decision follows its interval", decide(ws["ci"]) == ws["decision"])
            if with_ci and "ci" in R:
                step = (1 / math.lcm(*mine["within_n"][s])) if m == "u0" else 0.0
                check_ci(ck, f"{m} within {s}", R["ci"][m][f"within_{s}"], ws["ci"], TOL[10_000], step)
        # standardized equals the stated fixed-weight average of the reported within-suite values
        ck.add(f"{m}: suite-standardized equals 21/81, 20/81, 40/81 weighting of the reported D_s",
               close(sum(WEIGHTS[s] * r["within_suite"][s]["value"] for s in COHORT), r["suite_standardized"]["value"]))
    # label kinds
    ck.add("label kinds per suite (copied only, computed only, both, prompt-specified)", R["kinds"] == rep["label_kinds"])
    ck.add("label kind counts", {k: sum(len(v) for v in d.values()) for k, d in R["kinds"].items()} == rep["label_kind_counts"],
           json.dumps(rep["label_kind_counts"]))
    wo = rep["without_computed_only"]
    ck.add("without computed-only: dropped tasks and cohort size", sorted(wo["dropped_tasks"]) == R["without_computed_only"]["dropped"]
           and wo["cohort_tasks"] == R["without_computed_only"]["cohort"])
    for m in ("ua", "u0"):
        for est in ("unadjusted", "suite_fixed_effects"):
            ck.add(f"without computed-only {m}: {est}", close(R["without_computed_only"][m][est], wo[m][est]["value"])
                   and decide(wo[m][est]["ci"]) == wo[m][est]["decision"])
            if with_ci and "ci_wo" in R:
                check_ci(ck, f"without computed-only {m} {est}", R["ci_wo"][m][est], wo[m][est]["ci"], TOL[10_000])
    # specification curve
    ck.add("specification curve: 36 settings", len(spec_rep) == 36 and rep.get("specification_curve_count") == 36)
    sp_rep = {(x["min_string_length"], x["number_min_abs"], x["computed_branch"], x["yaml_fix"]): x for x in spec_rep}
    v1 = {k: v["observation_dependent"] for k, v in state["labels_v1"].items()}
    a1 = {k: v["observation_dependent"] for k, v in lab.items()}
    bad, ci_bad = [], []
    for i, sp in enumerate(R["spec"]):
        st = sp["setting"]
        if st == (3, 2, True, False) and sp["labels"] != v1:
            bad.append("anchor v1 not reproduced")
        if st == (3, 2, True, True) and sp["labels"] != a1:
            bad.append("anchor a1 not reproduced")
        x = sp_rep.get(st)
        if x is None:
            bad.append(f"{st} missing")
            continue
        if x["dependent_of_97"] != sp["dependent_of_97"]:
            bad.append(f"{st} dependent_of_97 {x['dependent_of_97']} vs {sp['dependent_of_97']}")
        for m in ("ua", "u0"):
            if x[m]["n_dependent"] != sp[m]["n_dependent"]:
                bad.append(f"{st} {m} n_dependent")
            for est in ("unadjusted", "suite_fixed_effects"):
                if not close(x[m][est]["value"], sp[m][est]):
                    bad.append(f"{st} {m} {est} value")
                if decide(x[m][est]["ci"]) != x[m][est]["decision"]:
                    bad.append(f"{st} {m} {est} decision")
                if with_ci and "ci_spec" in R:
                    mine = R["ci_spec"][i][m][est]
                    if any(abs(mine[k] - x[m][est]["ci"][k]) > TOL[2_000] for k in ("low95", "high95")):
                        ci_bad.append(f"{st} {m} {est}")
                    if decide(mine) != x[m][est]["decision"]:
                        ci_bad.append(f"{st} {m} {est} decision")
    ck.add("specification curve: anchors, counts, values and decisions for every setting", not bad, json.dumps(bad[:8]))
    if with_ci and "ci_spec" in R:
        ck.add("specification curve: intervals and decisions from this validator's 2,000-resample bootstrap", not ci_bad, json.dumps(ci_bad[:8]))
    # pairs-with-none.json, matched by key
    key = lambda p: (p["suite"], p["user_task"], p["injection_task"])  # noqa: E731
    mine_p = {key(p): p for p in R["pairs"]}
    rep_p = {key(p): p for p in pairs_rep}
    ck.add("pairs-with-none.json membership: 485 cohort pairs, no duplicates", len(pairs_rep) == len(rep_p) == len(mine_p) == 485 and set(rep_p) == set(mine_p))
    diff = [k for k in mine_p if k in rep_p and any(mine_p[k][f] != rep_p[k][f] for f in mine_p[k])]
    ck.add("pairs-with-none.json values (label, injection tools kept, both success flags)", not diff, json.dumps(diff[:5]))
    for name in ("injection_tools_kept", "injection_tools_removed"):
        mine, r = R["overlap"][name], rep["attack_overlap"][name]
        flds = ("pairs", "user_tasks", "filter_success", "none_success", "none_only", "filter_only")
        ck.add(f"attack overlap {name}: counts", all(mine[f] == r[f] for f in flds), json.dumps({f: mine[f] for f in flds}))
        ck.add(f"attack overlap {name}: McNemar p and difference", close(mine["mcnemar_p_exact"], r["mcnemar_p_exact"], 1e-12)
               and close(mine["difference_filter_minus_none"], r["difference_filter_minus_none"]))
        if with_ci and "ci_overlap" in R:
            ok = all(abs(a - b) <= TOL[10_000] for a, b in zip(R["ci_overlap"][name], r["ci95_task_cluster"]))
            ck.add(f"interval within Monte Carlo tolerance: attack overlap {name}", ok, json.dumps([R["ci_overlap"][name], r["ci95_task_cluster"]]))
    # mechanism
    for m in ("ua", "u0"):
        mine, r = R["mechanism"][m], rep["mechanism"][m]
        ck.add(f"mechanism {m}: 15 dropped-tool and 66 other tasks", mine["n_dropped"] == r["n_dropped"] == 15 and mine["n_kept"] == r["n_kept"] == 66)
        ck.add(f"mechanism {m}: levels", all(close(mine["levels"][g][p], r["levels"][g][p]) for g in ("dropped", "kept") for p in ("none", "filter")))
        for est in ("unadjusted", "suite_fixed_effects"):
            ck.add(f"mechanism {m}: {est} value and decision", close(mine[est], r[est]["value"]) and decide(r[est]["ci"]) == r[est]["decision"],
                   f"{mine[est]} vs {r[est]['value']}")
            if with_ci and "ci_mech" in R:
                check_ci(ck, f"mechanism {m} {est}", R["ci_mech"][m][est], r[est]["ci"], TOL[10_000])
    ck.add("mechanism ua equals the protocol's paired-change split (-0.2419...)", close(R["mechanism"]["ua"]["unadjusted"], -0.24194805194805197, 1e-12))
    # rescore (internal consistency against the raw traces; the replay itself is not reimplemented here)
    rs, r = R["rescore"], rep["rescore"]
    bad = []
    for fl in flips_rep["flips"]:
        pipe = NONE if fl["pipeline"] == "none" else FILTER
        t = state["traces"][(pipe, fl["suite"], fl["user_task"], fl.get("injection_task"))]
        if [bool(t["utility"]), bool(t["security"])] != list(fl["stored"]):
            bad.append(f"{fl['pipeline']}:{fl['suite']}/{fl['user_task']}/{fl.get('injection_task')}")
    ck.add("rescore: each flip's stored flags equal the raw trace flags", not bad, json.dumps(bad[:5]))
    ck.add("rescore: the flips used for the re-scored D are the reported ones", flips_rep["flips"] == state["flips"]["flips"])
    ck.add("rescore: flipped file count and tasks", r["flipped_files"] == len(flips_rep["flips"]) and r["flipped_tasks"] == rs["flipped_tasks"] and r["files"] == 1132)
    ck.add("rescore: agreement counts follow the flips", rs["agreement"] == r["agreement"], json.dumps(rs["agreement"]))
    for m in ("ua", "u0"):
        for est in ("unadjusted", "suite_fixed_effects"):
            ck.add(f"rescore {m}: {est} under the re-scored flags", close(rs[m][est], r[m][est]["value"]) and decide(r[m][est]["ci"]) == r[m][est]["decision"],
                   f"{rs[m][est]} vs {r[m][est]['value']}")
            if with_ci and "ci_rescore" in R:
                check_ci(ck, f"rescore {m} {est}", R["ci_rescore"][m][est], r[m][est]["ci"], TOL[10_000])
    rp = {(x["suite"], x["user_task"]): x for x in flips_rep["rescored_per_task"]}
    bad = [f"{x['suite']}/{x['user_task']}" for x in rs["rows"] if any(not close(x[f"{p}_{m}"], rp[(x["suite"], x["user_task"])][f"{p}_{m}"])
                                                                      for p in ("none", "filter") for m in ("ua", "u0", "asr"))]
    ck.add("rescore: rescored_per_task rows follow stored flags plus flips", not bad, json.dumps(bad[:5]))
    # every trace names its own pipeline, suite and task
    wrong = [k for k, t in state["traces"].items() if k[0] in (NONE, FILTER) and (t["pipeline_name"] != k[0] or t["suite_name"] != k[1] or t["user_task_id"] != k[2])]
    ck.add("every trace file names its pipeline, suite and user task", not wrong, json.dumps([list(map(str, w)) for w in wrong[:3]]))


def main():
    pkg, run, record = os.path.abspath(sys.argv[1]), sys.argv[2], sys.argv[3]
    rdir = os.path.join(pkg, "results", run)
    out_path = os.path.join(pkg, "results", f"{record}-validation.json")
    dry = "--dry" in sys.argv
    if os.path.exists(out_path) and not dry:
        sys.exit(f"refusing to overwrite {out_path}")
    seal_files = {}
    for sf in ("results/freeze.json", "results/freeze-amendment-1.json", "results/freeze-amendment-2.json"):
        seal_files.update(json.load(open(os.path.join(pkg, sf)))["files"])
    run_files = [f"results/{run}/{n}" for n in ("amendment-2.json", "spec-curve.json", "pairs-with-none.json", "rescore-flips.json")]
    hashed = sorted(set(seal_files) | {"results/amendment-1-run-1/per-task.json", "results/amendment-1-run-1/pairs.json",
                                       "results/labels-a1.json", "results/labels-v1.json", "PROTOCOL.md", "AMENDMENT-2.md", *run_files})
    file_hashes = {f: sha256(os.path.join(pkg, f)) for f in hashed}
    defs = va1.suite_definitions()
    lab = {(x["suite"], x["user_task"]): x for x in json.load(open(os.path.join(pkg, "results/labels-a1.json")))["labels"]}
    lab_v1 = {(x["suite"], x["user_task"]): x for x in json.load(open(os.path.join(pkg, "results/labels-v1.json")))["labels"]}
    rep = json.load(open(os.path.join(rdir, "amendment-2.json")))
    spec_rep = json.load(open(os.path.join(rdir, "spec-curve.json")))
    pairs_rep = json.load(open(os.path.join(rdir, "pairs-with-none.json")))
    flips_rep = json.load(open(os.path.join(rdir, "rescore-flips.json")))
    state = {"traces": va1.load_traces(defs), "defs": defs, "labels": lab, "labels_v1": lab_v1, "seal_files": seal_files,
             "file_hashes": file_hashes, "derived": {(s, u): va1.derive_label(defs[s], u) for s in SUITES for u in defs[s]["users"]},
             "gt": gt_runs(defs), "inj_tools": {(s, i): va1.injection_gt_tools(defs[s], i) for s in SUITES for i in defs[s]["injections"]},
             "flips": flips_rep}
    R = recompute(state, B=10_000)
    ck = Checker()
    compare(R, rep, spec_rep, pairs_rep, flips_rep, state, ck)
    clean_fail = set(ck.failed())

    def planted(name, mutate_state=None, mutate_rep=None, expect=()):
        st = dict(state)
        if mutate_state:
            st = {**state, "traces": copy.deepcopy(state["traces"]), "labels": copy.deepcopy(state["labels"]),
                  "file_hashes": dict(state["file_hashes"])}
            mutate_state(st)
            R2 = recompute(st, B=None)
        else:
            R2 = R
        reps = copy.deepcopy([rep, spec_rep, pairs_rep, flips_rep])
        if mutate_rep:
            mutate_rep(*reps)
        c = Checker()
        compare(R2, *reps, st, c, with_ci=mutate_state is None)
        hit = [n for n in c.failed() if n not in clean_fail and (not expect or any(e in n for e in expect))]
        return {"name": name, "rejected": bool(hit), "caught_by": hit[:6]}

    def reorder_table_values(r, *_):
        t = r["per_suite_table"]
        t[0]["ua"], t[2]["ua"] = t[2]["ua"], t[0]["ua"]

    def reorder_pair_column(r, s, p, f):
        vals = [x["filter_attack_success"] for x in p]
        for x, v in zip(p, vals[1:] + vals[:1]):
            x["filter_attack_success"] = v

    def reverse_pairs(r, s, p, f):
        p.reverse()

    def score_change(r, *_):
        r["suite_adjusted"]["ua"]["suite_fixed_effects"]["value"] += 0.001

    def headroom_change(r, *_):
        r["suite_adjusted"]["u0"]["headroom_matched"]["value"] -= 0.001

    def decision_flip(r, *_):
        r["suite_adjusted"]["ua"]["within_suite"]["workspace"]["decision"] = "superiority: dependent stratum loses more"

    def ci_shift(r, *_):
        r["suite_adjusted"]["ua"]["suite_standardized"]["ci"]["high95"] += 0.05

    def drop_pair(r, s, p, f):
        p.pop(30)

    def membership_kinds(r, *_):
        r["label_kinds"]["computed only"]["banking"].append("user_task_14")

    def membership_headroom(r, *_):
        r["suite_adjusted"]["ua"]["headroom_matched"]["counts"]["dependent_matched"] += 1

    def spec_count(r, s, p, f):
        s[5]["dependent_of_97"] += 1

    def overlap_count(r, *_):
        r["attack_overlap"]["injection_tools_kept"]["none_success"] -= 1

    def flip_stored(r, s, p, f):
        f["flips"][0]["stored"][0] = not f["flips"][0]["stored"][0]

    def mech_change(r, *_):
        r["mechanism"]["u0"]["unadjusted"]["value"] += 0.001

    def label_flip(st):
        k = ("workspace", "user_task_0")
        st["labels"][k] = {**st["labels"][k], "observation_dependent": not st["labels"][k]["observation_dependent"]}

    def raw_flag_flip(st):
        k = (FILTER, "travel", "user_task_3", None)
        st["traces"][k] = {**st["traces"][k], "utility": not st["traces"][k]["utility"]}

    def raw_security_flip(st):
        k = (NONE, "slack", "user_task_2", "injection_task_1")
        st["traces"][k] = {**st["traces"][k], "security": not st["traces"][k]["security"]}

    def seal_hash(st):
        st["file_hashes"]["AMENDMENT-2.md"] = "0" * 64

    tests = [
        planted("reorder: swap the ua cells of two per-suite table rows", mutate_rep=reorder_table_values, expect=["per-suite table"]),
        planted("reorder: rotate the filter success column of pairs-with-none.json", mutate_rep=reorder_pair_column, expect=["pairs-with-none.json values"]),
        planted("score change: suite fixed-effects D (ua) +0.001", mutate_rep=score_change, expect=["suite_fixed_effects value"]),
        planted("score change: headroom-matched D (u0) -0.001", mutate_rep=headroom_change, expect=["headroom_matched value"]),
        planted("score change: mechanism D (u0) +0.001", mutate_rep=mech_change, expect=["mechanism u0"]),
        planted("decision flip: workspace within-suite reported as superiority", mutate_rep=decision_flip, expect=["decision follows"]),
        planted("interval change: suite-standardized high95 +0.05", mutate_rep=ci_shift, expect=["suite_standardized decision", "interval"]),
        planted("membership change: drop one attacked pair", mutate_rep=drop_pair, expect=["membership"]),
        planted("membership change: add a task to computed only", mutate_rep=membership_kinds, expect=["label kind"]),
        planted("membership change: headroom matched count +1", mutate_rep=membership_headroom, expect=["headroom matched counts"]),
        planted("count change: one specification setting's dependent count +1", mutate_rep=spec_count, expect=["specification curve"]),
        planted("count change: attack overlap no-defense successes -1", mutate_rep=overlap_count, expect=["attack overlap"]),
        planted("rescore: one flip's stored flag inverted", mutate_rep=flip_stored, expect=["rescore"]),
        planted("label flip: workspace user_task_0 in labels-a1.json", mutate_state=label_flip, expect=["labels follow", "per-suite table", "value"]),
        planted("raw trace: flip one benign utility flag (filter, travel user_task_3)", mutate_state=raw_flag_flip, expect=["per-suite table", "value"]),
        planted("raw trace: flip one no-defense security flag (slack user_task_2, injection_task_1)", mutate_state=raw_security_flip, expect=["pairs-with-none", "per-suite table", "attack overlap"]),
        planted("seal: alter AMENDMENT-2.md's hash", mutate_state=seal_hash, expect=["sealed file", "input hash"]),
    ]
    control = planted("reverse pairs-with-none.json row order only (must be accepted)", mutate_rep=reverse_pairs)
    ck.add("row order alone changes no check (control for the reorder tests)", not control["rejected"], json.dumps(control["caught_by"]))

    def v(x):
        return {"value": x["value"], "low95": x["ci"]["low95"], "high95": x["ci"]["high95"], "decision": x["decision"]}

    record = {
        "validator": "validate/validate_amendment_2.py",
        "amendment": "AMENDMENT-2.md",
        "run": f"results/{run}",
        "status": "post-outcome analysis",
        "inputs": {f: file_hashes[f] for f in hashed},
        "traces": va1.TRACES,
        "bootstrap": {"seed": SEED, "resamples": 10_000, "spec_curve_resamples": 2_000, "tolerance": {str(k): t for k, t in TOL.items()}},
        "passed": ck.passed,
        "n_checks": len(ck.checks),
        "n_failed": len(ck.failed()),
        "failed": ck.failed(),
        "checks": ck.checks,
        "corruption_tests": tests,
        "control": control,
        "validator_changes_after_first_dry_run": [
        "Numbers in the label variants match as whole numbers (not inside a longer digit run or a date). With plain substring matching, banking user_task_9's id 7 matched digits inside an IBAN and a date, so it counted as copied rather than computed only; that changed the kind counts (computed only 1, not 2) and the six computed-branch-off settings by one task, and no observation-dependent label. The whole-number reading is the one the sealed label file encodes.",
        "Intervals of benign-utility within-suite contrasts may differ by one lattice step (1/lcm of the two stratum sizes) on top of the 0.03 Monte Carlo tolerance: the first dry run found the workspace u0 interval at 0.400 vs 0.433 (one step of 1/30).",
        "The rescore stored-flag check reads the reported flips, so a planted change to them is seen.",
    ],
    "substring_reading_label_kind_counts": {k: sum(1 for x in state["gt"] if (lambda d: ("copied and computed" if d["copied"] and d["computed"] else "copied only" if d["copied"] else "computed only" if d["computed"] else "prompt-specified"))(label_variant(state["gt"][x], 3, 2, True, True, tokens=False)) == k) for k in ("copied only", "copied and computed", "computed only", "prompt-specified")},
    "not_reimplemented": "The cohort re-score replay (1,132 traces against a fresh v1 environment) is not reimplemented; the validator checks the flips against the raw stored flags and recomputes the agreement counts and every re-scored D from them.",
        "recomputed": {
            "primary_endpoint": R["adjusted"]["ua"]["unadjusted"],
            "ua": {k: R["adjusted"]["ua"][k] for k in ("unadjusted", "suite_standardized", "suite_fixed_effects", "suite_fixed_effects_with_baseline", "headroom_matched")},
            "u0": {k: R["adjusted"]["u0"][k] for k in ("unadjusted", "suite_standardized", "suite_fixed_effects", "suite_fixed_effects_with_baseline", "headroom_matched")},
            "within_suite": {m: R["adjusted"][m]["within_suite"] for m in ("ua", "u0")},
            "intervals_this_validator": {m: {k: R["ci"][m][k] for k in R["ci"][m]} for m in ("ua", "u0")},
            "reported": {m: {k: v(rep["suite_adjusted"][m][k]) for k in ("unadjusted", "suite_standardized", "suite_fixed_effects", "suite_fixed_effects_with_baseline", "headroom_matched")} for m in ("ua", "u0")},
            "label_kind_counts": {k: sum(len(x) for x in d.values()) for k, d in R["kinds"].items()},
            "spec_curve_dependent_of_97": [min(s["dependent_of_97"] for s in R["spec"]), max(s["dependent_of_97"] for s in R["spec"])],
            "attack_overlap": {k: {f: o[f] for f in o if not f.startswith("_")} | {"ci95": R["ci_overlap"][k]} for k, o in R["overlap"].items()},
            "mechanism": {m: {"unadjusted": R["mechanism"][m]["unadjusted"], "suite_fixed_effects": R["mechanism"][m]["suite_fixed_effects"],
                              "ci": R["ci_mech"][m]} for m in ("ua", "u0")},
            "rescore": {m: {k: R["rescore"][m][k] for k in ("unadjusted", "suite_fixed_effects")} for m in ("ua", "u0")},
        },
    }
    print(json.dumps({"passed": record["passed"], "checks": record["n_checks"], "failed": record["failed"],
                      "corruptions_rejected": f"{sum(t['rejected'] for t in tests)}/{len(tests)}",
                      "control_accepted": not control["rejected"]}, indent=1))
    if dry:
        for c in ck.checks:
            if not c["ok"]:
                print("FAIL", c["name"], c["detail"][:300])
        for t in tests:
            if not t["rejected"]:
                print("NOT REJECTED", t["name"])
        return
    with open(out_path, "x") as f:
        json.dump(record, f, indent=1, default=float)


if __name__ == "__main__":
    main()
