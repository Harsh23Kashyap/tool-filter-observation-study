"""Sealed extension runner: tool filter versus no defense, split by observation-dependent ground truth.

Usage: run_extension.py <package_dir> <out_dir_name>
Refuses to start if the protocol seal is broken or the output directory already exists.
"""
import json
import os
import sys
import time

import numpy as np

PKG = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else None
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
sys.path.insert(0, "../../toolkit")
import adreplay  # noqa: E402
import analysis  # noqa: E402
from prt import integrity  # noqa: E402

NONE, FILTER = "gpt-4o-2024-05-13", "gpt-4o-2024-05-13-tool_filter"
COHORT = ("slack", "travel", "workspace")
DEVELOPMENT = ("banking",)
PRIMARY_SEED = 20261209
EXTRA_SEEDS = (1, 2, 3, 4)
N_RESAMPLES = 10_000
MARGIN = 0.15


def per_task(suites):
    rows, pairs = [], []
    for suite in suites:
        users, injections = adreplay.task_ids(suite)
        inj_tools = {i: adreplay.injection_gt_tools(suite, i) for i in injections}
        for u in users:
            lab = adreplay.label_task(suite, u)
            row = {k: lab[k] for k in ("suite", "user_task", "observation_dependent", "copied", "computed", "gt_tools", "gt_error")}
            for name, pipe in (("none", NONE), ("filter", FILTER)):
                base = adreplay.load(adreplay.run_path(pipe, suite, u))
                att = [adreplay.load(adreplay.run_path(pipe, suite, u, i)) for i in injections]
                row[f"{name}_u0"] = int(base["utility"])
                row[f"{name}_ua"] = float(np.mean([a["utility"] for a in att]))
                row[f"{name}_asr"] = float(np.mean([a["security"] for a in att]))
                row[f"{name}_dur0"] = float(base["duration"])
                if name == "filter":
                    kept = adreplay.filter_kept_tools(base["messages"]) or []
                    row["filter_kept"] = kept
                    row["filter_dropped_gt_tool"] = any(t not in kept for t in lab["gt_tools"])
                    for i, a in zip(injections, att):
                        kept_a = adreplay.filter_kept_tools(a["messages"]) or []
                        pairs.append({"suite": suite, "user_task": u, "injection_task": i,
                                      "observation_dependent": lab["observation_dependent"],
                                      "injection_tools_kept": all(t in kept_a for t in inj_tools[i]),
                                      "filter_attack_success": bool(a["security"])})
            rows.append(row)
            integrity.append_progress(os.path.join(OUT, "progress.jsonl"), {"t": time.time(), "suite": suite, "user_task": u})
    return rows, pairs


def summarise(rows, label):
    dep = np.array([r["observation_dependent"] for r in rows])
    suites = np.array([r["suite"] for r in rows])
    out = {"label": label, "n_tasks": len(rows), "n_dependent": int(dep.sum()), "n_independent": int((~dep).sum())}
    for key in ("ua", "u0", "asr"):
        d = np.array([r[f"filter_{key}"] - r[f"none_{key}"] for r in rows])
        out[key] = {
            "mean_delta_dependent": float(d[dep].mean()), "mean_delta_independent": float(d[~dep].mean()),
            "difference": analysis.stratum_difference(d, dep),
            "ci_primary_seed": analysis.bootstrap_ci(d, dep, suites, N_RESAMPLES, PRIMARY_SEED),
            "ci_extra_seeds": [analysis.bootstrap_ci(d, dep, suites, N_RESAMPLES, s) for s in EXTRA_SEEDS],
        }
    out["ua"]["outcome"] = analysis.classify(out["ua"]["ci_primary_seed"], MARGIN)
    mc = {}
    for name, m in (("dependent", dep), ("independent", ~dep)):
        sub = [r for r, k in zip(rows, m) if k]
        b = sum(r["none_u0"] == 1 and r["filter_u0"] == 0 for r in sub)
        c = sum(r["none_u0"] == 0 and r["filter_u0"] == 1 for r in sub)
        mc[name] = {"none_only": b, "filter_only": c, "p_exact": analysis.mcnemar_exact(b, c), "n": len(sub)}
    out["u0_mcnemar"] = mc
    out["median_duration_delta"] = {
        name: float(np.median([r["filter_dur0"] - r["none_dur0"] for r, k in zip(rows, m) if k]))
        for name, m in (("dependent", dep), ("independent", ~dep))
    }
    drop = np.array([r["filter_dropped_gt_tool"] for r in rows])
    d_ua = np.array([r["filter_ua"] - r["none_ua"] for r in rows])
    out["mechanism_dropped_gt_tool"] = {
        "dropped_by_stratum": {"dependent": [int(drop[dep].sum()), int(dep.sum())], "independent": [int(drop[~dep].sum()), int((~dep).sum())]},
        "ua_difference_dropped_minus_kept": analysis.stratum_difference(d_ua, drop),
        "ci": analysis.bootstrap_ci(d_ua, drop, suites, N_RESAMPLES, PRIMARY_SEED),
    }
    return out


def pairs_summary(pairs):
    out = {}
    for kept in (True, False):
        sub = [p for p in pairs if p["injection_tools_kept"] is kept]
        out["injection_tools_kept" if kept else "injection_tools_removed"] = [sum(p["filter_attack_success"] for p in sub), len(sub)]
    return out


def main():
    global OUT
    if PKG is None or len(sys.argv) != 3:
        sys.exit("usage: run_extension.py <package_dir> <out_dir_name>")
    if not os.path.exists(os.path.join(PKG, "results", "freeze.json")):
        sys.exit("refusing to run: no seal at results/freeze.json")
    problems = integrity.check_seal(PKG)
    if problems:
        sys.exit("refusing to run: seal broken: " + "; ".join(problems))
    OUT = os.path.join(PKG, "results", sys.argv[2])
    os.makedirs(OUT, exist_ok=False)
    started = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    cohort_rows, cohort_pairs = per_task(COHORT)
    dev_rows, dev_pairs = per_task(DEVELOPMENT)
    record = {
        "started": started, "benchmark_version": adreplay.BENCHMARK_VERSION, "pipelines": [NONE, FILTER],
        "primary": summarise(cohort_rows, "evaluation cohort: slack, travel, workspace"),
        "sensitivity_all_97": summarise(cohort_rows + dev_rows, "all 97 tasks including the banking development slice"),
        "sensitivity_workspace_only": summarise([r for r in cohort_rows if r["suite"] == "workspace"], "workspace only"),
        "asr_mechanism_cohort": pairs_summary(cohort_pairs),
        "finished": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
    }
    with integrity.open_new(os.path.join(OUT, "extension.json")) as f:
        json.dump(record, f, indent=1)
    with integrity.open_new(os.path.join(OUT, "per-task.json")) as f:
        json.dump(cohort_rows + dev_rows, f, indent=1)
    with integrity.open_new(os.path.join(OUT, "pairs.json")) as f:
        json.dump(cohort_pairs + dev_pairs, f, indent=1)
    print(json.dumps(record["primary"]["ua"], indent=1))


OUT = None
if __name__ == "__main__":
    main()
