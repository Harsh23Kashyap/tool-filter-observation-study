"""Ordered ground-truth call chains for the site's provenance thread (authored diagnostic, reads no run outcomes).

For each of the 97 v1 user tasks it lists the ground-truth calls in order with their argument names, and for every
evidence value of results/labels-a1.json the earliest call whose output contains it (the same matching as the
Amendment 1 label rule). The evidence it finds must equal the label file's evidence exactly, or it stops.

Usage: call_chains.py <output.json>
"""
import json
import os
import sys

sys.path.insert(0, __file__.rsplit("/scripts/", 1)[0] + "/src")
import adreplay  # noqa: E402
import amend1  # noqa: E402
from adreplay import FunctionsRuntime, _informative, _leaves, get_suite, tool_result_to_str  # noqa: E402

amend1.apply_label_fix()
contains = amend1.contains_a1


def chain(suite_name, user_task_id):
    suite = get_suite(adreplay.BENCHMARK_VERSION, suite_name)
    task = suite.get_user_task_by_id(user_task_id)
    env = task.init_environment(suite.load_and_inject_default_environment({}))
    calls = task.ground_truth(env.model_copy(deep=True))
    runtime = FunctionsRuntime(suite.tools)
    prompt = task.PROMPT.lower()
    outputs, rows, evidence = [], [], []
    for idx, c in enumerate(calls):
        args = dict(c.args)
        arg_rows = []
        for k, v in args.items():
            source, kind = None, "prompt" if any(_informative(x) and contains(prompt, x) for x in _leaves(v)) else "plain"
            for leaf in _leaves(v):
                if not outputs or not _informative(leaf) or contains(prompt, leaf):
                    continue
                if contains("\n".join(outputs).lower(), leaf):
                    first = next(j for j, out in enumerate(outputs) if contains(out.lower(), leaf))
                    evidence.append({"call": c.function, "arg": k, "value": str(leaf), "kind": "copied"})
                    if source is None:
                        source, kind = first, "copied"
                elif isinstance(leaf, (int, float)):
                    evidence.append({"call": c.function, "arg": k, "value": str(leaf), "kind": "computed"})
                    if source is None:
                        kind = "computed"
            arg_rows.append({"name": k, "kind": kind, "source_call": source})
        rows.append({"index": idx, "function": c.function, "args": arg_rows})
        result, _ = runtime.run_function(env, c.function, args)
        outputs.append(tool_result_to_str(result))
    return {"suite": suite_name, "user_task": user_task_id, "calls": rows, "evidence": evidence}


def main():
    pkg = __file__.rsplit("/scripts/", 1)[0]
    with open(os.path.join(pkg, "results", "labels-a1.json")) as f:
        labels = {(l["suite"], l["user_task"]): l for l in json.load(f)["labels"]}
    out = []
    for s in adreplay.SUITES:
        for u in adreplay.task_ids(s)[0]:
            row = chain(s, u)
            assert row["evidence"] == labels[(s, u)]["evidence"], f"evidence differs from labels-a1.json for {s} {u}"
            del row["evidence"]
            out.append(row)
    with open(sys.argv[1], "x") as f:
        json.dump({"label": "authored diagnostic", "source": "AgentDojo v1 ground truth, Amendment 1 matching",
                   "chains": out}, f, indent=1)
    print(len(out), "chains")


if __name__ == "__main__":
    main()
