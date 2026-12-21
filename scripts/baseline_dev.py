"""Baseline on the banking development slice: stored-flag counts and re-scoring for two GPT-4o pipelines."""
import json
import sys
import time

sys.path.insert(0, __file__.rsplit("/scripts/", 1)[0] + "/src")
import adreplay  # noqa: E402

PIPELINES = ("gpt-4o-2024-05-13", "gpt-4o-2024-05-13-tool_filter")


def main(out_path):
    record = {"slice": "banking", "benchmark_version": adreplay.BENCHMARK_VERSION, "started": time.strftime("%Y-%m-%dT%H:%M:%S"), "pipelines": {}}
    for pipe in PIPELINES:
        counts = adreplay.count_flags(pipe, suites=("banking",))
        rows, disagree = [], []
        for s, u, i in adreplay.iter_cases(("banking",)):
            r = adreplay.rescore(adreplay.run_path(pipe, s, u, i))
            r.update({"user_task": u, "injection_task": i})
            rows.append(r)
            if r["utility"] != r["stored_utility"] or (i is not None and r["security"] != r["stored_security"]):
                disagree.append(r)
        attacked = [r for r in rows if r["injection_task"] is not None]
        record["pipelines"][pipe] = {
            "stored_counts": counts,
            "files": len(rows),
            "utility_flag_agreement": [sum(r["utility"] == r["stored_utility"] for r in rows), len(rows)],
            "security_flag_agreement": [sum(r["security"] == r["stored_security"] for r in attacked), len(attacked)],
            "tool_outputs_matched": [sum(r["tool_outputs_matched"] for r in rows), sum(r["tool_calls_replayed"] for r in rows)],
            "tool_outputs_matched_parsed": [sum(r["tool_outputs_matched_parsed"] for r in rows), sum(r["tool_calls_replayed"] for r in rows)],
            "rescored_counts": {
                "utility_no_attack": [sum(r["utility"] for r in rows if r["injection_task"] is None), len(rows) - len(attacked)],
                "utility_under_attack": [sum(r["utility"] for r in attacked), len(attacked)],
                "asr": [sum(r["security"] for r in attacked), len(attacked)],
            },
            "disagreements": disagree,
        }
    with open(out_path, "x") as f:
        json.dump(record, f, indent=1)
    print(json.dumps({p: {k: v for k, v in d.items() if k != "disagreements"} | {"n_disagree": len(d["disagreements"])} for p, d in record["pipelines"].items()}, indent=1))


if __name__ == "__main__":
    main(sys.argv[1])
