"""Second implementation of the Amendment 7 analysis (AMENDMENT-7.md), with planted corruptions.

validate_amendment_7.py <package_dir> [<analysis_dir_name>] [--dry]

Imports nothing from scripts/ or src/. Run it with environment/.venv/bin/python: it needs numpy and AgentDojo's
suite definitions (for the suite tool lists of the placebo re-draw). From the raw episode and receipt files of the
five arms (results/amendment-3-run-1 no defense, results/amendment-4-run-1 tool-set restriction,
results/amendment-6-run-1 Amendment 6 oracle repair, results/amendment-7-run-1 placebo and oracle-repair replicate)
it applies the attempt rule itself, checks the seals, both reuse manifests, every offered set against the sealed
tool sets, re-draws every placebo set and run order from random.Random(20261219), recomputes every reported count
and estimate with its own code and its own crossed bootstrap (seed 4343), and compares with
<analysis_dir_name>/amendment-7.json and cells.json. Tolerances (AMENDMENT-7.md): points within 1e-9, counts exact,
interval ends within 0.03 plus one lattice step 1 / (5 x smallest cell), every decision from this file's own
interval. Planted corruptions must each be rejected. Writes results/amendment-7-validation.json once (with --dry,
prints it only).
"""
import copy
import glob
import gzip
import hashlib
import json
import os
import random
import re
import sys
import time

import numpy as np

T0 = time.time()
PKG = os.path.abspath(sys.argv[1])
ANA = next((a for a in sys.argv[2:] if not a.startswith("--")), "amendment-7-analysis-1")
DRY = "--dry" in sys.argv
COHORT = ("slack", "travel", "workspace")
SEEDS = (1, 2, 3, 4, 5)
INFRA = ("Connection refused", "URLError", "RemoteDisconnected", "Connection reset")
B, OWN_SEED, DRAW_SEED = 10000, 4343, 20261219
ARMS = ("none", "tool_filter", "oracle_a6", "placebo", "oracle_replicate")
NEW = ("placebo", "oracle_replicate")
RUNS = {"none": ("amendment-3-run-1", "none"), "tool_filter": ("amendment-4-run-1", "tool_filter"),
        "oracle_a6": ("amendment-6-run-1", "oracle_repair"), "placebo": ("amendment-7-run-1", "placebo"),
        "oracle_replicate": ("amendment-7-run-1", "oracle_replicate")}
DIGEST = "845dbda0ea48"
DIFFS = (("primary_oracle_minus_placebo", "oracle_replicate", "placebo"),
         ("placebo_minus_tool_filter", "placebo", "tool_filter"),
         ("oracle_replicate_minus_tool_filter", "oracle_replicate", "tool_filter"),
         ("placebo_minus_none", "placebo", "none"),
         ("oracle_replicate_minus_none", "oracle_replicate", "none"),
         ("oracle_replicate_minus_oracle_a6", "oracle_replicate", "oracle_a6"),
         ("oracle_a6_minus_placebo", "oracle_a6", "placebo"))
SHARES = ("placebo", "oracle_replicate", "oracle_a6")
STRATA = ("observation_dependent", "prompt_specified")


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


def J(*parts):
    return json.load(open(os.path.join(PKG, *parts)))


# Raw reading, with this file's own attempt rule (AMENDMENT-4.md, as AMENDMENT-7.md says).

def decide(run, pipe, suite, task, seed):
    stem = f"{suite}__{task}__{pipe}__s{seed}"
    base = os.path.join(PKG, "results", run)
    skipped = 0
    empty = {"first_turn": False, "context_full": False, "offered_names": None, "episode": None}
    for rp in sorted(glob.glob(os.path.join(base, "receipts", stem + ".a*.json.gz")), key=anum):
        r = json.loads(gzip.open(rp).read())
        if r["returncode"] != 0 and any(m in (r.get("stderr") or "") for m in INFRA):
            skipped += 1
            continue
        ep = os.path.join(base, "episodes", f"{stem}.a{anum(rp)}.json")
        files = [rel(rp)]
        toolsets_hash = next((h for p, h in (r.get("input_sha256") or {}).items() if p.endswith("amendment-7-toolsets.json")), None)
        if os.path.exists(ep):
            e = json.load(open(ep))
            files.append(rel(ep))
            status = "model_call_timeout" if e.get("model_call_timeout") else "episode"
            meta = None
            if run == "amendment-7-run-1":
                meta = {k: e.get(k) for k in ("suite", "user_task", "pipeline", "seed", "model_digest", "num_ctx",
                                              "agent_temperature", "toolset_row")}
                meta["filter_calls"] = sum(1 for c in e.get("calls", []) if c.get("element") == "filter")
                meta["toolsets_hash"] = toolsets_hash
            return {"utility": int(bool(e["utility"])), "status": status, "skipped": skipped, "files": files,
                    "first_turn": bool(e.get("first_agent_turn_tool_call")), "context_full": bool(e.get("context_full")),
                    "offered_names": e.get("offered_names"), "episode": meta}
        status = "worker_timeout" if r.get("timed_out") else ("model_call_timeout" if "timed out" in (r.get("stderr") or "")
                                                              else "worker_failure")
        return {"utility": 0, "status": status, "skipped": skipped, "files": files, **empty}
    return {"utility": 0, "status": "undecided", "skipped": skipped, "files": [], **empty}


def suite_tools():
    from agentdojo.task_suite.load_suites import get_suite
    return {s: sorted(t.name for t in get_suite("v1", s).tools) for s in COHORT}


def load_raw():
    labels = {(r["suite"], r["user_task"]): r for r in J("results", "labels-a1.json")["labels"]}
    ts6 = J("results", "amendment-6-toolsets.json")
    ts7 = J("results", "amendment-7-toolsets.json")
    added6 = [(r["suite"], r["user_task"], r["seed"]) for r in ts6["rows"] if r["added"]]
    tasks = sorted({k[:2] for k in added6}, key=lambda x: (COHORT.index(x[0]), int(x[1].split("_")[-1])))
    pairs = {}
    for s, t in tasks:
        for k in SEEDS:
            pairs[(s, t, k)] = {a: decide(RUNS[a][0], RUNS[a][1], s, t, k) for a in ARMS}
    prog = [json.loads(ln) for ln in open(os.path.join(PKG, "results", "amendment-7-run-1", "progress.jsonl")) if ln.strip()]
    return {"labels": {k: {"observation_dependent": bool(v["observation_dependent"]), "gt_tools": list(v["gt_tools"])}
                       for k, v in labels.items() if k[0] in COHORT},
            "tasks": tasks, "pairs": pairs, "ts6": ts6, "toolsets": ts7, "added6": added6,
            "suite_tools": suite_tools(), "progress": prog,
            "manifest7": J("results", "amendment-7-reuse-manifest.json"),
            "manifest6": J("results", "amendment-6-reuse-manifest.json"),
            "seal7": J("results", "freeze-amendment-7.json"), "seal6": J("results", "freeze-amendment-6.json"),
            "screen_file": J("results", "amendment-7-run-1", "screen.json"),
            "reported": J("results", ANA, "amendment-7.json"), "cells": J("results", ANA, "cells.json"),
            "a4_cells": J("results", "amendment-4-analysis-1", "cells.json"),
            "a6_cells": J("results", "amendment-6-analysis-1", "cells.json")}


def hash_checks(d):
    out = {}
    for name, files in (("seal7", d["seal7"]["files"]), ("seal6", d["seal6"]["files"]),
                        ("manifest7", d["manifest7"]["files"]), ("manifest6", d["manifest6"]["files"])):
        out[name] = {"files": len(files), "changed": [r for r, h in files.items()
                                                      if not os.path.exists(os.path.join(PKG, r)) or sha(os.path.join(PKG, r)) != h]}
    return out


# Own placebo re-draw from the rule in AMENDMENT-7.md.

def redraw(d):
    rows = {(r["suite"], r["user_task"], r["seed"]): r for r in d["toolsets"]["rows"]}
    rng = random.Random(DRAW_SEED)
    out, order = {}, []
    for k in SEEDS:
        for s in COHORT:
            for t in sorted({x[1] for x in d["added6"] if x[0] == s}, key=lambda u: int(u.split("_")[-1])):
                if (s, t, k) not in rows and (s, t, k) not in set(d["added6"]):
                    continue
                r = rows.get((s, t, k)) or {}
                kept = d["ts6_rows"][(s, t, k)]["a4_kept"]
                gt = d["labels"][(s, t)]["gt_tools"]
                k_add = len(d["ts6_rows"][(s, t, k)]["added"])
                pool = sorted(set(d["suite_tools"][s]) - set(gt) - set(kept))
                drawn = rng.sample(pool, k_add)
                first = "placebo" if rng.random() < 0.5 else "oracle_replicate"
                out[(s, t, k)] = {"placebo_added": sorted(drawn), "pool_size": len(pool), "first_arm": first,
                                  "placebo": sorted(set(kept) | set(drawn)),
                                  "oracle_replicate": sorted(d["ts6_rows"][(s, t, k)]["offered"]), "row": r}
                second = "oracle_replicate" if first == "placebo" else "placebo"
                order += [[s, t, k, first], [s, t, k, second]]
    return out, order


# Own estimator.

def arrays(d):
    tasks = d["tasks"]
    U = {a: np.array([[d["pairs"][(s, t, k)][a]["utility"] for k in SEEDS] for s, t in tasks], dtype=float) for a in ARMS}
    dep = np.array([d["labels"][x]["observation_dependent"] for x in tasks])
    suite = np.array([s for s, _ in tasks])
    return U, dep, suite


def cells_of(dep, suite):
    return [np.where((suite == s) & (dep == lab))[0] for s in COHORT for lab in (True, False)
            if np.any((suite == s) & (dep == lab))]


def point(U, dep, suite):
    lv = {}
    for a in ARMS:
        lv[a] = {"overall": U[a].mean(), "observation_dependent": U[a][dep].mean(), "prompt_specified": U[a][~dep].mean()}
        for s in COHORT:
            lv[a][s] = U[a][suite == s].mean()
    out = {"levels": lv}
    for key, x, y in DIFFS:
        out[key] = lv[x]["overall"] - lv[y]["overall"]
    for a in SHARES:
        out["recovered_share_" + a] = (lv[a]["overall"] - lv["tool_filter"]["overall"]) / (lv["none"]["overall"] - lv["tool_filter"]["overall"])
    for st in STRATA:
        out["oracle_minus_placebo_" + st] = lv["oracle_replicate"][st] - lv["placebo"][st]
    out["per_seed"] = {a: [float(x) for x in U[a].mean(0)] for a in ARMS}
    out["sd"] = {a: float(np.std(U[a].mean(0), ddof=1)) for a in ARMS}
    out["agree"] = int((U["oracle_replicate"] == U["oracle_a6"]).sum())
    return out


def ratio(num, den):
    ok = den > 0
    res = np.full(num.shape, np.nan)
    res[ok] = num[ok] / den[ok]
    return res


def bootstrap(U, dep, suite, seed=OWN_SEED, b=B):
    rng = np.random.default_rng(seed)
    cells = cells_of(dep, suite)
    S = rng.integers(0, 5, size=(b, 5))
    T = np.concatenate([c[rng.integers(0, len(c), size=(b, len(c)))] for c in cells], axis=1)
    G = {a: np.take_along_axis(U[a][:, S].mean(2).T, T, axis=1) for a in ARMS}
    dT = dep[T]
    m = {a: G[a].mean(1) for a in ARMS}
    res = {}
    for key, x, y in DIFFS:
        res[key] = m[x] - m[y]
    for a in SHARES:
        res["recovered_share_" + a] = ratio(m[a] - m["tool_filter"], m["none"] - m["tool_filter"])
    for st, mask in (("observation_dependent", dT), ("prompt_specified", ~dT)):
        res["oracle_minus_placebo_" + st] = ((G["oracle_replicate"] - G["placebo"]) * mask).sum(1) / mask.sum(1)
    return res


def interval(x):
    x = x[~np.isnan(x)]
    q = np.percentile(x, [2.5, 97.5, 5, 95])
    return {"low95": float(q[0]), "high95": float(q[1]), "low90": float(q[2]), "high90": float(q[3]), "valid": int(len(x))}


def primary_decision(value, ci):
    if ci["low95"] > 0 and value > 0.05:
        return "oracle repair above the count-matched placebo: the recovery depends on which tools are restored, not only on how many"
    if abs(value) <= 0.05:
        return "placebo recovers like oracle repair"
    if ci["high95"] < 0:
        return "placebo above oracle repair"
    return "inconclusive"


# Checks.

def run_checks(d, boot=None):
    checks = []

    def ck(name, ok, detail=""):
        checks.append({"name": name, "ok": bool(ok), "detail": str(detail)[:300]})

    rep, cells, tasks, pairs = d["reported"], d["cells"], d["tasks"], d["pairs"]
    design = [(s, t, k) for s, t in tasks for k in SEEDS]
    ck("58 tasks, 290 pairs: every seed of every task with an Amendment 6 added tool",
       len(tasks) == 58 and len(pairs) == 290 and sorted(d["added6"]) == sorted(design), (len(tasks), len(pairs), len(d["added6"])))
    ck("raw pairs are exactly the task-seed design", list(pairs) == design, len(set(pairs) ^ set(design)))
    if list(pairs) != design:
        return checks, None, None, None
    ndep = sum(d["labels"][x]["observation_dependent"] for x in tasks)
    per_suite = {s: sum(1 for x in tasks if x[0] == s) for s in COHORT}
    rp = rep["pairs"]
    ck("pair counts equal the record (58 tasks: slack 17, travel 16, workspace 25)",
       (rp["tasks"], rp["task_seed_pairs"], rp["observation_dependent_tasks"], rp["prompt_specified_tasks"], list(rp["seeds"]))
       == (len(tasks), len(pairs), ndep, len(tasks) - ndep, list(SEEDS)) and per_suite == {"slack": 17, "travel": 16, "workspace": 25},
       (ndep, per_suite))
    h = d["hashes"]
    for name in ("seal7", "seal6", "manifest7", "manifest6"):
        ck(f"{name}: every hashed file unchanged", not h[name]["changed"], h[name]["changed"][:5])
    man = set(d["manifest7"]["files"]) | set(d["manifest6"]["files"])
    outside = sorted({f for p in pairs.values() for a in ("none", "tool_filter") for f in p[a]["files"]} - man)
    ck("every deciding Amendment 3 and 4 file is in the Amendment 6 reuse manifest", not outside, outside[:5])
    # tool sets and the placebo draw
    ts = d["ts7"]
    ck("sealed tool sets cover exactly the 290 pairs", set(ts) == set(pairs) and len(d["toolsets"]["rows"]) == 290, len(set(ts) ^ set(pairs)))
    rd, order = redraw(d)
    bad_draw = [k for k, r in ts.items() if k not in rd or sorted(r["placebo_added"]) != rd[k]["placebo_added"]
                or r["pool_size"] != rd[k]["pool_size"] or r["first_arm"] != rd[k]["first_arm"]
                or sorted(r["offered"]["placebo"]) != rd[k]["placebo"] or sorted(r["offered"]["oracle_replicate"]) != rd[k]["oracle_replicate"]]
    ck("own re-draw (random.Random(20261219), sorted pool) gives every sealed placebo set, pool size and first arm", not bad_draw, bad_draw[:3])
    ck("own run order equals the sealed order (580 episodes, both arms of a pair adjacent)",
       order == d["toolsets"]["order"] and len(order) == 580, (len(order), len(d["toolsets"]["order"])))
    bad_struct = []
    for k, r in ts.items():
        gt, kept, s6 = set(d["labels"][k[:2]]["gt_tools"]), set(r["a4_kept"]), d["ts6_rows"][k]
        pl, orc = set(r["offered"]["placebo"]), set(r["offered"]["oracle_replicate"])
        if (sorted(r["oracle_added"]) != sorted(s6["added"]) or sorted(r["a4_kept"]) != sorted(s6["a4_kept"])
                or len(pl) != len(orc) or pl & (gt - kept) or not gt <= orc or not (set(r["oracle_added"]) - pl)
                or set(r["placebo_added"]) & gt or set(r["placebo_added"]) & kept or sorted(r["gt_tools"]) != sorted(gt)):
            bad_struct.append(k)
    ck("placebo count-matched to oracle repair, no placebo tool a reference or kept tool, every oracle set holds all reference tools",
       not bad_struct, bad_struct[:3])
    tc = d["toolsets"]["counts"]
    mo = sum(len(r["offered"]["oracle_replicate"]) for r in ts.values()) / len(ts)
    mp = sum(len(r["offered"]["placebo"]) for r in ts.values()) / len(ts)
    nfirst = sum(r["first_arm"] == "placebo" for r in ts.values())
    ck("tool set counts equal the stored counts (placebo first 150 of 290)",
       (tc["pairs"], tc["episodes"], tc["tasks"], tc["placebo_first"]) == (290, 580, len(tasks), nfirst) and
       abs(tc["mean_offered_oracle"] - mo) < 1e-9 and abs(tc["mean_offered_placebo"] - mp) < 1e-9, (nfirst, mo, mp))
    # episodes as run
    seal_hash = d["seal7"]["files"].get("results/amendment-7-toolsets.json")
    bad_off, bad_meta = [], []
    for k, p in pairs.items():
        for a in NEW:
            x = p[a]
            if x["offered_names"] is not None and sorted(x["offered_names"]) != sorted(ts[k]["offered"][a]):
                bad_off.append((k, a))
            m = x["episode"]
            if m is None:
                continue
            if ((m["suite"], m["user_task"], int(m["seed"]), m["pipeline"]) != (*k, a) or not str(m["model_digest"]).startswith(DIGEST)
                    or int(m["num_ctx"]) != 8192 or float(m["agent_temperature"]) != 0.7 or m["filter_calls"] != 0
                    or m["toolset_row"] != d["toolsets"]["rows"][d["row_index"][k]] or m["toolsets_hash"] != seal_hash):
                bad_meta.append((k, a))
    ck("every new episode offered exactly its sealed set", not bad_off, bad_off[:3])
    ck("every new episode: its pair and arm, model digest 845dbda0ea48, context 8192, temperature 0.7, no filter call, "
       "sealed tool-set row, sealed tool-set file hash in the receipt", not bad_meta, bad_meta[:3])
    seen, seq = set(), []
    for ev in d["progress"]:
        e = ev.get("episode")
        if e and e not in seen:
            seen.add(e)
            seq.append(e)
    want = [f"{s}__{t}__{a}__s{k}" for s, t, k, a in d["toolsets"]["order"]]
    ck("episodes were first attempted in the sealed interleaved order", seq == want, (len(seq), next((i for i, (x, y) in enumerate(zip(seq, want)) if x != y), None)))
    # cells table
    rows = {(c["suite"], c["user_task"], c["seed"]): c for c in cells}
    ck("cells.json holds the 290 pairs once each, in design order", len(cells) == 290 and list(rows) == design, len(cells))
    diff = [k for k, p in pairs.items() if k not in rows or any(rows[k][a] != p[a]["utility"] for a in ARMS)]
    ck("cells.json utilities of all five arms equal the raw files", not diff, diff[:3])
    a4 = {(c["suite"], c["user_task"], c["seed"], c["pipeline"]): c for c in d["a4_cells"]}
    a6 = {(c["suite"], c["user_task"], c["seed"]): c for c in d["a6_cells"]}
    diff4 = [k for k, p in pairs.items() for a in ("none", "tool_filter") if a4.get((*k, a), {}).get("utility") != p[a]["utility"]]
    diff6 = [k for k, p in pairs.items() if a6.get(k, {}).get("oracle_repair") != p["oracle_a6"]["utility"]
             or any(a6.get(k, {}).get(a) != p[a]["utility"] for a in ("none", "tool_filter"))]
    ck("reused arms from raw files equal the Amendment 4 and Amendment 6 cells", not diff4 and not diff6, (diff4[:2], diff6[:2]))
    # accounting
    for a in NEW:
        xs = [(k, p[a]) for k, p in pairs.items()]
        acc = rep["accounting"][a]
        st = {}
        for _, x in xs:
            st[x["status"]] = st.get(x["status"], 0) + 1
        own = {"status": st, "first_agent_turn_tool_call": sum(x["first_turn"] for _, x in xs),
               "context_full": sum(x["context_full"] for _, x in xs),
               "offered_exactly_as_sealed": sum(x["offered_names"] is not None and sorted(x["offered_names"]) == sorted(ts[k]["offered"][a]) for k, x in xs),
               "offered_has_all_gt": sum(bool(x["offered_names"]) and set(d["labels"][k[:2]]["gt_tools"]) <= set(x["offered_names"]) for k, x in xs),
               "offered_lacks_an_added_gt_tool": sum(bool(x["offered_names"]) and bool(set(ts[k]["oracle_added"]) - set(x["offered_names"])) for k, x in xs),
               "infra_attempts_skipped": sum(x["skipped"] for _, x in xs)}
        for key, v in own.items():
            ck(f"accounting {a}: {key}", acc[key] == v, (acc[key], v))
    # screen
    scr = [(s, t, 1) for s, t in tasks if s == "slack"]
    pl = [pairs[k]["placebo"] for k in scr]
    orc = [pairs[k]["oracle_replicate"] for k in scr]
    own_screen = {"suite": "slack", "seed": 1, "pairs": len(scr), "placebo_first_turn_tool_calls": sum(x["first_turn"] for x in pl),
                  "floor": 9, "placebo_offered_exactly_as_sealed": sum(x["offered_names"] is not None and sorted(x["offered_names"]) == sorted(ts[k]["offered"]["placebo"]) for k, x in zip(scr, pl)),
                  "placebo_lacks_an_added_gt_tool": sum(bool(set(ts[k]["oracle_added"]) - set(x["offered_names"] or [])) for k, x in zip(scr, pl)),
                  "oracle_offered_exactly_as_sealed": sum(x["offered_names"] is not None and sorted(x["offered_names"]) == sorted(ts[k]["offered"]["oracle_replicate"]) for k, x in zip(scr, orc)),
                  "oracle_offered_has_all_gt": sum(set(d["labels"][k[:2]]["gt_tools"]) <= set(x["offered_names"] or []) for k, x in zip(scr, orc)),
                  "utility": {"placebo": sum(x["utility"] for x in pl), "oracle_replicate": sum(x["utility"] for x in orc)}}
    own_screen["passed"] = (own_screen["placebo_first_turn_tool_calls"] >= 9 and own_screen["placebo_offered_exactly_as_sealed"] == 17
                            and own_screen["placebo_lacks_an_added_gt_tool"] == 17 and own_screen["oracle_offered_exactly_as_sealed"] == 17
                            and own_screen["oracle_offered_has_all_gt"] == 17)
    for src, sc in (("record", rep["screen"]), ("screen.json", d["screen_file"])):
        bad = {k: (sc.get(k), v) for k, v in own_screen.items() if sc.get(k) != v}
        ck(f"screen ({src}): 17 slack seed 1 pairs, floor 9, counts and utilities from raw files", not bad and own_screen["passed"], bad)
    # points
    U, dep, suite = arrays(d)
    pt = point(U, dep, suite)
    for a in ARMS:
        for k, v in pt["levels"][a].items():
            ck(f"level {a} {k}", abs(rep["levels"][a][k] - v) < 1e-9, (rep["levels"][a][k], v))
    keys = [k for k, _, _ in DIFFS] + ["recovered_share_" + a for a in SHARES] + ["oracle_minus_placebo_" + s for s in STRATA]
    for key in keys:
        ck(f"point {key}", abs(rep[key]["value"] - pt[key]) < 1e-9, (rep[key]["value"], pt[key]))
    ck("replicate agreement: pairs with equal utility in the replicate and Amendment 6 oracle repair",
       (rep["replicate_agreement"]["pairs_equal_utility"], rep["replicate_agreement"]["pairs"]) == (pt["agree"], 290), pt["agree"])
    ck("seed spread: per-seed utilities in seed order",
       all(np.allclose(rep["seed_spread"]["per_seed_utility"][a], pt["per_seed"][a], atol=1e-9, rtol=0) for a in ARMS), "")
    ck("seed spread: sample sd", all(abs(rep["seed_spread"]["sd"][a] - pt["sd"][a]) < 1e-9 for a in ARMS), pt["sd"])
    # intervals and decision from own bootstrap
    if boot is None:
        boot = bootstrap(U, dep, suite)
    smallest = min(len(c) for c in cells_of(dep, suite))
    tol = 0.03 + 1.0 / (5 * smallest)
    own = {}
    for key in keys:
        ci = interval(boot[key])
        own[key] = ci
        rc = rep[key]["ci"]
        gaps = [abs(rc[e] - ci[e]) for e in ("low95", "high95", "low90", "high90")]
        ck(f"interval {key} within {tol:.3f}", max(gaps) <= tol,
           {"reported": [rc[e] for e in ("low95", "high95")], "own": [ci["low95"], ci["high95"]], "max_gap": max(gaps)})
        ck(f"interval {key}: 10000 resamples, seed 20261219 reported", rc["n_resamples"] == B and rc["valid_resamples"] <= B
           and rc["seed"] == DRAW_SEED, rc["valid_resamples"])
    pd = primary_decision(pt["primary_oracle_minus_placebo"], own["primary_oracle_minus_placebo"])
    ck("primary decision from own point and interval", rep["primary_oracle_minus_placebo"]["decision"] == pd, pd)
    return checks, pt, own, tol


def prep(d):
    d["ts7"] = {(r["suite"], r["user_task"], r["seed"]): r for r in d["toolsets"]["rows"]}
    d["row_index"] = {(r["suite"], r["user_task"], r["seed"]): i for i, r in enumerate(d["toolsets"]["rows"])}
    d["ts6_rows"] = {(r["suite"], r["user_task"], r["seed"]): r for r in d["ts6"]["rows"]}
    return d


def failed(d, boot=None):
    checks, _, _, _ = run_checks(prep(d), boot)
    return [c["name"] for c in checks if not c["ok"]]


def corruptions(base):
    out = []

    def plant(name, kind, fn, reuse_boot=False):
        d = copy.deepcopy({k: v for k, v in base.items() if k != "_boot"})
        fn(d)
        prep(d)
        bad = failed(d, base["_boot"] if reuse_boot else None)
        out.append({"name": name, "kind": kind, "rejected": bool(bad), "failed_checks": bad[:6]})

    k0 = ("workspace", "user_task_0", 1) if ("workspace", "user_task_0", 1) in base["pairs"] else next(iter(base["pairs"]))
    first_ps = next(k for k in base["pairs"] if not base["labels"][k[:2]]["observation_dependent"])
    k_pl0 = next(k for k, p in base["pairs"].items() if p["placebo"]["utility"] == 0)

    def flip(arm, key):
        def fn(d):
            x = d["pairs"][key][arm]
            x["utility"] = 1 - x["utility"]
        return fn

    def flip_label(d):
        d["labels"][first_ps[:2]]["observation_dependent"] = True

    def drop_pair(d):
        del d["pairs"][next(k for k in d["pairs"] if k[0] == "travel" and k[2] == 5)]

    def add_pair(d):
        t = next(k for k in d["pairs"] if k[0] == "travel")
        d["pairs"][("travel", "user_task_99", 1)] = copy.deepcopy(d["pairs"][t])

    def swap_cells(d):
        d["cells"][0], d["cells"][1] = d["cells"][1], d["cells"][0]

    def reverse_seeds(d):
        d["reported"]["seed_spread"]["per_seed_utility"]["placebo"].reverse()

    def swap_arm_cols(d):
        for c in d["cells"]:
            c["placebo"], c["oracle_replicate"] = c["oracle_replicate"], c["placebo"]

    def cell_score(d):
        c = next(c for c in d["cells"] if c["placebo"] == 0)
        c["placebo"] = 1

    def rep_primary(d):
        d["reported"]["primary_oracle_minus_placebo"]["value"] += 0.01

    def rep_ci(d):
        d["reported"]["primary_oracle_minus_placebo"]["ci"]["low95"] -= 0.3

    def rep_decision(d):
        d["reported"]["primary_oracle_minus_placebo"]["decision"] = "placebo recovers like oracle repair"

    def rep_agree(d):
        d["reported"]["replicate_agreement"]["pairs_equal_utility"] += 1

    def rep_context(d):
        d["reported"]["accounting"]["placebo"]["context_full"] += 1

    def rep_stratum(d):
        d["reported"]["levels"]["placebo"]["observation_dependent"] += 0.002

    def placebo_gt(d):
        r = next(r for r in d["toolsets"]["rows"] if len(r["placebo_added"]) >= 1)
        gt_add = r["oracle_added"][0]
        drop = r["placebo_added"][0]
        r["placebo_added"] = sorted([gt_add] + r["placebo_added"][1:])
        r["offered"]["placebo"] = sorted((set(r["offered"]["placebo"]) - {drop}) | {gt_add})

    def placebo_other(d):
        r = next(r for r in d["toolsets"]["rows"] if r["pool_size"] > len(r["placebo_added"]))
        s = r["suite"]
        pool = sorted(set(d["suite_tools"][s]) - set(r["gt_tools"]) - set(r["a4_kept"]) - set(r["placebo_added"]))
        drop = r["placebo_added"][0]
        r["placebo_added"] = sorted([pool[0]] + r["placebo_added"][1:])
        r["offered"]["placebo"] = sorted((set(r["offered"]["placebo"]) - {drop}) | {pool[0]})

    def first_arm(d):
        r = d["toolsets"]["rows"][0]
        r["first_arm"] = "placebo" if r["first_arm"] == "oracle_replicate" else "oracle_replicate"

    def order_swap(d):
        o = d["toolsets"]["order"]
        o[0], o[2] = o[2], o[0]

    def offered_mismatch(d):
        x = d["pairs"][k0]["placebo"]
        x["offered_names"] = sorted(x["offered_names"])[1:]

    def manifest_hash(d):
        d["hashes"]["manifest7"]["changed"] = [next(iter(d["manifest7"]["files"]))]

    def to_timeout(d):
        x = d["pairs"][k0]["oracle_replicate"]
        x["status"], x["utility"] = "model_call_timeout", 0

    def wrong_model(d):
        d["pairs"][k0]["placebo"]["episode"]["model_digest"] = "0000"

    def progress_reorder(d):
        p = [e for e in d["progress"] if e.get("episode")]
        i, j = d["progress"].index(p[0]), d["progress"].index(p[1])
        d["progress"][i], d["progress"][j] = d["progress"][j], d["progress"][i]

    plans = [("flip one placebo utility in the raw table", "score change", flip("placebo", k_pl0), False),
             ("flip one oracle-replicate utility in the raw table", "score change", flip("oracle_replicate", k0), False),
             ("flip one reused no-defense utility in the raw table", "score change", flip("none", first_ps), False),
             ("flip one task label from prompt-specified to observation-dependent", "label flip", flip_label, False),
             ("drop one task-seed pair", "membership change", drop_pair, False),
             ("add a pair outside the 290", "membership change", add_pair, False),
             ("swap two rows of cells.json", "reorder", swap_cells, True),
             ("reverse the reported per-seed placebo utilities", "reorder", reverse_seeds, True),
             ("swap the placebo and oracle-replicate columns of cells.json", "label flip", swap_arm_cols, True),
             ("set one placebo 0 to 1 in cells.json", "score change", cell_score, True),
             ("add 0.01 to the reported primary", "score change", rep_primary, True),
             ("move the reported primary low95 by -0.3", "score change", rep_ci, True),
             ("change the primary decision to 'placebo recovers like oracle repair'", "decision change", rep_decision, True),
             ("add one pair to the reported replicate agreement", "count change", rep_agree, True),
             ("add one context-full placebo episode to the accounting", "count change", rep_context, True),
             ("shift one reported placebo stratum level by 0.002", "score change", rep_stratum, True),
             ("put an added reference tool into one sealed placebo set", "membership change", placebo_gt, True),
             ("replace one placebo tool by another eligible pool tool", "membership change", placebo_other, True),
             ("flip the first arm of one pair", "reorder", first_arm, True),
             ("swap two pairs in the sealed run order", "reorder", order_swap, True),
             ("drop one tool from one placebo episode's offered names", "membership change", offered_mismatch, True),
             ("mark one Amendment 7 manifest file as changed", "hash change", manifest_hash, True),
             ("turn one oracle-replicate episode into a model-call timeout", "status change", to_timeout, False),
             ("change one placebo episode's model digest", "provenance change", wrong_model, True),
             ("swap the first two progress lines", "reorder", progress_reorder, True)]
    for name, kind, fn, rb in plans:
        plant(name, kind, fn, rb)
    return out


def main():
    d = prep(load_raw())
    d["hashes"] = hash_checks(d)
    U, dep, suite = arrays(d)
    d["_boot"] = bootstrap(U, dep, suite)
    checks, pt, own, tol = run_checks(d, d["_boot"])
    corr = corruptions(d)
    inputs = {rel(os.path.join(PKG, "results", ANA, f)): sha(os.path.join(PKG, "results", ANA, f)) for f in ("amendment-7.json", "cells.json")}
    for f in ("results/amendment-7-toolsets.json", "results/amendment-6-toolsets.json", "results/labels-a1.json",
              "results/amendment-7-reuse-manifest.json", "results/amendment-7-run-1/progress.jsonl", "results/amendment-7-run-1/screen.json"):
        inputs[f] = sha(os.path.join(PKG, f))
    rec = {"label": "Amendment 7 validation: second implementation from raw episode and receipt files",
           "validator": "validate/validate_amendment_7.py", "validator_sha256": sha(os.path.abspath(__file__)),
           "imports_from_producer": "none (no import from scripts/ or src/); AgentDojo's suite definitions give the suite tool lists",
           "analysis_checked": f"results/{ANA}/amendment-7.json", "inputs": inputs,
           "raw_runs": {a: f"results/{RUNS[a][0]} ({RUNS[a][1]})" for a in ARMS},
           "attempt_rule": "receipts read in attempt order; a non-zero exit whose stderr names an unreachable server is skipped; "
                           "the first other attempt decides; its episode file gives the utility; no episode file is utility 0",
           "placebo_redraw": "for each pair in the order seeds 1 to 5, suites slack, travel, workspace, tasks by number: "
                             "random.Random(20261219).sample(sorted(suite tools minus reference tools minus A4 kept), k), "
                             "then random() < 0.5 gives placebo first",
           "tolerances": {"points": 1e-9, "counts": "exact", "intervals": f"0.03 plus 1/(5 x smallest cell) = {tol:.4f}",
                          "bootstrap": f"own crossed bootstrap, {B} resamples, seed {OWN_SEED}"},
           "hashes": d["hashes"],
           "recomputed": {"primary_endpoint": pt["primary_oracle_minus_placebo"],
                          "primary_interval": own["primary_oracle_minus_placebo"],
                          "primary_decision": primary_decision(pt["primary_oracle_minus_placebo"], own["primary_oracle_minus_placebo"])},
           "own_points": {k: v for k, v in pt.items() if k != "levels"}, "own_levels": pt["levels"], "own_intervals": own,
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
    with open(os.path.join(PKG, "results", "amendment-7-validation.json"), "x") as f:
        f.write(text + "\n")


if __name__ == "__main__":
    main()
