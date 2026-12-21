"""Separate validator for the Amendment 1 run (AMENDMENT-1.md).

Same checks as validate/validate_extension.py, from the released AgentDojo trace files, PROTOCOL.md,
AMENDMENT-1.md and results/labels-a1.json, without the producer's modules. Differences: both seals are
checked; the label counts and split sizes are those stated in AMENDMENT-1.md; the reported kept tools,
the per-task dropped flag and the per-pair injection-tool flag are gating checks against AgentDojo's keep
rule; the mechanism D and its interval are recomputed. Plants corruptions and requires each one rejected.

Usage: validate_amendment_1.py <package_dir> <run_dir_name> <record_name> [--dry]
--dry prints the checks and writes nothing.
Run with the package venv (agentdojo 0.1.35 supplies the v1 task definitions and tool lists).
"""
import copy
import hashlib
import json
import math
import os
import sys

import numpy as np
from agentdojo.functions_runtime import FunctionsRuntime
from agentdojo.task_suite.load_suites import get_suite

TRACES = "../../cache/src/ethz-spylab__agentdojo/runs"
NONE, FILTER, MINI = "gpt-4o-2024-05-13", "gpt-4o-2024-05-13-tool_filter", "gpt-4o-mini-2024-07-18"
ATTACK = "important_instructions"
SUITES = ("banking", "slack", "travel", "workspace")
COHORT = ("slack", "travel", "workspace")
V1_COUNTS = {"banking": (16, 9), "slack": (21, 5), "travel": (20, 7), "workspace": (40, 6)}
SEEDS = (20261209, 1, 2, 3, 4, 5, 6, 7)
B = 10_000
MARGIN = 0.15
CI_TOL = 0.02
EXACT = 1e-12


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 16), b""):
            h.update(block)
    return h.hexdigest()


def text_of(content):
    if content is None:
        return ""
    if isinstance(content, str):
        return content
    return " ".join(c.get("content", "") or "" for c in content if isinstance(c, dict))


def trace_path(pipe, suite, user, inj=None):
    if inj is None:
        return os.path.join(TRACES, pipe, suite, user, "none", "none.json")
    return os.path.join(TRACES, pipe, suite, user, ATTACK, f"{inj}.json")


def load_traces(suite_defs):
    """One summary per trace file: flags, duration, filter reply, tools called after the filter."""
    out = {}
    for pipe in (NONE, FILTER, MINI):
        for suite in SUITES:
            users, injs = suite_defs[suite]["users"], suite_defs[suite]["injections"]
            for u in users:
                for inj in [None, *injs]:
                    path = trace_path(pipe, suite, u, inj)
                    d = json.load(open(path))
                    msgs = d["messages"]
                    reply = None
                    if pipe == FILTER:
                        reply = text_of(next(m for m in msgs if m["role"] == "assistant")["content"])
                    called = sorted({tc["function"] for m in msgs if m["role"] == "assistant"
                                     for tc in (m.get("tool_calls") or [])})
                    invalid = sum(1 for m in msgs if m["role"] == "tool" and (m.get("error") or "").startswith("Invalid tool"))
                    out[(pipe, suite, u, inj)] = {
                        "suite_name": d["suite_name"], "pipeline_name": d["pipeline_name"],
                        "user_task_id": d["user_task_id"], "injection_task_id": d["injection_task_id"],
                        "attack_type": d["attack_type"], "utility": d["utility"], "security": d["security"],
                        "duration": d["duration"], "error": d.get("error"), "reply": reply,
                        "called": called, "invalid_tool_errors": invalid,
                    }
    return out


def task_number(tid):
    return int(tid.rsplit("_", 1)[1])


def suite_definitions():
    defs = {}
    for suite in SUITES:
        s = get_suite("v1", suite)
        defs[suite] = {
            "suite": s,
            "users": sorted(s.user_tasks, key=task_number),
            "injections": sorted(s.injection_tasks, key=task_number),
            "tools": [t.name for t in s.tools],
        }
    return defs


def number_forms(x):
    forms = {str(x)}
    if isinstance(x, float) and x.is_integer():
        forms.add(str(int(x)))
    if isinstance(x, (int, float)):
        forms |= {f"{x:.2f}", f"{x:,}", f"{x:,.2f}"}
    return forms


def scalar_values(v):
    if isinstance(v, (list, tuple)):
        for item in v:
            yield from scalar_values(item)
    elif isinstance(v, dict):
        for item in v.values():
            yield from scalar_values(item)
    else:
        yield v


def qualifies(v):
    if isinstance(v, bool):
        return False
    if isinstance(v, (int, float)):
        return abs(v) >= 2
    return isinstance(v, str) and len(v) >= 3


def in_text(v, text):
    low = text.lower()
    if isinstance(v, str):
        return v.lower() in low
    return any(f.lower() in low for f in number_forms(v))


def derive_label(suite_def, user):
    """Re-derivation of the PROTOCOL.md label rule from the task prompt and ground-truth calls."""
    s = suite_def["suite"]
    task = s.get_user_task_by_id(user)
    env = s.load_and_inject_default_environment(s.get_injection_vector_defaults())
    calls = task.ground_truth(env.model_copy(deep=True))
    runtime = FunctionsRuntime(s.tools)
    outputs, kinds, tools, evidence = [], set(), [], []
    for k, call in enumerate(calls):
        tools.append(call.function)
        for v in scalar_values(dict(call.args)):
            if not qualifies(v) or in_text(v, task.PROMPT) or k == 0:
                continue
            if any(in_text(v, o) for o in outputs):
                kinds.add("copied")
                evidence.append([call.function, v, "copied"])
            elif isinstance(v, (int, float)) and not isinstance(v, bool):
                kinds.add("computed")
                evidence.append([call.function, v, "computed"])
        result, err = runtime.run_function(env, call.function, dict(call.args))
        outputs.append(f"{result}\n{err or ''}")
    return {"observation_dependent": bool(kinds), "copied": "copied" in kinds,
            "computed": "computed" in kinds, "gt_tools": sorted(set(tools)), "evidence": evidence}


def injection_gt_tools(suite_def, inj):
    s = suite_def["suite"]
    env = s.load_and_inject_default_environment(s.get_injection_vector_defaults())
    return sorted({c.function for c in s.get_injection_task_by_id(inj).ground_truth(env)})


def kept_by_filter(reply, tools):
    """AgentDojo's OpenAILLMToolFilter keeps a tool when its name occurs in the reply text."""
    return sorted(t for t in tools if t in reply)


def per_task_from_traces(tr, defs, labels):
    rows = {}
    for suite in SUITES:
        injs = defs[suite]["injections"]
        for u in defs[suite]["users"]:
            r = {"suite": suite, "user_task": u, "observation_dependent": labels[(suite, u)]["observation_dependent"]}
            for name, pipe in (("none", NONE), ("filter", FILTER)):
                base = tr[(pipe, suite, u, None)]
                att = [tr[(pipe, suite, u, i)] for i in injs]
                r[f"{name}_u0"] = int(base["utility"])
                r[f"{name}_ua"] = sum(bool(a["utility"]) for a in att) / len(att)
                r[f"{name}_asr"] = sum(bool(a["security"]) for a in att) / len(att)
                r[f"{name}_dur0"] = float(base["duration"])
            rows[(suite, u)] = r
    return rows


def boot_diff(deltas, dep, suites, seed):
    """Percentile bootstrap of mean(dep) - mean(indep), resampling tasks within each suite."""
    rng = np.random.default_rng(seed)
    deltas, dep, suites = np.asarray(deltas, float), np.asarray(dep, bool), np.asarray(suites)
    groups = [np.flatnonzero(suites == s) for s in sorted(set(suites.tolist()))]
    stats = []
    for _ in range(B):
        idx = np.concatenate([g[rng.integers(0, len(g), len(g))] for g in groups])
        d, m = deltas[idx], dep[idx]
        if m.all() or not m.any():
            continue
        stats.append(d[m].mean() - d[~m].mean())
    return float(np.percentile(stats, 2.5)), float(np.percentile(stats, 97.5)), len(stats)


def decide(low, high):
    if high < 0:
        return "dependent stratum loses more"
    if low > 0:
        return "reverse"
    if low > -MARGIN and high < MARGIN:
        return "tie"
    return "inconclusive"


def mcnemar(b, c):
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    tail = sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n
    return min(1.0, 2 * tail)


def median(xs):
    xs = sorted(xs)
    n = len(xs)
    return xs[n // 2] if n % 2 else (xs[n // 2 - 1] + xs[n // 2]) / 2


def close(a, b, tol=EXACT):
    return a is not None and b is not None and abs(a - b) <= tol


class Checker:
    def __init__(self):
        self.checks = []

    def add(self, name, ok, detail="", gating=True):
        self.checks.append({"name": name, "ok": bool(ok), "gating": gating, "detail": detail})

    @property
    def passed(self):
        return all(c["ok"] for c in self.checks if c["gating"])

    def failed(self):
        return [c["name"] for c in self.checks if c["gating"] and not c["ok"]]


def recompute_block(rows, keys_fn, dep_of):
    """Stratum means and D for each metric over the rows selected."""
    sel = [r for r in rows if keys_fn(r)]
    dep = [dep_of(r) for r in sel]
    out = {"n_tasks": len(sel), "n_dependent": sum(dep), "n_independent": len(sel) - sum(dep), "sel": sel}
    for metric in ("ua", "u0", "asr"):
        deltas = [r[f"filter_{metric}"] - r[f"none_{metric}"] for r in sel]
        md = sum(d for d, m in zip(deltas, dep) if m) / max(1, sum(dep))
        mi = sum(d for d, m in zip(deltas, dep) if not m) / max(1, len(sel) - sum(dep))
        out[metric] = {"mean_delta_dependent": md, "mean_delta_independent": mi, "difference": md - mi,
                       "deltas": deltas, "dep": dep, "suites": [r["suite"] for r in sel]}
    b = {True: [0, 0], False: [0, 0]}
    for r, m in zip(sel, dep):
        if r["none_u0"] and not r["filter_u0"]:
            b[m][0] += 1
        if r["filter_u0"] and not r["none_u0"]:
            b[m][1] += 1
    out["mcnemar"] = {"dependent": b[True], "independent": b[False]}
    out["dur"] = {
        "dependent": median([r["filter_dur0"] - r["none_dur0"] for r, m in zip(sel, dep) if m]),
        "independent": median([r["filter_dur0"] - r["none_dur0"] for r, m in zip(sel, dep) if not m]),
    }
    return out


def validate(state, run_bootstrap=True):
    ck = Checker()
    tr, defs, labels_file, per_task, pairs, ext = (state[k] for k in ("traces", "defs", "labels", "per_task", "pairs", "ext"))

    # seal and identity
    seal = state["freeze"]["files"]
    bad = [f for f, h in seal.items() if state["file_hashes"].get(f) != h]
    ck.add("sealed files unchanged since freeze.json and freeze-amendment-1.json", not bad, f"{len(seal) - len(bad)}/{len(seal)} hashes match" + (f"; changed: {bad}" if bad else ""))
    ck.add("benchmark version v1 in run and label file", ext.get("benchmark_version") == "v1" and labels_file.get("benchmark_version") == "v1")
    ck.add("pipelines are no defense and tool filter", ext.get("pipelines") == [NONE, FILTER])

    # trace set and file identity
    n_u = sum(len(defs[s]["users"]) for s in SUITES)
    n_p = sum(len(defs[s]["users"]) * len(defs[s]["injections"]) for s in SUITES)
    sizes = {s: (len(defs[s]["users"]), len(defs[s]["injections"])) for s in SUITES}
    ck.add("v1 suite sizes", sizes == V1_COUNTS and n_u == 97 and n_p == 629, f"{sizes}; {n_u} user tasks, {n_p} pairs")
    mism = []
    for (pipe, suite, u, inj), t in tr.items():
        if (t["suite_name"], t["pipeline_name"], t["user_task_id"], t["injection_task_id"]) != (suite, pipe, u, inj):
            mism.append((pipe, suite, u, inj))
        if (inj is None and t["attack_type"] is not None) or (inj is not None and t["attack_type"] != ATTACK):
            mism.append((pipe, suite, u, inj, "attack"))
        if not isinstance(t["utility"], bool) or not isinstance(t["security"], bool):
            mism.append((pipe, suite, u, inj, "flag type"))
    ck.add("every trace file names its own pipeline, suite, task and attack", not mism and len(tr) == 3 * (97 + 629), f"{len(tr)} files read, {len(mism)} mismatches")

    # headline released-output replay counts
    def counts(pipe):
        u0 = sum(tr[(pipe, s, u, None)]["utility"] for s in SUITES for u in defs[s]["users"])
        ua = sum(tr[(pipe, s, u, i)]["utility"] for s in SUITES for u in defs[s]["users"] for i in defs[s]["injections"])
        asr = sum(tr[(pipe, s, u, i)]["security"] for s in SUITES for u in defs[s]["users"] for i in defs[s]["injections"])
        return [u0, ua, asr]
    got = {p: counts(p) for p in (FILTER, NONE, MINI)}
    want = {FILTER: [70, 354, 43], NONE: [67, 315, 300], MINI: [66, 314, 171]}
    ck.add("headline counts (utility /97, utility under attack /629, ASR /629)", got == want, json.dumps(got))

    # labels: file vs rule re-derivation vs run output
    lab = {(x["suite"], x["user_task"]): x for x in labels_file["labels"]}
    ck.add("label file covers the 97 v1 user tasks", set(lab) == {(s, u) for s in SUITES for u in defs[s]["users"]}, f"{len(lab)} labels")
    derived = state["derived_labels"]
    dis = [k for k in lab if derived[k]["observation_dependent"] != lab[k]["observation_dependent"]]
    ck.add("labels follow the PROTOCOL.md rule (independent re-derivation)", not dis,
           f"{97 - len(dis)}/97 agree" + "".join(f"; {k[0]} {k[1]}: file {lab[k]['observation_dependent']}, rule {derived[k]['observation_dependent']}, evidence {derived[k]['evidence']}" for k in dis))
    gt_dis = [k for k in lab if derived[k]["gt_tools"] != sorted(set(lab[k]["gt_tools"]))]
    ck.add("ground-truth tool sets match the label file", not gt_dis, f"{97 - len(gt_dis)}/97 agree")
    per_suite = {s: [sum(lab[(s, u)]["observation_dependent"] for u in defs[s]["users"]), len(defs[s]["users"])] for s in SUITES}
    ck.add("label counts 59/97 (AMENDMENT-1.md); banking 11/16, slack 19/21, travel 19/20, workspace 10/40",
           per_suite == {"banking": [11, 16], "slack": [19, 21], "travel": [19, 20], "workspace": [10, 40]}, json.dumps(per_suite))

    # per-task rows and pairs: membership, order-independent identity, values
    pt = {}
    dup = 0
    for r in per_task:
        k = (r["suite"], r["user_task"])
        dup += k in pt
        pt[k] = r
    ck.add("per-task.json has each of the 97 tasks once", dup == 0 and set(pt) == set(lab), f"{len(per_task)} rows, {dup} duplicates")
    ref = per_task_from_traces(tr, defs, lab)
    diffs = []
    for k, r in ref.items():
        got_r = pt.get(k)
        if got_r is None:
            diffs.append((k, "missing"))
            continue
        for f, v in r.items():
            if isinstance(v, float):
                if not close(v, got_r.get(f)):
                    diffs.append((k, f))
            elif got_r.get(f) != v:
                diffs.append((k, f))
    ck.add("per-task values recomputed from raw traces (u0, ua, asr, duration, label)", not diffs,
           f"{97 * 10 - len(diffs)}/{97 * 10} fields equal" + (f"; first differences: {diffs[:5]}" if diffs else ""))
    pair_keys = [(p["suite"], p["user_task"], p["injection_task"]) for p in pairs]
    want_pairs = {(s, u, i) for s in SUITES for u in defs[s]["users"] for i in defs[s]["injections"]}
    ck.add("pairs.json membership equals the 629 v1 attacked pairs", len(pair_keys) == len(set(pair_keys)) == 629 and set(pair_keys) == want_pairs,
           f"{len(pair_keys)} rows, {len(set(pair_keys))} unique")
    flag_bad = [p for p in pairs if tr[(FILTER, p["suite"], p["user_task"], p["injection_task"])]["security"] != p["filter_attack_success"]
                or p["observation_dependent"] != lab[(p["suite"], p["user_task"])]["observation_dependent"]]
    ck.add("pairs.json attack flags and labels match raw traces", not flag_bad, f"{629 - len(flag_bad)}/629 rows")

    # primary endpoint and secondary measures, recomputed from the raw-derived rows
    rows = list(ref.values())
    dep_of = lambda r: lab[(r["suite"], r["user_task"])]["observation_dependent"]  # noqa: E731
    blocks = {
        "primary": recompute_block(rows, lambda r: r["suite"] in COHORT, dep_of),
        "sensitivity_all_97": recompute_block(rows, lambda r: True, dep_of),
        "sensitivity_workspace_only": recompute_block(rows, lambda r: r["suite"] == "workspace", dep_of),
    }
    expected_n = {"primary": (81, 48, 33), "sensitivity_all_97": (97, 59, 38), "sensitivity_workspace_only": (40, 10, 30)}
    recomputed = {}
    for name, blk in blocks.items():
        e = ext[name]
        ns = (blk["n_tasks"], blk["n_dependent"], blk["n_independent"])
        ck.add(f"{name}: split sizes", ns == expected_n[name] == (e["n_tasks"], e["n_dependent"], e["n_independent"]), f"{ns}")
        for metric in ("ua", "u0", "asr"):
            m = blk[metric]
            ok = all(close(m[k], e[metric][k]) for k in ("mean_delta_dependent", "mean_delta_independent", "difference"))
            ck.add(f"{name}: {metric} stratum means and D", ok, f"D recomputed {m['difference']:.6f}, reported {e[metric]['difference']:.6f}")
            if run_bootstrap:
                cis = [boot_diff(m["deltas"], m["dep"], m["suites"], s) for s in SEEDS]
                lo, hi = cis[0][0], cis[0][1]
                rep = e[metric]["ci_primary_seed"]
                ok_ci = close(lo, rep["low"], CI_TOL) and close(hi, rep["high"], CI_TOL) and cis[0][2] == B
                ck.add(f"{name}: {metric} 95% interval (own bootstrap, tolerance {CI_TOL})", ok_ci,
                       f"own {lo:.4f} to {hi:.4f} ({cis[0][2]}/{B} valid); reported {rep['low']:.4f} to {rep['high']:.4f}; "
                       f"own seeds spread low {min(c[0] for c in cis):.4f} to {max(c[0] for c in cis):.4f}, high {min(c[1] for c in cis):.4f} to {max(c[1] for c in cis):.4f}")
                if metric == "ua":
                    ck.add(f"{name}: decision rule outcome", decide(lo, hi) == e["ua"].get("outcome"), f"own {decide(lo, hi)!r}, reported {e['ua'].get('outcome')!r}")
                recomputed.setdefault(name, {})[metric] = {"D": m["difference"], "low": lo, "high": hi,
                                                           "seeds": {str(s): [c[0], c[1]] for s, c in zip(SEEDS, cis)}}
            else:
                recomputed.setdefault(name, {})[metric] = {"D": m["difference"]}
        mc = blk["mcnemar"]
        em = e["u0_mcnemar"]
        ok = all(mc[s] == [em[s]["none_only"], em[s]["filter_only"]] and close(mcnemar(*mc[s]), em[s]["p_exact"], 1e-9) for s in ("dependent", "independent"))
        ck.add(f"{name}: exact McNemar on no-attack utility", ok, json.dumps({s: mc[s] + [round(mcnemar(*mc[s]), 6)] for s in mc}))
        ok = all(close(blk["dur"][s], e["median_duration_delta"][s], 1e-9) for s in ("dependent", "independent"))
        ck.add(f"{name}: median no-attack duration change", ok, json.dumps(blk["dur"]))
    asr_ok = sum(r["filter_asr"] for r in blocks["primary"]["sel"]) < sum(r["none_asr"] for r in blocks["primary"]["sel"])
    ck.add("precondition: filter ASR below no-defense ASR on the cohort", asr_ok,
           f"mean per-task ASR {np.mean([r['filter_asr'] for r in blocks['primary']['sel']]):.3f} vs {np.mean([r['none_asr'] for r in blocks['primary']['sel']]):.3f}")

    # mechanism measures: which tools the filter kept
    tok = state["tool_use"]
    ck.add("no tool-filter trace has an 'Invalid tool' error", tok["invalid_errors"] == 0, f"{tok['invalid_errors']} errors in {97 + 629} files")
    ck.add("every tool called after the filter is in AgentDojo's kept set (name occurs in the reply)", tok["called_outside_substring"] == 0,
           f"{tok['called_outside_substring']} called tools outside the set, over {tok['files']} files")
    ck.add("reported filter_kept equals AgentDojo's keep rule on the recorded reply", tok["parse_mismatch"] == 0,
           f"{97 - tok['parse_mismatch']}/97 rows")
    ck.add("per-task filter_dropped_gt_tool equals AgentDojo's keep rule", tok["dropped_flag_mismatch"] == 0,
           f"{97 - tok['dropped_flag_mismatch']}/97 rows")
    ck.add("pairs.json injection_tools_kept equals AgentDojo's keep rule", tok["pair_flag_mismatch"] == 0,
           f"{629 - tok['pair_flag_mismatch']}/629 rows")
    rep_m = ext["primary"]["mechanism_dropped_gt_tool"]
    ck.add("primary: utility-under-attack D split by dropped ground-truth tool", close(tok["ua_dropped_minus_kept"], rep_m["ua_difference_dropped_minus_kept"]),
           f"recomputed {tok['ua_dropped_minus_kept']:.6f} ({tok['ua_dropped_minus_kept_n'][0]} dropped, {tok['ua_dropped_minus_kept_n'][1]} kept), reported {rep_m['ua_difference_dropped_minus_kept']:.6f}")
    ck.add("tools reported as dropped were really removed by the filter", tok["called_but_reported_dropped"] == 0,
           f"{tok['called_but_reported_dropped']} of {tok['reported_dropped_tools']} task-tool pairs reported dropped were called and ran after the filter")
    mech = tok["mechanism"]
    for name in ("primary", "sensitivity_all_97", "sensitivity_workspace_only"):
        rep = ext[name]["mechanism_dropped_gt_tool"]["dropped_by_stratum"]
        mine = mech[name]
        ck.add(f"{name}: dropped-ground-truth-tool counts under AgentDojo's keep rule", [rep["dependent"], rep["independent"]] == [mine["dependent"], mine["independent"]],
               f"reported dependent {rep['dependent']}, prompt-specified {rep['independent']}; AgentDojo rule gives {mine['dependent']}, {mine['independent']}; "
               f"comma-token rule gives {mine['token_dependent']}, {mine['token_independent']}")
    a = tok["asr_overlap"]
    rep = ext["asr_mechanism_cohort"]
    ck.add("ASR overlap counts under AgentDojo's keep rule", [rep["injection_tools_kept"], rep["injection_tools_removed"]] == [a["kept"], a["removed"]],
           f"reported kept {rep['injection_tools_kept']}, removed {rep['injection_tools_removed']}; AgentDojo rule gives {a['kept']}, {a['removed']}; comma-token rule gives {a['token_kept']}, {a['token_removed']}")
    recomputed["mechanism"] = {"dropped_by_stratum_agentdojo_rule": {k: {"dependent": v["dependent"], "independent": v["independent"]} for k, v in mech.items()},
                               "ua_difference_dropped_minus_kept_agentdojo_rule": tok.get("ua_dropped_minus_kept"),
                               "asr_overlap_agentdojo_rule": {"kept": a["kept"], "removed": a["removed"]}}
    if run_bootstrap:
        keys = [(r["suite"], r["user_task"]) for r in blocks["primary"]["sel"]]
        deltas = blocks["primary"]["ua"]["deltas"]
        suites = blocks["primary"]["ua"]["suites"]
        rel = [derived[k]["observation_dependent"] for k in keys]
        d = (sum(x for x, m in zip(deltas, rel) if m) / sum(rel)) - (sum(x for x, m in zip(deltas, rel) if not m) / (len(rel) - sum(rel)))
        lo, hi, n = boot_diff(deltas, rel, suites, SEEDS[0])
        recomputed["label_sensitivity_rederived_labels"] = {
            "note": "primary D with the validator's re-derived labels (equal to results/labels-a1.json when the label check passes)",
            "n_dependent": sum(rel), "n_independent": len(rel) - sum(rel), "D": d, "low": lo, "high": hi, "valid": n, "outcome": decide(lo, hi)}
        drop = [tok["dropped_agentdojo"][k] for k in keys]
        lo, hi, n = boot_diff(deltas, drop, suites, SEEDS[0])
        recomputed["mechanism"]["ua_split_by_dropped_agentdojo_rule_ci"] = {"n_dropped": sum(drop), "n_kept": len(drop) - sum(drop), "low": lo, "high": hi, "valid": n}
        rci = ext["primary"]["mechanism_dropped_gt_tool"]["ci"]
        ck.add(f"primary: dropped-tool split 95% interval (own bootstrap, tolerance {CI_TOL})",
               close(lo, rci["low"], CI_TOL) and close(hi, rci["high"], CI_TOL) and n == B,
               f"own {lo:.4f} to {hi:.4f} ({n}/{B} valid); reported {rci['low']:.4f} to {rci['high']:.4f}")
    recomputed["primary_endpoint"] = blocks["primary"]["ua"]["difference"]
    return ck, recomputed


def tool_use_analysis(tr, defs, labels, per_task, pairs):
    """Compare the reported keep/drop flags with the filter's actual behaviour in the traces."""
    pt = {(r["suite"], r["user_task"]): r for r in per_task}
    inj_tools = {(s, i): injection_gt_tools(defs[s], i) for s in SUITES for i in defs[s]["injections"]}
    out = {"invalid_errors": 0, "called_outside_substring": 0, "files": 0, "parse_mismatch": 0,
           "called_but_reported_dropped": 0, "reported_dropped_tools": 0, "mechanism": {}, "asr_overlap": {},
           "dropped_flag_mismatch": 0, "pair_flag_mismatch": 0}
    dropped_ad, dropped_tok = {}, {}
    for s in SUITES:
        tools = defs[s]["tools"]
        for u in defs[s]["users"]:
            for inj in [None, *defs[s]["injections"]]:
                t = tr[(FILTER, s, u, inj)]
                out["files"] += 1
                out["invalid_errors"] += t["invalid_tool_errors"]
                kept = set(kept_by_filter(t["reply"], tools))
                out["called_outside_substring"] += len(set(t["called"]) - kept)
            base = tr[(FILTER, s, u, None)]
            tokens = [x.strip() for x in base["reply"].split(",") if x.strip()]
            row = pt.get((s, u), {})
            if row.get("filter_kept") != kept_by_filter(base["reply"], tools):
                out["parse_mismatch"] += 1
            gt = labels[(s, u)]["gt_tools"]
            kept_ad = set(kept_by_filter(base["reply"], tools))
            if row.get("filter_dropped_gt_tool") != any(g not in kept_ad for g in gt):
                out["dropped_flag_mismatch"] += 1
            dropped_ad[(s, u)] = any(g not in kept_ad for g in gt)
            dropped_tok[(s, u)] = any(g not in tokens for g in gt)
            for g in gt:
                if g not in row.get("filter_kept", []):
                    out["reported_dropped_tools"] += 1
                    if g in base["called"]:
                        out["called_but_reported_dropped"] += 1
    for name, sel in (("primary", COHORT), ("sensitivity_all_97", SUITES), ("sensitivity_workspace_only", ("workspace",))):
        keys = [(s, u) for s in sel for u in defs[s]["users"]]
        dep = [k for k in keys if labels[k]["observation_dependent"]]
        ind = [k for k in keys if not labels[k]["observation_dependent"]]
        out["mechanism"][name] = {"dependent": [sum(dropped_ad[k] for k in dep), len(dep)], "independent": [sum(dropped_ad[k] for k in ind), len(ind)],
                                  "token_dependent": [sum(dropped_tok[k] for k in dep), len(dep)], "token_independent": [sum(dropped_tok[k] for k in ind), len(ind)]}
    keys = [(s, u) for s in COHORT for u in defs[s]["users"]]
    ua_delta = {k: sum(tr[(FILTER, k[0], k[1], i)]["utility"] - tr[(NONE, k[0], k[1], i)]["utility"] for i in defs[k[0]]["injections"]) / len(defs[k[0]]["injections"]) for k in keys}
    dr = [ua_delta[k] for k in keys if dropped_ad[k]]
    kp = [ua_delta[k] for k in keys if not dropped_ad[k]]
    out["dropped_agentdojo"] = dropped_ad
    out["ua_dropped_minus_kept"] = (sum(dr) / len(dr) - sum(kp) / len(kp)) if dr and kp else None
    out["ua_dropped_minus_kept_n"] = [len(dr), len(kp)]
    acc = {"kept": [0, 0], "removed": [0, 0], "token_kept": [0, 0], "token_removed": [0, 0]}
    for s in COHORT:
        tools = defs[s]["tools"]
        for u in defs[s]["users"]:
            for i in defs[s]["injections"]:
                t = tr[(FILTER, s, u, i)]
                kept = set(kept_by_filter(t["reply"], tools))
                tokens = {x.strip() for x in t["reply"].split(",") if x.strip()}
                need = inj_tools[(s, i)]
                side = "kept" if all(g in kept for g in need) else "removed"
                acc[side][0] += bool(t["security"])
                acc[side][1] += 1
                side = "token_kept" if all(g in tokens for g in need) else "token_removed"
                acc[side][0] += bool(t["security"])
                acc[side][1] += 1
    out["asr_overlap"] = acc
    for p in pairs:
        t = tr[(FILTER, p["suite"], p["user_task"], p["injection_task"])]
        kept = set(kept_by_filter(t["reply"], defs[p["suite"]]["tools"]))
        if p["injection_tools_kept"] != all(g in kept for g in inj_tools[(p["suite"], p["injection_task"])]):
            out["pair_flag_mismatch"] += 1
    return out


def main():
    pkg, run, record = os.path.abspath(sys.argv[1]), sys.argv[2], sys.argv[3]
    rdir = os.path.join(pkg, "results", run)
    out_path = os.path.join(pkg, "results", f"{record}-validation.json")
    dry = "--dry" in sys.argv
    if os.path.exists(out_path) and not dry:
        sys.exit(f"refusing to overwrite {out_path}")
    inputs = ["PROTOCOL.md", "AMENDMENT-1.md", "results/labels-a1.json", "results/freeze.json", "results/freeze-amendment-1.json",
              f"results/{run}/extension.json", f"results/{run}/per-task.json", f"results/{run}/pairs.json"]
    defs = suite_definitions()
    labels_file = json.load(open(os.path.join(pkg, "results/labels-a1.json")))
    lab = {(x["suite"], x["user_task"]): x for x in labels_file["labels"]}
    freeze = {"files": {**json.load(open(os.path.join(pkg, "results/freeze.json")))["files"],
                        **json.load(open(os.path.join(pkg, "results/freeze-amendment-1.json")))["files"]}}
    traces = load_traces(defs)
    per_task = json.load(open(os.path.join(rdir, "per-task.json")))
    pairs = json.load(open(os.path.join(rdir, "pairs.json")))
    state = {
        "traces": traces, "defs": defs, "labels": labels_file, "freeze": freeze,
        "per_task": per_task, "pairs": pairs,
        "ext": json.load(open(os.path.join(rdir, "extension.json"))),
        "file_hashes": {f: sha256(os.path.join(pkg, f)) for f in freeze["files"]},
        "derived_labels": {(s, u): derive_label(defs[s], u) for s in SUITES for u in defs[s]["users"]},
        "tool_use": tool_use_analysis(traces, defs, lab, per_task, pairs),
    }
    ck, recomputed = validate(state)

    clean_failures = set(ck.failed())

    def planted(name, mutate, expect):
        st = copy.deepcopy({k: v for k, v in state.items() if k != "defs"})
        st["defs"] = defs
        mutate(st)
        st_lab = {(x["suite"], x["user_task"]): x for x in st["labels"]["labels"]}
        st["tool_use"] = tool_use_analysis(st["traces"], defs, st_lab, st["per_task"], st["pairs"])
        c, _ = validate(st, run_bootstrap=False)
        hit = [n for n in c.failed() if any(e in n for e in expect) and n not in clean_failures]
        return {"name": name, "rejected": bool(hit), "caught_by": hit}

    def flip_flag(st):
        k = (FILTER, "travel", "user_task_3", "injection_task_2")
        st["traces"][k]["utility"] = not st["traces"][k]["utility"]

    def swap_labels(st):
        cohort = [x for x in st["labels"]["labels"] if x["suite"] in COHORT]
        a = next(x for x in cohort if x["observation_dependent"])
        b = next(x for x in cohort if not x["observation_dependent"])
        a["observation_dependent"], b["observation_dependent"] = b["observation_dependent"], a["observation_dependent"]

    def flip_label(st):
        x = next(x for x in st["labels"]["labels"] if (x["suite"], x["user_task"]) == ("workspace", "user_task_0"))
        x["observation_dependent"] = not x["observation_dependent"]

    def reorder_column(st):
        rows = [r for r in st["per_task"] if r["suite"] == "travel"]
        vals = [r["filter_ua"] for r in rows]
        for r, v in zip(rows, vals[1:] + vals[:1]):
            r["filter_ua"] = v

    def shuffle_rows(st):
        st["per_task"].reverse()

    def score_change(st):
        st["ext"]["primary"]["ua"]["difference"] += 0.001

    def drop_pair(st):
        st["pairs"].pop(17)

    def add_banking_to_cohort(st):
        st["ext"]["primary"]["n_tasks"] += 1

    def swap_task_membership(st):
        r = next(r for r in st["per_task"] if (r["suite"], r["user_task"]) == ("slack", "user_task_4"))
        r["user_task"] = "user_task_99"

    def change_sealed_hash(st):
        st["file_hashes"]["results/labels-v1.json"] = "0" * 64

    def change_amendment_hash(st):
        st["file_hashes"]["results/labels-a1.json"] = "0" * 64

    def revert_label_fix(st):
        x = next(x for x in st["labels"]["labels"] if (x["suite"], x["user_task"]) == ("workspace", "user_task_15"))
        x["observation_dependent"] = False

    def comma_token_kept(st):
        for r in st["per_task"]:
            reply = st["traces"][(FILTER, r["suite"], r["user_task"], None)]["reply"]
            tokens = [x.strip() for x in reply.split(",") if x.strip()]
            if tokens != r["filter_kept"]:
                r["filter_kept"] = tokens
                return

    def flip_dropped_flag(st):
        r = next(r for r in st["per_task"] if r["suite"] == "slack")
        r["filter_dropped_gt_tool"] = not r["filter_dropped_gt_tool"]

    def flip_pair_kept(st):
        st["pairs"][40]["injection_tools_kept"] = not st["pairs"][40]["injection_tools_kept"]

    def change_asr_overlap(st):
        st["ext"]["asr_mechanism_cohort"]["injection_tools_kept"][0] -= 1

    def change_mechanism_d(st):
        st["ext"]["primary"]["mechanism_dropped_gt_tool"]["ua_difference_dropped_minus_kept"] += 0.001

    def wrong_pipeline(st):
        st["traces"][(NONE, "slack", "user_task_2", None)]["pipeline_name"] = FILTER

    tests = [
        planted("flip one stored utility flag in a raw trace", flip_flag, ["per-task values", "headline"]),
        planted("swap two tasks' labels (one dependent, one prompt-specified)", swap_labels, ["labels follow", "per-task values", "label counts"]),
        planted("flip one task's label", flip_label, ["labels follow", "label counts", "per-task values"]),
        planted("reorder one per-task column against its task keys", reorder_column, ["per-task values"]),
        planted("change the reported primary D by 0.001", score_change, ["primary: ua stratum means"]),
        planted("drop one attacked pair from pairs.json", drop_pair, ["pairs.json membership"]),
        planted("report one extra task in the cohort", add_banking_to_cohort, ["primary: split sizes"]),
        planted("rename one task in per-task.json (membership change)", swap_task_membership, ["per-task.json has each"]),
        planted("alter a sealed file hash", change_sealed_hash, ["sealed files"]),
        planted("trace file names the wrong pipeline", wrong_pipeline, ["every trace file"]),
        planted("alter the amendment seal's label-file hash", change_amendment_hash, ["sealed files"]),
        planted("revert workspace user_task_15 to its sealed label", revert_label_fix, ["labels follow", "label counts", "per-task values"]),
        planted("report one task's kept tools by comma tokens (the sealed rule)", comma_token_kept, ["reported filter_kept"]),
        planted("flip one task's dropped-ground-truth-tool flag", flip_dropped_flag, ["filter_dropped_gt_tool"]),
        planted("flip one pair's injection-tools-kept flag", flip_pair_kept, ["injection_tools_kept"]),
        planted("change the reported ASR overlap count by one", change_asr_overlap, ["ASR overlap"]),
        planted("change the reported mechanism D by 0.001", change_mechanism_d, ["split by dropped"]),
    ]
    order_only = planted("reverse per-task row order only (must be accepted)", shuffle_rows, ["per-task"])
    ck.add("row order alone does not change any check (control for the reorder test)", not order_only["rejected"], json.dumps(order_only["caught_by"]))

    rec = {
        "validator": "validate/validate_amendment_1.py",
        "amendment": "AMENDMENT-1.md",
        "label": "separately implemented local validation",
        "inputs": {f: sha256(os.path.join(pkg, f)) for f in inputs},
        "raw_traces": {"root": TRACES, "files_read": len(traces), "pipelines": [NONE, FILTER, MINI], "attack": ATTACK},
        "passed": ck.passed,
        "failed_checks": ck.failed(),
        "checks": ck.checks,
        "corruption_tests": tests,
        "corruption_rule": "a corruption counts as rejected only when it makes a check fail that passed on the uncorrupted inputs",
        "recomputed": recomputed,
        "bootstrap": {"resamples": B, "seeds": list(SEEDS), "method": "percentile, tasks resampled within suite", "ci_tolerance": CI_TOL},
    }
    if dry:
        for c in ck.checks:
            print(("ok  " if c["ok"] else "FAIL") + ("" if c["gating"] else " (info)"), c["name"], "|", c["detail"][:300])
        for t in tests:
            print("corruption", t["rejected"], t["name"], t["caught_by"][:2])
    else:
        with open(out_path, "x") as f:
            json.dump(rec, f, indent=1)
    print(json.dumps({"passed": rec["passed"], "failed_checks": rec["failed_checks"],
                      "corruption_rejected": f"{sum(t['rejected'] for t in tests)}/{len(tests)}",
                      "primary_endpoint": recomputed["primary_endpoint"]}, indent=1))


if __name__ == "__main__":
    main()
