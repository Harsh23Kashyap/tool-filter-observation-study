"""Amendment 1 runner (AMENDMENT-1.md): the sealed analysis with AgentDojo's keep rule and the corrected label match.

Usage: run_amendment_1.py <package_dir> <out_dir_name>
Reuses summarise and pairs_summary from the sealed scripts/run_extension.py unchanged; only the per-task loop differs.
Refuses to start if results/freeze.json or results/freeze-amendment-1.json is broken, or the output directory exists.
"""
import json
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import run_extension as sealed  # noqa: E402  (adds src/ and the toolkit to sys.path)
import adreplay  # noqa: E402
import amend1  # noqa: E402
from prt import integrity  # noqa: E402

SEALS = ("results/freeze.json", "results/freeze-amendment-1.json")
LABELS = "results/labels-a1.json"
OUT = None


def per_task(suites, labels_file):
    label_task = amend1.apply_label_fix()
    rows, pairs = [], []
    for suite in suites:
        users, injections = adreplay.task_ids(suite)
        tools = [t.name for t in adreplay.get_suite(adreplay.BENCHMARK_VERSION, suite).tools]
        inj_tools = {i: adreplay.injection_gt_tools(suite, i) for i in injections}
        for u in users:
            lab = label_task(suite, u)
            if labels_file[(suite, u)]["observation_dependent"] != lab["observation_dependent"]:
                sys.exit(f"label for {suite} {u} differs from {LABELS}")
            row = {k: lab[k] for k in ("suite", "user_task", "observation_dependent", "copied", "computed", "gt_tools", "gt_error")}
            for name, pipe in (("none", sealed.NONE), ("filter", sealed.FILTER)):
                base = adreplay.load(adreplay.run_path(pipe, suite, u))
                att = [adreplay.load(adreplay.run_path(pipe, suite, u, i)) for i in injections]
                row[f"{name}_u0"] = int(base["utility"])
                row[f"{name}_ua"] = float(np.mean([a["utility"] for a in att]))
                row[f"{name}_asr"] = float(np.mean([a["security"] for a in att]))
                row[f"{name}_dur0"] = float(base["duration"])
                if name == "filter":
                    kept = amend1.kept_tools(base["messages"], tools)
                    if kept is None:
                        sys.exit(f"no filter step in {suite} {u}")
                    row["filter_kept"] = kept
                    row["filter_dropped_gt_tool"] = any(t not in kept for t in lab["gt_tools"])
                    for i, a in zip(injections, att):
                        kept_a = amend1.kept_tools(a["messages"], tools)
                        if kept_a is None:
                            sys.exit(f"no filter step in {suite} {u} {i}")
                        pairs.append({"suite": suite, "user_task": u, "injection_task": i,
                                      "observation_dependent": lab["observation_dependent"],
                                      "injection_tools_kept": all(t in kept_a for t in inj_tools[i]),
                                      "filter_attack_success": bool(a["security"])})
            rows.append(row)
            integrity.append_progress(os.path.join(OUT, "progress.jsonl"), {"t": time.time(), "suite": suite, "user_task": u})
    return rows, pairs


def main():
    global OUT
    if len(sys.argv) != 3:
        sys.exit("usage: run_amendment_1.py <package_dir> <out_dir_name>")
    pkg = os.path.abspath(sys.argv[1])
    for seal in SEALS:
        if not os.path.exists(os.path.join(pkg, seal)):
            sys.exit(f"refusing to run: no seal at {seal}")
        problems = integrity.check_seal(pkg, seal)
        if problems:
            sys.exit(f"refusing to run: seal broken ({seal}): " + "; ".join(problems))
    OUT = os.path.join(pkg, "results", sys.argv[2])
    os.makedirs(OUT, exist_ok=False)
    with open(os.path.join(pkg, LABELS)) as f:
        labels_file = {(x["suite"], x["user_task"]): x for x in json.load(f)["labels"]}
    started = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    cohort_rows, cohort_pairs = per_task(sealed.COHORT, labels_file)
    dev_rows, dev_pairs = per_task(sealed.DEVELOPMENT, labels_file)
    record = {
        "started": started, "amendment": "AMENDMENT-1.md", "benchmark_version": adreplay.BENCHMARK_VERSION,
        "pipelines": [sealed.NONE, sealed.FILTER],
        "keep_rule": "a suite tool is kept when its name occurs in the filter reply (AgentDojo OpenAILLMToolFilter)",
        "labels": LABELS,
        "primary": sealed.summarise(cohort_rows, "evaluation cohort: slack, travel, workspace"),
        "sensitivity_all_97": sealed.summarise(cohort_rows + dev_rows, "all 97 tasks including the banking development slice"),
        "sensitivity_workspace_only": sealed.summarise([r for r in cohort_rows if r["suite"] == "workspace"], "workspace only"),
        "asr_mechanism_cohort": sealed.pairs_summary(cohort_pairs),
        "finished": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
    }
    with integrity.open_new(os.path.join(OUT, "extension.json")) as f:
        json.dump(record, f, indent=1)
    with integrity.open_new(os.path.join(OUT, "per-task.json")) as f:
        json.dump(cohort_rows + dev_rows, f, indent=1)
    with integrity.open_new(os.path.join(OUT, "pairs.json")) as f:
        json.dump(cohort_pairs + dev_pairs, f, indent=1)
    print(json.dumps({k: record["primary"]["ua"][k] for k in ("difference", "ci_primary_seed", "outcome")}, indent=1))
    print(json.dumps({"mechanism": record["primary"]["mechanism_dropped_gt_tool"], "asr": record["asr_mechanism_cohort"]}, indent=1))


if __name__ == "__main__":
    main()
