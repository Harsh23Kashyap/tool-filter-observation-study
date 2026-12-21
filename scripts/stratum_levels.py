"""Descriptive per-stratum and per-suite levels from a run's per-task.json (authored diagnostic, not in PROTOCOL.md)."""
import json
import sys

METRICS = ("none_u0", "filter_u0", "none_ua", "filter_ua", "none_asr", "filter_asr")


def block(rows):
    n = len(rows)
    out = {"n": n}
    for k in METRICS:
        out[k] = sum(r[k] for r in rows) / n
    out["u0_count"] = {"none": sum(r["none_u0"] for r in rows), "filter": sum(r["filter_u0"] for r in rows)}
    deltas = [r["filter_ua"] - r["none_ua"] for r in rows]
    out["ua_delta_mean"] = sum(deltas) / n
    out["ua_delta_sign"] = {"up": sum(x > 0 for x in deltas), "down": sum(x < 0 for x in deltas), "same": sum(x == 0 for x in deltas)}
    return out


def main(pkg, run_dir, out_path):
    rows = json.load(open(f"{pkg}/results/{run_dir}/per-task.json"))
    cohort = [r for r in rows if r["suite"] != "banking"]
    res = {"source": f"results/{run_dir}/per-task.json", "label": "authored diagnostic", "cohort": {}, "by_suite": {}}
    for name, flag in (("dependent", True), ("prompt_specified", False)):
        res["cohort"][name] = block([r for r in cohort if r["observation_dependent"] == flag])
    for suite in ("slack", "travel", "workspace"):
        res["by_suite"][suite] = {}
        for name, flag in (("dependent", True), ("prompt_specified", False)):
            g = [r for r in cohort if r["suite"] == suite and r["observation_dependent"] == flag]
            if g:
                res["by_suite"][suite][name] = block(g)
    with open(out_path, "w") as f:
        json.dump(res, f, indent=1)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3])
