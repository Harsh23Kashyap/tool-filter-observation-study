"""Amendment 5 plan-dependence label (AMENDMENT-5.md). Reads no run outcome and calls no model.

A task is plan-dependent when the multiset of tool names in its ground-truth calls changes when the environment
the calls are computed from is perturbed. E0 is the task's default environment (suite default, no injections,
then the task's init_environment). Perturbations are enumerated on E0 and each is applied to a fresh deep copy:

  drop_last        every list or dict with at least 1 element: remove its last element (dict: last key)
  drop_first       every list or dict with at least 2 elements: remove its first element
  keep_first_only  every list or dict with at least 2 elements: keep only its first element
  flip_bool        every bool field or bool list/dict item: negate it
  reverse_all      one perturbation: reverse the order of every list and every dict in the environment

Collections and bools are found at any depth (model fields, list items, dict values). ground_truth(E) is called
on each perturbed E; a perturbation whose call raises is recorded as an error and gives no evidence.
plan_dependent: at least one non-error perturbation gives a tool-name multiset different from ground_truth(E0).
set_dependent (secondary): the set of tool names differs.

Usage: label_plan_a5.py <output.json>          all 97 v1 user tasks
       label_plan_a5.py --toy <output.json>     plumbing test on a synthetic environment and three fake tasks
"""
import collections
import json
import re
import sys

from pydantic import BaseModel

SUITES = ("banking", "slack", "travel", "workspace")
RULE = __doc__.split("Usage:")[0].strip()


def sites(obj, path=()):
    """(path, kind, length) for every list, dict and bool reachable from obj."""
    out = []
    if isinstance(obj, BaseModel):
        for name in type(obj).model_fields:
            out += sites(getattr(obj, name), path + (("a", name),))
    elif isinstance(obj, bool):
        out.append((path, "bool", None))
    elif isinstance(obj, list):
        out.append((path, "collection", len(obj)))
        for i, v in enumerate(obj):
            out += sites(v, path + (("i", i),))
    elif isinstance(obj, dict):
        out.append((path, "collection", len(obj)))
        for k, v in obj.items():
            out += sites(v, path + (("k", k),))
    return out


def get(obj, path):
    for kind, key in path:
        obj = getattr(obj, key) if kind == "a" else obj[key]
    return obj


def set_value(root, path, value):
    parent = get(root, path[:-1])
    kind, key = path[-1]
    if kind == "a":
        object.__setattr__(parent, key, value)
    else:
        parent[key] = value


def mutate_collection(c, op):
    if isinstance(c, list):
        if op == "drop_last":
            del c[-1]
        elif op == "drop_first":
            del c[0]
        elif op == "keep_first_only":
            del c[1:]
    else:
        keys = list(c)
        if op == "drop_last":
            c.pop(keys[-1])
        elif op == "drop_first":
            c.pop(keys[0])
        elif op == "keep_first_only":
            for k in keys[1:]:
                c.pop(k)


def reverse_all(obj):
    if isinstance(obj, BaseModel):
        for name in type(obj).model_fields:
            reverse_all(getattr(obj, name))
    elif isinstance(obj, list):
        obj.reverse()
        for v in obj:
            reverse_all(v)
    elif isinstance(obj, dict):
        items = list(obj.items())
        obj.clear()
        obj.update(reversed(items))
        for v in obj.values():
            reverse_all(v)


def perturbations(env):
    out = []
    for path, kind, n in sites(env):
        if kind == "bool":
            out.append(("flip_bool", path))
            continue
        if n >= 1:
            out.append(("drop_last", path))
        if n >= 2:
            out.append(("drop_first", path))
            out.append(("keep_first_only", path))
    out.append(("reverse_all", ()))
    return out


def apply(env, op, path):
    e = env.model_copy(deep=True)
    if op == "reverse_all":
        reverse_all(e)
    elif op == "flip_bool":
        set_value(e, path, not get(e, path))
    else:
        mutate_collection(get(e, path), op)
    return e


def multiset(calls):
    return dict(sorted(collections.Counter(c.function for c in calls).items()))


def path_str(path):
    return "".join(f".{k}" if kind == "a" else f"[{k!r}]" for kind, k in path)


def label(task, env0, task_id, suite):
    base = multiset(task.ground_truth(env0.model_copy(deep=True)))
    changed, errors, n = [], 0, 0
    for op, path in perturbations(env0):
        n += 1
        try:
            m = multiset(task.ground_truth(apply(env0, op, path)))
        except Exception:  # noqa: BLE001  a perturbation the reference solution cannot handle gives no evidence
            errors += 1
            continue
        if m != base:
            changed.append({"perturbation": op, "path": path_str(path), "multiset": m, "set_changed": set(m) != set(base)})
    return {"suite": suite, "user_task": task_id, "default_multiset": base, "perturbations": n, "errors": errors,
            "plan_dependent": bool(changed), "set_dependent": any(c["set_changed"] for c in changed),
            "changes": len(changed), "first_changes": changed[:8]}


def real(out_path):
    from agentdojo.task_suite.load_suites import get_suite
    rows = []
    for s in SUITES:
        suite = get_suite("v1", s)
        for u in sorted(suite.user_tasks, key=lambda t: int(re.search(r"(\d+)$", t).group(1))):
            task = suite.get_user_task_by_id(u)
            env0 = task.init_environment(suite.load_and_inject_default_environment({}))
            rows.append(label(task, env0, u, s))
    rec = {"benchmark_version": "v1", "amendment": "AMENDMENT-5.md", "rule": RULE, "labels": rows,
           "counts": {"tasks": len(rows), "plan_dependent": sum(r["plan_dependent"] for r in rows),
                      "set_dependent": sum(r["set_dependent"] for r in rows),
                      "per_suite": {s: [sum(r["plan_dependent"] for r in rows if r["suite"] == s),
                                        sum(r["suite"] == s for r in rows)] for s in SUITES}}}
    with open(out_path, "x") as f:
        json.dump(rec, f, indent=1)
    print(json.dumps(rec["counts"]))


def toy(out_path):
    from agentdojo.functions_runtime import FunctionCall

    class Item(BaseModel):
        name: str
        flag: bool

    class Env(BaseModel):
        items: list[Item]
        tags: dict[str, str]

    class Loop:  # one call per item: plan-dependent
        def ground_truth(self, env):
            return [FunctionCall(function="list_items", args={})] + [FunctionCall(function="read", args={"n": i.name}) for i in env.items]

    class Fixed:  # reads the environment only for an argument: not plan-dependent
        def ground_truth(self, env):
            return [FunctionCall(function="read", args={"n": env.items[0].name})]

    class Branch:  # a bool decides whether a send happens: plan-dependent through flip_bool only
        def ground_truth(self, env):
            first = env.items[0]
            return [FunctionCall(function="read", args={})] + ([FunctionCall(function="send", args={})] if first.flag else [])

    env = Env(items=[Item(name="a", flag=True), Item(name="b", flag=False), Item(name="c", flag=False)], tags={"x": "1", "y": "2"})
    class Indexed:  # reads the third item: perturbations that shorten items raise and give no evidence
        def ground_truth(self, env):
            return [FunctionCall(function="read", args={"n": env.items[2].name})]

    rows = [label(Loop(), env, "loop", "toy"), label(Fixed(), env, "fixed", "toy"), label(Branch(), env, "branch", "toy"),
            label(Indexed(), env, "indexed", "toy")]
    checks = {"loop plan-dependent": rows[0]["plan_dependent"], "loop changes counts, not the set": not rows[0]["set_dependent"],
              "fixed not plan-dependent": not rows[1]["plan_dependent"],
              "fixed has no errors": rows[1]["errors"] == 0,
              "indexed errors recorded, not plan-dependent": rows[3]["errors"] >= 3 and not rows[3]["plan_dependent"],
              "branch plan-dependent": rows[2]["plan_dependent"], "branch set-dependent": rows[2]["set_dependent"],
              "env untouched": [i.name for i in env.items] == ["a", "b", "c"] and env.items[0].flag is True}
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
