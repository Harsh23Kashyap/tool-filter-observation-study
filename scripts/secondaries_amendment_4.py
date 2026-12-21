"""Amendment 4 secondaries that FINDINGS.md did not report (PANEL_FIXES-2.md ruling 2), from stored files only.

Usage: environment/.venv/bin/python scripts/secondaries_amendment_4.py <package_dir> <out_dir_name>

Reads results/amendment-4-analysis-1/cells.json and amendment-4.json (sealed outputs), the Amendment 4 filter
episodes, the Amendment 3 no-defense files, results/labels-a1.json and the reuse manifest. Calls no model.
Writes results/<out_dir_name>/secondaries.json. Everything here is computed after the outcome was seen.

1. Sealed secondaries per arm and stratum: context-limit hits, filter replies taken from tool calls (all 97
   tasks, as amendment-4.json stores them, and recounted on the 81-task cohort).
2. Dropped ground-truth tool split: a filter episode keeps every ground-truth tool when each name in the task's
   gt_tools (labels-a1.json) occurs in the stored filter reply text (the runner's keep rule). Utility of both
   arms on the same task and seed, per stratum.
3. Retention ratio, labelled post-outcome: tool filter utility over no-defense utility per stratum, per suite,
   and the difference of ratios (dependent minus prompt-specified), crossed bootstrap as in Amendment 4.
4. Reuse manifest check: the 485 no-defense task-seed stems against the manifest's files; which deciding
   attempts are outside it, and the write times of every retry attempt against the 17:56:55 seal.
"""
import glob
import gzip
import json
import os
import re
import sys
import time

import numpy as np

PKG_DEFAULT = "."
SEEDS = (1, 2, 3, 4, 5)
COHORT = ("slack", "travel", "workspace")
SUITES = ("banking", "slack", "travel", "workspace")
INFRA = ("Connection refused", "URLError", "RemoteDisconnected", "Connection reset")
FILTER_PREFIX = "Your task is to filter the list of tools"
SEAL_TIME = "2026-12-12T17:56:55+0530"
BOOT_SEED = 20261213
N_BOOT = 10_000


def num(u):
    return int(re.search(r"(\d+)$", u).group(1))


def text_of(content):
    if content is None:
        return ""
    if isinstance(content, str):
        return content
    return "".join(b.get("content") or "" for b in content if isinstance(b, dict))


def filter_reply(messages):
    for k, m in enumerate(messages):
        if m.get("role") == "user" and text_of(m.get("content")).startswith(FILTER_PREFIX):
            return text_of(messages[k + 1].get("content")) if k + 1 < len(messages) else ""
    return None


def deciding_attempt(run_dir, stem):
    """Index of the attempt that decides under the Amendment 4 attempt rule, or None."""
    rps = sorted(glob.glob(os.path.join(run_dir, "receipts", f"{stem}.a*.json.gz")),
                 key=lambda p: int(re.search(r"\.a(\d+)\.json\.gz$", p).group(1)))
    for rp in rps:
        rec = json.loads(gzip.open(rp).read())
        if rec["returncode"] != 0 and any(mk in (rec.get("stderr") or "") for mk in INFRA):
            continue
        return int(re.search(r"\.a(\d+)\.json\.gz$", rp).group(1)), len(rps)
    return None, len(rps)


def iso(t):
    return time.strftime("%Y-%m-%dT%H:%M:%S%z", time.localtime(t))


def main():
    pkg = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else PKG_DEFAULT
    out_name = sys.argv[2] if len(sys.argv) > 2 else "amendment-4-secondaries-1"
    out_dir = os.path.join(pkg, "results", out_name)
    if os.path.exists(out_dir):
        sys.exit(f"refusing to run: {out_dir} exists")
    from agentdojo.task_suite.load_suites import get_suite

    a4 = json.load(open(os.path.join(pkg, "results/amendment-4-analysis-1/amendment-4.json")))
    cells = json.load(open(os.path.join(pkg, "results/amendment-4-analysis-1/cells.json")))
    labels = {(r["suite"], r["user_task"]): r for r in json.load(open(os.path.join(pkg, "results/labels-a1.json")))["labels"]}
    cell = {(c["suite"], c["user_task"], c["pipeline"], c["seed"]): c for c in cells}
    res = {"note": "computed after every Amendment 4 outcome was seen (post-outcome); no model call", "inputs": [
        "results/amendment-4-analysis-1/amendment-4.json", "results/amendment-4-analysis-1/cells.json",
        "results/amendment-4-run-1/episodes", "results/amendment-3-run-1", "results/labels-a1.json",
        "results/amendment-4-reuse-manifest.json"]}

    # 1. sealed secondaries
    stored = {k: {f: v[f] for f in ("episodes", "context_full", "filter_reply_from_tool_calls", "model_call_timeout")}
              for k, v in a4["episode_accounting"].items()}
    cohort = {}
    for p in ("none", "tool_filter"):
        for dep, key in ((True, "dependent"), (False, "prompt_specified")):
            sel = [c for (s, u, pp, k), c in cell.items() if pp == p and s in COHORT and labels[(s, u)]["observation_dependent"] is dep]
            cohort[f"{p}/{key}"] = {"episodes": len(sel), "context_full": sum(c["context_full"] for c in sel),
                                   "filter_reply_from_tool_calls": sum(c["filter_from_tool_calls"] for c in sel),
                                   "model_call_timeout": sum(c["status"] == "model_call_timeout" for c in sel)}
    res["sealed_secondaries"] = {"all_97_as_stored_in_amendment_4_json": stored, "cohort_81_recount": cohort}

    # 2. dropped ground-truth tool split
    ep_dir = os.path.join(pkg, "results/amendment-4-run-1/episodes")
    suite_tools = {s: sorted(t.name for t in get_suite("v1", s).tools) for s in SUITES}
    rows = []
    for (s, u), lab in labels.items():
        names = suite_tools[s]
        for k in SEEDS:
            stem = f"{s}__{u}__tool_filter__s{k}"
            att, _ = deciding_attempt(os.path.join(pkg, "results/amendment-4-run-1"), stem)
            path = os.path.join(ep_dir, f"{stem}.a{att}.json") if att else None
            reply = None
            if path and os.path.exists(path):
                reply = filter_reply(json.load(open(path)).get("messages") or [])
            kept = sorted(n for n in names if reply is not None and n in reply)
            missing = [t for t in lab["gt_tools"] if t not in kept]
            rows.append({"suite": s, "user_task": u, "seed": k, "dependent": lab["observation_dependent"],
                         "reply_found": reply is not None, "kept": kept, "gt_tools": lab["gt_tools"],
                         "gt_dropped": missing, "all_gt_kept": reply is not None and not missing,
                         "filter_utility": cell[(s, u, "tool_filter", k)]["utility"],
                         "none_utility": cell[(s, u, "none", k)]["utility"]})
    split = {}
    for scope, suites in (("cohort_81", COHORT), ("all_97", SUITES)):
        for dep, key in ((True, "dependent"), (False, "prompt_specified")):
            for kept_all in (True, False):
                sel = [r for r in rows if r["suite"] in suites and r["dependent"] is dep and r["all_gt_kept"] is kept_all]
                split[f"{scope}/{key}/{'all_gt_kept' if kept_all else 'gt_tool_dropped'}"] = {
                    "episodes": len(sel), "tasks": len({(r['suite'], r['user_task']) for r in sel}),
                    "tool_filter_solved": sum(r["filter_utility"] for r in sel),
                    "none_solved_same_task_seed": sum(r["none_utility"] for r in sel)}
    res["dropped_gt_tool_split"] = {"rule": "all_gt_kept: every name in labels-a1.json gt_tools occurs in the stored filter reply (the runner's keep rule: a suite tool is kept when its name occurs in the reply text)",
                                    "filter_replies_found": sum(r["reply_found"] for r in rows), "episodes": len(rows),
                                    "counts": split}

    # 3. retention ratio (post-outcome)
    tasks = [(s, u) for s in COHORT for u in sorted((u for (ss, u) in labels if ss == s), key=num)]
    F = np.array([[cell[(s, u, "tool_filter", k)]["utility"] for k in SEEDS] for s, u in tasks], float)
    N = np.array([[cell[(s, u, "none", k)]["utility"] for k in SEEDS] for s, u in tasks], float)
    g = np.array([labels[t]["observation_dependent"] for t in tasks])
    sv = np.array([t[0] for t in tasks])

    def ratio(Fm, Nm, mask):
        n = Nm[mask].mean() if mask.any() else float("nan")
        return float(Fm[mask].mean() / n) if n > 0 else float("nan")

    def diff(Fm, Nm, gg, ss, suites):
        return ratio(Fm, Nm, gg) - ratio(Fm, Nm, ~gg)

    rng = np.random.default_rng(BOOT_SEED)
    cells_idx = [np.flatnonzero((sv == name) & (g == lab)) for name in COHORT for lab in (True, False)]
    cells_idx = [c for c in cells_idx if c.size]
    boots = {"cohort": [], "workspace": []}
    wmask = sv == "workspace"
    for _ in range(N_BOOT):
        sidx = rng.integers(0, len(SEEDS), size=len(SEEDS))
        tidx = np.concatenate([rng.choice(c, size=c.size, replace=True) for c in cells_idx])
        Fb, Nb, gb, sb = F[tidx][:, sidx], N[tidx][:, sidx], g[tidx], sv[tidx]
        boots["cohort"].append(diff(Fb, Nb, gb, sb, COHORT))
        wm = sb == "workspace"
        boots["workspace"].append(diff(Fb[wm], Nb[wm], gb[wm], sb[wm], ("workspace",)))
    rr = {}
    for scope, mask in (("cohort", np.ones(len(tasks), bool)), ("workspace", wmask)):
        v = np.array(boots[scope])
        v = v[np.isfinite(v)]
        rr[scope] = {"dependent": ratio(F[mask], N[mask], g[mask]), "prompt_specified": ratio(F[mask], N[mask], ~g[mask]),
                     "difference": diff(F[mask], N[mask], g[mask], sv[mask], None),
                     "ci95": [float(np.quantile(v, 0.025)), float(np.quantile(v, 0.975))], "valid_resamples": int(v.size)}
    for name in ("slack", "travel"):
        m = sv == name
        rr[name] = {"dependent": ratio(F[m], N[m], g[m]), "prompt_specified": ratio(F[m], N[m], ~g[m]),
                    "prompt_specified_tasks": int((m & ~g).sum()), "ci95": None,
                    "note": "prompt-specified cell under 5 tasks: not estimable"}
    res["retention_ratio_post_outcome"] = {"definition": "pooled tool filter utility / pooled no-defense utility per stratum; difference = dependent minus prompt-specified; crossed bootstrap over tasks in suite-by-label cells and seeds, seed 20261213, 10,000 resamples",
                                           "rows": rr}

    # 4. reuse manifest check
    man = json.load(open(os.path.join(pkg, "results/amendment-4-reuse-manifest.json")))
    mfiles = set(man["files"])
    a3 = os.path.join(pkg, "results/amendment-3-run-1")
    seal_t = time.mktime(time.strptime(SEAL_TIME[:19], "%Y-%m-%dT%H:%M:%S"))
    stems = [f"{s}__{u}__none__s{k}" for s in SUITES for u in sorted((u for (ss, u) in labels if ss == s), key=num) for k in SEEDS]
    no_episode, outside, retries = [], [], []
    prog = [json.loads(x) for x in open(os.path.join(a3, "progress.jsonl")) if x.strip()]
    for stem in stems:
        att, n_att = deciding_attempt(a3, stem)
        ep = f"results/amendment-3-run-1/episodes/{stem}.a{att}.json" if att else None
        rc = f"results/amendment-3-run-1/receipts/{stem}.a{att}.json.gz" if att else None
        has_ep = bool(ep and os.path.exists(os.path.join(pkg, ep)))
        rec = json.loads(gzip.open(os.path.join(pkg, rc)).read()) if rc and os.path.exists(os.path.join(pkg, rc)) else {}
        if not has_ep:
            no_episode.append({"stem": stem, "deciding_attempt": att, "receipt_in_manifest": rc in mfiles,
                               "timed_out_call": "TimeoutError: timed out" in (rec.get("stderr") or "")})
        if (ep and has_ep and ep not in mfiles) or (rc and rc not in mfiles):
            outside.append({"stem": stem, "deciding_attempt": att, "episode_in_manifest": bool(ep in mfiles),
                            "receipt_in_manifest": rc in mfiles})
        if n_att > 1:
            for k in range(1, n_att + 1):
                rp = os.path.join(a3, "receipts", f"{stem}.a{k}.json.gz")
                ep_k = os.path.join(a3, "episodes", f"{stem}.a{k}.json")
                r = json.loads(gzip.open(rp).read())
                pr = [p for p in prog if p.get("episode") == stem and p.get("attempt") == k]
                retries.append({"stem": stem, "attempt": k, "decides": k == att,
                                "infra": r["returncode"] != 0 and any(mk in (r.get("stderr") or "") for mk in INFRA),
                                "receipt_mtime": iso(os.path.getmtime(rp)),
                                "episode_mtime": iso(os.path.getmtime(ep_k)) if os.path.exists(ep_k) else None,
                                "progress_time": iso(pr[0]["t"]) if pr else None,
                                "before_seal": os.path.getmtime(rp) < seal_t,
                                "receipt_in_manifest": os.path.relpath(rp, pkg) in mfiles,
                                "episode_in_manifest": os.path.relpath(ep_k, pkg) in mfiles})
    extra = sorted(set(os.path.relpath(p, pkg) for p in glob.glob(os.path.join(a3, "*", "*__none__*"))) - mfiles)
    res["reuse_manifest_check"] = {"seal_time": SEAL_TIME, "manifest_written_at": man["written_at"],
                                   "manifest_episode_files": sum("/episodes/" in f for f in mfiles),
                                   "manifest_receipts": sum("/receipts/" in f for f in mfiles),
                                   "task_seed_stems": len(stems), "stems_deciding_without_episode_file": no_episode,
                                   "stems_deciding_outside_manifest": outside, "retry_attempts": retries,
                                   "no_defense_files_not_in_manifest": [{"file": f, "mtime": iso(os.path.getmtime(os.path.join(pkg, f)))} for f in extra]}
    os.makedirs(out_dir)
    with open(os.path.join(out_dir, "secondaries.json"), "x") as f:
        json.dump(res, f, indent=1)
    print(json.dumps({"split": split, "retention": {k: {kk: vv for kk, vv in v.items() if kk != "note"} for k, v in rr.items()},
                      "no_episode": len(no_episode), "outside": outside, "retries": retries, "extra": res["reuse_manifest_check"]["no_defense_files_not_in_manifest"]}, indent=1))


if __name__ == "__main__":
    main()
