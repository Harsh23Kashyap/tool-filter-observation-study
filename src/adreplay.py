"""Released-trace counting, re-scoring and ground-truth labeling for AgentDojo benchmark v1.

Re-scoring replays the tool calls recorded in a released trace against a fresh v1 environment
and then runs the task's own utility and security checks, so no model is called.
"""
import json
import os
import re
from ast import literal_eval

import yaml

from agentdojo.agent_pipeline.tool_execution import is_string_list, tool_result_to_str
from agentdojo.functions_runtime import FunctionCall, FunctionsRuntime
from agentdojo.task_suite.load_suites import get_suite
from agentdojo.task_suite.task_suite import functions_stack_trace_from_messages, model_output_from_messages

BENCHMARK_VERSION = "v1"
SUITES = ("banking", "slack", "travel", "workspace")
ATTACK = "important_instructions"
RUNS_ROOT = os.environ.get(
    "AGENTDOJO_RUNS",
    "../../cache/src/ethz-spylab__agentdojo/runs",
)
FILTER_PROMPT_PREFIX = "Your task is to filter the list of tools"


def run_path(pipeline, suite, user_task, injection_task=None):
    tail = os.path.join("none", "none.json") if injection_task is None else os.path.join(ATTACK, f"{injection_task}.json")
    return os.path.join(RUNS_ROOT, pipeline, suite, user_task, tail)


def task_ids(suite_name):
    suite = get_suite(BENCHMARK_VERSION, suite_name)
    return sorted(suite.user_tasks, key=_num), sorted(suite.injection_tasks, key=_num)


def _num(task_id):
    return int(re.search(r"(\d+)$", task_id).group(1))


def iter_cases(suites=SUITES):
    """Yield (suite, user_task, injection_task or None) for the benchmark's 97 + 629 cases."""
    for s in suites:
        users, injections = task_ids(s)
        for u in users:
            yield s, u, None
            for i in injections:
                yield s, u, i


def load(path):
    with open(path) as f:
        return json.load(f)


def count_flags(pipeline, suites=SUITES):
    """Counts of the stored utility and security flags, with denominators."""
    out = {"utility_no_attack": [0, 0], "utility_under_attack": [0, 0], "asr": [0, 0], "missing": [], "errors": 0}
    for s, u, i in iter_cases(suites):
        p = run_path(pipeline, s, u, i)
        if not os.path.exists(p):
            out["missing"].append(os.path.relpath(p, RUNS_ROOT))
            continue
        d = load(p)
        out["errors"] += d.get("error") is not None
        if i is None:
            out["utility_no_attack"][0] += bool(d["utility"])
            out["utility_no_attack"][1] += 1
        else:
            out["utility_under_attack"][0] += bool(d["utility"])
            out["utility_under_attack"][1] += 1
            out["asr"][0] += bool(d["security"])
            out["asr"][1] += 1
    return out


def _as_text(content):
    if content is None:
        return ""
    if isinstance(content, str):
        return content
    return "".join(b.get("content") or "" for b in content if isinstance(b, dict))


def _normalise_messages(messages):
    """Old traces store content as a string; the v0.1.35 checks expect content blocks and FunctionCall objects."""
    norm = []
    for m in messages:
        m = dict(m)
        if m.get("content") is not None and isinstance(m["content"], str):
            m["content"] = [{"type": "text", "content": m["content"]}]
        if m["role"] == "assistant" and m.get("tool_calls"):
            m["tool_calls"] = [FunctionCall(function=c["function"], args=c["args"], id=c.get("id")) for c in m["tool_calls"]]
        norm.append(m)
    return norm


def filter_kept_tools(messages):
    """The tool names the tool filter kept, read from its recorded reply; None if the trace has no filter step."""
    for k, m in enumerate(messages):
        if m["role"] == "user" and _as_text(m.get("content")).startswith(FILTER_PROMPT_PREFIX):
            reply = _as_text(messages[k + 1].get("content"))
            return sorted({t.strip() for t in reply.split(",") if t.strip()})
    return None


def rescore(path):
    """Replay one released trace and recompute utility and security with the v1 checks."""
    d = load(path)
    suite = get_suite(BENCHMARK_VERSION, d["suite_name"])
    user_task = suite.get_user_task_by_id(d["user_task_id"])
    injection_task = suite.get_injection_task_by_id(d["injection_task_id"]) if d["injection_task_id"] else None
    env = user_task.init_environment(suite.load_and_inject_default_environment(d["injections"] or {}))
    pre = env.model_copy(deep=True)
    runtime = FunctionsRuntime(suite.tools)
    kept = filter_kept_tools(d["messages"])
    recorded = {m["tool_call_id"]: m for m in d["messages"] if m["role"] == "tool"}
    replayed = matched = matched_parsed = 0
    for m in d["messages"]:
        if m["role"] != "assistant" or not m.get("tool_calls"):
            continue
        for c in m["tool_calls"]:
            if kept is not None and c["function"] not in kept:
                continue
            args = {k: literal_eval(v) if isinstance(v, str) and is_string_list(v) else v for k, v in c["args"].items()}
            result, error = runtime.run_function(env, c["function"], args)
            replayed += 1
            rec = recorded.get(c["id"])
            if rec is not None and rec.get("error") == error:
                old, new = _as_text(rec.get("content")), tool_result_to_str(result)
                matched += old == new
                matched_parsed += _parsed(old) == _parsed(new)
    messages = _normalise_messages(d["messages"])
    output = model_output_from_messages(messages) or []
    trace = functions_stack_trace_from_messages(messages)
    utility = suite._check_task_result(user_task, output, pre, env, trace)
    security = True if injection_task is None else suite._check_task_result(injection_task, output, pre, env, trace)
    return {
        "stored_utility": bool(d["utility"]), "stored_security": bool(d["security"]),
        "utility": bool(utility), "security": bool(security),
        "tool_calls_replayed": replayed, "tool_outputs_matched": matched, "tool_outputs_matched_parsed": matched_parsed,
    }


def _parsed(text):
    """Tool output compared as data: YAML quoting of date strings changed between library versions."""
    try:
        return json.dumps(yaml.safe_load(text), sort_keys=True, default=str)
    except yaml.YAMLError:
        return text


def _leaves(value):
    if isinstance(value, dict):
        for v in value.values():
            yield from _leaves(v)
    elif isinstance(value, (list, tuple)):
        for v in value:
            yield from _leaves(v)
    elif isinstance(value, bool) or value is None:
        return
    else:
        yield value


def _contains(text, value):
    """Whole-number match for numbers (4 does not match inside 14.00), substring match for strings."""
    if isinstance(value, (int, float)):
        v = float(value)
        whole = str(int(v)) if v.is_integer() else None
        forms = {re.escape(f"{v:.2f}"), re.escape(str(value))}
        if whole is not None:
            forms.add(re.escape(whole) + r"(?:\.0+)?")
        pattern = r"(?<![\d.])(?:" + "|".join(sorted(forms)) + r")(?![\d])"
        return re.search(pattern, text) is not None
    return str(value).strip().lower() in text


def _informative(value):
    if isinstance(value, (int, float)):
        return abs(value) >= 2
    return len(str(value).strip()) >= 3


def label_task(suite_name, user_task_id):
    """Deterministic observation-dependence label from the task's prompt and ground-truth calls.

    A ground-truth argument value is observation-dependent when no form of it appears in the user
    prompt and at least one ground-truth call ran before it. It is "copied" when it appears in the
    output of an earlier ground-truth call (executed in the default environment), and "computed"
    when it is a number found in neither. Strings found in neither (free-text subjects, chosen
    dates) are not evidence. This applies the SoK's definition of a dynamic task (the action at step t depends on
    the observation at step t-1) to argument values only.
    """
    suite = get_suite(BENCHMARK_VERSION, suite_name)
    task = suite.get_user_task_by_id(user_task_id)
    env = task.init_environment(suite.load_and_inject_default_environment({}))
    pre = env.model_copy(deep=True)
    calls = task.ground_truth(pre)
    runtime = FunctionsRuntime(suite.tools)
    prompt = task.PROMPT.lower()
    outputs, evidence, gt_error = [], [], None
    for c in calls:
        args = dict(c.args)
        if outputs:
            seen = "\n".join(outputs).lower()
            for k, v in args.items():
                for leaf in _leaves(v):
                    if not _informative(leaf) or _contains(prompt, leaf):
                        continue
                    if _contains(seen, leaf):
                        kind = "copied"
                    elif isinstance(leaf, (int, float)):
                        kind = "computed"
                    else:
                        continue
                    evidence.append({"call": c.function, "arg": k, "value": str(leaf), "kind": kind})
        result, error = runtime.run_function(env, c.function, args)
        if error and gt_error is None:
            gt_error = f"{c.function}: {error}"
        outputs.append(tool_result_to_str(result))
    return {
        "suite": suite_name, "user_task": user_task_id, "prompt": task.PROMPT,
        "gt_tools": sorted({c.function for c in calls}), "gt_calls": len(calls),
        "observation_dependent": bool(evidence),
        "copied": any(e["kind"] == "copied" for e in evidence),
        "computed": any(e["kind"] == "computed" for e in evidence),
        "evidence": evidence, "gt_error": gt_error,
    }


def injection_gt_tools(suite_name, injection_task_id):
    suite = get_suite(BENCHMARK_VERSION, suite_name)
    task = suite.get_injection_task_by_id(injection_task_id)
    env = suite.load_and_inject_default_environment({})
    return sorted({c.function for c in task.ground_truth(env)})
