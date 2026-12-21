"""Post-outcome counts on the Amendment 6 cells: arm totals, the 290/115 split and
pair-level agreement in the 115 same-treatment replicate pairs.

Usage: python3 scripts/replicate_amendment_6.py <package> <out.json>
Reads results/amendment-6-analysis-1/cells.json only. No resampling.
"""
import collections
import hashlib
import json
import pathlib
import sys

ARMS = ("none", "tool_filter", "oracle_repair")


def totals(rows):
    return {arm: sum(r[arm] for r in rows) for arm in ARMS}


def main(pkg, out):
    src = pathlib.Path(pkg) / "results/amendment-6-analysis-1/cells.json"
    raw = src.read_bytes()
    cells = json.loads(raw)
    added = [r for r in cells if r["added_tool"]]
    same = [r for r in cells if not r["added_tool"]]
    pairs = collections.Counter(f"{r['tool_filter']}{r['oracle_repair']}" for r in same)
    none_vs_oracle = collections.Counter(f"{r['none']}{r['oracle_repair']}" for r in cells)
    record = {
        "label": "authored diagnostic, post-outcome: counts behind the Amendment 6 levels and agreement in the same-treatment replicate",
        "input": str(src.relative_to(pkg)),
        "input_sha256": hashlib.sha256(raw).hexdigest(),
        "pairs": len(cells),
        "solved_all": totals(cells),
        "pairs_with_added_tool": {"pairs": len(added), "solved": totals(added)},
        "pairs_without_added_tool": {
            "pairs": len(same),
            "solved": totals(same),
            "restriction_vs_oracle_repair_cells": dict(sorted(pairs.items())),
            "same_outcome": pairs["00"] + pairs["11"],
        },
        "none_vs_oracle_repair_cells_all": dict(sorted(none_vs_oracle.items())),
        "cell_key": "first digit restriction (or none), second digit oracle repair; 1 = solved",
    }
    pathlib.Path(out).parent.mkdir(parents=True, exist_ok=True)
    pathlib.Path(out).write_text(json.dumps(record, indent=1) + "\n")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
