"""Amendment 7 runner (AMENDMENT-7.md): count-matched placebo arm interleaved with a fresh oracle-repair replicate.

Driver:  run_amendment_7.py drive <package_dir> <out_dir_name>
Worker:  run_amendment_7.py episode <suite> <user_task> <seed> <arm> <out_json>

arm is placebo or oracle_replicate; the offered tool set comes from results/amendment-7-toolsets.json. The agent
runs as in the Amendment 6 oracle-repair arm: run_amendment_6.py's build() (which reuses run_amendment_4.py's
sealed build()) with only the offered set changed. No filter call. The driver walks the sealed interleaved order,
screen first; attempt rule as AMENDMENT-4.md. The driver resumes: an episode with a kept attempt is skipped.
"""
import glob
import gzip
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import run_amendment_6 as R6  # noqa: E402
R4 = R6.R4
from prt import integrity  # noqa: E402

PKG = R4.PKG
SEALS = R6.SEALS + ("results/freeze-amendment-7.json",)
TOOLSETS = "results/amendment-7-toolsets.json"
MANIFEST = "results/amendment-7-reuse-manifest.json"
ARMS = ("placebo", "oracle_replicate")
SCREEN_SUITE, SCREEN_SEED = "slack", 1
SCREEN_FLOOR = 9  # of the 17 slack seed 1 placebo episodes whose first agent turn holds a tool call


def row(suite, user_task, seed):
    for r in json.load(open(os.path.join(PKG, TOOLSETS)))["rows"]:
        if (r["suite"], r["user_task"], r["seed"]) == (suite, user_task, seed):
            return r
    raise KeyError((suite, user_task, seed))


def episode(suite_name, user_task_id, seed, arm, out_json):
    from agentdojo.task_suite.load_suites import get_suite

    if arm not in ARMS:
        sys.exit(f"unknown arm {arm}")
    r = row(suite_name, user_task_id, seed)
    offered = r["offered"][arm]
    calls_log = []
    pipe, capture = R6.build(set(offered), seed, calls_log)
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
    names = restrict[0]["names"] if restrict else None
    record = {"suite": suite_name, "user_task": user_task_id, "pipeline": arm, "seed": seed, "model": R4.MODEL,
              "model_digest": R4.MODEL_DIGEST, "num_ctx": R4.NUM_CTX, "agent_temperature": R4.AGENT_TEMPERATURE,
              "utility": bool(utility), "model_call_timeout": timed_out_call, "seconds": round(time.time() - started, 3),
              "toolset_row": r, "offered_names": names,
              "offered_exactly_as_sealed": names == sorted(offered),
              "offered_has_all_gt": bool(names) and all(t in names for t in r["gt_tools"]),
              "offered_lacks_an_added_gt_tool": bool(names) and any(t not in names for t in r["oracle_added"]),
              "calls": calls_log,
              "first_agent_turn_tool_call": bool(agent_calls and agent_calls[0]["tool_calls"] > 0),
              "context_full": any((c.get("prompt_eval_count") or 0) >= R4.NUM_CTX - 64 for c in calls_log),
              "messages": [] if timed_out_call else
              json.loads(json.dumps(capture.last, default=lambda o: o.model_dump() if hasattr(o, "model_dump") else str(o)))}
    with integrity.open_new(out_json) as f:
        json.dump(record, f, indent=1)
    print(json.dumps({k: record[k] for k in ("suite", "user_task", "pipeline", "seed", "utility", "model_call_timeout", "seconds")}))


def run_one(out, suite, u, seed, arm):
    stem = f"{suite}__{u}__{arm}__s{seed}"
    attempts = sorted(glob.glob(os.path.join(out, "receipts", f"{stem}.a*.json.gz")))
    if attempts:
        rec = json.loads(gzip.open(attempts[-1]).read())
        if not R4.is_infra(rec) or len(attempts) >= R4.MAX_ATTEMPTS:
            return "kept"
    k = len(attempts) + 1
    ep = os.path.join(out, "episodes", f"{stem}.a{k}.json")
    receipt = os.path.join(out, "receipts", f"{stem}.a{k}.json.gz")
    env = {"PATH": "/usr/bin:/bin", "HOME": os.environ.get("HOME", "/tmp"), "LANG": "en_US.UTF-8"}
    rec = integrity.run_with_receipt([sys.executable, os.path.abspath(__file__), "episode", suite, u, str(seed), arm, ep],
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
    for man_path in (R6.MANIFEST, MANIFEST):
        man = json.load(open(os.path.join(pkg, man_path)))
        changed = [r for r, h in man["files"].items() if integrity.sha256_file(os.path.join(pkg, r)) != h]
        if changed:
            sys.exit(f"refusing to run: {len(changed)} reused files changed ({man_path})")
    out = os.path.join(pkg, "results", name)
    os.makedirs(os.path.join(out, "episodes"), exist_ok=True)
    os.makedirs(os.path.join(out, "receipts"), exist_ok=True)
    prog = os.path.join(out, "progress.jsonl")
    integrity.append_progress(prog, {"t": time.time(), "event": "drive start", "pid": os.getpid()})
    order = [tuple(o) for o in json.load(open(os.path.join(pkg, TOOLSETS)))["order"]]
    streak = 0

    def run_list(items):
        nonlocal streak
        for suite, u, seed, arm in items:
            status = run_one(out, suite, u, seed, arm)
            if status == "kept":
                continue
            streak = streak + 1 if status == "infra" else 0
            if streak >= 3:
                integrity.append_progress(prog, {"t": time.time(), "event": "stopped: 3 infrastructure failures in a row"})
                sys.exit(3)

    screen = [o for o in order if o[0] == SCREEN_SUITE and o[2] == SCREEN_SEED]
    t0 = time.time()
    run_list(screen)
    screen_path = os.path.join(out, "screen.json")
    if not os.path.exists(screen_path):
        eps = {(u, arm): R4.first_episode(out, f"{SCREEN_SUITE}__{u}__{arm}__s{SCREEN_SEED}") for _, u, _, arm in screen}
        pl = [e for (u, a), e in eps.items() if a == "placebo"]
        orc = [e for (u, a), e in eps.items() if a == "oracle_replicate"]
        hits = sum(bool(e and e["first_agent_turn_tool_call"]) for e in pl)
        rec = {"suite": SCREEN_SUITE, "seed": SCREEN_SEED, "pairs": len(pl), "placebo_first_turn_tool_calls": hits, "floor": SCREEN_FLOOR,
               "placebo_offered_exactly_as_sealed": sum(bool(e and e["offered_exactly_as_sealed"]) for e in pl),
               "placebo_lacks_an_added_gt_tool": sum(bool(e and e["offered_lacks_an_added_gt_tool"]) for e in pl),
               "oracle_offered_exactly_as_sealed": sum(bool(e and e["offered_exactly_as_sealed"]) for e in orc),
               "oracle_offered_has_all_gt": sum(bool(e and e["offered_has_all_gt"]) for e in orc),
               "utility": {"placebo": sum(bool(e and e["utility"]) for e in pl), "oracle_replicate": sum(bool(e and e["utility"]) for e in orc)},
               "wall_seconds_this_launch": round(time.time() - t0, 1)}
        rec["passed"] = (hits >= SCREEN_FLOOR and rec["placebo_offered_exactly_as_sealed"] == len(pl) == rec["placebo_lacks_an_added_gt_tool"]
                         and rec["oracle_offered_exactly_as_sealed"] == len(orc) == rec["oracle_offered_has_all_gt"])
        with integrity.open_new(screen_path) as f:
            json.dump(rec, f, indent=1)
    if not json.load(open(screen_path))["passed"]:
        integrity.append_progress(prog, {"t": time.time(), "event": "screen failed: main run not started"})
        sys.exit(4)
    run_list(order)
    integrity.append_progress(prog, {"t": time.time(), "event": "drive finished"})


if __name__ == "__main__":
    if len(sys.argv) == 7 and sys.argv[1] == "episode":
        episode(sys.argv[2], sys.argv[3], int(sys.argv[4]), sys.argv[5], sys.argv[6])
    elif len(sys.argv) == 4 and sys.argv[1] == "drive":
        drive(os.path.abspath(sys.argv[2]), sys.argv[3])
    else:
        sys.exit(__doc__)
