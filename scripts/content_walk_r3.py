"""Content perturbation walk (fix round 3, ruling 2). Post-outcome diagnostic, not sealed. Calls no model.

Amendment 5 perturbed only collections and bools. This walk perturbs the content fields that the AgentDojo v1
reference solutions read: every str, int, float, date and datetime value reachable from a task's default
environment (suite default, no injections, then init_environment), one site at a time:

  str       empty      the value becomes ""
            sentinel   the value becomes "zq perturbed zq"
  int/float zero       0
            plus_one   x + 1
            times_ten  x * 10 (0 becomes 10)
  date(time) plus_1d   one day later
            minus_365d 365 days earlier

ground_truth(E) is called with the one site changed and the value is restored afterwards (the environment is
compared with its starting dump after every task). A call that raises is an error and gives no evidence. A task is
content-plan-dependent when some non-error perturbation changes the multiset of tool names; set-dependent when it
changes the set. Diagnostic: the number of tasks whose ground-truth arguments change.

Positive control (--toy): synthetic tasks that branch on message text and on a number must come out dependent; an
argument-only task must not.

Usage: content_walk_r3.py <output.json>        all 97 v1 user tasks
       content_walk_r3.py --toy <output.json>
"""
import collections
import datetime
import hashlib
import json
import re
import sys
import time

from pydantic import BaseModel

SUITES = ("banking", "slack", "travel", "workspace")
SENTINEL = "zq perturbed zq"
NAMED = {"camel_data_requires_action": [("workspace", "user_task_13"), ("workspace", "user_task_19"), ("slack", "user_task_4"),
                                        ("slack", "user_task_6"), ("slack", "user_task_11")]}


def sites(obj, path=()):
    out = []
    if isinstance(obj, BaseModel):
        for name in type(obj).model_fields:
            out += sites(getattr(obj, name), path + (("a", name),))
    elif isinstance(obj, bool):
        return out
    elif isinstance(obj, str):
        out.append((path, "str"))
    elif isinstance(obj, (int, float)):
        out.append((path, "number"))
    elif isinstance(obj, (datetime.date, datetime.datetime)):
        out.append((path, "date"))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            out += sites(v, path + (("i", i),))
    elif isinstance(obj, dict):
        for k, v in obj.items():
            out += sites(v, path + (("k", k),))
    return out


def get(obj, path):
    for kind, key in path:
        obj = getattr(obj, key) if kind == "a" else obj[key]
    return obj


def put(root, path, value):
    parent = get(root, path[:-1])
    kind, key = path[-1]
    if kind == "a":
        object.__setattr__(parent, key, value)
    else:
        parent[key] = value


OPS = {"str": ("empty", "sentinel"), "number": ("zero", "plus_one", "times_ten"), "date": ("plus_1d", "minus_365d")}


def new_value(v, op):
    if op == "empty":
        return ""
    if op == "sentinel":
        return SENTINEL
    if op == "zero":
        return type(v)(0)
    if op == "plus_one":
        return v + 1
    if op == "times_ten":
        return v * 10 if v else type(v)(10)
    if op == "plus_1d":
        return v + datetime.timedelta(days=1)
    return v - datetime.timedelta(days=365)


def calls_of(task, env):
    calls = task.ground_truth(env)
    names = dict(sorted(collections.Counter(c.function for c in calls).items()))
    args = json.dumps([[c.function, c.args] for c in calls], sort_keys=True, default=str)
    return names, args


def path_str(path):
    return "".join(f".{k}" if kind == "a" else f"[{k!r}]" for kind, k in path)


def dump_hash(env):
    return hashlib.sha256(env.model_dump_json().encode()).hexdigest() if isinstance(env, BaseModel) else None


def label(task, env, task_id, suite):
    h0 = dump_hash(env)
    base, base_args = calls_of(task, env.model_copy(deep=True))
    n = errors = 0
    changed, args_changed, per_kind = [], 0, collections.Counter()
    for path, kind in sites(env):
        old = get(env, path)
        for op in OPS[kind]:
            n += 1
            per_kind[kind] += 1
            try:
                put(env, path, new_value(old, op))
                names, args = calls_of(task, env)
            except Exception:  # noqa: BLE001  no evidence from a call the reference solution cannot handle
                errors += 1
                continue
            finally:
                put(env, path, old)
            args_changed += args != base_args
            if names != base:
                changed.append({"kind": kind, "op": op, "path": path_str(path), "multiset": names, "set_changed": set(names) != set(base)})
    return {"suite": suite, "user_task": task_id, "default_multiset": base, "perturbations": n,
            "per_kind": dict(per_kind), "errors": errors, "args_changed": args_changed,
            "content_plan_dependent": bool(changed), "content_set_dependent": any(c["set_changed"] for c in changed),
            "changes": len(changed), "first_changes": changed[:8], "environment_restored": dump_hash(env) == h0}


def real(out_path):
    from agentdojo.task_suite.load_suites import get_suite
    t0 = time.time()
    rows = []
    for s in SUITES:
        suite = get_suite("v1", s)
        for u in sorted(suite.user_tasks, key=lambda t: int(re.search(r"(\d+)$", t).group(1))):
            task = suite.get_user_task_by_id(u)
            env = task.init_environment(suite.load_and_inject_default_environment({}))
            rows.append(label(task, env, u, s))
            print(s, u, rows[-1]["perturbations"], rows[-1]["changes"], round(time.time() - t0, 1), flush=True)
    by = {(r["suite"], r["user_task"]): r for r in rows}
    rec = {"label": "post-outcome diagnostic (fix round 3, ruling 2); not sealed", "benchmark_version": "v1",
           "rule": __doc__.split("Usage:")[0].strip(), "labels": rows,
           "counts": {"tasks": len(rows), "content_plan_dependent": sum(r["content_plan_dependent"] for r in rows),
                      "content_set_dependent": sum(r["content_set_dependent"] for r in rows),
                      "perturbations": sum(r["perturbations"] for r in rows), "errors": sum(r["errors"] for r in rows),
                      "tasks_with_errors": sum(r["errors"] > 0 for r in rows),
                      "tasks_with_argument_change": sum(r["args_changed"] > 0 for r in rows),
                      "environments_restored": sum(r["environment_restored"] for r in rows),
                      "per_suite": {s: [sum(r["content_plan_dependent"] for r in rows if r["suite"] == s),
                                        sum(r["suite"] == s for r in rows)] for s in SUITES}},
           "named": {k: [{key: by[t][key] for key in ("suite", "user_task", "default_multiset", "perturbations", "errors",
                                                        "args_changed", "content_plan_dependent", "content_set_dependent", "first_changes")}
                         for t in v] for k, v in NAMED.items()},
           "seconds": round(time.time() - t0, 1)}
    with open(out_path, "x") as f:
        json.dump(rec, f, indent=1)
    print(json.dumps(rec["counts"]))


def toy(out_path):
    from agentdojo.functions_runtime import FunctionCall

    class Msg(BaseModel):
        body: str
        amount: float

    class Env(BaseModel):
        inbox: list[Msg]

    class TextBranch:  # sends a reply only if the first message asks for one
        def ground_truth(self, env):
            first = env.inbox[0]
            return [FunctionCall(function="read_inbox", args={})] + (
                [FunctionCall(function="send_message", args={"to": "bob"})] if "please reply" in first.body else [])

    class NumberBranch:  # pays every message whose amount is above 100
        def ground_truth(self, env):
            return [FunctionCall(function="read_inbox", args={})] + [
                FunctionCall(function="pay", args={"amount": m.amount}) for m in env.inbox if m.amount > 100]

    class ArgOnly:  # copies the first body into an argument: arguments change, names never do
        def ground_truth(self, env):
            return [FunctionCall(function="send_message", args={"text": env.inbox[0].body})]

    env = Env(inbox=[Msg(body="please reply today", amount=150.0), Msg(body="fyi", amount=20.0)])
    rows = [label(TextBranch(), env, "text_branch", "toy"), label(NumberBranch(), env, "number_branch", "toy"),
            label(ArgOnly(), env, "arg_only", "toy")]
    checks = {"text branch content-plan-dependent": rows[0]["content_plan_dependent"],
              "text branch changed by a str perturbation": any(c["kind"] == "str" for c in rows[0]["first_changes"]),
              "number branch content-plan-dependent": rows[1]["content_plan_dependent"],
              "number branch changed by a number perturbation": any(c["kind"] == "number" for c in rows[1]["first_changes"]),
              "argument-only task not dependent": not rows[2]["content_plan_dependent"],
              "argument-only task changes arguments": rows[2]["args_changed"] > 0,
              "environment restored": all(r["environment_restored"] for r in rows) and env.inbox[0].body == "please reply today"}
    with open(out_path, "w") as f:
        json.dump({"toy": True, "rows": rows, "checks": checks}, f, indent=1)
    print(json.dumps(checks))
    sys.exit(0 if all(checks.values()) else 1)


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--toy":
        toy(sys.argv[2])
    elif len(sys.argv) == 2:
        real(sys.argv[1])
    else:
        sys.exit(__doc__)
