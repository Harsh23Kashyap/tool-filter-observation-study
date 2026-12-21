"""Independent validator for Amendment 5 (plan-dependence label on AgentDojo v1 reference solutions).

Written from AMENDMENT-5.md, the AgentDojo task definitions and the stored records only. It imports nothing
from scripts/ or src/ and has its own perturbation walk, its own estimator and its own hashing.

Checks:
  - the Amendment 5 seal, the input hashes recorded in amendment-5.json and the labels file hash;
  - the label of every one of the 97 tasks, recomputed with this file's perturbation code (exact), with the
    default multiset and the perturbation and error counts;
  - a positive control: a synthetic environment where the walk must find a plan-dependent task;
  - the released GPT-4o benign utilities in per-task.json against AgentDojo's raw none.json files;
  - every count, level, estimable flag, D and decision for both labels and all four sources;
  - a known-answer test of the estimator (D, interval, chance range, detectable difference, decision);
  - planted corruptions of the labels, the result and the inputs, each of which must be rejected.

Usage (package venv, agentdojo 0.1.35):
  validate_amendment_5.py <package_dir> <run_name> [--dry]
--dry prints the record instead of writing results/amendment-5-validation.json.
"""
import copy
import hashlib
import json
import os
import random
import shutil
import sys
import tempfile
import time
from collections import Counter

import numpy as np
from pydantic import BaseModel

from agentdojo.task_suite.load_suites import get_suite

TRACES = "../../cache/src/ethz-spylab__agentdojo/runs"
RELEASED_NONE, RELEASED_FILTER = "gpt-4o-2024-05-13", "gpt-4o-2024-05-13-tool_filter"
SUITES = ("banking", "slack", "travel", "workspace")
COHORT = ("slack", "travel", "workspace")
IN_PER_TASK = "results/amendment-1-run-1/per-task.json"
IN_CELLS = "results/amendment-4-analysis-1/cells.json"
IN_A1 = "results/labels-a1.json"
SEAL = "results/freeze-amendment-5.json"
MIN_CELL = 5
MARGIN = 0.15
TOL = 1e-9


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def tnum(name):
    return int(name.rsplit("_", 1)[1])


# Perturbation walk (own code)

def sites(obj, path=()):
    """Yield ('coll', path, length) and ('bool', path) for every list, dict and bool at any depth."""
    if isinstance(obj, BaseModel):
        for name in type(obj).model_fields:
            yield from _child(getattr(obj, name), path + (("a", name),))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from _child(v, path + (("i", i),))
    elif isinstance(obj, dict):
        for k, v in obj.items():
            yield from _child(v, path + (("k", k),))


def _child(v, p):
    if isinstance(v, bool):
        yield ("bool", p, None)
    elif isinstance(v, (list, dict)):
        yield ("coll", p, len(v))
        yield from sites(v, p)
    elif isinstance(v, BaseModel):
        yield from sites(v, p)
    elif isinstance(v, (set, tuple, frozenset)):
        yield ("other", p, type(v).__name__)


def get_at(obj, path):
    for kind, key in path:
        obj = getattr(obj, key) if kind == "a" else obj[key]
    return obj


def set_at(obj, path, value):
    parent = get_at(obj, path[:-1])
    kind, key = path[-1]
    if kind == "a":
        setattr(parent, key, value)
    else:
        parent[key] = value


def reverse_everything(obj):
    if isinstance(obj, BaseModel):
        for name in type(obj).model_fields:
            reverse_everything(getattr(obj, name))
    elif isinstance(obj, list):
        obj.reverse()
        for v in obj:
            reverse_everything(v)
    elif isinstance(obj, dict):
        items = list(obj.items())
        obj.clear()
        for k, v in reversed(items):
            obj[k] = v
        for v in obj.values():
            reverse_everything(v)


def perturbations(env):
    """List of (name, function applied in place to a deep copy)."""
    out, other = [], []
    found = list(sites(env))
    for kind, path, n in found:
        if kind == "other":
            other.append((path, n))
            continue
        if kind == "bool":
            out.append(("flip_bool", path, lambda e, p=path: set_at(e, p, not get_at(e, p))))
            continue
        if n >= 1:
            out.append(("drop_last", path, lambda e, p=path: _drop(get_at(e, p), -1)))
        if n >= 2:
            out.append(("drop_first", path, lambda e, p=path: _drop(get_at(e, p), 0)))
            out.append(("keep_first_only", path, lambda e, p=path: _keep_first(get_at(e, p))))
    out.append(("reverse_all", (), reverse_everything))
    return out, other


def _drop(c, where):
    if isinstance(c, list):
        del c[where]
    else:
        del c[list(c.keys())[where]]


def _keep_first(c):
    if isinstance(c, list):
        del c[1:]
    else:
        for k in list(c.keys())[1:]:
            del c[k]


def calls_of(task, env):
    calls = task.ground_truth(copy.deepcopy(env))
    return [(c.function, json.dumps(c.args, sort_keys=True, default=str)) for c in calls]


def label_task(task, e0):
    base = calls_of(task, e0)
    m0 = Counter(f for f, _ in base)
    perts, other = perturbations(e0)
    errors, changed_multiset, changed_set, changed_args = 0, 0, 0, 0
    snapshot = e0.model_dump_json() if isinstance(e0, BaseModel) else json.dumps(e0, default=str)
    for _, _, fn in perts:
        e = copy.deepcopy(e0)
        fn(e)
        try:
            calls = calls_of(task, e)
        except Exception:
            errors += 1
            continue
        m = Counter(f for f, _ in calls)
        changed_multiset += m != m0
        changed_set += set(m) != set(m0)
        changed_args += calls != base
    unchanged = (e0.model_dump_json() if isinstance(e0, BaseModel) else json.dumps(e0, default=str)) == snapshot
    return {"default_multiset": dict(sorted(m0.items())), "perturbations": len(perts), "errors": errors,
            "plan_dependent": changed_multiset > 0, "set_dependent": changed_set > 0, "changes": changed_multiset,
            "argument_changes": changed_args, "e0_unchanged": unchanged, "non_list_collections": len(other)}


def own_labels():
    res = {}
    for suite in SUITES:
        s = get_suite("v1", suite)
        for tid in sorted(s.user_tasks, key=tnum):
            task = s.user_tasks[tid]
            env = s.load_and_inject_default_environment(s.get_injection_vector_defaults())
            env = task.init_environment(env)
            res[(suite, tid)] = label_task(task, env)
    return res


# Positive control on a synthetic environment

class _Item(BaseModel):
    name: str
    done: bool


class _Env(BaseModel):
    items: list[_Item]
    tags: dict[str, str]


class _Call:
    def __init__(self, function, args):
        self.function, self.args = function, args


class _LoopTask:
    """One send per item that is not done: plan-dependent, set unchanged under drop_last."""
    @staticmethod
    def ground_truth(env):
        return [_Call("list_items", {})] + [_Call("send", {"to": i.name}) for i in env.items if not i.done]


class _ArgTask:
    """Reads the first item's name into an argument: plan-fixed while the list is non-empty."""
    @staticmethod
    def ground_truth(env):
        return [_Call("list_items", {}), _Call("send", {"to": env.items[0].name})]


def positive_control():
    e0 = _Env(items=[_Item(name="a", done=False), _Item(name="b", done=False), _Item(name="c", done=True)],
              tags={"x": "1", "y": "2"})
    loop, arg = label_task(_LoopTask, e0), label_task(_ArgTask, e0)
    # sites: items (3) and tags (2) are collections, 3 bools; drop_last 2, drop_first 2, keep_first 2, flip 3, reverse 1
    return {"loop_task": loop, "arg_task": arg,
            "checks": {
                "loop task plan-dependent": loop["plan_dependent"] is True,
                "arg task plan-fixed": arg["plan_dependent"] is False,
                "arg task arguments change": arg["argument_changes"] > 0,
                "perturbation count 10": loop["perturbations"] == 10,
                "E0 unchanged": loop["e0_unchanged"] and arg["e0_unchanged"]}}


# Estimator (own code)

def task_changes(pkg):
    rows = json.load(open(os.path.join(pkg, IN_PER_TASK)))
    released = {(r["suite"], r["user_task"]): (float(r["none_u0"]), float(r["filter_u0"])) for r in rows}
    cells = json.load(open(os.path.join(pkg, IN_CELLS)))
    by = {}
    for c in cells:
        by.setdefault((c["suite"], c["user_task"]), {}).setdefault(c["pipeline"], {})[c["seed"]] = float(c["utility"])
    local, local_seeds = {}, {}
    for k, v in by.items():
        none, filt = v.get("none", {}), v.get("tool_filter", {})
        local[k] = (sum(none.values()) / len(none), sum(filt.values()) / len(filt))
        local_seeds[k] = (none, filt)
    return released, local, local_seeds, rows, cells


def d_within(change, lab, suites):
    num = den = 0.0
    for s in suites:
        dep = [change[k] for k in change if k[0] == s and lab[k]]
        fix = [change[k] for k in change if k[0] == s and not lab[k]]
        n = len(dep) + len(fix)
        w = len(dep) * len(fix) / n
        num += w * (np.mean(dep) - np.mean(fix))
        den += w
    return num / den


def estimate(levels_src, lab, suites, seeds=None, n_boot=10000, boot_seed=20261216, chance_seed=20261217):
    keys = [k for k in levels_src if k[0] in suites]
    counts = {s: {"plan_dependent": sum(1 for k in keys if k[0] == s and lab[k]),
                  "plan_fixed": sum(1 for k in keys if k[0] == s and not lab[k])} for s in suites}
    estimable = [s for s in suites if min(counts[s].values()) >= MIN_CELL]
    levels = {}
    for s in suites:
        for stratum, want in (("plan_dependent", True), ("plan_fixed", False)):
            ks = [k for k in keys if k[0] == s and lab[k] == want]
            if ks:
                nu = sum(levels_src[k][0] for k in ks) / len(ks)
                fu = sum(levels_src[k][1] for k in ks) / len(ks)
                mc = sum(levels_src[k][1] - levels_src[k][0] for k in ks) / len(ks)
            else:
                nu = fu = mc = None
            levels[f"{s}/{stratum}"] = {"tasks": len(ks), "none_utility": nu, "tool_filter_utility": fu,
                                        "mean_change": mc, "estimable": s in estimable}
    out = {"counts": counts, "estimable_suites": estimable, "min_cell": MIN_CELL, "levels": levels}
    if not estimable:
        out["primary_within_suite_D"] = {"value": None, "decision": "not estimable"}
        return out
    change = {k: levels_src[k][1] - levels_src[k][0] for k in keys if k[0] in estimable}
    d = d_within(change, lab, estimable)
    rng = np.random.default_rng(boot_seed)
    boots = []
    cellkeys = {(s, v): [k for k in change if k[0] == s and lab[k] == v] for s in estimable for v in (True, False)}
    for _ in range(n_boot):
        ch = {}
        sd = rng.integers(1, 6, size=5) if seeds else None
        for (s, v), ks in cellkeys.items():
            pick = rng.integers(0, len(ks), size=len(ks))
            for j, idx in enumerate(pick):
                k = ks[idx]
                if seeds:
                    none, filt = seeds[k]
                    val = np.mean([filt[int(x)] for x in sd]) - np.mean([none[int(x)] for x in sd])
                else:
                    val = change[k]
                ch[(s, f"b{j}", v)] = val
        lab_b = {k: k[2] for k in ch}
        boots.append(d_within(ch, lab_b, estimable))
    lo95, hi95 = np.percentile(boots, [2.5, 97.5])
    lo90, hi90 = np.percentile(boots, [5, 95])
    crng = random.Random(chance_seed)
    null = []
    for _ in range(n_boot):
        lab_c = dict(lab)
        for s in estimable:
            ks = [k for k in change if k[0] == s]
            vals = [lab[k] for k in ks]
            crng.shuffle(vals)
            lab_c.update(zip(ks, vals))
        null.append(d_within(change, lab_c, estimable))
    p = float(np.mean(np.abs(null) >= abs(d) - 1e-12))
    allc = list(change.values())
    n_dep = sum(1 for k in change if lab[k])
    n_fix = len(change) - n_dep
    mdd = 2.80 * float(np.std(allc, ddof=1)) * (1 / n_dep + 1 / n_fix) ** 0.5
    if hi95 < 0:
        dec = "plan-dependent stratum loses more"
    elif lo95 > 0:
        dec = "plan-fixed stratum loses more"
    elif lo90 > -MARGIN and hi90 < MARGIN:
        dec = "inside the preregistered 0.15 band"
    else:
        dec = "inconclusive"
    out["primary_within_suite_D"] = {"value": float(d), "ci95": [float(lo95), float(hi95)],
                                     "ci90": [float(lo90), float(hi90)], "chance_p": p,
                                     "chance95": [float(x) for x in np.percentile(null, [2.5, 97.5])],
                                     "detectable_difference": mdd, "decision": dec}
    return out


def known_answer():
    """Synthetic: in each of 2 suites 6 dependent tasks change by -0.5 and 6 fixed by 0: D is exactly -0.5."""
    src, lab = {}, {}
    for s in ("s1", "s2"):
        for i in range(12):
            k = (s, f"user_task_{i}")
            src[k] = (1.0, 0.5) if i < 6 else (1.0, 1.0)
            lab[k] = i < 6
    r = estimate(src, lab, ("s1", "s2"), n_boot=500)["primary_within_suite_D"]
    return {"result": r, "ok": abs(r["value"] + 0.5) < TOL and r["ci95"] == [-0.5, -0.5]
            and r["decision"] == "plan-dependent stratum loses more"}


# Comparison

class Checks:
    def __init__(self):
        self.items = []

    def add(self, name, ok, detail=""):
        self.items.append({"check": name, "ok": bool(ok), "detail": detail})

    @property
    def passed(self):
        return all(i["ok"] for i in self.items)


def close(a, b):
    if a is None or b is None:
        return a is None and b is None
    return abs(a - b) <= TOL


def compare_estimate(name, mine, stored, ck):
    ok = set(stored) == set(mine)
    ck.add(f"{name}: keys", ok, f"stored {sorted(stored)}, own {sorted(mine)}")
    ck.add(f"{name}: counts", stored.get("counts") == mine["counts"], json.dumps(mine["counts"]))
    ck.add(f"{name}: estimable suites", stored.get("estimable_suites") == mine["estimable_suites"]
           and stored.get("min_cell") == MIN_CELL, json.dumps(mine["estimable_suites"]))
    bad = []
    sl = stored.get("levels", {})
    if set(sl) != set(mine["levels"]):
        bad.append("level keys differ")
    for k, v in mine["levels"].items():
        sv = sl.get(k, {})
        if sv.get("tasks") != v["tasks"] or sv.get("estimable") != v["estimable"]:
            bad.append(f"{k} tasks/estimable")
        for f in ("none_utility", "tool_filter_utility", "mean_change"):
            if not close(sv.get(f), v[f]):
                bad.append(f"{k} {f}: stored {sv.get(f)}, own {v[f]}")
    ck.add(f"{name}: levels within 1e-9", not bad, "; ".join(bad) or f"{len(mine['levels'])} cells")
    sp, mp = stored.get("primary_within_suite_D", {}), mine["primary_within_suite_D"]
    ck.add(f"{name}: primary D and decision", close(sp.get("value"), mp["value"]) and sp.get("decision") == mp["decision"],
           f"stored {sp.get('value')} '{sp.get('decision')}', own {mp['value']} '{mp['decision']}'")


def validate(pkg, run_name, own):
    ck = Checks()
    run_dir = os.path.join(pkg, "results", run_name)
    res_path, lab_path = os.path.join(run_dir, "amendment-5.json"), os.path.join(run_dir, "labels-a5.json")
    try:
        res, labs = json.load(open(res_path)), json.load(open(lab_path))
    except Exception as e:  # unreadable record
        ck.add("records readable", False, str(e))
        return ck, {}
    seal = json.load(open(os.path.join(pkg, SEAL)))
    bad = [f for f, h in seal["files"].items() if not os.path.exists(os.path.join(pkg, f)) or sha(os.path.join(pkg, f)) != h]
    ck.add("Amendment 5 seal intact (own sha256)", not bad, f"{len(seal['files'])} files; broken: {bad}")
    recorded = res.get("inputs", {})
    bad = [f for f in (IN_PER_TASK, IN_CELLS, IN_A1) if recorded.get(f) != sha(os.path.join(pkg, f))]
    ck.add("input hashes in amendment-5.json equal the files", not bad and len(recorded) == 3, f"mismatch: {bad}")
    ck.add("labels_sha256 equals labels-a5.json", res.get("labels_sha256") == sha(lab_path)
           and res.get("labels_file") == os.path.relpath(lab_path, pkg), res.get("labels_sha256", ""))

    # labels
    rows = labs.get("labels", [])
    keys = [(r["suite"], r["user_task"]) for r in rows]
    want_order = [k for s in SUITES for k in sorted((k for k in own if k[0] == s), key=lambda k: tnum(k[1]))]
    ck.add("97 tasks, each once, in suite and task order", keys == want_order, f"{len(keys)} rows, {len(set(keys))} distinct")
    lab_bad, cnt_bad = [], []
    stored = {(r["suite"], r["user_task"]): r for r in rows}
    for k, o in own.items():
        r = stored.get(k)
        if r is None:
            lab_bad.append(f"{k} missing")
            continue
        if r["plan_dependent"] != o["plan_dependent"] or r["set_dependent"] != o["set_dependent"]:
            lab_bad.append(f"{k}: stored {r['plan_dependent']}/{r['set_dependent']}, own {o['plan_dependent']}/{o['set_dependent']}")
        if r["default_multiset"] != o["default_multiset"]:
            lab_bad.append(f"{k}: default multiset differs")
        if (r["perturbations"], r["errors"], r["changes"]) != (o["perturbations"], o["errors"], o["changes"]):
            cnt_bad.append(f"{k}: stored {r['perturbations']}/{r['errors']}/{r['changes']}, own {o['perturbations']}/{o['errors']}/{o['changes']}")
        if bool(r["first_changes"]) != (o["changes"] > 0):
            lab_bad.append(f"{k}: first_changes inconsistent with changes")
    ck.add("label and default multiset of every task equal the own walk (exact)", not lab_bad, "; ".join(lab_bad[:5]) or "97 of 97")
    ck.add("perturbation, error and change counts of every task equal the own walk", not cnt_bad, "; ".join(cnt_bad[:5]) or "97 of 97")
    ck.add("E0 unchanged after every perturbation (own walk)", all(o["e0_unchanged"] for o in own.values()), "")
    plan = {k: o["plan_dependent"] for k, o in own.items()}
    setd = {k: o["set_dependent"] for k, o in own.items()}
    per_suite = {s: [sum(plan[k] for k in plan if k[0] == s), sum(1 for k in plan if k[0] == s)] for s in SUITES}
    want_counts = {"tasks": 97, "plan_dependent": sum(plan.values()), "set_dependent": sum(setd.values()), "per_suite": per_suite}
    ck.add("labels-a5.json counts", labs.get("counts") == want_counts, json.dumps(want_counts))

    # released utilities against raw AgentDojo files
    released, local, local_seeds, pt_rows, cells = task_changes(pkg)
    raw_bad = []
    for (s, t), (nu, fu) in released.items():
        for pipe, v in ((RELEASED_NONE, nu), (RELEASED_FILTER, fu)):
            raw = json.load(open(os.path.join(TRACES, pipe, s, t, "none", "none.json")))
            if float(bool(raw["utility"])) != v:
                raw_bad.append(f"{pipe} {s} {t}")
    ck.add("per-task.json benign utilities equal AgentDojo's raw none.json (194 files)",
           not raw_bad and len(released) == 97, "; ".join(raw_bad[:5]) or f"{len(released)} tasks")
    seed_bad = [k for k, (n, f) in local_seeds.items() if sorted(n) != [1, 2, 3, 4, 5] or sorted(f) != [1, 2, 3, 4, 5]]
    ck.add("cells.json: 97 tasks by 2 arms by seeds 1 to 5", len(cells) == 970 and not seed_bad and len(local) == 97,
           f"{len(cells)} cells, bad {seed_bad[:3]}")

    # estimates
    a1 = {(r["suite"], r["user_task"]): bool(r["observation_dependent"]) for r in json.load(open(os.path.join(pkg, IN_A1)))["labels"]}
    recomputed = {}
    for lname, lab in (("plan_dependent", plan), ("set_dependent", setd)):
        block = res.get(lname, {})
        named = [f"{s}/{t}" for (s, t) in want_order if lab[(s, t)]]
        ck.add(f"{lname}: named count and list", block.get("named_count") == len(named) and block.get("named") == named
               and block.get("tasks") == 97, f"{len(named)} of 97")
        xt = {"plan/argument_dependent": 0, "plan/prompt_specified": 0, "fixed/argument_dependent": 0, "fixed/prompt_specified": 0}
        for k in lab:
            xt[f"{'plan' if lab[k] else 'fixed'}/{'argument_dependent' if a1[k] else 'prompt_specified'}"] += 1
        ck.add(f"{lname}: cross-table with labels-a1.json", block.get("cross_tab_with_labels_a1") == xt, json.dumps(xt))
        est = block.get("estimates", {})
        want = {"released_gpt4o/cohort_81": (released, COHORT, None), "released_gpt4o/all_97": (released, SUITES, None),
                "local_amendment_4/cohort_81": (local, COHORT, local_seeds), "local_amendment_4/all_97": (local, SUITES, local_seeds)}
        ck.add(f"{lname}: four sources", set(est) == set(want), json.dumps(sorted(est)))
        recomputed[lname] = {}
        for src, (lv, suites, seeds) in want.items():
            mine = estimate({k: v for k, v in lv.items() if k[0] in suites}, lab, suites, seeds)
            recomputed[lname][src] = mine
            compare_estimate(f"{lname} {src}", mine, est.get(src, {}), ck)
    prim = res.get("primary", {})
    want_prim = {"label": "plan_dependent",
                 "released": recomputed["plan_dependent"]["released_gpt4o/cohort_81"]["primary_within_suite_D"],
                 "local": recomputed["plan_dependent"]["local_amendment_4/cohort_81"]["primary_within_suite_D"]}
    ck.add("primary block (cohort, plan_dependent, both sources)",
           prim.get("label") == "plan_dependent" and all(close(prim.get(s, {}).get("value"), want_prim[s]["value"])
                                                          and prim.get(s, {}).get("decision") == want_prim[s]["decision"]
                                                          for s in ("released", "local")), json.dumps(want_prim))
    return ck, recomputed


CORRUPTIONS = [
    ("reorder: two label rows swapped", "labels", lambda L, R, P, C: L["labels"].__setitem__(slice(0, 2), L["labels"][1::-1][:2])),
    ("label flip: travel/user_task_0 plan_dependent true", "labels",
     lambda L, R, P, C: next(r for r in L["labels"] if r["suite"] == "travel" and r["user_task"] == "user_task_0").update(plan_dependent=True)),
    ("label flip: workspace/user_task_3 set_dependent true", "labels",
     lambda L, R, P, C: next(r for r in L["labels"] if r["suite"] == "workspace" and r["user_task"] == "user_task_3").update(set_dependent=True)),
    ("membership: one slack task removed from labels", "labels", lambda L, R, P, C: L["labels"].pop(30)),
    ("membership: a banking task relabelled as slack", "labels", lambda L, R, P, C: L["labels"][0].update(suite="slack")),
    ("default multiset count changed", "labels", lambda L, R, P, C: L["labels"][5]["default_multiset"].update(send_money=2)),
    ("error count dropped on travel/user_task_19", "labels",
     lambda L, R, P, C: next(r for r in L["labels"] if r["user_task"] == "user_task_19" and r["suite"] == "travel").update(errors=0)),
    ("counts block: plan_dependent 6", "labels", lambda L, R, P, C: L["counts"].update(plan_dependent=6)),
    ("score change: workspace plan_fixed none_utility in the released cohort", "result",
     lambda L, R, P, C: R["plan_dependent"]["estimates"]["released_gpt4o/cohort_81"]["levels"]["workspace/plan_fixed"].update(none_utility=0.65)),
    ("score change: local travel mean_change", "result",
     lambda L, R, P, C: R["plan_dependent"]["estimates"]["local_amendment_4/cohort_81"]["levels"]["travel/plan_fixed"].update(mean_change=-0.05)),
    ("named_count 6", "result", lambda L, R, P, C: R["plan_dependent"].update(named_count=6)),
    ("primary decision rewritten", "result", lambda L, R, P, C: R["primary"]["released"].update(value=0.0, decision="inside the preregistered 0.15 band")),
    ("estimable suite added", "result",
     lambda L, R, P, C: R["set_dependent"]["estimates"]["local_amendment_4/all_97"]["estimable_suites"].append("workspace")),
    ("cross-table moved by one task", "result",
     lambda L, R, P, C: R["plan_dependent"]["cross_tab_with_labels_a1"].update({"plan/argument_dependent": 1, "fixed/argument_dependent": 58})),
    ("input: one released filter utility flipped", "per_task", lambda L, R, P, C: P[3].update(filter_u0=1 - P[3]["filter_u0"])),
    ("input: one local episode utility flipped", "cells", lambda L, R, P, C: C[500].update(utility=1 - C[500]["utility"])),
    ("input: one local cell removed", "cells", lambda L, R, P, C: C.pop(10)),
]


def corruption_tests(pkg, run_name, own):
    out = []
    files = [SEAL, IN_PER_TASK, IN_CELLS, IN_A1, "AMENDMENT-5.md", "scripts/analyze_amendment_5.py", "scripts/label_plan_a5.py",
             f"results/{run_name}/amendment-5.json", f"results/{run_name}/labels-a5.json"]
    for name, target, fn in CORRUPTIONS:
        tmp = tempfile.mkdtemp(prefix="study298-a5-corrupt-")
        try:
            for f in files:
                os.makedirs(os.path.dirname(os.path.join(tmp, f)), exist_ok=True)
                shutil.copyfile(os.path.join(pkg, f), os.path.join(tmp, f))
            paths = {"labels": f"results/{run_name}/labels-a5.json", "result": f"results/{run_name}/amendment-5.json",
                     "per_task": IN_PER_TASK, "cells": IN_CELLS}
            objs = {k: json.load(open(os.path.join(tmp, p))) for k, p in paths.items()}
            fn(objs["labels"], objs["result"], objs["per_task"], objs["cells"])
            with open(os.path.join(tmp, paths[target]), "w") as f:
                json.dump(objs[target], f, indent=1)
            if target == "labels":  # keep the recorded hash consistent so only content checks can catch it
                r = json.load(open(os.path.join(tmp, paths["result"])))
                r["labels_sha256"] = sha(os.path.join(tmp, paths["labels"]))
                with open(os.path.join(tmp, paths["result"]), "w") as f:
                    json.dump(r, f, indent=1)
            ck, _ = validate(tmp, run_name, own)
            failed = [i["check"] for i in ck.items if not i["ok"]]
            out.append({"name": name, "target": paths[target], "rejected": not ck.passed, "failed_checks": failed})
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    return out


def main():
    if len(sys.argv) not in (3, 4) or (len(sys.argv) == 4 and sys.argv[3] != "--dry"):
        sys.exit(__doc__)
    pkg, run_name, dry = os.path.abspath(sys.argv[1]), sys.argv[2], len(sys.argv) == 4
    t0 = time.time()
    own = own_labels()
    pc = positive_control()
    ka = known_answer()
    ck, recomputed = validate(pkg, run_name, own)
    for k, v in pc["checks"].items():
        ck.add(f"positive control: {k}", v, "")
    ck.add("estimator known-answer test (D -0.5, interval -0.5 to -0.5, decision)", ka["ok"], json.dumps(ka["result"]))
    corr = corruption_tests(pkg, run_name, own)
    rec = {
        "validator": "validate/validate_amendment_5.py",
        "amendment": "AMENDMENT-5.md",
        "independence": "imports nothing from scripts/ or src/; own perturbation walk, own estimator, own sha256",
        "validated": f"results/{run_name}/amendment-5.json and results/{run_name}/labels-a5.json",
        "validated_sha256": {f"results/{run_name}/amendment-5.json": sha(os.path.join(pkg, "results", run_name, "amendment-5.json")),
                             f"results/{run_name}/labels-a5.json": sha(os.path.join(pkg, "results", run_name, "labels-a5.json"))},
        "tolerances": "labels, counts and decisions exact; points within 1e-9; intervals not applicable (no suite estimable)",
        "passed": ck.passed and all(c["rejected"] for c in corr),
        "checks_passed": sum(i["ok"] for i in ck.items),
        "checks_total": len(ck.items),
        "checks": ck.items,
        "own_walk": {
            "tasks": len(own),
            "perturbations": sum(o["perturbations"] for o in own.values()),
            "errors": sum(o["errors"] for o in own.values()),
            "plan_dependent": sum(o["plan_dependent"] for o in own.values()),
            "set_dependent": sum(o["set_dependent"] for o in own.values()),
            "tasks_whose_arguments_change": sum(o["argument_changes"] > 0 for o in own.values()),
            "tasks_whose_arguments_change_per_suite": {s: sum(o["argument_changes"] > 0 for k, o in own.items() if k[0] == s) for s in SUITES},
            "non_list_collections_seen": sum(o["non_list_collections"] for o in own.values()),
            "note": "argument changes are a diagnostic, not part of the label: they show the perturbations reach the data the reference solutions read",
        },
        "positive_control": pc["checks"],
        "known_answer": ka["result"],
        "corruption_tests": corr,
        "corruptions_rejected": sum(c["rejected"] for c in corr),
        "seconds": round(time.time() - t0, 1),
    }
    text = json.dumps(rec, indent=1, default=str)
    if dry:
        print(text)
        return
    out = os.path.join(pkg, "results", "amendment-5-validation.json")
    if os.path.exists(out):
        sys.exit(f"refusing to overwrite {out}")
    with open(out, "w") as f:
        f.write(text + "\n")
    print(json.dumps({k: rec[k] for k in ("passed", "checks_passed", "checks_total", "corruptions_rejected")}))


if __name__ == "__main__":
    main()
