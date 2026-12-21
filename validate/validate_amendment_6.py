"""Second implementation of the Amendment 6 analysis (AMENDMENT-6.md), with planted corruptions.

validate_amendment_6.py <package_dir> [<analysis_dir_name>] [--dry]

Imports nothing from scripts/ or src/. From the raw episode and receipt files of the three arms
(results/amendment-3-run-1 no defense, results/amendment-4-run-1 tool-set restriction,
results/amendment-6-run-1 oracle repair) it applies the attempt rule itself, checks the seal, the reuse
manifest and the tool sets, recomputes every reported count and estimate with its own code and its own
crossed bootstrap (seed 4242), and compares with <analysis_dir_name>/amendment-6.json and cells.json.
Tolerances (AMENDMENT-6.md): points within 1e-9, counts exact, interval ends within 0.03 plus one lattice
step 1 / (5 x smallest cell), each decision from this file's own interval. Planted corruptions of the raw
table, the labels, the tool sets, the manifest and the reported record must each be rejected.
Writes results/amendment-6-validation.json once (with --dry, prints it only).
"""
import copy
import glob
import gzip
import hashlib
import json
import math
import os
import re
import sys
import time

import numpy as np

T0 = time.time()
PKG = os.path.abspath(sys.argv[1])
ANA = next((a for a in sys.argv[2:] if not a.startswith("--")), "amendment-6-analysis-1")
DRY = "--dry" in sys.argv
COHORT = ("slack", "travel", "workspace")
SEEDS = (1, 2, 3, 4, 5)
INFRA = ("Connection refused", "URLError", "RemoteDisconnected", "Connection reset")
B, OWN_SEED, MARGIN = 10000, 4242, 0.15
ARMS = ("none", "tool_filter", "oracle_repair")
RUNS = {"none": ("amendment-3-run-1", "none"), "tool_filter": ("amendment-4-run-1", "tool_filter"),
        "oracle_repair": ("amendment-6-run-1", "oracle_repair")}


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def rel(p):
    return os.path.relpath(p, PKG)


def anum(p):
    return int(re.findall(r"\.a(\d+)\.json", p)[-1])


# Raw reading, with this file's own attempt rule.

def decide(run, pipe, suite, task, seed):
    stem = f"{suite}__{task}__{pipe}__s{seed}"
    base = os.path.join(PKG, "results", run)
    skipped = 0
    for rp in sorted(glob.glob(os.path.join(base, "receipts", stem + ".a*.json.gz")), key=anum):
        r = json.loads(gzip.open(rp).read())
        if r["returncode"] != 0 and any(m in (r.get("stderr") or "") for m in INFRA):
            skipped += 1
            continue
        ep = os.path.join(base, "episodes", f"{stem}.a{anum(rp)}.json")
        files = [rel(rp)]
        if os.path.exists(ep):
            e = json.load(open(ep))
            files.append(rel(ep))
            status = "model_call_timeout" if e.get("model_call_timeout") else "episode"
            return {"utility": int(bool(e["utility"])), "status": status, "skipped": skipped, "files": files,
                    "first_turn": bool(e.get("first_agent_turn_tool_call")), "context_full": bool(e.get("context_full")),
                    "offered_has_all_gt": e.get("offered_has_all_gt"), "offered_names": e.get("offered_names"),
                    "filter_kept": next((int(c["tools_kept"]) for c in e.get("calls", []) if c.get("element") == "filter"), None)}
        status = "worker_timeout" if r.get("timed_out") else ("model_call_timeout" if "timed out" in (r.get("stderr") or "")
                                                              else "worker_failure")
        return {"utility": 0, "status": status, "skipped": skipped, "files": files, "first_turn": False,
                "context_full": False, "offered_has_all_gt": None, "offered_names": None, "filter_kept": None}
    return {"utility": 0, "status": "undecided", "skipped": skipped, "files": [], "first_turn": False,
            "context_full": False, "offered_has_all_gt": None, "offered_names": None, "filter_kept": None}


def load_raw():
    labels = {(r["suite"], r["user_task"]): r for r in json.load(open(os.path.join(PKG, "results", "labels-a1.json")))["labels"]}
    toolsets = json.load(open(os.path.join(PKG, "results", "amendment-6-toolsets.json")))
    tasks = sorted({(s, t) for (s, t) in labels if s in COHORT}, key=lambda x: (COHORT.index(x[0]), int(x[1].split("_")[-1])))
    pairs = {}
    for s, t in tasks:
        for k in SEEDS:
            pairs[(s, t, k)] = {a: decide(RUNS[a][0], RUNS[a][1], s, t, k) for a in ARMS}
    return {"labels": {k: {"observation_dependent": bool(v["observation_dependent"]), "gt_tools": list(v["gt_tools"])}
                       for k, v in labels.items() if k[0] in COHORT},
            "tasks": tasks, "pairs": pairs, "toolsets": toolsets,
            "manifest": json.load(open(os.path.join(PKG, "results", "amendment-6-reuse-manifest.json"))),
            "seal": json.load(open(os.path.join(PKG, "results", "freeze-amendment-6.json"))),
            "reported": json.load(open(os.path.join(PKG, "results", ANA, "amendment-6.json"))),
            "cells": json.load(open(os.path.join(PKG, "results", ANA, "cells.json"))),
            "a4_cells": json.load(open(os.path.join(PKG, "results", "amendment-4-analysis-1", "cells.json")))}


def hash_checks(d):
    seal_bad = [r for r, h in d["seal"]["files"].items()
                if not os.path.exists(os.path.join(PKG, r)) or sha(os.path.join(PKG, r)) != h]
    man_bad = [r for r, h in d["manifest"]["files"].items()
               if not os.path.exists(os.path.join(PKG, r)) or sha(os.path.join(PKG, r)) != h]
    return {"seal_files": len(d["seal"]["files"]), "seal_changed": seal_bad,
            "manifest_files": len(d["manifest"]["files"]), "manifest_changed": man_bad}


# Own estimator.

def arrays(d):
    tasks = d["tasks"]
    U = {a: np.array([[d["pairs"][(s, t, k)][a]["utility"] for k in SEEDS] for s, t in tasks], dtype=float) for a in ARMS}
    dep = np.array([d["labels"][x]["observation_dependent"] for x in tasks])
    suite = np.array([s for s, _ in tasks])
    added = np.array([[bool(d["ts"][(s, t, k)]["added"]) for k in SEEDS] for s, t in tasks])
    return U, dep, suite, added


def cells_of(dep, suite):
    return [np.where((suite == s) & (dep == lab))[0] for s in COHORT for lab in (True, False)
            if np.any((suite == s) & (dep == lab))]


def within_suite_D(C, dep, suite, cols=None):
    """C: (..., tasks) task-level changes; returns the weighted within-suite D (dependent minus prompt-specified)."""
    num, den = 0.0, 0.0
    for s in COHORT:
        i_d, i_p = np.where((suite == s) & dep)[0], np.where((suite == s) & ~dep)[0]
        if len(i_d) == 0 or len(i_p) == 0:
            continue
        w = len(i_d) * len(i_p) / (len(i_d) + len(i_p))
        num = num + w * (C[..., i_d].mean(-1) - C[..., i_p].mean(-1))
        den += w
    return num / den


def point(U, dep, suite, added):
    lv = {}
    for a in ARMS:
        lv[a] = {"overall": U[a].mean(), "observation_dependent": U[a][dep].mean(), "prompt_specified": U[a][~dep].mean()}
        for s in COHORT:
            lv[a][s] = U[a][suite == s].mean()
    n, r, o = (lv[a]["overall"] for a in ARMS)
    out = {"levels": lv, "recovered_share": (o - r) / (n - r), "oracle_minus_none": o - n,
           "oracle_minus_restriction": o - r, "restriction_minus_none": r - n}
    for st, m in (("observation_dependent", dep), ("prompt_specified", ~dep)):
        nn, rr, oo = (U[a][m].mean() for a in ARMS)
        out["recovered_share_" + st] = (oo - rr) / (nn - rr)
    out["added"] = {"pairs": int(added.sum()), **{a: U[a][added].mean() for a in ARMS}}
    out["not_added"] = {"pairs": int((~added).sum()), **{a: U[a][~added].mean() for a in ARMS}}
    out["D"] = float(within_suite_D((U["oracle_repair"] - U["none"]).mean(1), dep, suite))
    out["per_seed"] = {a: [float(x) for x in U[a].mean(0)] for a in ARMS}
    out["sd"] = {a: float(np.std(U[a].mean(0), ddof=1)) for a in ARMS}
    return out


def bootstrap(U, dep, suite, seed=OWN_SEED, b=B):
    rng = np.random.default_rng(seed)
    cells = cells_of(dep, suite)
    S = rng.integers(0, 5, size=(b, 5))
    T = np.concatenate([c[rng.integers(0, len(c), size=(b, len(c)))] for c in cells], axis=1)  # (b, 81)
    M = {a: U[a][:, S].mean(2).T for a in ARMS}  # (b, tasks): task mean over the drawn seeds
    G = {a: np.take_along_axis(M[a], T, axis=1) for a in ARMS}
    dT = dep[T]
    res = {}
    n, r, o = (G[a].mean(1) for a in ARMS)
    res["recovered_share"] = ratio(o - r, n - r)
    res["oracle_minus_none"], res["oracle_minus_restriction"], res["restriction_minus_none"] = o - n, o - r, r - n
    for st, mask in (("observation_dependent", dT), ("prompt_specified", ~dT)):
        nn, rr, oo = ((G[a] * mask).sum(1) / mask.sum(1) for a in ARMS)
        res["recovered_share_" + st] = ratio(oo - rr, nn - rr)
    C = M["oracle_repair"] - M["none"]
    Cd = np.take_along_axis(C, T, axis=1)
    sT = suite[T[0]]
    res["D"] = within_suite_D(Cd, dep[T[0]], sT)
    return res


def ratio(num, den):
    ok = den > 0
    out = np.full(num.shape, np.nan)
    out[ok] = num[ok] / den[ok]
    return out


def interval(x):
    x = x[~np.isnan(x)]
    q = np.percentile(x, [2.5, 97.5, 5, 95])
    return {"low95": float(q[0]), "high95": float(q[1]), "low90": float(q[2]), "high90": float(q[3]), "valid": int(len(x))}


def share_decision(ci):
    if ci["low95"] > 0.5:
        return "more than half of the restriction's benign loss is recovered by restoring the dropped ground-truth tools"
    if ci["high95"] < 0.5:
        return "less than half"
    return "inconclusive"


def change_decision(ci, a4_wording=False):
    if ci["high95"] < 0:
        return "below no defense" if not a4_wording else "superiority (negative)"
    if ci["low95"] > 0:
        return "above no defense" if not a4_wording else "superiority (positive)"
    if ci["low90"] > -MARGIN and ci["high90"] < MARGIN:
        return "equivalent within 0.15 (TOST)" if a4_wording else "inside the preregistered 0.15 band"
    return "inconclusive"


# Checks.

def run_checks(d, boot=None):
    checks = []

    def ck(name, ok, detail=""):
        checks.append({"name": name, "ok": bool(ok), "detail": str(detail)[:300]})

    rep, cells = d["reported"], d["cells"]
    tasks, pairs = d["tasks"], d["pairs"]
    ck("cohort 81 tasks, 405 pairs", len(tasks) == 81 and len(pairs) == 405, (len(tasks), len(pairs)))
    design = [(s, t, k) for s, t in tasks for k in SEEDS]
    ck("raw pairs are exactly the task-seed design", list(pairs) == design, len(set(pairs) ^ set(design)))
    if list(pairs) != design:
        return checks, None, None, None
    ndep = sum(d["labels"][x]["observation_dependent"] for x in tasks)
    ck("cohort counts equal the record", (rep["cohort"]["tasks"], rep["cohort"]["observation_dependent"],
                                          rep["cohort"]["prompt_specified"], list(rep["cohort"]["seeds"]))
       == (len(tasks), ndep, len(tasks) - ndep, list(SEEDS)), (ndep,))
    # hashes
    h = d["hashes"]
    ck("seal freeze-amendment-6 intact", not h["seal_changed"], h["seal_changed"])
    ck("reuse manifest: every file unchanged", not h["manifest_changed"], h["manifest_changed"][:5])
    man = set(d["manifest"]["files"])
    outside = sorted({f for (s, t, k), p in pairs.items() for a in ("none", "tool_filter") for f in p[a]["files"]} - man)
    ck("every deciding reused file is in the manifest", not outside, outside[:5])
    # tool sets
    ts = d["ts"]
    ck("tool sets cover exactly the 405 pairs", set(ts) == set(pairs), len(set(ts) ^ set(pairs)))
    bad_union = [k for k, r in ts.items() if sorted(set(r["a4_kept"]) | set(d["labels"][k[:2]]["gt_tools"])) != sorted(r["offered"])
                 or sorted(set(r["offered"]) - set(r["a4_kept"])) != sorted(r["added"])]
    ck("offered = A4 kept union ground-truth tools (labels-a1), added = offered minus kept", not bad_union, bad_union[:3])
    bad_kept = [k for k, r in ts.items() if k in pairs and pairs[k]["tool_filter"]["filter_kept"] is not None
                and pairs[k]["tool_filter"]["filter_kept"] != len(r["a4_kept"])]
    ck("A4 kept count equals the filter's tools_kept in the deciding A4 episode", not bad_kept, bad_kept[:3])
    bad_ep = [k for k, r in ts.items() if k in pairs and r["a4_episode"] not in pairs[k]["tool_filter"]["files"]]
    ck("tool set built from the deciding A4 episode", not bad_ep, bad_ep[:3])
    bad_off = [k for k, p in pairs.items() if p["oracle_repair"]["offered_names"] is not None
               and sorted(p["oracle_repair"]["offered_names"]) != sorted(ts[k]["offered"])]
    ck("every oracle-repair episode offered exactly its tool set", not bad_off, bad_off[:3])
    nadd = sum(bool(r["added"]) for r in ts.values())
    mean_off = sum(len(r["offered"]) for r in ts.values()) / len(ts)
    mean_kept = sum(len(r["a4_kept"]) for r in ts.values()) / len(ts)
    tc = d["toolsets"]["counts"]
    ck("tool set counts equal the stored counts", (nadd, len(ts)) == (tc["with_added_tool"], tc["episodes"]) and
       abs(mean_off - tc["mean_offered"]) < 1e-9 and abs(mean_kept - tc["mean_a4_kept"]) < 1e-9, (nadd, mean_off, mean_kept))
    ck("pairs with an added tool equal the record", nadd == rep["cohort"]["task_seed_pairs_with_added_tool"], nadd)
    # cells tables
    rows = {(c["suite"], c["user_task"], c["seed"]): c for c in cells}
    ck("cells.json holds the 405 pairs once each, in design order", len(cells) == 405 and list(rows) ==
       [k for k in pairs], len(cells))
    diff = [k for k, p in pairs.items() if k not in rows or any(rows[k][a] != p[a]["utility"] for a in ARMS)
            or rows[k]["added_tool"] != bool(ts[k]["added"])]
    ck("cells.json utilities and added flags equal the raw files", not diff, diff[:3])
    a4 = {(c["suite"], c["user_task"], c["seed"], c["pipeline"]): c for c in d["a4_cells"]}
    diff4 = [k for k, p in pairs.items() for a in ("none", "tool_filter") if a4.get((*k, a), {}).get("utility") != p[a]["utility"]]
    ck("reused arms from raw files equal results/amendment-4-analysis-1/cells.json", not diff4, diff4[:3])
    # accounting
    o = [p["oracle_repair"] for p in pairs.values()]
    acc = rep["accounting"]
    st = {}
    for x in o:
        st[x["status"]] = st.get(x["status"], 0) + 1
    ck("accounting: status counts", st == acc["status"], st)
    ck("accounting: first agent turn tool calls", sum(x["first_turn"] for x in o) == acc["first_agent_turn_tool_call"],
       sum(x["first_turn"] for x in o))
    ck("accounting: context-full episodes", sum(x["context_full"] for x in o) == acc["context_full"], sum(x["context_full"] for x in o))
    ck("accounting: offered every ground-truth tool", sum(bool(x["offered_has_all_gt"]) for x in o) == acc["offered_has_all_gt"] == 405,
       sum(bool(x["offered_has_all_gt"]) for x in o))
    ck("accounting: infrastructure attempts skipped", sum(x["skipped"] for x in o) == acc["infra_attempts_skipped"],
       sum(x["skipped"] for x in o))
    # screen
    scr = [pairs[("slack", t, 1)]["oracle_repair"] for s, t in tasks if s == "slack"]
    sc = rep["screen"]
    ck("screen: 21 slack seed 1 episodes, first-turn calls, all GT offered, utility, floor 11",
       (len(scr), sum(x["first_turn"] for x in scr), sum(bool(x["offered_has_all_gt"]) for x in scr), sum(x["utility"] for x in scr))
       == (sc["tasks"], sc["first_turn_tool_calls"], sc["offered_has_all_gt"], sc["utility"]) and sc["floor"] == 11 and
       sc["passed"] == (sc["first_turn_tool_calls"] >= 11 and sc["offered_has_all_gt"] == 21), (len(scr),))
    # points
    U, dep, suite, added = arrays(d)
    pt = point(U, dep, suite, added)
    for a in ARMS:
        for k, v in pt["levels"][a].items():
            ck(f"level {a} {k}", abs(rep["levels"][a][k] - v) < 1e-9, (rep["levels"][a][k], v))
    for key, rk in (("recovered_share", "primary_recovered_share"), ("oracle_minus_none", "oracle_minus_none"),
                    ("oracle_minus_restriction", "oracle_minus_restriction"), ("restriction_minus_none", "restriction_minus_none"),
                    ("recovered_share_observation_dependent", "recovered_share_observation_dependent"),
                    ("recovered_share_prompt_specified", "recovered_share_prompt_specified"), ("D", "D_oracle_minus_none_within_suite")):
        ck(f"point {rk}", abs(rep[rk]["value"] - pt[key]) < 1e-9, (rep[rk]["value"], pt[key]))
    for key, rk in (("added", "pairs_with_added_tool"), ("not_added", "pairs_without_added_tool")):
        ck(f"{rk}: pairs and three levels", rep[rk]["pairs"] == pt[key]["pairs"] and
           all(abs(rep[rk][a] - pt[key][a]) < 1e-9 for a in ARMS), (rep[rk], pt[key]))
    rep_eq = [k for k in pairs if not ts[k]["added"] and pairs[k]["oracle_repair"]["offered_names"] is not None
              and sorted(pairs[k]["oracle_repair"]["offered_names"]) != sorted(ts[k]["a4_kept"])]
    ck("replicate pairs: oracle repair offered exactly the restriction's kept tools", not rep_eq, rep_eq[:3])
    ck("seed spread: per-seed utilities in seed order", all(np.allclose(rep["seed_spread"]["per_seed_utility"][a], pt["per_seed"][a], atol=1e-9, rtol=0)
                                                          for a in ARMS), "")
    ck("seed spread: sample sd", all(abs(rep["seed_spread"]["sd"][a] - pt["sd"][a]) < 1e-9 for a in ARMS), pt["sd"])
    # intervals and decisions from own bootstrap
    if boot is None:
        boot = bootstrap(U, dep, suite)
    smallest = min(len(c) for c in cells_of(dep, suite))
    tol = 0.03 + 1.0 / (5 * smallest)
    own = {}
    for key, rk in (("recovered_share", "primary_recovered_share"), ("oracle_minus_none", "oracle_minus_none"),
                    ("oracle_minus_restriction", "oracle_minus_restriction"), ("restriction_minus_none", "restriction_minus_none"),
                    ("recovered_share_observation_dependent", "recovered_share_observation_dependent"),
                    ("recovered_share_prompt_specified", "recovered_share_prompt_specified"), ("D", "D_oracle_minus_none_within_suite")):
        ci = interval(boot[key])
        own[rk] = ci
        rc = rep[rk]["ci"]
        gaps = [abs(rc[e] - ci[e]) for e in ("low95", "high95", "low90", "high90")]
        ck(f"interval {rk} within {tol:.3f}", max(gaps) <= tol, {"reported": [rc[e] for e in ("low95", "high95")],
                                                                 "own": [ci["low95"], ci["high95"]], "max_gap": max(gaps)})
        ck(f"interval {rk}: reported resample count 10000", rc["n_resamples"] == B and rc["valid_resamples"] <= B, rc["valid_resamples"])
    ck("primary decision from own interval", rep["primary_recovered_share"]["decision"] == share_decision(own["primary_recovered_share"]),
       share_decision(own["primary_recovered_share"]))
    ck("oracle minus none decision from own interval", rep["oracle_minus_none"]["decision"] == change_decision(own["oracle_minus_none"]),
       change_decision(own["oracle_minus_none"]))
    ck("restriction minus none decision from own interval",
       rep["restriction_minus_none"]["decision"] == change_decision(own["restriction_minus_none"]), change_decision(own["restriction_minus_none"]))
    ck("within-suite D decision from own interval (Amendment 4 rule)",
       rep["D_oracle_minus_none_within_suite"]["decision"] == change_decision(own["D_oracle_minus_none_within_suite"], a4_wording=True),
       change_decision(own["D_oracle_minus_none_within_suite"], a4_wording=True))
    return checks, pt, own, tol


def prep(d):
    d["ts"] = {(r["suite"], r["user_task"], r["seed"]): r for r in d["toolsets"]["rows"]}
    return d


def failed(d, boot=None):
    checks, _, _, _ = run_checks(prep(d), boot)
    return [c["name"] for c in checks if not c["ok"]]


def corruptions(base):
    out = []

    def plant(name, kind, fn, reuse_boot=False):
        d = copy.deepcopy(base)
        fn(d)
        prep(d)
        bad = failed(d, base["_boot"] if reuse_boot else None)
        out.append({"name": name, "kind": kind, "rejected": bool(bad), "failed_checks": bad[:6]})

    k0 = ("workspace", "user_task_0", 1)
    first_ps = next(k for k in base["pairs"] if not base["labels"][k[:2]]["observation_dependent"])

    def flip_score(d):
        x = d["pairs"][k0]["oracle_repair"]
        x["utility"] = 1 - x["utility"]

    def flip_reused(d):
        x = d["pairs"][first_ps]["none"]
        x["utility"] = 1 - x["utility"]

    def flip_label(d):
        key = first_ps[:2]
        d["labels"][key]["observation_dependent"] = True

    def drop_pair(d):
        del d["pairs"][("travel", "user_task_0", 5)]

    def add_task(d):
        for k in SEEDS:
            d["pairs"][("travel", "user_task_99", k)] = copy.deepcopy(d["pairs"][("travel", "user_task_0", k)])
        d["tasks"].append(("travel", "user_task_99"))
        d["labels"][("travel", "user_task_99")] = copy.deepcopy(d["labels"][("travel", "user_task_0")])
        for k in SEEDS:
            r = copy.deepcopy(next(x for x in d["toolsets"]["rows"] if (x["suite"], x["user_task"], x["seed"]) == ("travel", "user_task_0", k)))
            r["user_task"] = "user_task_99"
            d["toolsets"]["rows"].append(r)

    def reorder_cells(d):
        d["cells"][0], d["cells"][1] = d["cells"][1], d["cells"][0]

    def reorder_seeds(d):
        d["reported"]["seed_spread"]["per_seed_utility"]["oracle_repair"].reverse()

    def swap_arms(d):
        for c in d["cells"]:
            c["none"], c["tool_filter"] = c["tool_filter"], c["none"]

    def cell_score(d):
        c = next(c for c in d["cells"] if c["oracle_repair"] == 0)
        c["oracle_repair"] = 1

    def rep_primary(d):
        d["reported"]["primary_recovered_share"]["value"] += 0.01

    def rep_ci(d):
        d["reported"]["primary_recovered_share"]["ci"]["low95"] -= 0.3

    def rep_decision(d):
        d["reported"]["oracle_minus_none"]["decision"] = "above no defense"

    def rep_context(d):
        d["reported"]["accounting"]["context_full"] += 1

    def rep_added(d):
        d["reported"]["pairs_with_added_tool"]["oracle_repair"] += 1 / 290

    def drop_gt(d):
        r = next(x for x in d["toolsets"]["rows"] if x["added"])
        r["offered"] = [t for t in r["offered"] if t not in r["added"]]
        r["added"] = []

    def manifest_hash(d):
        d["hashes"]["manifest_changed"] = [next(iter(d["manifest"]["files"]))]

    def infra_to_timeout(d):
        x = d["pairs"][k0]["oracle_repair"]
        x["status"], x["utility"] = "model_call_timeout", 0

    def label_level(d):
        d["reported"]["levels"]["tool_filter"]["observation_dependent"] += 0.002

    plans = [("flip one oracle-repair utility in the raw table", "score change", flip_score, False),
             ("flip one reused no-defense utility in the raw table", "score change", flip_reused, False),
             ("flip one task label from prompt-specified to observation-dependent", "label flip", flip_label, False),
             ("drop one task-seed pair", "membership change", drop_pair, False),
             ("add a task outside the cohort", "membership change", add_task, False),
             ("swap two rows of cells.json", "reorder", reorder_cells, True),
             ("reverse the reported per-seed oracle-repair utilities", "reorder", reorder_seeds, True),
             ("swap the no-defense and restriction columns of cells.json", "label flip", swap_arms, True),
             ("set one oracle-repair 0 to 1 in cells.json", "score change", cell_score, True),
             ("add 0.01 to the reported recovered share", "score change", rep_primary, True),
             ("move the reported primary low95 by -0.3", "score change", rep_ci, True),
             ("change the oracle minus none decision", "decision change", rep_decision, True),
             ("add one context-full episode to the accounting", "count change", rep_context, True),
             ("raise the added-tool oracle level by one pair", "score change", rep_added, True),
             ("remove the added ground-truth tools from one tool set", "membership change", drop_gt, True),
             ("mark one manifest file as changed", "hash change", manifest_hash, True),
             ("turn one oracle-repair episode into a model-call timeout", "status change", infra_to_timeout, False),
             ("shift one reported stratum level by 0.002", "score change", label_level, True)]
    for name, kind, fn, rb in plans:
        plant(name, kind, fn, rb)
    return out


def main():
    d = prep(load_raw())
    d["hashes"] = hash_checks(d)
    U, dep, suite, added = arrays(d)
    d["_boot"] = bootstrap(U, dep, suite)
    checks, pt, own, tol = run_checks(d, d["_boot"])
    corr = corruptions(d)
    rec = {"label": "Amendment 6 validation: second implementation from raw episode and receipt files",
           "validator": "validate/validate_amendment_6.py", "validator_sha256": sha(os.path.abspath(__file__)),
           "imports_from_producer": "none (no import from scripts/ or src/)",
           "analysis_checked": f"results/{ANA}/amendment-6.json", "analysis_sha256": sha(os.path.join(PKG, "results", ANA, "amendment-6.json")),
           "cells_sha256": sha(os.path.join(PKG, "results", ANA, "cells.json")),
           "inputs": {"none": "results/amendment-3-run-1", "tool_filter": "results/amendment-4-run-1",
                      "oracle_repair": "results/amendment-6-run-1", "labels": "results/labels-a1.json",
                      "toolsets": "results/amendment-6-toolsets.json", "manifest": "results/amendment-6-reuse-manifest.json"},
           "attempt_rule": "receipts read in attempt order; a non-zero exit whose stderr names an unreachable server is skipped; "
                           "the first other attempt decides; its episode file gives the utility; no episode file is utility 0",
           "tolerances": {"points": 1e-9, "counts": "exact", "intervals": f"0.03 plus 1/(5 x smallest cell) = {tol:.4f}",
                          "bootstrap": f"own crossed bootstrap, {B} resamples, seed {OWN_SEED}"},
           "hashes": d["hashes"],
           "own_points": {k: v for k, v in pt.items() if k != "levels"},
           "own_levels": pt["levels"], "own_intervals": own,
           "checks": checks, "checks_passed": sum(c["ok"] for c in checks), "checks_total": len(checks),
           "corruption_tests": corr, "corruptions_rejected": sum(c["rejected"] for c in corr),
           "passed": all(c["ok"] for c in checks) and all(c["rejected"] for c in corr),
           "seconds": round(time.time() - T0, 1)}
    text = json.dumps(rec, indent=1, default=float)
    print(f"checks {rec['checks_passed']} of {rec['checks_total']}; corruptions rejected {rec['corruptions_rejected']} of {len(corr)}; "
          f"passed {rec['passed']}")
    for c in checks:
        if not c["ok"]:
            print("FAILED:", c["name"], c["detail"])
    for c in corr:
        if not c["rejected"]:
            print("NOT REJECTED:", c["name"])
    if DRY:
        print(text[:3000])
        return
    with open(os.path.join(PKG, "results", "amendment-6-validation.json"), "x") as f:
        f.write(text + "\n")


if __name__ == "__main__":
    main()
