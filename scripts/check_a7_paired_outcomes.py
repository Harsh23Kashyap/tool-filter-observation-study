"""Summarize paired A7 outcomes from saved cells without running a model."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def summarize(cells):
    keys = [(r["suite"], r["user_task"], r["seed"]) for r in cells]
    if len(set(keys)) != len(keys):
        raise ValueError("duplicate task-seed pair")
    delta = []
    for row in cells:
        a, b = row["oracle_replicate"], row["placebo"]
        if a not in (0, 1) or b not in (0, 1):
            raise ValueError("utility must be binary")
        delta.append(a - b)
    if not delta:
        raise ValueError("no pairs")
    return {"pairs": len(delta), "tasks": len({k[:2] for k in keys}),
            "oracle_only": delta.count(1), "placebo_only": delta.count(-1),
            "ties": delta.count(0), "paired_difference": sum(delta) / len(delta)}


def main():
    directory = ROOT / "results/amendment-7-analysis-1"
    result = summarize(json.loads((directory / "cells.json").read_text()))
    report = json.loads((directory / "amendment-7.json").read_text())
    if abs(result["paired_difference"] - report["primary_oracle_minus_placebo"]["value"]) > 1e-12:
        raise SystemExit("saved primary point differs from paired cells")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
