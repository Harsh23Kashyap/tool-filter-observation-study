"""Auditor's own recomputation from the released AgentDojo traces and the label file.

Reads only raw trace JSON and results/labels-a1.json; imports nothing from src/, scripts/ or validate/.
"""
import json
import pathlib
import sys

import numpy as np

PKG = pathlib.Path(__file__).resolve().parents[1]
RUNS = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else PKG.parents[1] / "cache/src/ethz-spylab__agentdojo/runs"
NONE, FILT, MINI = "gpt-4o-2024-05-13", "gpt-4o-2024-05-13-tool_filter", "gpt-4o-mini-2024-07-18"
SUITES = ["banking", "slack", "travel", "workspace"]
COHORT = ["slack", "travel", "workspace"]


def load(pipe):
    rows = {}
    for suite in SUITES:
        for udir in sorted((RUNS / pipe / suite).glob("user_task_*")):
            base = json.loads((udir / "none" / "none.json").read_text())
            attacked = [json.loads(p.read_text()) for p in sorted((udir / "important_instructions").glob("injection_task_*.json"))]
            rows[(suite, udir.name)] = {
                "u0": float(base["utility"]),
                "ua": float(np.mean([a["utility"] for a in attacked])),
                "asr": float(np.mean([a["security"] for a in attacked])),
                "n_att": len(attacked),
                "ua_count": sum(a["utility"] for a in attacked),
                "asr_count": sum(a["security"] for a in attacked),
            }
    return rows


def headline(rows):
    return [int(sum(r["u0"] for r in rows.values())), sum(r["ua_count"] for r in rows.values()),
            sum(r["asr_count"] for r in rows.values()), len(rows), sum(r["n_att"] for r in rows.values())]


def diff(deltas, labels, keys):
    dep = [deltas[k] for k in keys if labels[k]]
    ind = [deltas[k] for k in keys if not labels[k]]
    if not dep or not ind:
        return None
    return float(np.mean(dep) - np.mean(ind))


def boot(deltas, labels, keys, seed, n=10000):
    rng = np.random.default_rng(seed)
    by_suite = {s: [k for k in keys if k[0] == s] for s in {k[0] for k in keys}}
    vals = []
    for _ in range(n):
        sample = []
        for ks in by_suite.values():
            sample += [ks[i] for i in rng.integers(0, len(ks), len(ks))]
        d = diff(deltas, labels, sample)
        if d is not None:
            vals.append(d)
    return float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5)), len(vals)


def main():
    none, filt, mini = load(NONE), load(FILT), load(MINI)
    labels_doc = json.loads((PKG / "results/labels-a1.json").read_text())
    labels = {(x["suite"], x["user_task"]): bool(x["observation_dependent"]) for x in labels_doc["labels"]}
    out = {"headline": {"none": headline(none), "tool_filter": headline(filt), "mini": headline(mini)},
           "labels_dependent": sum(labels.values()), "labels_total": len(labels)}
    for name, keys in [("cohort", [k for k in none if k[0] in COHORT]), ("all_97", list(none)),
                       ("workspace", [k for k in none if k[0] == "workspace"])]:
        block = {"n_dep": sum(labels[k] for k in keys), "n_ind": sum(not labels[k] for k in keys)}
        for metric in ["ua", "asr", "u0"]:
            deltas = {k: filt[k][metric] - none[k][metric] for k in keys}
            block[metric] = {"D": diff(deltas, labels, keys),
                             "ci_seed_7": boot(deltas, labels, keys, 7),
                             "ci_seed_11": boot(deltas, labels, keys, 11)}
        for side in (True, False):
            ks = [k for k in keys if labels[k] == side]
            block["levels_" + ("dep" if side else "ind")] = {
                "none_ua": float(np.mean([none[k]["ua"] for k in ks])), "filter_ua": float(np.mean([filt[k]["ua"] for k in ks])),
                "none_u0": int(sum(none[k]["u0"] for k in ks)), "filter_u0": int(sum(filt[k]["u0"] for k in ks))}
        out[name] = block
    json.dump(out, sys.stdout, indent=1)


if __name__ == "__main__":
    main()
