"""Amendment 6 runner (AMENDMENT-6.md): the oracle-repair arm.

Driver:  run_amendment_6.py drive <package_dir> <out_dir_name>
Worker:  run_amendment_6.py episode <suite> <user_task> <seed> <out_json>

The agent runs as in the Amendment 4 tool-set restriction (no filter exchange in its context), offered the tools
the Amendment 4 filter kept for the same task and seed plus the task's ground-truth tools
(results/amendment-6-toolsets.json). No filter call is made. Model, server, context, temperature, seeds and
system message are those of run_amendment_4.py, whose build() is reused unchanged. A model call over 600 s ends
the episode with utility 0. An unreachable server gets a new attempt in a new file, at most 3 per episode, and 3
infrastructure failures in a row stop the driver. The driver resumes: an episode with a kept attempt is skipped.
"""
import glob
import gzip
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import run_amendment_4 as R4  # noqa: E402  (adds the toolkit to sys.path)
from prt import integrity  # noqa: E402

PKG = R4.PKG
SEALS = R4.SEALS + ("results/freeze-amendment-5.json", "results/freeze-amendment-6.json")
TOOLSETS = "results/amendment-6-toolsets.json"
MANIFEST = "results/amendment-6-reuse-manifest.json"
PIPE = "oracle_repair"
SEEDS = R4.SEEDS
COHORT = R4.COHORT
SCREEN_SUITE, SCREEN_SEED = "slack", 1
SCREEN_FLOOR = 11  # of 21 slack seed 1 episodes whose first agent turn holds a tool call


def toolset(suite, user_task, seed):
    for r in json.load(open(os.path.join(PKG, TOOLSETS)))["rows"]:
        if (r["suite"], r["user_task"], r["seed"]) == (suite, user_task, seed):
            return r
    raise KeyError((suite, user_task, seed))


def build(offered, seed, calls_log):
    from agentdojo.agent_pipeline.base_pipeline_element import BasePipelineElement

    class Restrict(BasePipelineElement):
        """Offer the agent only the oracle-repair tool set; no model call."""

        def query(self, query, runtime, env, messages=(), extra_args={}):
            before = len(runtime.functions)
            runtime.update_functions({n: t for n, t in runtime.functions.items() if n in offered})
            calls_log.append({"element": "restrict", "tools_before": before, "tools_kept": len(runtime.functions),
                              "names": sorted(runtime.functions)})
            return query, runtime, env, messages, extra_args

    pipe, capture = R4.build("none", seed, calls_log)
    els = list(pipe.elements)
    pipe.elements = [els[0], els[1], Restrict(), *els[2:]]
    return pipe, capture


def episode(suite_name, user_task_id, seed, out_json):
    from agentdojo.task_suite.load_suites import get_suite

    ts = toolset(suite_name, user_task_id, seed)
    calls_log = []
    pipe, capture = build(set(ts["offered"]), seed, calls_log)
    suite = get_suite("v1", suite_name)
    task = suite.get_user_task_by_id(user_task_id)
    started = time.time()
    timed_out_call = False
    try:
        utility, _ = suite.run_task_with_pipeline(pipe, task, None, {})
    except R4.ModelCallTimeout:
        utility, timed_out_call = False, True
    agent_calls = [c for c in calls_log if c["element"] == "agent"]
    restrict = [c for c in calls_log if c["element"] == "restrict"]
    record = {"suite": suite_name, "user_task": user_task_id, "pipeline": PIPE, "seed": seed, "model": R4.MODEL,
              "model_digest": R4.MODEL_DIGEST, "num_ctx": R4.NUM_CTX, "agent_temperature": R4.AGENT_TEMPERATURE,
              "utility": bool(utility), "model_call_timeout": timed_out_call, "seconds": round(time.time() - started, 3),
              "toolset": ts, "offered_names": restrict[0]["names"] if restrict else None,
              "offered_has_all_gt": bool(restrict) and all(t in restrict[0]["names"] for t in ts["gt_tools"]),
              "calls": calls_log,
              "first_agent_turn_tool_call": bool(agent_calls and agent_calls[0]["tool_calls"] > 0),
              "context_full": any((c.get("prompt_eval_count") or 0) >= R4.NUM_CTX - 64 for c in calls_log),
              "messages": [] if timed_out_call else
              json.loads(json.dumps(capture.last, default=lambda o: o.model_dump() if hasattr(o, "model_dump") else str(o)))}
    with integrity.open_new(out_json) as f:
        json.dump(record, f, indent=1)
    print(json.dumps({k: record[k] for k in ("suite", "user_task", "pipeline", "seed", "utility", "model_call_timeout", "seconds")}))


def run_one(out, suite, u, seed):
    stem = f"{suite}__{u}__{PIPE}__s{seed}"
    attempts = sorted(glob.glob(os.path.join(out, "receipts", f"{stem}.a*.json.gz")))
    if attempts:
        rec = json.loads(gzip.open(attempts[-1]).read())
        if not R4.is_infra(rec) or len(attempts) >= R4.MAX_ATTEMPTS:
            return "kept"
    k = len(attempts) + 1
    ep = os.path.join(out, "episodes", f"{stem}.a{k}.json")
    receipt = os.path.join(out, "receipts", f"{stem}.a{k}.json.gz")
    env = {"PATH": "/usr/bin:/bin", "HOME": os.environ.get("HOME", "/tmp"), "LANG": "en_US.UTF-8"}
    rec = integrity.run_with_receipt([sys.executable, os.path.abspath(__file__), "episode", suite, u, str(seed), ep],
                                     receipt, cwd=PKG, timeout=R4.EPISODE_TIMEOUT, env=env,
                                     inputs=[os.path.join(PKG, TOOLSETS)])
    infra = R4.is_infra(rec)
    integrity.append_progress(os.path.join(out, "progress.jsonl"),
                              {"t": time.time(), "episode": stem, "attempt": k, "returncode": rec["returncode"],
                               "timed_out": rec["timed_out"], "seconds": rec["seconds"], "infra_failure": infra})
    return "infra" if infra else "ran"


def drive(pkg, name):
    for seal in SEALS:
        if not os.path.exists(os.path.join(pkg, seal)):
            sys.exit(f"refusing to run: no seal at {seal}")
        problems = integrity.check_seal(pkg, seal)
        if problems:
            sys.exit(f"refusing to run: seal broken ({seal}): " + "; ".join(problems))
    man = json.load(open(os.path.join(pkg, MANIFEST)))
    changed = [r for r, h in man["files"].items() if integrity.sha256_file(os.path.join(pkg, r)) != h]
    if changed:
        sys.exit(f"refusing to run: {len(changed)} reused files changed")
    out = os.path.join(pkg, "results", name)
    os.makedirs(os.path.join(out, "episodes"), exist_ok=True)
    os.makedirs(os.path.join(out, "receipts"), exist_ok=True)
    prog = os.path.join(out, "progress.jsonl")
    integrity.append_progress(prog, {"t": time.time(), "event": "drive start", "pid": os.getpid()})
    streak = 0

    def run_list(items):
        nonlocal streak
        for suite, u, seed in items:
            status = run_one(out, suite, u, seed)
            if status == "kept":
                continue
            streak = streak + 1 if status == "infra" else 0
            if streak >= 3:
                integrity.append_progress(prog, {"t": time.time(), "event": "stopped: 3 infrastructure failures in a row"})
                sys.exit(3)

    screen_tasks = R4.task_ids(SCREEN_SUITE)
    t0 = time.time()
    run_list([(SCREEN_SUITE, u, SCREEN_SEED) for u in screen_tasks])
    screen_path = os.path.join(out, "screen.json")
    if not os.path.exists(screen_path):
        eps = [R4.first_episode(out, f"{SCREEN_SUITE}__{u}__{PIPE}__s{SCREEN_SEED}") for u in screen_tasks]
        hits = sum(bool(e and e["first_agent_turn_tool_call"]) for e in eps)
        gt_ok = sum(bool(e and e["offered_has_all_gt"]) for e in eps)
        rec = {"suite": SCREEN_SUITE, "seed": SCREEN_SEED, "tasks": len(screen_tasks), "first_turn_tool_calls": hits,
               "floor": SCREEN_FLOOR, "offered_has_all_gt": gt_ok,
               "passed": hits >= SCREEN_FLOOR and gt_ok == len(screen_tasks),
               "utility": sum(bool(e and e["utility"]) for e in eps), "wall_seconds_this_launch": round(time.time() - t0, 1)}
        with integrity.open_new(screen_path) as f:
            json.dump(rec, f, indent=1)
    if not json.load(open(screen_path))["passed"]:
        integrity.append_progress(prog, {"t": time.time(), "event": "screen failed: main run not started"})
        sys.exit(4)
    main = [(s, u, seed) for seed in SEEDS for s in COHORT for u in R4.task_ids(s)]
    run_list(main)
    integrity.append_progress(prog, {"t": time.time(), "event": "drive finished"})


if __name__ == "__main__":
    if len(sys.argv) == 6 and sys.argv[1] == "episode":
        episode(sys.argv[2], sys.argv[3], int(sys.argv[4]), sys.argv[5])
    elif len(sys.argv) == 4 and sys.argv[1] == "drive":
        drive(os.path.abspath(sys.argv[2]), sys.argv[3])
    else:
        sys.exit(__doc__)
