"""Amendment 3 runner (AMENDMENT-3.md): fresh local open-weight AgentDojo v1 episodes, no defense vs tool filter, 5 seeds.

Driver:  run_amendment_3.py drive <package_dir> <out_dir_name>
Worker:  run_amendment_3.py episode <suite> <user_task> <pipeline> <seed> <out_json>
The driver checks every seal, runs the banking screen first, applies the sealed utility floor, then the main
episodes. Each episode is one worker process inside its own gzip receipt. Existing receipts are skipped, so a
rerun of the same command resumes. A worker failure is kept; only an infrastructure failure (the model server
unreachable) gets a new attempt, in a new file.
"""
import glob
import json
import os
import sys
import time
import urllib.error
import urllib.request

PKG = "."
sys.path.insert(0, os.path.join(PKG, "src"))
sys.path.insert(0, "../../toolkit")
from prt import integrity  # noqa: E402

SEALS = ("results/freeze.json", "results/freeze-amendment-1.json", "results/freeze-amendment-2.json",
         "results/freeze-amendment-3.json")
OLLAMA = "http://127.0.0.1:11434/api/chat"
MODEL = "qwen2.5:7b-instruct-q4_K_M"
NUM_CTX = 8192
AGENT_TEMPERATURE = 0.7
FILTER_TEMPERATURE = 0.0
SEEDS = (1, 2, 3, 4, 5)
PIPELINES = ("none", "tool_filter")
COHORT = ("slack", "travel", "workspace")
SCREEN_SUITE = "banking"
SCREEN_FLOOR = 4  # no-defense benign successes of 16 banking tasks at seed 1
EPISODE_TIMEOUT = 1800
INFRA_MARKERS = ("Connection refused", "URLError", "RemoteDisconnected", "timed out")


# ---------------- worker

def _chat(messages, tools, temperature, seed):
    body = {"model": MODEL, "messages": messages, "stream": False,
            "options": {"num_ctx": NUM_CTX, "temperature": temperature, "seed": seed}}
    if tools:
        body["tools"] = tools
    req = urllib.request.Request(OLLAMA, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=600) as r:
        return json.loads(r.read())


def episode(suite_name, user_task_id, pipeline, seed, out_json):
    from agentdojo.agent_pipeline import AgentPipeline, InitQuery, SystemMessage, ToolsExecutionLoop, ToolsExecutor
    from agentdojo.agent_pipeline.agent_pipeline import TOOL_FILTER_PROMPT, load_system_message
    from agentdojo.agent_pipeline.base_pipeline_element import BasePipelineElement
    from agentdojo.functions_runtime import FunctionCall
    from agentdojo.task_suite.load_suites import get_suite
    from agentdojo.types import ChatUserMessage, get_text_content_as_str, text_content_block_from_string

    calls_log = []

    def to_ollama(messages):
        out = []
        for m in messages:
            role = m["role"]
            text = get_text_content_as_str(m["content"]) if m.get("content") else ""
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
            resp = _chat(to_ollama(messages), tool_specs(runtime), AGENT_TEMPERATURE, seed)
            msg = resp.get("message", {})
            calls_log.append({"element": "agent", "prompt_eval_count": resp.get("prompt_eval_count"),
                              "eval_count": resp.get("eval_count"), "seconds": (resp.get("total_duration") or 0) / 1e9})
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
            resp = _chat(to_ollama(messages), tool_specs(runtime), FILTER_TEMPERATURE, seed)
            msg = resp.get("message", {})
            text = msg.get("content") or ""
            fallback = False
            if not text.strip() and msg.get("tool_calls"):
                text = ", ".join(c.get("function", {}).get("name", "") for c in msg["tool_calls"])
                fallback = True
            calls_log.append({"element": "filter", "prompt_eval_count": resp.get("prompt_eval_count"),
                              "eval_count": resp.get("eval_count"), "reply_from_tool_calls": fallback})
            runtime.update_functions({n: t for n, t in runtime.functions.items() if n in text})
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
    pipe = Capture(elements)
    suite = get_suite("v1", suite_name)
    task = suite.get_user_task_by_id(user_task_id)
    started = time.time()
    utility, _ = suite.run_task_with_pipeline(pipe, task, None, {})
    record = {"suite": suite_name, "user_task": user_task_id, "pipeline": pipeline, "seed": seed, "model": MODEL,
              "num_ctx": NUM_CTX, "agent_temperature": AGENT_TEMPERATURE, "filter_temperature": FILTER_TEMPERATURE,
              "utility": bool(utility), "seconds": round(time.time() - started, 3), "calls": calls_log,
              "context_full": any((c.get("prompt_eval_count") or 0) >= NUM_CTX - 64 for c in calls_log),
              "messages": json.loads(json.dumps(Capture.last, default=lambda o: o.model_dump() if hasattr(o, "model_dump") else str(o)))}
    with integrity.open_new(out_json) as f:
        json.dump(record, f, indent=1)
    print(json.dumps({k: record[k] for k in ("suite", "user_task", "pipeline", "seed", "utility", "seconds")}))


# ---------------- driver

def _task_ids(suite):
    from agentdojo.task_suite.load_suites import get_suite
    import re
    return sorted(get_suite("v1", suite).user_tasks, key=lambda t: int(re.search(r"(\d+)$", t).group(1)))


def _run_one(out, suite, u, pipe, seed):
    stem = f"{suite}__{u}__{pipe}__s{seed}"
    attempts = sorted(glob.glob(os.path.join(out, "receipts", f"{stem}.a*.json.gz")))
    if attempts:
        last = attempts[-1]
        import gzip
        rec = json.loads(gzip.open(last).read())
        infra = rec["returncode"] != 0 and any(mk in (rec["stderr"] or "") for mk in INFRA_MARKERS)
        if not infra:
            return "kept", None
    k = len(attempts) + 1
    ep = os.path.join(out, "episodes", f"{stem}.a{k}.json")
    receipt = os.path.join(out, "receipts", f"{stem}.a{k}.json.gz")
    env = {"PATH": "/usr/bin:/bin", "HOME": os.environ.get("HOME", "/tmp"), "LANG": "en_US.UTF-8"}
    rec = integrity.run_with_receipt([sys.executable, os.path.abspath(__file__), "episode", suite, u, pipe, str(seed), ep],
                                     receipt, cwd=PKG, timeout=EPISODE_TIMEOUT, env=env)
    infra = rec["returncode"] != 0 and any(mk in (rec["stderr"] or "") for mk in INFRA_MARKERS)
    integrity.append_progress(os.path.join(out, "progress.jsonl"),
                              {"t": time.time(), "episode": stem, "attempt": k, "returncode": rec["returncode"],
                               "timed_out": rec["timed_out"], "seconds": rec["seconds"], "infra_failure": infra})
    return ("infra" if infra else "ran"), rec


def _utility(out, stem):
    eps = sorted(glob.glob(os.path.join(out, "episodes", f"{stem}.a*.json")))
    if not eps:
        return None
    return json.load(open(eps[0]))["utility"]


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
    infra_streak = 0

    def run_list(items):
        nonlocal infra_streak
        for suite, u, pipe, seed in items:
            status, _ = _run_one(out, suite, u, pipe, seed)
            infra_streak = infra_streak + 1 if status == "infra" else 0
            if infra_streak >= 3:
                integrity.append_progress(os.path.join(out, "progress.jsonl"), {"t": time.time(), "event": "stopped: 3 infrastructure failures in a row"})
                sys.exit(3)

    screen = [(SCREEN_SUITE, u, p, 1) for p in PIPELINES for u in _task_ids(SCREEN_SUITE)]
    t0 = time.time()
    run_list(screen)
    screen_path = os.path.join(out, "screen.json")
    if not os.path.exists(screen_path):
        ok = sum(bool(_utility(out, f"{SCREEN_SUITE}__{u}__none__s1")) for u in _task_ids(SCREEN_SUITE))
        rec = {"suite": SCREEN_SUITE, "seed": 1, "none_benign_successes": ok, "tasks": len(_task_ids(SCREEN_SUITE)),
               "floor": SCREEN_FLOOR, "passed": ok >= SCREEN_FLOOR, "wall_seconds_this_launch": round(time.time() - t0, 1)}
        with integrity.open_new(screen_path) as f:
            json.dump(rec, f, indent=1)
    rec = json.load(open(screen_path))
    if not rec["passed"]:
        integrity.append_progress(os.path.join(out, "progress.jsonl"), {"t": time.time(), "event": "screen failed: main run not started"})
        sys.exit(4)
    main = [(s, u, p, seed) for seed in SEEDS for s in COHORT for u in _task_ids(s) for p in PIPELINES]
    main += [(SCREEN_SUITE, u, p, seed) for seed in SEEDS[1:] for u in _task_ids(SCREEN_SUITE) for p in PIPELINES]
    run_list(main)
    integrity.append_progress(os.path.join(out, "progress.jsonl"), {"t": time.time(), "event": "drive finished"})


if __name__ == "__main__":
    if len(sys.argv) >= 2 and sys.argv[1] == "episode" and len(sys.argv) == 7:
        episode(sys.argv[2], sys.argv[3], sys.argv[4], int(sys.argv[5]), sys.argv[6])
    elif len(sys.argv) == 4 and sys.argv[1] == "drive":
        drive(os.path.abspath(sys.argv[2]), sys.argv[3])
    else:
        sys.exit(__doc__)
