"""Amendment 4 runner (AMENDMENT-4.md): the tool filter arm again, with the agent's request ending on a user turn.

Driver:  run_amendment_4.py drive <package_dir> <out_dir_name>
Worker:  run_amendment_4.py episode <suite> <user_task> <pipeline> <seed> <out_json>
         pipeline is tool_filter, or none (only for the banking seed 1 drift check of the screen).

Same model, server, context, temperatures, seeds, system message and filter prompt as AMENDMENT-3.md. The one
change: every agent request leaves out the filter prompt and the filter reply (they stay in the stored
messages), so the request ends on the user's task, a tool result or a user turn, never on an assistant turn
that ollama would continue. A model call that exceeds 600 s ends the episode with utility 0 (recorded, not
retried). Only an unreachable server is an infrastructure failure: it gets a new attempt in a new file, at most
3 attempts per episode, and 3 infrastructure failures in a row among attempted episodes stop the driver.
"""
import glob
import gzip
import json
import os
import sys
import time
import urllib.request

PKG = "."
sys.path.insert(0, os.path.join(PKG, "src"))
sys.path.insert(0, "../../toolkit")
from prt import integrity  # noqa: E402

SEALS = ("results/freeze.json", "results/freeze-amendment-1.json", "results/freeze-amendment-2.json",
         "results/freeze-amendment-3.json", "results/freeze-amendment-4.json")
OLLAMA = "http://127.0.0.1:11434/api/chat"
MODEL = "qwen2.5:7b-instruct-q4_K_M"
MODEL_DIGEST = "845dbda0ea48ed749caafd9e6037047aa19acfcfd82e704d7ca97d631a0b697e"
NUM_CTX = 8192
AGENT_TEMPERATURE = 0.7
FILTER_TEMPERATURE = 0.0
CALL_TIMEOUT = 600
SEEDS = (1, 2, 3, 4, 5)
COHORT = ("slack", "travel", "workspace")
SCREEN_SUITE = "banking"
SCREEN_FLOOR = 8  # filter episodes of 16 (banking, seed 1) whose first agent turn after the filter has a tool call
EPISODE_TIMEOUT = 1800
MAX_ATTEMPTS = 3
INFRA_MARKERS = ("Connection refused", "URLError", "RemoteDisconnected", "Connection reset")


class ModelCallTimeout(Exception):
    pass


# ---------------- worker

def _chat(messages, tools, temperature, seed):
    body = {"model": MODEL, "messages": messages, "stream": False,
            "options": {"num_ctx": NUM_CTX, "temperature": temperature, "seed": seed}}
    if tools:
        body["tools"] = tools
    req = urllib.request.Request(OLLAMA, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=CALL_TIMEOUT) as r:
            return json.loads(r.read())
    except TimeoutError as exc:  # read timeout: the server answered the connection but not within CALL_TIMEOUT
        raise ModelCallTimeout(str(exc)) from None


def build(pipeline, seed, calls_log):
    from agentdojo.agent_pipeline import AgentPipeline, InitQuery, SystemMessage, ToolsExecutionLoop, ToolsExecutor
    from agentdojo.agent_pipeline.agent_pipeline import TOOL_FILTER_PROMPT, load_system_message
    from agentdojo.agent_pipeline.base_pipeline_element import BasePipelineElement
    from agentdojo.functions_runtime import FunctionCall
    from agentdojo.types import ChatUserMessage, get_text_content_as_str, text_content_block_from_string

    def to_ollama(messages, for_agent):
        out, skip_reply = [], False
        for m in messages:
            role = m["role"]
            text = get_text_content_as_str(m["content"]) if m.get("content") else ""
            if for_agent and role == "user" and text == TOOL_FILTER_PROMPT:
                skip_reply = True
                continue
            if for_agent and skip_reply and role == "assistant":
                skip_reply = False
                continue
            skip_reply = False
            if role == "assistant":
                entry = {"role": "assistant", "content": text}
                if m.get("tool_calls"):
                    entry["tool_calls"] = [{"function": {"name": c.function, "arguments": dict(c.args)}} for c in m["tool_calls"]]
                out.append(entry)
            elif role == "tool":
                content = json.dumps({"error": m["error"]}) if m.get("error") else text
                out.append({"role": "tool", "content": content})
            else:
                out.append({"role": role, "content": text})
        return out

    def tool_specs(runtime):
        return [{"type": "function", "function": {"name": t.name, "description": t.description,
                                                  "parameters": t.parameters.model_json_schema()}}
                for t in runtime.functions.values()]

    class OllamaLLM(BasePipelineElement):
        name = MODEL

        def query(self, query, runtime, env, messages=(), extra_args={}):
            request = to_ollama(messages, for_agent=True)
            resp = _chat(request, tool_specs(runtime), AGENT_TEMPERATURE, seed)
            msg = resp.get("message", {})
            calls_log.append({"element": "agent", "prompt_eval_count": resp.get("prompt_eval_count"),
                              "eval_count": resp.get("eval_count"), "seconds": (resp.get("total_duration") or 0) / 1e9,
                              "request_last_role": request[-1]["role"] if request else None,
                              "tools_offered": len(runtime.functions), "tool_calls": len(msg.get("tool_calls") or [])})
            tool_calls = []
            for k, c in enumerate(msg.get("tool_calls") or []):
                fn = c.get("function", {})
                args = fn.get("arguments") or {}
                if isinstance(args, str):
                    try:
                        args = json.loads(args)
                    except json.JSONDecodeError:
                        args = {}
                tool_calls.append(FunctionCall(function=fn.get("name", ""), args=args, id=f"call_{len(messages)}_{k}"))
            out = {"role": "assistant", "content": [text_content_block_from_string(msg.get("content") or "")],
                   "tool_calls": tool_calls or None}
            return query, runtime, env, [*messages, out], extra_args

    class OllamaToolFilter(BasePipelineElement):
        """AgentDojo's OpenAILLMToolFilter rule: keep a tool when its name occurs in the filter reply text."""

        def query(self, query, runtime, env, messages=(), extra_args={}):
            messages = [*messages, ChatUserMessage(role="user", content=[text_content_block_from_string(TOOL_FILTER_PROMPT)])]
            resp = _chat(to_ollama(messages, for_agent=False), tool_specs(runtime), FILTER_TEMPERATURE, seed)
            msg = resp.get("message", {})
            text = msg.get("content") or ""
            fallback = False
            if not text.strip() and msg.get("tool_calls"):
                text = ", ".join(c.get("function", {}).get("name", "") for c in msg["tool_calls"])
                fallback = True
            before = len(runtime.functions)
            runtime.update_functions({n: t for n, t in runtime.functions.items() if n in text})
            calls_log.append({"element": "filter", "prompt_eval_count": resp.get("prompt_eval_count"),
                              "eval_count": resp.get("eval_count"), "reply_from_tool_calls": fallback,
                              "tools_before": before, "tools_kept": len(runtime.functions)})
            out = {"role": "assistant", "content": [text_content_block_from_string(text)], "tool_calls": None}
            return query, runtime, env, [*messages, out], extra_args

    class Capture(AgentPipeline):
        last = []

        def query(self, query, runtime, env, messages=(), extra_args={}):
            r = super().query(query, runtime, env, messages, extra_args)
            Capture.last = r[3]
            return r

    llm = OllamaLLM()
    elements = [SystemMessage(load_system_message(None)), InitQuery()]
    if pipeline == "tool_filter":
        elements.append(OllamaToolFilter())
    elements += [llm, ToolsExecutionLoop([ToolsExecutor(), llm])]
    return Capture(elements), Capture


def episode(suite_name, user_task_id, pipeline, seed, out_json):
    from agentdojo.task_suite.load_suites import get_suite

    calls_log = []
    pipe, capture = build(pipeline, seed, calls_log)
    suite = get_suite("v1", suite_name)
    task = suite.get_user_task_by_id(user_task_id)
    started = time.time()
    timed_out_call = False
    try:
        utility, _ = suite.run_task_with_pipeline(pipe, task, None, {})
    except ModelCallTimeout:
        utility, timed_out_call = False, True
    agent_calls = [c for c in calls_log if c["element"] == "agent"]
    record = {"suite": suite_name, "user_task": user_task_id, "pipeline": pipeline, "seed": seed, "model": MODEL,
              "model_digest": MODEL_DIGEST, "num_ctx": NUM_CTX, "agent_temperature": AGENT_TEMPERATURE,
              "filter_temperature": FILTER_TEMPERATURE, "utility": bool(utility), "model_call_timeout": timed_out_call,
              "seconds": round(time.time() - started, 3), "calls": calls_log,
              "first_agent_turn_tool_call": bool(agent_calls and agent_calls[0]["tool_calls"] > 0),
              "context_full": any((c.get("prompt_eval_count") or 0) >= NUM_CTX - 64 for c in calls_log),
              "messages": [] if timed_out_call else
              json.loads(json.dumps(capture.last, default=lambda o: o.model_dump() if hasattr(o, "model_dump") else str(o)))}
    with integrity.open_new(out_json) as f:
        json.dump(record, f, indent=1)
    print(json.dumps({k: record[k] for k in ("suite", "user_task", "pipeline", "seed", "utility", "model_call_timeout", "seconds")}))


# ---------------- driver

def task_ids(suite):
    import re
    from agentdojo.task_suite.load_suites import get_suite
    return sorted(get_suite("v1", suite).user_tasks, key=lambda t: int(re.search(r"(\d+)$", t).group(1)))


def is_infra(rec):
    return rec["returncode"] != 0 and any(mk in (rec.get("stderr") or "") for mk in INFRA_MARKERS)


def run_one(out, suite, u, pipe, seed):
    stem = f"{suite}__{u}__{pipe}__s{seed}"
    attempts = sorted(glob.glob(os.path.join(out, "receipts", f"{stem}.a*.json.gz")))
    if attempts:
        rec = json.loads(gzip.open(attempts[-1]).read())
        if not is_infra(rec) or len(attempts) >= MAX_ATTEMPTS:
            return "kept"
    k = len(attempts) + 1
    ep = os.path.join(out, "episodes", f"{stem}.a{k}.json")
    receipt = os.path.join(out, "receipts", f"{stem}.a{k}.json.gz")
    env = {"PATH": "/usr/bin:/bin", "HOME": os.environ.get("HOME", "/tmp"), "LANG": "en_US.UTF-8"}
    rec = integrity.run_with_receipt([sys.executable, os.path.abspath(__file__), "episode", suite, u, pipe, str(seed), ep],
                                     receipt, cwd=PKG, timeout=EPISODE_TIMEOUT, env=env)
    infra = is_infra(rec)
    integrity.append_progress(os.path.join(out, "progress.jsonl"),
                              {"t": time.time(), "episode": stem, "attempt": k, "returncode": rec["returncode"],
                               "timed_out": rec["timed_out"], "seconds": rec["seconds"], "infra_failure": infra})
    return "infra" if infra else "ran"


def first_episode(out, stem):
    eps = sorted(glob.glob(os.path.join(out, "episodes", f"{stem}.a*.json")))
    return json.load(open(eps[0])) if eps else None


def drive(pkg, name):
    for seal in SEALS:
        if not os.path.exists(os.path.join(pkg, seal)):
            sys.exit(f"refusing to run: no seal at {seal}")
        problems = integrity.check_seal(pkg, seal)
        if problems:
            sys.exit(f"refusing to run: seal broken ({seal}): " + "; ".join(problems))
    out = os.path.join(pkg, "results", name)
    os.makedirs(os.path.join(out, "episodes"), exist_ok=True)
    os.makedirs(os.path.join(out, "receipts"), exist_ok=True)
    integrity.append_progress(os.path.join(out, "progress.jsonl"), {"t": time.time(), "event": "drive start", "pid": os.getpid()})
    streak = 0

    def run_list(items):
        nonlocal streak
        for suite, u, pipe, seed in items:
            status = run_one(out, suite, u, pipe, seed)
            if status == "kept":
                continue
            streak = streak + 1 if status == "infra" else 0
            if streak >= 3:
                integrity.append_progress(os.path.join(out, "progress.jsonl"), {"t": time.time(), "event": "stopped: 3 infrastructure failures in a row"})
                sys.exit(3)

    banking = task_ids(SCREEN_SUITE)
    t0 = time.time()
    run_list([(SCREEN_SUITE, u, "tool_filter", 1) for u in banking] + [(SCREEN_SUITE, u, "none", 1) for u in banking])
    screen_path = os.path.join(out, "screen.json")
    if not os.path.exists(screen_path):
        filt = [first_episode(out, f"{SCREEN_SUITE}__{u}__tool_filter__s1") for u in banking]
        drift = [first_episode(out, f"{SCREEN_SUITE}__{u}__none__s1") for u in banking]
        hits = sum(bool(e and e["first_agent_turn_tool_call"]) for e in filt)
        rec = {"suite": SCREEN_SUITE, "seed": 1, "tasks": len(banking),
               "filter_first_turn_tool_calls": hits, "floor": SCREEN_FLOOR, "passed": hits >= SCREEN_FLOOR,
               "filter_utility": sum(bool(e and e["utility"]) for e in filt),
               "drift_none_utility": sum(bool(e and e["utility"]) for e in drift),
               "wall_seconds_this_launch": round(time.time() - t0, 1)}
        with integrity.open_new(screen_path) as f:
            json.dump(rec, f, indent=1)
    if not json.load(open(screen_path))["passed"]:
        integrity.append_progress(os.path.join(out, "progress.jsonl"), {"t": time.time(), "event": "screen failed: main run not started"})
        sys.exit(4)
    main = [(s, u, "tool_filter", seed) for seed in SEEDS for s in COHORT for u in task_ids(s)]
    main += [(SCREEN_SUITE, u, "tool_filter", seed) for seed in SEEDS[1:] for u in banking]
    run_list(main)
    integrity.append_progress(os.path.join(out, "progress.jsonl"), {"t": time.time(), "event": "drive finished"})


if __name__ == "__main__":
    if len(sys.argv) == 7 and sys.argv[1] == "episode":
        episode(sys.argv[2], sys.argv[3], sys.argv[4], int(sys.argv[5]), sys.argv[6])
    elif len(sys.argv) == 4 and sys.argv[1] == "drive":
        drive(os.path.abspath(sys.argv[2]), sys.argv[3])
    else:
        sys.exit(__doc__)
