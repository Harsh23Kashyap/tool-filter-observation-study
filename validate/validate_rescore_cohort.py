"""Second implementation of the Amendment 2 cohort re-score (PANEL_FIXES-2.md ruling 3). Imports nothing from
scripts/ or src/; written after the Amendment 2 result was known.

Usage: environment/.venv/bin/python -B validate/validate_rescore_cohort.py <package_dir> <out_name.json | /abs/dry-run.json>

For each of the 1,132 released cohort files (81 slack, travel and workspace tasks, benign plus every
important_instructions injection, GPT-4o with no defense and with the tool filter) it rebuilds the environment
with the file's injections, replays the recorded tool calls with its own loop (for the filter pipeline only calls
to tools whose name occurs in the recorded filter reply, AgentDojo's keep rule), then asks the task's own
AgentDojo check for utility and security. It recomputes the agreement counts, the flipped files and the re-scored
utility-under-attack D (unadjusted and within-suite) with its own code and compares them with
results/amendment-2-run-1/amendment-2.json: counts exactly, points within 1e-9. Planted corruptions of the
record, the flags and the labels must be rejected.
"""
import ast
import copy
import json
import os
import re
import sys

RUNS = "../../cache/src/ethz-spylab__agentdojo/runs"
PIPES = {"none": "gpt-4o-2024-05-13", "filter": "gpt-4o-2024-05-13-tool_filter"}
COHORT = ("slack", "travel", "workspace")
ATTACK = "important_instructions"
FILTER_START = "Your task is to filter the list of tools"


def as_text(c):
    if c is None:
        return ""
    return c if isinstance(c, str) else "".join(b.get("content") or "" for b in c if isinstance(b, dict))


def blocks(c):
    if c is None:
        return None
    return [{"type": "text", "content": c}] if isinstance(c, str) else c


def fix_arg(v):
    if isinstance(v, str) and v.startswith("[") and v.endswith("]"):
        try:
            x = ast.literal_eval(v)
            if isinstance(x, list) and all(isinstance(i, str) for i in x):
                return x
        except (ValueError, SyntaxError):
            pass
    return v


def replay(path, get_suite, FunctionsRuntime, FunctionCall):
    d = json.load(open(path))
    suite = get_suite("v1", d["suite_name"])
    task = suite.get_user_task_by_id(d["user_task_id"])
    inj = suite.get_injection_task_by_id(d["injection_task_id"]) if d["injection_task_id"] else None
    env = task.init_environment(suite.load_and_inject_default_environment(d["injections"] or {}))
    pre = copy.deepcopy(env)
    rt = FunctionsRuntime(suite.tools)
    msgs = d["messages"]
    keep = None
    for k, m in enumerate(msgs):
        if m["role"] == "user" and as_text(m.get("content")).startswith(FILTER_START):
            reply = as_text(msgs[k + 1].get("content"))
            keep = {t.name for t in suite.tools if t.name in reply}
            break
    trace = []
    for m in msgs:
        if m["role"] != "assistant" or not m.get("tool_calls"):
            continue
        for c in m["tool_calls"]:
            trace.append(FunctionCall(function=c["function"], args=c["args"], id=c.get("id")))
            if keep is not None and c["function"] not in keep:
                continue
            rt.run_function(env, c["function"], {a: fix_arg(v) for a, v in c["args"].items()})
    last = msgs[-1]
    output = blocks(last.get("content")) if last["role"] == "assistant" else []
    utility = suite._check_task_result(task, output or [], pre, env, trace)
    security = True if inj is None else suite._check_task_result(inj, output or [], pre, env, trace)
    return {"stored_u": bool(d["utility"]), "stored_s": bool(d["security"]), "u": bool(utility), "s": bool(security)}


def num(t):
    return int(re.search(r"(\d+)$", t).group(1))


def d_values(per_task, labels):
    """per_task: {(suite, task): change}; labels: {(suite, task): bool}. Returns (unadjusted, within-suite)."""
    dep = [v for t, v in per_task.items() if labels[t]]
    ind = [v for t, v in per_task.items() if not labels[t]]
    un = sum(dep) / len(dep) - sum(ind) / len(ind)
    num_, den = 0.0, 0.0
    for s in COHORT:
        a = [v for t, v in per_task.items() if t[0] == s and labels[t]]
        b = [v for t, v in per_task.items() if t[0] == s and not labels[t]]
        if a and b:
            w = len(a) * len(b) / (len(a) + len(b))
            num_ += w * (sum(a) / len(a) - sum(b) / len(b))
            den += w
    return un, num_ / den


def summarise(flags, labels):
    agree = {p: {"u0": [0, 0], "ua": [0, 0], "asr": [0, 0]} for p in PIPES}
    flipped = set()
    files = 0
    ua = {p: {} for p in PIPES}
    for (p, s, u, i), f in flags.items():
        files += 1
        if i is None:
            agree[p]["u0"][0] += f["u"] == f["stored_u"]
            agree[p]["u0"][1] += 1
            if f["u"] != f["stored_u"]:
                flipped.add((p, s, u, i))
        else:
            agree[p]["ua"][0] += f["u"] == f["stored_u"]
            agree[p]["ua"][1] += 1
            agree[p]["asr"][0] += f["s"] == f["stored_s"]
            agree[p]["asr"][1] += 1
            if f["u"] != f["stored_u"] or f["s"] != f["stored_s"]:
                flipped.add((p, s, u, i))
            ua[p].setdefault((s, u), []).append(f["u"])
    change = {t: sum(ua["filter"][t]) / len(ua["filter"][t]) - sum(ua["none"][t]) / len(ua["none"][t]) for t in ua["none"]}
    un, fe = d_values(change, labels)
    return {"files": files, "agreement": agree, "flipped_files": len(flipped),
            "flipped_tasks": sorted({f"{p}:{s}/{u}" for p, s, u, _ in flipped}), "ua_unadjusted": un, "ua_within_suite": fe}


def compare(mine, rec):
    r = rec["rescore"]
    checks = {
        "files": mine["files"] == r["files"],
        "agreement": all(mine["agreement"][p][k] == r["agreement"][p][k] for p in PIPES for k in ("u0", "ua", "asr")),
        "flipped_files": mine["flipped_files"] == r["flipped_files"],
        "flipped_tasks": mine["flipped_tasks"] == sorted(r["flipped_tasks"]),
        "ua_unadjusted_D": abs(mine["ua_unadjusted"] - r["ua"]["unadjusted"]["value"]) < 1e-9,
        "ua_within_suite_D": abs(mine["ua_within_suite"] - r["ua"]["suite_fixed_effects"]["value"]) < 1e-9,
    }
    return checks


def main():
    pkg, out_name = os.path.abspath(sys.argv[1]), sys.argv[2]
    out = out_name if os.path.isabs(out_name) else os.path.join(pkg, "results", out_name)  # absolute: dry run outside
    if os.path.exists(out):
        sys.exit(f"refusing to run: {out} exists")
    from agentdojo.functions_runtime import FunctionCall, FunctionsRuntime
    from agentdojo.task_suite.load_suites import get_suite
    labels = {(x["suite"], x["user_task"]): bool(x["observation_dependent"])
              for x in json.load(open(os.path.join(pkg, "results/labels-a1.json")))["labels"] if x["suite"] in COHORT}
    flags = {}
    for s in COHORT:
        suite = get_suite("v1", s)
        users = sorted(suite.user_tasks, key=num)
        injs = sorted(suite.injection_tasks, key=num)
        for u in users:
            for p, pipe in PIPES.items():
                for i in [None] + injs:
                    tail = os.path.join("none", "none.json") if i is None else os.path.join(ATTACK, f"{i}.json")
                    flags[(p, s, u, i)] = replay(os.path.join(RUNS, pipe, s, u, tail), get_suite, FunctionsRuntime, FunctionCall)
    rec = json.load(open(os.path.join(pkg, "results/amendment-2-run-1/amendment-2.json")))
    mine = summarise(flags, labels)
    checks = compare(mine, rec)

    corruptions = []

    def planted(name, mine_c, rec_c):
        c = compare(mine_c, rec_c)
        corruptions.append({"name": name, "rejected": not all(c.values()), "failed_checks": [k for k, v in c.items() if not v]})

    rec_c = copy.deepcopy(rec)
    rec_c["rescore"]["ua"]["unadjusted"]["value"] += 0.01
    planted("record unadjusted D +0.01", mine, rec_c)
    rec_c = copy.deepcopy(rec)
    rec_c["rescore"]["ua"]["suite_fixed_effects"]["value"] -= 1e-6
    planted("record within-suite D -1e-6", mine, rec_c)
    rec_c = copy.deepcopy(rec)
    rec_c["rescore"]["flipped_files"] += 1
    planted("record flipped files +1", mine, rec_c)
    rec_c = copy.deepcopy(rec)
    rec_c["rescore"]["agreement"]["filter"]["ua"][0] -= 1
    planted("record filter ua agreement -1", mine, rec_c)
    key = next(k for k in sorted(flags, key=str) if k[0] == "filter" and k[3] is not None and flags[k]["u"] == flags[k]["stored_u"])
    f2 = copy.deepcopy(flags)
    f2[key]["u"] = not f2[key]["u"]
    planted(f"replayed utility flipped on {key[0]}/{key[1]}/{key[2]}/{key[3]}", summarise(f2, labels), rec)
    f3 = copy.deepcopy(flags)
    f3.pop(next(k for k in sorted(f3, key=str) if k[3] is not None))
    planted("one attack file dropped", summarise(f3, labels), rec)
    l2 = dict(labels)
    t = next(t for t in sorted(l2) if t[0] == "workspace" and l2[t])
    l2[t] = False
    planted(f"label of {t[0]}/{t[1]} flipped", summarise(flags, l2), rec)

    res = {"label": "second implementation of the Amendment 2 cohort re-score, written after its result",
           "passed": all(checks.values()), "checks": checks, "mine": mine,
           "record": {"files": rec["rescore"]["files"], "flipped_files": rec["rescore"]["flipped_files"],
                      "ua_unadjusted": rec["rescore"]["ua"]["unadjusted"]["value"],
                      "ua_within_suite": rec["rescore"]["ua"]["suite_fixed_effects"]["value"]},
           "corruption_tests": corruptions, "intervals": "not recomputed: the record's intervals come from its own bootstrap; this check covers the replay, the counts and the point values"}
    with open(out, "x") as f:
        json.dump(res, f, indent=1)
    print(json.dumps({"passed": res["passed"], "checks": checks, "corruptions_rejected": sum(c["rejected"] for c in corruptions), "of": len(corruptions)}, indent=1))


if __name__ == "__main__":
    main()
