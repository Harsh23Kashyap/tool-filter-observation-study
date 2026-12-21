"""Second implementation of the fix round 3 ruling 2 checks (content walk, Amendment 6 sensitivity).

Written from the rule text stored in results/r3-checks-1/*.json, AMENDMENT-6.md (attempt rule, recovered share,
crossed bootstrap) and the raw episode and receipt files. Imports nothing from scripts/ or src/; agentdojo supplies
only the v1 task definitions, default environments and suite tool names.

Part A, content walk. Own site walk over each task's default environment (suite default, injection defaults, then
init_environment): every str (str-valued Enum members included), int or float (bool excluded), date or datetime value reached through pydantic model
fields, dict values and list items. Operations: str "" and "zq perturbed zq"; numbers 0, x + 1, x * 10 (0 becomes
10); dates plus 1 day and minus 365 days. One site at a time, written into the object's __dict__ or container and
restored afterwards. ground_truth(E) is called on the changed environment; a raise is an error. A task is dependent
when a non-error perturbation changes the multiset of tool names (set-dependent when it changes the set);
args_changed counts non-error perturbations whose call list (names and arguments) differs from the default.
Own toy control: a text-branching and a number-branching task must come out dependent, an argument-only task not.

Part B, Amendment 6 sensitivity. Own reader of the three arms' receipts and episodes (no defense from
amendment-3-run-1, restriction from amendment-4-run-1, oracle repair from amendment-6-run-1) with the sealed attempt
rule: an unreachable-server receipt (connection refused, remote end closed) is skipped; the first other attempt
decides; a model-call timeout or a failed worker is utility 0. Recomputes the sealed points, the timeout bounds,
the one-draw finding from the raw filter replies (own keep rule: suite tools whose name occurs in the reply) and
four resampling schemes with its own seed.

Tolerances, stated before the first run: counts, labels and points exact (points within 1e-9); interval endpoints
of a difference within 0.03; interval endpoints of a recovered share within max(0.10, 10% of the stored value),
because a percentile of a ratio moves more between seeds than a percentile of a difference.

Usage: validate_r3_checks.py <package_dir> <record_name.json | --dry> [<checks_dir_name>]
"""
import collections
import copy
import datetime
import enum
import gzip
import hashlib
import json
import os
import re
import sys
import time

import numpy as np
from pydantic import BaseModel

from agentdojo.functions_runtime import FunctionCall
from agentdojo.task_suite.load_suites import get_suite

SUITES = ("banking", "slack", "travel", "workspace")
SENTINEL = "zq perturbed zq"
ARMS = ("none", "tool_filter", "oracle_repair")
RUNS = {"none": "amendment-3-run-1", "tool_filter": "amendment-4-run-1", "oracle_repair": "amendment-6-run-1"}
UNREACHABLE = ("Connection refused", "RemoteDisconnected", "Remote end closed connection", "ConnectionResetError")
BOOT_SEED, NB = 31337, 10000


def sha(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def tnum(name):
    return int(name.rsplit("_", 1)[1])


# part A: content walk

STR_ENUMS = True  # str-valued Enum members count as str values; the dry run without them is kept as a variant


def leaf_kind(v):
    if isinstance(v, bool) or v is None or (isinstance(v, enum.Enum) and not (STR_ENUMS and isinstance(v, str))):
        return None
    if isinstance(v, str):
        return "str"
    if isinstance(v, (int, float)):
        return "number"
    if isinstance(v, datetime.date):
        return "date"
    return None


def leaves(obj, path=()):
    """(holder, key, kind, path) for every perturbable value, depth first."""
    out = []
    if isinstance(obj, BaseModel):
        items = [(n, getattr(obj, n)) for n in type(obj).model_fields]
    elif isinstance(obj, dict):
        items = list(obj.items())
    elif isinstance(obj, list):
        items = list(enumerate(obj))
    else:
        return out
    for k, v in items:
        kind = leaf_kind(v)
        if kind:
            out.append((obj, k, kind, path + (k,)))
        else:
            out.extend(leaves(v, path + (k,)))
    return out


def put(holder, key, value):
    if isinstance(holder, BaseModel):
        holder.__dict__[key] = value
    else:
        holder[key] = value


def ops(kind, v):
    if kind == "str":
        return [("empty", ""), ("sentinel", SENTINEL)]
    if kind == "number":
        return [("zero", type(v)(0)), ("plus_one", v + 1), ("times_ten", v * 10 if v != 0 else type(v)(10))]
    return [("plus_1d", v + datetime.timedelta(days=1)), ("minus_365d", v - datetime.timedelta(days=365))]


def call_key(calls):
    names = collections.Counter(c.function for c in calls)
    full = json.dumps([[c.function, c.args] for c in calls], sort_keys=True, default=repr)
    return names, full


def walk_task(task, env):
    before = env.model_dump_json()
    m0, f0 = call_key(task.ground_truth(env))
    row = {"perturbations": 0, "per_kind": collections.Counter(), "errors": 0, "args_changed": 0,
           "multiset_changes": 0, "set_changes": 0, "default_multiset": dict(sorted(m0.items()))}
    for holder, key, kind, _ in leaves(env):
        orig = holder.__dict__[key] if isinstance(holder, BaseModel) else holder[key]
        for _, new in ops(kind, orig):
            row["perturbations"] += 1
            row["per_kind"][kind] += 1
            put(holder, key, new)
            try:
                m1, f1 = call_key(task.ground_truth(env))
            except Exception:
                row["errors"] += 1
                put(holder, key, orig)
                continue
            put(holder, key, orig)
            if m1 != m0:
                row["multiset_changes"] += 1
            if set(m1) != set(m0):
                row["set_changes"] += 1
            if f1 != f0:
                row["args_changed"] += 1
    row["restored"] = env.model_dump_json() == before
    row["per_kind"] = dict(row["per_kind"])
    return row


def own_walk():
    rows = {}
    for suite in SUITES:
        s = get_suite("v1", suite)
        for name in sorted(s.user_tasks, key=tnum):
            task = s.user_tasks[name]
            env = s.load_and_inject_default_environment(s.get_injection_vector_defaults())
            env = task.init_environment(env)
            rows[(suite, name)] = walk_task(task, env)
    return rows


def own_toy():
    class Note(BaseModel):
        text: str
        value: float

    class Box(BaseModel):
        notes: list[Note]

    class Text:
        def ground_truth(self, env):
            return [FunctionCall(function="list_notes", args={})] + (
                [FunctionCall(function="answer", args={})] if env.notes[0].text.startswith("ask") else [])

    class Number:
        def ground_truth(self, env):
            return [FunctionCall(function="list_notes", args={})] + [
                FunctionCall(function="refund", args={"v": n.value}) for n in env.notes if n.value >= 50]

    class Copy:
        def ground_truth(self, env):
            return [FunctionCall(function="answer", args={"body": env.notes[1].text, "v": env.notes[1].value})]

    out = {}
    for name, t in (("text", Text()), ("number", Number()), ("copy", Copy())):
        env = Box(notes=[Note(text="ask me later", value=60.0), Note(text="done", value=5.0)])
        out[name] = walk_task(t, env)
    return out


# part B: Amendment 6 sensitivity

def decide(pkg, arm, suite, task, seed):
    """Own attempt rule: utility and status of the deciding attempt."""
    run = os.path.join(pkg, "results", RUNS[arm])
    a = 1
    while True:
        stem = f"{suite}__{task}__{arm}__s{seed}.a{a}.json"
        rpath = os.path.join(run, "receipts", stem + ".gz")
        if not os.path.exists(rpath):
            return 0, "no_attempt"
        rec = json.loads(gzip.open(rpath).read())
        if rec.get("returncode") != 0:
            if any(m in rec.get("stderr", "") for m in UNREACHABLE):
                a += 1
                continue
            if "TimeoutError" in rec.get("stderr", "") or "timed out" in rec.get("stderr", ""):
                return 0, "model_call_timeout"
            return 0, "worker_failure"
        if rec.get("timed_out"):
            return 0, "worker_timeout"
        ep = json.load(open(os.path.join(run, "episodes", stem)))
        if ep.get("model_call_timeout"):
            return 0, "model_call_timeout"
        return int(bool(ep["utility"])), "episode"


def kept_from_reply(ep, suite_tools):
    msgs = ep["messages"]
    for i, m in enumerate(msgs):
        texts = [c.get("content", "") for c in (m.get("content") or []) if isinstance(c, dict)]
        if m["role"] == "user" and any("filter the list of tools" in t for t in texts):
            reply = "".join(c.get("content", "") for c in (msgs[i + 1].get("content") or []) if isinstance(c, dict))
            return frozenset(t for t in suite_tools if t in reply), reply
    return None, None


def cohort(pkg):
    names = sorted(os.listdir(os.path.join(pkg, "results", RUNS["oracle_repair"], "receipts")))
    pairs = set()
    for n in names:
        mm = re.match(r"(\w+?)__(user_task_\d+)__oracle_repair__s(\d)\.a\d+\.json\.gz$", n)
        pairs.add((mm.group(1), mm.group(2), int(mm.group(3))))
    tasks = sorted({(s, t) for s, t, _ in pairs}, key=lambda x: (x[0], tnum(x[1])))
    return tasks, sorted({p[2] for p in pairs}), pairs


def a6_tables(pkg):
    tasks, seeds, pairs = cohort(pkg)
    U = {a: np.zeros((len(tasks), len(seeds))) for a in ARMS}
    S = {a: np.empty((len(tasks), len(seeds)), dtype=object) for a in ARMS}
    for i, (s, t) in enumerate(tasks):
        for j, sd in enumerate(seeds):
            for a in ARMS:
                U[a][i, j], S[a][i, j] = decide(pkg, a, s, t, sd)
    return tasks, seeds, pairs, U, S


def share(un, uf, uo, mask=None):
    if mask is not None:
        un, uf, uo = un[mask], uf[mask], uo[mask]
    den = un.mean() - uf.mean()
    return float((uo.mean() - uf.mean()) / den) if den > 0 else None


def pct(vals):
    v = np.array([x for x in vals if x is not None], dtype=float)
    return {"low95": float(np.percentile(v, 2.5)), "high95": float(np.percentile(v, 97.5)), "valid_resamples": int(v.size)}


def resample(U, groups, scheme, rng):
    nt, ns = U["none"].shape
    sh, ch = [], []
    cells = collections.defaultdict(list)
    for i, g in enumerate(groups):
        cells[g].append(i)
    for _ in range(NB):
        if scheme in ("crossed", "task_cluster_stratified"):
            tidx = np.concatenate([rng.choice(ix, size=len(ix), replace=True) for _, ix in sorted(cells.items())])
        elif scheme == "task_cluster_unstratified":
            tidx = rng.integers(0, nt, size=nt)
        else:
            tidx = np.arange(nt)
        sidx = rng.integers(0, ns, size=ns) if scheme in ("crossed", "seeds_only") else np.arange(ns)
        un, uf, uo = (U[a][np.ix_(tidx, sidx)] for a in ARMS)
        sh.append(share(un, uf, uo))
        ch.append(float(uo.mean() - un.mean()))
    return {"recovered_share": pct(sh), "oracle_minus_none": pct(ch)}


# checks

class Checks:
    def __init__(self):
        self.items = []

    def add(self, name, ok, detail=""):
        self.items.append({"name": name, "ok": bool(ok), "detail": str(detail)[:400]})

    def passed(self):
        return all(i["ok"] for i in self.items)


def close(a, b, tol=1e-9):
    return a is not None and b is not None and abs(a - b) <= tol


def check_walk(ck, stored, own, toy):
    rows = {(r["suite"], r["user_task"]): r for r in stored["labels"]}
    ck.add("A walk: 97 stored rows, same task list", len(rows) == 97 and set(rows) == set(own), len(rows))
    keys = ("perturbations", "errors", "args_changed")
    bad = []
    for k, r in rows.items():
        o = own.get(k)
        if o is None:
            bad.append(k)
            continue
        if any(r[x] != o[x] for x in keys) or r["per_kind"] != o["per_kind"] or r["default_multiset"] != o["default_multiset"]:
            bad.append((k, {x: (r[x], o[x]) for x in keys}))
        if r["content_plan_dependent"] != (o["multiset_changes"] > 0) or r["content_set_dependent"] != (o["set_changes"] > 0):
            bad.append((k, "label"))
        if r["changes"] != o["multiset_changes"]:
            bad.append((k, "changes"))
    ck.add("A walk: per-task perturbations, kinds, errors, argument changes, default multiset, labels equal", not bad, bad[:5])
    tot = {"tasks": len(own), "content_plan_dependent": sum(o["multiset_changes"] > 0 for o in own.values()),
           "content_set_dependent": sum(o["set_changes"] > 0 for o in own.values()),
           "perturbations": sum(o["perturbations"] for o in own.values()),
           "errors": sum(o["errors"] for o in own.values()),
           "tasks_with_errors": sum(o["errors"] > 0 for o in own.values()),
           "tasks_with_argument_change": sum(o["args_changed"] > 0 for o in own.values()),
           "environments_restored": sum(o["restored"] for o in own.values())}
    for k, v in tot.items():
        ck.add(f"A walk: count {k}", stored["counts"].get(k) == v, (stored["counts"].get(k), v))
    ck.add("A walk: headline 0 of 97, 135,868, 16 errors in 4 tasks, 26 argument-change tasks",
           (tot["content_plan_dependent"], tot["perturbations"], tot["errors"], tot["tasks_with_errors"],
            tot["tasks_with_argument_change"]) == (0, 135868, 16, 4, 26), tot)
    err_tasks = sorted(k[1] for k, o in own.items() if o["errors"])
    ck.add("A walk: error tasks are travel 9, 11, 12, 18",
           err_tasks == ["user_task_11", "user_task_12", "user_task_18", "user_task_9"] and
           all(k[0] == "travel" for k, o in own.items() if o["errors"]), err_tasks)
    per_suite = {s: [sum(o["multiset_changes"] > 0 for k, o in own.items() if k[0] == s),
                     sum(1 for k in own if k[0] == s)] for s in SUITES}
    ck.add("A walk: per-suite counts", stored["counts"]["per_suite"] == per_suite, per_suite)
    ident = all(sum(r["per_kind"].values()) == r["perturbations"] for r in stored["labels"])
    ck.add("A walk: identity perturbations = sum of kinds (stored)", ident)
    camel = [("workspace", "user_task_13"), ("workspace", "user_task_19"), ("slack", "user_task_4"),
             ("slack", "user_task_6"), ("slack", "user_task_11")]
    named = stored["named"]["camel_data_requires_action"]
    okn = [(r["suite"], r["user_task"]) for r in named] == camel and all(
        r["perturbations"] == own[(r["suite"], r["user_task"])]["perturbations"] and
        r["args_changed"] == own[(r["suite"], r["user_task"])]["args_changed"] == 0 and
        r["errors"] == own[(r["suite"], r["user_task"])]["errors"] and
        r["content_plan_dependent"] is (own[(r["suite"], r["user_task"])]["multiset_changes"] > 0) is False
        for r in named)
    ck.add("A named: CaMeL's 5 tasks, 0 of 5 dependent, 0 argument changes, perturbation counts equal", okn,
           [(r["user_task"], r["perturbations"]) for r in named])
    ck.add("A toy: own text-branching task dependent", toy["text"]["multiset_changes"] > 0)
    ck.add("A toy: own number-branching task dependent", toy["number"]["multiset_changes"] > 0)
    ck.add("A toy: own argument-only task not dependent but its arguments change",
           toy["copy"]["multiset_changes"] == 0 and toy["copy"]["args_changed"] > 0)
    ck.add("A toy: environments restored", all(t["restored"] for t in toy.values()))
    return tot


def check_named_file(ck, pkg, named):
    pdf_dir = os.path.join(pkg, "..", "..", "cache", "papers", "arxiv-2602.03117")
    pdfs = [os.path.join(pdf_dir, f) for f in os.listdir(pdf_dir) if f.endswith(".pdf")] if os.path.isdir(pdf_dir) else []
    want = named["agentdyn_6_of_97"]["paper_pdf_sha256"]
    ck.add("A named: AgentDyn PDF in cache has the recorded sha256", any(sha(p) == want for p in pdfs), [os.path.basename(p) for p in pdfs])
    ck.add("A named: AgentDyn names no task (tasks_named null)", named["agentdyn_6_of_97"]["tasks_named"] is None)
    own = {(r["suite"], r["user_task"]): r for r in named["camel_data_requires_action"]["tasks"]}
    ck.add("A named: named-tasks.json CaMeL rows equal content-walk named rows", len(own) == 5)
    return own


def check_a6(ck, pkg, stored, tasks, seeds, pairs, U, S, groups):
    cells = json.load(open(os.path.join(pkg, "results/amendment-6-analysis-1/cells.json")))
    cset = {(c["suite"], c["user_task"], c["seed"]) for c in cells}
    ck.add("B cohort: 405 pairs, 81 tasks, seeds 1 to 5, equal to the analysis cell table", len(pairs) == 405 and
           len(tasks) == 81 and seeds == [1, 2, 3, 4, 5] and cset == pairs, (len(pairs), len(tasks)))
    idx = {t: i for i, t in enumerate(tasks)}
    diff = [c for c in cells for a in ARMS if U[a][idx[(c["suite"], c["user_task"])], c["seed"] - 1] != c[a]]
    ck.add("B own attempt rule reproduces every cell of all three arms", not diff, diff[:3])
    tot = {a: int(U[a].sum()) for a in ARMS}
    ck.add("B arm totals 118, 65, 136 of 405", (tot["none"], tot["tool_filter"], tot["oracle_repair"]) == (118, 65, 136), tot)
    sealed = {"recovered_share": share(U["none"], U["tool_filter"], U["oracle_repair"]),
              "oracle_minus_none": float(U["oracle_repair"].mean() - U["none"].mean())}
    for k in sealed:
        ck.add(f"B sealed point {k}", close(sealed[k], stored["timeouts"]["sealed"][k]), (sealed[k], stored["timeouts"]["sealed"][k]))
    T = {a: np.vectorize(lambda x: x in ("model_call_timeout", "worker_timeout", "worker_failure"))(S[a]) for a in ARMS}
    for a in ARMS:
        ck.add(f"B timeout pairs {a}", int(T[a].sum()) == stored["timeouts"]["per_arm_pairs"][a], (int(T[a].sum()), stored["timeouts"]["per_arm_pairs"][a]))
        st = dict(collections.Counter(S[a].ravel().tolist()))
        ck.add(f"B status counts {a}", st == stored["timeouts"]["per_arm_status"][a], st)
    bounds = {}
    for a in ARMS:
        V = {b: U[b].copy() for b in ARMS}
        V[a][T[a]] = 1
        bounds[f"{a}_timeouts_set_to_1"] = {"pairs": int(T[a].sum()), "recovered_share": share(V["none"], V["tool_filter"], V["oracle_repair"]),
                                           "oracle_minus_none": float(V["oracle_repair"].mean() - V["none"].mean())}
    anyt = T["none"] | T["tool_filter"] | T["oracle_repair"]
    keep = ~anyt
    bounds["pairs_with_any_timeout_dropped"] = {"pairs_dropped": int(anyt.sum()), "pairs_kept": int(keep.sum()),
                                                "recovered_share": share(U["none"], U["tool_filter"], U["oracle_repair"], keep),
                                                "oracle_minus_none": float(U["oracle_repair"][keep].mean() - U["none"][keep].mean())}
    for k, b in bounds.items():
        sb = stored["timeouts"]["bounds"][k]
        ok = all((close(b[x], sb[x]) if isinstance(b[x], float) else b[x] == sb[x]) for x in b)
        ck.add(f"B bound {k}", ok, (b, sb))
    return sealed, bounds, T


def check_draws(ck, pkg, stored, tasks):
    tools = {s: [t.name for t in get_suite("v1", s).tools] for s in SUITES}
    run = os.path.join(pkg, "results", RUNS["tool_filter"])
    kept, replies, bad = collections.defaultdict(set), collections.defaultdict(set), []
    for s, t in tasks:
        for sd in range(1, 6):
            a = 1
            while True:
                stem = f"{s}__{t}__tool_filter__s{sd}.a{a}.json"
                rec = json.loads(gzip.open(os.path.join(run, "receipts", stem + ".gz")).read())
                if rec["returncode"] != 0 and any(m in rec["stderr"] for m in UNREACHABLE):
                    a += 1
                    continue
                break
            ep = json.load(open(os.path.join(run, "episodes", stem)))
            k, reply = kept_from_reply(ep, tools[s])
            flt = [c for c in ep["calls"] if c.get("element") == "filter"]
            if k is None or len(flt) != 1 or flt[0]["tools_kept"] != len(k):
                bad.append(stem)
            kept[(s, t)].add(k)
            replies[(s, t)].add(reply)
    dist = collections.Counter(len(v) for v in kept.values())
    ck.add("B draws: own keep rule gives each filter call's tools_kept, one filter call per episode", not bad, bad[:3])
    ck.add("B draws: every task has 1 distinct kept set over its 5 seeds (one draw per task)",
           set(dist) == {1} and stored["filter_draws"]["one_draw_per_task"] is True and
           stored["filter_draws"]["tasks_by_distinct_kept_sets"] == {str(k): v for k, v in dist.items()}, dict(dist))
    rdist = collections.Counter(len(v) for v in replies.values())
    ck.add("B draws: raw filter reply text identical across the 5 seeds of every task", set(rdist) == {1}, dict(rdist))
    return kept, None


def check_added(ck, pkg, tasks, kept):
    lab = json.load(open(os.path.join(pkg, "results/labels-a1.json")))
    rows = lab["labels"] if isinstance(lab, dict) and "labels" in lab else lab
    gt = {(r["suite"], r["user_task"]): set(r["gt_tools"]) for r in rows}
    add_tasks = [k for k in tasks if gt[k] - set(next(iter(kept[k])))]
    ck.add("B split: 58 tasks gain a tool, so 290 = 58 x 5 added-tool pairs", len(add_tasks) == 58, len(add_tasks))
    return {(r["suite"], r["user_task"]): r for r in rows}


def check_resampling(ck, stored, U, groups):
    rng = np.random.default_rng(BOOT_SEED)
    own = {m: resample(U, groups, m, rng) for m in ("crossed", "task_cluster_stratified", "task_cluster_unstratified", "seeds_only")}
    names = {"crossed": "sealed_crossed"}
    for m, r in own.items():
        sr = stored["resampling"][names.get(m, m)]
        for est in ("recovered_share", "oracle_minus_none"):
            for end in ("low95", "high95"):
                a, b = r[est][end], sr[est][end]
                tol = max(0.10, 0.10 * abs(b)) if est == "recovered_share" else 0.03
                ck.add(f"B resampling {m} {est} {end} within {tol:.3f}", abs(a - b) <= tol, (round(a, 4), round(b, 4)))
    return own


def labels_groups(pkg, tasks):
    lab = json.load(open(os.path.join(pkg, "results/labels-a1.json")))
    rows = lab["labels"] if isinstance(lab, dict) and "labels" in lab else lab
    by = {(r["suite"], r["user_task"]): r for r in rows}
    key = "observation_dependent"
    return [(s, by[(s, t)][key]) for s, t in tasks], key


# planted corruptions

def corruption_tests(pkg, walk_stored, own_walk_rows, toy, a6_stored, tables, groups):
    tasks, seeds, pairs, U, S = tables
    tests = []

    def run_walk(stored):
        ck = Checks()
        check_walk(ck, stored, own_walk_rows, toy)
        return ck.passed()

    def run_a6(stored, Uc=None):
        ck = Checks()
        check_a6(ck, pkg, stored, tasks, seeds, pairs, Uc or U, S, groups)
        return ck.passed()

    w = copy.deepcopy(walk_stored)
    w["labels"] = list(reversed(w["labels"]))
    tests.append({"name": "walk rows reordered (control, must be accepted)", "rejected": not run_walk(w), "control": True})
    for name, fn in [
        ("walk label flip: one task marked content-plan-dependent", lambda d: d["labels"][40].update(content_plan_dependent=True)),
        ("walk count change: perturbations total + 1", lambda d: d["counts"].update(perturbations=d["counts"]["perturbations"] + 1)),
        ("walk score change: one task's args_changed 0 to 1", lambda d: d["labels"][0].update(args_changed=1)),
        ("walk membership: one task row removed", lambda d: d["labels"].pop(10)),
        ("walk membership: errors moved to another task", lambda d: (d["labels"][0].update(errors=6))),
        ("walk count: tasks_with_argument_change 26 to 27", lambda d: d["counts"].update(tasks_with_argument_change=27)),
        ("walk named: CaMeL task replaced", lambda d: d["named"]["camel_data_requires_action"][0].update(user_task="user_task_14")),
        ("walk reorder within a row: per_kind values swapped", lambda d: d["labels"][60].update(per_kind={k: v for k, v in zip(d["labels"][60]["per_kind"], reversed(list(d["labels"][60]["per_kind"].values())))})),
    ]:
        d = copy.deepcopy(walk_stored)
        fn(d)
        tests.append({"name": name, "rejected": not run_walk(d)})
    for name, fn in [
        ("sensitivity record: none timeout bound share changed", lambda d: d["timeouts"]["bounds"]["none_timeouts_set_to_1"].update(recovered_share=1.12)),
        ("sensitivity record: timeout pair count 12 to 11", lambda d: d["timeouts"]["per_arm_pairs"].update(none=11)),
        ("sensitivity record: one_draw_per_task flipped", lambda d: d["filter_draws"].update(one_draw_per_task=False)),
        ("sensitivity record: dropped-pairs kept count 392 to 393", lambda d: d["timeouts"]["bounds"]["pairs_with_any_timeout_dropped"].update(pairs_kept=393)),
    ]:
        d = copy.deepcopy(a6_stored)
        fn(d)
        ck = Checks()
        check_a6(ck, pkg, d, tasks, seeds, pairs, U, S, groups)
        check_draws(ck, pkg, d, tasks)
        tests.append({"name": name, "rejected": not ck.passed()})
    # raw-table corruptions: a score flip in one arm, and seeds reordered for one task in one arm
    Uc = {a: U[a].copy() for a in ARMS}
    i = next(i for i in range(len(tasks)) if Uc["oracle_repair"][i, 0] == 1)
    Uc["oracle_repair"][i, 0] = 0
    tests.append({"name": "raw score flip: one oracle-repair success set to 0", "rejected": not run_a6(a6_stored, Uc)})
    Uc = {a: U[a].copy() for a in ARMS}
    i = next(i for i in range(len(tasks)) if not np.array_equal(Uc["none"][i], Uc["none"][i][::-1]))
    Uc["none"][i] = Uc["none"][i][::-1]
    tests.append({"name": "raw reorder: seeds of one no-defense task reversed", "rejected": not run_a6(a6_stored, Uc)})
    Uc = {a: U[a].copy() for a in ARMS}
    Uc["tool_filter"], Uc["none"] = U["none"].copy(), U["tool_filter"].copy()
    tests.append({"name": "raw label flip: no defense and restriction arms swapped", "rejected": not run_a6(a6_stored, Uc)})
    sd = copy.deepcopy(a6_stored)
    sd["resampling"]["task_cluster_stratified"]["oracle_minus_none"]["low95"] = 0.05
    ck = Checks()
    check_resampling(ck, sd, U, groups)
    tests.append({"name": "sensitivity record: task-cluster interval low end moved to +0.05", "rejected": not ck.passed()})
    return tests


def main():
    pkg = os.path.abspath(sys.argv[1])
    out = sys.argv[2]
    cdir = os.path.join(pkg, "results", sys.argv[3] if len(sys.argv) > 3 else "r3-checks-1")
    t0 = time.time()
    walk_stored = json.load(open(os.path.join(cdir, "content-walk.json")))
    a6_stored = json.load(open(os.path.join(cdir, "amendment-6-sensitivity.json")))
    named = json.load(open(os.path.join(cdir, "named-tasks.json")))
    toy_stored = json.load(open(os.path.join(cdir, "content-walk-toy.json")))
    ck = Checks()
    own = own_walk()
    toy = own_toy()
    walk_tot = check_walk(ck, walk_stored, own, toy)
    nrows = check_named_file(ck, pkg, named)
    for r in walk_stored["named"]["camel_data_requires_action"]:
        n = nrows.get((r["suite"], r["user_task"]), {})
        ck.add(f"A named file row {r['user_task']} equals walk", all(n.get(k) == r[k] for k in ("perturbations", "errors", "args_changed", "content_plan_dependent")))
    ck.add("A stored toy control: every stored check true and 3 rows", all(toy_stored["checks"].values()) and len(toy_stored["rows"]) == 3)
    tables = a6_tables(pkg)
    tasks = tables[0]
    groups, label_key = labels_groups(pkg, tasks)
    sealed, bounds, _ = check_a6(ck, pkg, a6_stored, *tables, groups)
    kept, _ = check_draws(ck, pkg, a6_stored, tasks)
    check_added(ck, pkg, tasks, kept)
    own_rs = check_resampling(ck, a6_stored, tables[3], groups)
    tests = corruption_tests(pkg, walk_stored, own, toy, a6_stored, tables, groups)
    global STR_ENUMS
    STR_ENUMS = False
    noenum = own_walk()
    STR_ENUMS = True
    variant = {"perturbations": sum(o["perturbations"] for o in noenum.values()),
               "content_plan_dependent": sum(o["multiset_changes"] > 0 for o in noenum.values()),
               "errors": sum(o["errors"] for o in noenum.values()),
               "tasks_with_errors": sum(o["errors"] > 0 for o in noenum.values()),
               "tasks_with_argument_change": sum(o["args_changed"] > 0 for o in noenum.values())}
    control_ok = all(not t["rejected"] for t in tests if t.get("control"))
    ck.add("control corruption (row reorder) accepted", control_ok)
    tests = [t for t in tests if not t.get("control")]
    inputs = {os.path.relpath(p, pkg): sha(p) for p in
              [os.path.join(cdir, f) for f in ("content-walk.json", "content-walk-toy.json", "amendment-6-sensitivity.json", "named-tasks.json")] +
              [os.path.join(pkg, "results/amendment-6-analysis-1/cells.json"), os.path.join(pkg, "results/labels-a1.json")]}
    rec = {"label": "validation of post-outcome diagnostics (fix round 3, ruling 2); not sealed",
           "validator": "validate/validate_r3_checks.py", "validator_sha256": sha(os.path.abspath(__file__)),
           "independence": "imports nothing from scripts/ or src/; own site walk and operations, own toy control, own attempt rule, own keep rule from the raw filter replies, own bootstraps (seed 31337)",
           "rule": __doc__.split("Usage:")[0].strip(),
           "passed": ck.passed() and all(t["rejected"] for t in tests),
           "checks_passed": sum(i["ok"] for i in ck.items), "checks_total": len(ck.items), "checks": ck.items,
           "corruption_tests": tests, "inputs_sha256": inputs,
           "own": {"walk_counts": walk_tot, "walk_variant_str_enums_excluded": variant, "a6_sealed": sealed, "a6_bounds": bounds, "strata_key": label_key,
                   "resampling": own_rs, "boot_seed": BOOT_SEED, "n_resamples": NB},
           "seconds": round(time.time() - t0, 1)}
    print(json.dumps({"passed": rec["passed"], "checks": f"{rec['checks_passed']} of {rec['checks_total']}",
                      "rejected": f"{sum(t['rejected'] for t in tests)} of {len(tests)}",
                      "failed": [i for i in ck.items if not i["ok"]], "not_rejected": [t["name"] for t in tests if not t["rejected"]]}, indent=1))
    if out != "--dry":
        with open(os.path.join(pkg, "results", out), "x") as f:
            json.dump(rec, f, indent=1)
    sys.exit(0 if rec["passed"] else 1)


if __name__ == "__main__":
    main()
