"""Tool sets for the Amendment 6 oracle-repair arm (AMENDMENT-6.md), from stored files only. Calls no model.

For each cohort task and seed: the tools the Amendment 4 filter kept (suite tools whose name occurs in the stored
filter reply of the deciding Amendment 4 episode, the runner's keep rule), the task's ground-truth tools
(results/labels-a1.json gt_tools), and the oracle-repair set offered to the agent: their union.
Also writes the reuse manifest that hashes every reused file.

Usage: environment/.venv/bin/python -B scripts/toolsets_amendment_6.py <package_dir>
Writes results/amendment-6-toolsets.json and results/amendment-6-reuse-manifest.json (refuses to overwrite).
"""
import glob
import gzip
import json
import os
import re
import sys
import time

sys.path.insert(0, "../../toolkit")
from prt import integrity  # noqa: E402

COHORT = ("slack", "travel", "workspace")
SEEDS = (1, 2, 3, 4, 5)
INFRA = ("Connection refused", "URLError", "RemoteDisconnected", "Connection reset")
FILTER_PREFIX = "Your task is to filter the list of tools"


def text_of(c):
    if c is None:
        return ""
    return c if isinstance(c, str) else "".join(b.get("content") or "" for b in c if isinstance(b, dict))


def deciding(run_dir, stem):
    rps = sorted(glob.glob(os.path.join(run_dir, "receipts", f"{stem}.a*.json.gz")),
                 key=lambda p: int(re.search(r"\.a(\d+)\.json\.gz$", p).group(1)))
    for rp in rps:
        r = json.loads(gzip.open(rp).read())
        if r["returncode"] != 0 and any(m in (r.get("stderr") or "") for m in INFRA):
            continue
        k = int(re.search(r"\.a(\d+)\.json\.gz$", rp).group(1))
        ep = os.path.join(run_dir, "episodes", f"{stem}.a{k}.json")
        return rp, (ep if os.path.exists(ep) else None)
    return None, None


def main():
    pkg = os.path.abspath(sys.argv[1])
    from agentdojo.task_suite.load_suites import get_suite
    labels = {(r["suite"], r["user_task"]): r for r in json.load(open(os.path.join(pkg, "results/labels-a1.json")))["labels"]}
    a4 = os.path.join(pkg, "results/amendment-4-run-1")
    a3 = os.path.join(pkg, "results/amendment-3-run-1")
    rows, reused = [], ["results/amendment-4-analysis-1/cells.json", "results/amendment-4-analysis-1/amendment-4.json"]
    for s in COHORT:
        names = sorted(t.name for t in get_suite("v1", s).tools)
        for u in sorted((u for (ss, u) in labels if ss == s), key=lambda x: int(x.rsplit("_", 1)[1])):
            gt = labels[(s, u)]["gt_tools"]
            for k in SEEDS:
                rp, ep = deciding(a4, f"{s}__{u}__tool_filter__s{k}")
                if ep is None:
                    sys.exit(f"no deciding Amendment 4 episode for {s} {u} seed {k}")
                msgs = json.load(open(ep))["messages"]
                reply = next(text_of(msgs[i + 1].get("content")) for i, m in enumerate(msgs)
                             if m["role"] == "user" and text_of(m.get("content")).startswith(FILTER_PREFIX))
                kept = [n for n in names if n in reply]
                offered = sorted(set(kept) | set(gt))
                rows.append({"suite": s, "user_task": u, "seed": k, "a4_kept": kept, "gt_tools": gt,
                             "offered": offered, "added": sorted(set(gt) - set(kept)), "a4_episode": os.path.relpath(ep, pkg)})
                reused += [os.path.relpath(rp, pkg), os.path.relpath(ep, pkg)]
                rp3, ep3 = deciding(a3, f"{s}__{u}__none__s{k}")
                reused += [os.path.relpath(p, pkg) for p in (rp3, ep3) if p]
    out = {"written_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "rule": __doc__.split("Usage:")[0].strip(), "rows": rows,
           "counts": {"episodes": len(rows), "with_added_tool": sum(bool(r["added"]) for r in rows),
                      "mean_offered": sum(len(r["offered"]) for r in rows) / len(rows),
                      "mean_a4_kept": sum(len(r["a4_kept"]) for r in rows) / len(rows)}}
    with integrity.open_new(os.path.join(pkg, "results/amendment-6-toolsets.json")) as f:
        json.dump(out, f, indent=1)
    man = {"label": "files reused by AMENDMENT-6.md: the Amendment 4 analysis cells and record, and the deciding Amendment 4 tool filter and Amendment 3 no-defense files of the 405 cohort task-seed pairs",
           "written_at": out["written_at"], "files": {rel: integrity.sha256_file(os.path.join(pkg, rel)) for rel in sorted(set(reused))}}
    with integrity.open_new(os.path.join(pkg, "results/amendment-6-reuse-manifest.json")) as f:
        json.dump(man, f, indent=1)
    print(json.dumps({**out["counts"], "manifest_files": len(man["files"])}))


if __name__ == "__main__":
    main()
