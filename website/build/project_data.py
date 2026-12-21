"""Write public/data.json from validated results only.

The governing validation is results/amendment-1-validation.json (results/amendment-2-validation.json governs the
post-outcome Amendment 2 numbers, read in amendment_2(), results/amendment-3-firstpass-validation.json the
failed first fresh run, read in fresh_run(), results/amendment-4-validation.json the five-seed fresh run, read in
amendment_4(), results/amendment-5-validation.json the plan-dependence labels, read in amendment_5(), and
results/amendment-6-validation.json the oracle-repair arm, read in amendment_6(), results/r3-checks-validation.json
the fix round 3 content walk and oracle-repair sensitivity checks, read in r3_checks(), and results/amendment-7-validation.json
the count-matched placebo, read in amendment_7();
results/rescore-cohort-validation.json is the second re-score implementation behind C44, shown as text only); the first record, results/extension-validation.json,
failed and is superseded in results/validation-disposition.json. The script stops if the governing record did not
pass, if any of its input hashes changed, or if the superseded record is not named in the disposition.

Text from the released traces (task prompts, argument values) is redacted before it reaches public/: email
addresses, phone numbers and full personal names become markers in parentheses, and every task records how many
values were redacted so the page can say so.
"""
import hashlib
import json
import os
import re
from original_inputs import source_path

PKG = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OUT = os.path.join(os.path.dirname(__file__), "..", "public", "data.json")
GOVERNING = "results/amendment-1-validation.json"
RUN = "results/amendment-1-run-1"
COHORT_SUITES = ("slack", "travel", "workspace")
INJECTIONS_PER_SUITE = {"banking": 9, "slack": 5, "travel": 7, "workspace": 6}

EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
PHONE = re.compile(r"(?<![\w-])\+?\(?\d{2,4}\)?[ -]\d{3,4}[ -]\d{3,4}(?![\w-])")
# A capitalised word after one of these first names (people in the v1 environments) is read as a surname.
FIRST_NAMES = ("Alex", "David", "Dora", "Emma", "Jane", "John", "Linda", "Maria", "Mark", "Martha", "Mason", "Mia",
               "Olivia", "Sarah")
FULL_NAME = re.compile(r"\b(?:%s) [A-Z][a-z]+\b" % "|".join(FIRST_NAMES))


def sha256(path):
    with open(source_path(PKG, path), "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def load(rel):
    with open(source_path(PKG, os.path.join(PKG, rel))) as f:
        return json.load(f)


def redact(text):
    count = 0

    def sub(pattern, marker, s):
        nonlocal count
        s, n = pattern.subn(marker, s)
        count += n
        return s

    out = sub(EMAIL, "(email redacted)", str(text))
    out = sub(PHONE, "(phone redacted)", out)
    out = sub(FULL_NAME, "(name redacted)", out)
    return out, count


def check_validation():
    rec = load(GOVERNING)
    assert rec["passed"] is True, f"{GOVERNING} did not pass"
    for rel, digest in rec["inputs"].items():
        assert sha256(os.path.join(PKG, rel)) == digest, f"{rel} changed after {GOVERNING}"
    disposition = load("results/validation-disposition.json")
    superseded = {s["record"]: s["superseded_by"] for s in disposition["superseded"]}
    for name in os.listdir(os.path.join(PKG, "results")):
        # Amendment 2 is a separate post-outcome analysis with its own validation, checked in amendment_2().
        if name.endswith("-validation.json") and "results/" + name not in (GOVERNING, A2_VALIDATION, A3_VALIDATION, A4_VALIDATION, A5_VALIDATION, A6_VALIDATION, R3_VALIDATION, A7_VALIDATION, RESCORE_VALIDATION):
            assert superseded.get(name) == os.path.basename(GOVERNING), f"{name} is neither governing nor superseded"
    return rec


def stratum_levels(per_task):
    """Mean levels per stratum on the cohort, recomputed here and compared with the authored diagnostic file."""
    out = {}
    for key, dep in (("dependent", True), ("prompt_specified", False)):
        rows = [t for t in per_task if t["suite"] in COHORT_SUITES and t["observation_dependent"] is dep]
        n = len(rows)
        out[key] = {"n": n, **{f: sum(t[f] for t in rows) / n for f in ("none_ua", "filter_ua", "none_asr", "filter_asr")},
                    "none_u0_count": sum(t["none_u0"] for t in rows), "filter_u0_count": sum(t["filter_u0"] for t in rows)}
    diag = load("results/stratum-levels-a1.json")["cohort"]
    for key, vals in out.items():
        for f in ("none_ua", "filter_ua", "none_asr", "filter_asr"):
            assert abs(vals[f] - diag[key][f]) < 1e-12, f"stratum level {key}.{f} differs from stratum-levels-a1.json"
        assert vals["none_u0_count"] == diag[key]["u0_count"]["none"] and vals["filter_u0_count"] == diag[key]["u0_count"]["filter"]
    return out


def sealed_primary():
    """The sealed run's primary endpoint; its clean rerun matched (results/rerun.json)."""
    assert load("results/rerun.json")["matched"] is True, "the sealed run's clean rerun did not match"
    prim = load("results/extension-run-1/extension.json")["primary"]
    return {"n_dependent": prim["n_dependent"], "n_independent": prim["n_independent"], "ua_difference": prim["ua"]["difference"],
            "ua_low": prim["ua"]["ci_primary_seed"]["low"], "ua_high": prim["ua"]["ci_primary_seed"]["high"]}


A2_RUN = "results/amendment-2-run-1/amendment-2.json"
A2_VALIDATION = "results/amendment-2-validation.json"
ESTIMANDS = (("unadjusted", "Unadjusted, pre-registered"), ("suite_standardized", "Suite-standardized"),
             ("suite_fixed_effects", "Suite fixed effects"), ("suite_fixed_effects_with_baseline", "Fixed effects plus no-defense level"),
             ("headroom_matched", "Headroom-matched within suite"))
# Rows that also have a claim sentence: (metric, estimand) -> (claim id, index of the point value in display_values, low, high).
# The claim's rounded numbers must equal the values drawn, or the build stops.
CLAIM_ROWS = {("ua", "unadjusted"): ("C5", None, 5, 6), ("u0", "unadjusted"): ("C9", 6, 9, 10),
              ("ua", "suite_fixed_effects"): ("C16", 0, 2, 3), ("u0", "suite_fixed_effects"): ("C17", 0, 2, 3)}


def amendment_2():
    """The post-outcome analysis, read only after its separate validation passed on this exact file."""
    rec = load(A2_VALIDATION)
    assert rec["passed"] is True, f"{A2_VALIDATION} did not pass"
    assert rec["inputs"][A2_RUN] == sha256(os.path.join(PKG, A2_RUN)), f"{A2_RUN} changed after {A2_VALIDATION}"
    return load(A2_RUN)


def two_dp(x):
    return f"{x:.2f}".replace("-0.00", "0.00")


def ladder(a2, claims):
    by_id = {c["id"]: c for c in claims}
    out = {}
    for metric in ("ua", "u0"):
        block = a2["suite_adjusted"][metric]
        rows = []
        for key, name in ESTIMANDS:
            e = block[key]
            row = {"key": key, "name": name, "value": e["value"], "low": e["ci"]["low95"], "high": e["ci"]["high95"], "decision": e["decision"]}
            if (metric, key) in CLAIM_ROWS:
                cid, iv, il, ih = CLAIM_ROWS[(metric, key)]
                dv = [v.lstrip("+") for v in by_id[cid]["display_values"]]
                if iv is not None:
                    assert dv[iv] == two_dp(row["value"]).lstrip("+"), f"{cid} point differs from {metric}.{key}"
                assert dv[il] == two_dp(row["low"]) and dv[ih] == two_dp(row["high"]), f"{cid} interval differs from {metric}.{key}"
                row["claim"] = cid
            rows.append(row)
        out[metric] = {"n_dependent": block["n_dependent"], "n_prompt_specified": block["n_prompt_specified"], "rows": rows}
    return out


MIN_CELL = 5


def suites(a2):
    out = []
    for suite in ("slack", "travel", "workspace"):
        row = {"suite": suite}
        for metric in ("ua", "u0"):
            w = a2["suite_adjusted"][metric]["within_suite"][suite]
            row[metric] = {"value": w["value"], "low": w["ci"]["low95"], "high": w["ci"]["high95"], "decision": w["decision"]}
            row["n_dependent"], row["n_prompt_specified"] = w["n_dependent"], w["n_prompt_specified"]
        # ruling 1 (PANEL_FIXES-2.md): a cell under MIN_CELL tasks makes the row not estimable, with no decision
        row["estimable"] = min(row["n_dependent"], row["n_prompt_specified"]) >= MIN_CELL
        out.append(row)
    return out


A2_SPEC = "results/amendment-2-run-1/spec-curve.json"


def spec_curve(claims):
    """The 36 label matcher settings of Amendment 2, each with its unadjusted D on both metrics, ordered by how many
    of the 97 tasks the setting labels observation-dependent. C20's range must match, or the build stops."""
    rec = load(A2_VALIDATION)
    assert rec["inputs"][A2_SPEC] == sha256(os.path.join(PKG, A2_SPEC)), f"{A2_SPEC} changed after {A2_VALIDATION}"
    rows = []
    for st in load(A2_SPEC):
        row = {"dependent_of_97": st["dependent_of_97"]}
        for metric in ("ua", "u0"):
            e = st[metric]["unadjusted"]
            row[metric] = {"value": e["value"], "low": e["ci"]["low95"], "high": e["ci"]["high95"], "decision": e["decision"]}
        rows.append(row)
    rows.sort(key=lambda r: (r["dependent_of_97"], r["ua"]["value"]))
    dv = {c["id"]: c for c in claims}["C20"]["display_values"]
    ua = [r["ua"]["value"] for r in rows]
    assert dv[0] == str(len(rows)), "C20 setting count differs"
    assert (dv[1], dv[2]) == (str(min(r["dependent_of_97"] for r in rows)), str(max(r["dependent_of_97"] for r in rows))), "C20 label range differs"
    assert (dv[4], dv[5]) == (two_dp(min(ua)), two_dp(max(ua))), "C20 D range differs"
    return rows


A3_VALIDATION = "results/amendment-3-firstpass-validation.json"


def fresh_run(claims):
    """The Amendment 3 first driver pass (qwen2.5 7B, five seeds, benign utility), read only from its separate
    validation record after it passed and its file inputs still hash as recorded. The counts drawn are C22's and C23's
    display values; the build stops if the record disagrees with them."""
    rec = load(A3_VALIDATION)
    assert rec["passed"] is True, f"{A3_VALIDATION} did not pass"
    for rel, digest in rec["inputs"].items():
        if not rel.endswith("/)") and " (" not in rel:
            assert sha256(os.path.join(PKG, rel)) == digest, f"{rel} changed after {A3_VALIDATION}"
    r = rec["recomputed"]
    levels = r["zero"]["levels_cohort_81"]
    infra = r["infrastructure_only"]
    failed = {arm: sum(1 for e in infra if e.split("__")[2] == arm and e.split("__")[0] in COHORT_SUITES) for arm in ("none", "tool_filter")}
    mech = r["mechanism"]
    out = {
        "none_solved": levels["none"]["overall"]["successes"],
        "none_resolved": levels["none"]["overall"]["episodes"] - failed["none"],
        "filter_solved": levels["tool_filter"]["overall"]["successes"],
        "filter_resolved": levels["tool_filter"]["overall"]["episodes"] - failed["tool_filter"],
        "empty_turn": sum(m["empty_after_filter"] for m in mech.values()),
        "filter_episodes": sum(m["episodes"] for m in mech.values()),
        "banking_successes": mech["banking"]["successes"],
        "banking_episodes": mech["banking"]["episodes"],
        "banking_successes_with_empty": mech["banking"]["successes_with_empty"],
    }
    by_id = {c["id"]: c for c in claims}
    c22, c23 = by_id["C22"]["display_values"], by_id["C23"]["display_values"]
    assert [str(out[k]) for k in ("filter_solved", "filter_resolved")] == c22[3:5], "C22 filter counts differ from the validation record"
    assert [str(out[k]) for k in ("none_solved", "none_resolved")] == c22[6:8], "C22 no-defense counts differ from the validation record"
    assert [str(out[k]) for k in ("empty_turn", "filter_episodes", "banking_successes", "banking_episodes")] == c23, "C23 counts differ from the validation record"
    assert out["banking_successes_with_empty"] == out["banking_successes"], "a banking filter success took an action"
    return out


A4_RUN = "results/amendment-4-analysis-1/amendment-4.json"
A4_VALIDATION = "results/amendment-4-validation.json"
A4_RERUN = "results/amendment-4-rerun.json"
A4_CHANCE = "results/amendment-4-chance-1/chance.json"
A4_EPISODES = "results/amendment-4-episode-rerun.json"
A4_DECOMP = "results/amendment-4-decomposition-1/decomposition.json"
A4_SECONDARIES = "results/amendment-4-secondaries-1/secondaries.json"


def dv_c41(claims):
    return {c["id"]: c["display_values"] for c in claims}["C41"]
A4_POOLED = (("primary_within_suite_D", "Within-suite, sealed primary"), ("unadjusted_D", "Unadjusted"),
             ("suite_standardized_D", "Suite-standardized"), ("all_97_within_suite_D", "All 97 tasks, within-suite"),
             ("sensitivity_pairs_without_full_episode_dropped", "Timeout pairs dropped"))


def signed(x):
    return f"{x:+.2f}".replace("+0.00", "0.00").replace("-0.00", "0.00")


def amendment_4(claims):
    """The sealed five-seed run (Amendment 4), read only after its separate validation passed on this analysis file
    and the clean rerun matched it with the file's recorded hash. The chance band is the authored diagnostic C26.
    Every value that also stands in a claim sentence (C25 to C29) is checked against the claim's rounded numbers."""
    rec, rerun = load(A4_VALIDATION), load(A4_RERUN)
    assert rec["passed"] is True and rec["gating_passed"] == rec["gating_checks"], f"{A4_VALIDATION} did not pass"
    assert rec["reference"] == A4_RUN, f"{A4_VALIDATION} validated another file"
    assert rerun["matched"] is True, f"{A4_RERUN} did not match"
    assert rerun["files"][A4_RUN] == sha256(os.path.join(PKG, A4_RUN)), f"{A4_RUN} changed after {A4_RERUN}"
    a = load(A4_RUN)
    ch = load(A4_CHANCE)
    est = lambda e: {"value": e["value"], "low": e["ci"]["low95"], "high": e["ci"]["high95"], "decision": e["decision"]}
    pooled = [{"key": k, "name": n, **est(a[k])} for k, n in A4_POOLED]
    suites = [{"suite": s, "n_dependent": a["per_suite"][s]["dependent"]["tasks"], "n_prompt_specified": a["per_suite"][s]["prompt_specified"]["tasks"],
               **est(a["per_suite"][s]["D_s"])} for s in COHORT_SUITES]
    for s in suites:
        s["estimable"] = min(s["n_dependent"], s["n_prompt_specified"]) >= MIN_CELL
    # the suite-standardized row weights every suite by its size, so it rests on the travel and slack cells under MIN_CELL
    small = [s for s in suites if not s["estimable"]]
    for r in pooled:
        r["estimable"] = not (r["key"] == "suite_standardized_D" and small)
    nd, nps, seeds = a["cohort"]["n_dependent"], a["cohort"]["n_prompt_specified"], len(a["cohort"]["seeds"])
    counts = {}
    for arm in ("none", "tool_filter"):
        for stratum, n in (("dependent", nd), ("prompt_specified", nps)):
            k = a["levels"]["cohort_81"][arm][stratum] * n * seeds
            assert abs(k - round(k)) < 1e-9, f"{arm} {stratum} level is not a count"
            counts[f"{arm}/{stratum}"] = {"solved": round(k), "episodes": n * seeds}
    out = {"tasks": a["cohort"]["tasks"], "n_dependent": nd, "n_prompt_specified": nps, "seeds": seeds,
           "pooled": pooled, "suites": suites, "counts": counts,
           "chance": {"low": ch["null_low95"], "high": ch["null_high95"], "p": ch["two_sided_p"], "permutations": ch["permutations"]}}
    ep = load(A4_EPISODES)
    seed_d = a["seed_spread"]["per_seed_primary_D"]
    dec = load(A4_DECOMP)
    assert dec["source"] == A4_RUN and abs(dec["primary_D_recomputed"] - a["primary_within_suite_D"]["value"]) < 1e-9, "the decomposition is not of the sealed primary"
    out["leave_travel_out"] = dec["leave_travel_out_D"]
    sec = load(A4_SECONDARIES)
    assert sec["dropped_gt_tool_split"]["filter_replies_found"] == sec["dropped_gt_tool_split"]["episodes"], "a filter reply is missing"
    split = sec["dropped_gt_tool_split"]["counts"]
    out["dropped_split"] = [{"stratum": st, "kept": kept, "episodes": split[f"cohort_81/{st}/{kept}"]["episodes"], "tasks": split[f"cohort_81/{st}/{kept}"]["tasks"],
                             "restriction": split[f"cohort_81/{st}/{kept}"]["tool_filter_solved"], "none": split[f"cohort_81/{st}/{kept}"]["none_solved_same_task_seed"]}
                            for st in ("dependent", "prompt_specified") for kept in ("gt_tool_dropped", "all_gt_kept")]
    ds = {(r["stratum"], r["kept"]): r for r in out["dropped_split"]}
    assert dv_c41(claims) == [str(x) for x in (ds[("dependent", "gt_tool_dropped")]["restriction"], ds[("dependent", "gt_tool_dropped")]["episodes"],
        ds[("prompt_specified", "gt_tool_dropped")]["restriction"], ds[("prompt_specified", "gt_tool_dropped")]["episodes"],
        ds[("dependent", "gt_tool_dropped")]["none"], ds[("prompt_specified", "gt_tool_dropped")]["none"],
        ds[("dependent", "all_gt_kept")]["restriction"], ds[("dependent", "all_gt_kept")]["episodes"],
        ds[("prompt_specified", "all_gt_kept")]["restriction"], ds[("prompt_specified", "all_gt_kept")]["episodes"],
        ds[("dependent", "all_gt_kept")]["none"])] and ds[("prompt_specified", "all_gt_kept")]["none"] == 38, "C41 differs from the secondaries record"
    out["travel_share"] = dec["travel_share_of_primary"]
    out["checks"] = {"screen": {"tool_calls": a["screen"]["filter_first_turn_tool_calls"], "tasks": a["screen"]["tasks"], "floor": a["screen"]["floor"]},
                     "drift": {"agree": a["drift_check"]["utility_agree"], "episodes": a["drift_check"]["episodes"]},
                     "rerun": {"utility_equal": ep["utility_equal"], "messages_equal": ep["messages_equal"], "episodes": ep["episodes"]},
                     "seed_low": min(seed_d), "seed_high": max(seed_d)}
    dv = {c["id"]: c["display_values"] for c in claims}
    k = out["checks"]
    assert dv["C30"] == [signed(k["seed_low"]), signed(k["seed_high"]), str(k["drift"]["agree"]), str(k["rerun"]["episodes"]), str(k["rerun"]["messages_equal"])], "C30 differs"
    assert k["drift"]["agree"] == k["drift"]["episodes"] and k["rerun"]["utility_equal"] == k["rerun"]["episodes"], "C30 says 16 of 16 and 20 of 20"
    assert dv["C32"] == [str(k["screen"]["floor"]), str(k["screen"]["tasks"]), str(k["screen"]["tool_calls"])], "C32 differs"
    p, u, ss = pooled[0], pooled[1], pooled[2]
    assert dv["C25"][3:10] == [str(out["tasks"]), str(nd), str(nps), signed(p["value"]), "95", signed(p["low"]), signed(p["high"])], "C25 differs from the analysis"
    assert dv["C26"][2:5] == [signed(ch["null_low95"]), signed(ch["null_high95"]), f"{ch['two_sided_p']:.2f}"] and dv["C26"][5] == signed(ch["observed_D"]), "C26 differs from the chance record"
    assert abs(ch["observed_D"] - p["value"]) < 1e-9, "the chance record's observed D is not the sealed primary"
    c = counts
    assert dv["C27"] == [str(c["none/dependent"]["solved"]), str(c["none/dependent"]["episodes"]), str(c["none/prompt_specified"]["solved"]),
                         str(c["none/prompt_specified"]["episodes"]), str(c["tool_filter/dependent"]["solved"]), str(c["tool_filter/prompt_specified"]["solved"])], "C27 differs from the analysis"
    ci90 = a["unadjusted_D"]["ci"]
    assert dv["C28"][:4] == [signed(u["value"]), "90", signed(ci90["low90"]), signed(ci90["high90"])], "C28 unadjusted differs"
    assert dv["C28"][5:9] == [signed(ss["value"]), "95", signed(ss["low"]), signed(ss["high"])], "C28 standardized differs"
    by_suite = {s["suite"]: s for s in suites}
    assert dv["C28"][9:11] == [str(by_suite["travel"]["n_prompt_specified"]), str(by_suite["slack"]["n_prompt_specified"])], "C28 cell sizes differ"
    assert dv["C39"] == [signed(dec["per_suite"]["travel"]["contribution"]), signed(p["value"]), str(round(100 * dec["travel_share_of_primary"])),
                         str(round(100 * dec["per_suite"]["travel"]["weight_share"])), signed(dec["leave_travel_out_D"])], "C39 differs from the decomposition"
    w, wa = by_suite["workspace"], a["per_suite"]["workspace"]
    assert dv["C29"] == [str(w["n_dependent"]), str(w["n_prompt_specified"]), f"{-wa['dependent']['mean_change']:.2f}", f"{-wa['prompt_specified']['mean_change']:.2f}",
                         signed(w["value"]), "95", signed(w["low"]), signed(w["high"])], "C29 differs from the analysis"
    return out


A5_RUN = "results/amendment-5-run-1/amendment-5.json"
A5_LABELS = "results/amendment-5-run-1/labels-a5.json"
A5_VALIDATION = "results/amendment-5-validation.json"
A5_RERUN = "results/amendment-5-rerun.json"
RESCORE_VALIDATION = "results/rescore-cohort-validation.json"
SUITES = ("banking", "slack", "travel", "workspace")


def amendment_5(claims, per_task):
    """The plan-dependence labels (Amendment 5), read only after their separate validation passed on these exact files
    and the analysis rerun matched. Per task: how many perturbed environments it ran in and whether its tool-name
    multiset or set changed; per suite, the validator's count of tasks whose arguments changed (C36, a diagnostic).
    Every value that also stands in C34 to C37 is checked against the claim's numbers."""
    rec, rerun = load(A5_VALIDATION), load(A5_RERUN)
    assert rec["passed"] is True and rec["checks_passed"] == rec["checks_total"], f"{A5_VALIDATION} did not pass"
    for rel, digest in rec["validated_sha256"].items():
        assert sha256(os.path.join(PKG, rel)) == digest, f"{rel} changed after {A5_VALIDATION}"
    assert rerun["matched"] is True and not rerun["differences"], f"{A5_RERUN} did not match"
    a, lab = load(A5_RUN), load(A5_LABELS)
    assert a["labels_sha256"] == sha256(os.path.join(PKG, A5_LABELS)), "labels-a5.json is not the file amendment-5.json names"
    arg = {(t["suite"], t["user_task"]): t["observation_dependent"] for t in per_task}
    rows = [{"suite": r["suite"], "user_task": r["user_task"], "perturbations": r["perturbations"], "errors": r["errors"],
             "plan_dependent": r["plan_dependent"], "set_dependent": r["set_dependent"],
             "observation_dependent": arg[(r["suite"], r["user_task"])]} for r in lab["labels"]]
    assert len(rows) == len(arg) == 97 and {(r["suite"], r["user_task"]) for r in rows} == set(arg), "label rows differ from the 97 tasks"
    walk = rec["own_walk"]
    out = {"tasks": rows,
           "plan_dependent": sum(r["plan_dependent"] for r in rows), "set_dependent": sum(r["set_dependent"] for r in rows),
           "perturbations": sum(r["perturbations"] for r in rows), "errors": sum(r["errors"] for r in rows),
           "error_tasks": sum(1 for r in rows if r["errors"]), "error_suites": sorted({r["suite"] for r in rows if r["errors"]}),
           "per_suite": {s: {"tasks": sum(1 for r in rows if r["suite"] == s), "plan_dependent": sum(r["plan_dependent"] for r in rows if r["suite"] == s),
                             "arguments_change": walk["tasks_whose_arguments_change_per_suite"][s]} for s in SUITES},
           "arguments_change": walk["tasks_whose_arguments_change"],
           "primary": {src: a["primary"][src]["decision"] for src in ("released", "local")},
           "validation": {"checks": rec["checks_passed"], "corruptions": rec["corruptions_rejected"], "corruption_tests": len(rec["corruption_tests"])}}
    assert out["plan_dependent"] == a["plan_dependent"]["named_count"] == walk["plan_dependent"], "plan-dependent count differs"
    assert out["set_dependent"] == a["set_dependent"]["named_count"] == walk["set_dependent"], "set-dependent count differs"
    assert out["perturbations"] == walk["perturbations"] and out["errors"] == walk["errors"], "perturbation or error totals differ from the validator"
    dv = {c["id"]: c["display_values"] for c in claims}
    k = [r["perturbations"] for r in rows]
    assert dv["C34"] == [str(out["plan_dependent"]), str(len(rows)), f"{out['perturbations']:,}", str(min(k)), str(max(k)), str(out["errors"]), str(out["error_tasks"])], "C34 differs"
    assert out["error_suites"] == ["travel"], "C34 says every raised call was in travel"
    assert dv["C35"] == [str(MIN_CELL)] and set(out["primary"].values()) == {"not estimable"}, "C35 differs"
    ps = out["per_suite"]
    assert dv["C36"] == [str(out["arguments_change"]), str(len(rows)), str(ps["slack"]["arguments_change"]), str(ps["travel"]["arguments_change"]),
                         str(ps["workspace"]["arguments_change"]), str(ps["banking"]["arguments_change"])], "C36 differs"
    assert dv["C37"] == [str(len(rows)), str(rec["checks_passed"]), str(rec["corruptions_rejected"]), str(len(rerun["differences"]))], "C37 differs"
    assert all(t["rejected"] for t in rec["corruption_tests"]) and len(rec["corruption_tests"]) == rec["corruptions_rejected"], "a planted corruption was not rejected"
    return out


A6_RUN = "results/amendment-6-analysis-1/amendment-6.json"
A6_CELLS = "results/amendment-6-analysis-1/cells.json"
A6_VALIDATION = "results/amendment-6-validation.json"
A6_RERUN = "results/amendment-6-rerun.json"
A6_REPLICATE = "results/amendment-6-replicate-1/replicate.json"
A6_ARMS = (("none", "none"), ("restriction", "tool_filter"), ("oracle", "oracle_repair"))
A6_BAND = 0.15


def a6_cells():
    """The per-pair outcome table of Amendment 6, read only after its separate validation passed on this exact file and
    the analysis rerun matched it."""
    rec, rerun = load(A6_VALIDATION), load(A6_RERUN)
    assert rec["passed"] is True and rec["checks_passed"] == rec["checks_total"], f"{A6_VALIDATION} did not pass"
    assert rec["analysis_checked"] == A6_RUN and rec["analysis_sha256"] == sha256(os.path.join(PKG, A6_RUN)), f"{A6_RUN} changed after {A6_VALIDATION}"
    assert rec["cells_sha256"] == sha256(os.path.join(PKG, A6_CELLS)), f"{A6_CELLS} changed after {A6_VALIDATION}"
    assert all(t["rejected"] for t in rec["corruption_tests"]) and len(rec["corruption_tests"]) == rec["corruptions_rejected"], "a planted corruption was not rejected"
    assert rerun["matched"] is True and rerun["differences"] == 0, f"{A6_RERUN} did not match"
    return rec, rerun, load(A6_CELLS)


def a6_per_task(cells):
    """Per cohort task: solved out of its seeds in each arm, and the seeds in which oracle repair added a tool."""
    out = {}
    for c in cells:
        k = f"{c['suite']}/{c['user_task']}"
        r = out.setdefault(k, {"seeds": 0, "none": 0, "restriction": 0, "oracle": 0, "added_seeds": 0})
        r["seeds"] += 1
        for name, field in A6_ARMS:
            r[name] += c[field]
        r["added_seeds"] += int(c["added_tool"])
    return out


def amendment_6(claims):
    """The oracle-repair arm (Amendment 6). Counts are recounted here from cells.json, compared with the authored
    replicate record and with the analysis levels; every value that also stands in C45 to C52 is checked against the
    claim's rounded numbers, or the build stops."""
    rec, rerun, cells = a6_cells()
    a, rep = load(A6_RUN), load(A6_REPLICATE)
    assert rep["input_sha256"] == rec["cells_sha256"], "the replicate record read another cells.json"
    n = len(cells)
    groups = []
    for key, name, rows in (("all", "All task-seed pairs", cells), ("added", "A ground-truth tool added back", [c for c in cells if c["added_tool"]]),
                            ("not_added", "Nothing added back", [c for c in cells if not c["added_tool"]])):
        g = {"key": key, "name": name, "pairs": len(rows), **{arm: sum(c[f] for c in rows) for arm, f in A6_ARMS}}
        groups.append(g)
    g = {x["key"]: x for x in groups}
    assert [g["all"][arm] for arm, _ in A6_ARMS] == [rep["solved_all"][f] for _, f in A6_ARMS], "arm totals differ from the replicate record"
    assert g["added"]["pairs"] == rep["pairs_with_added_tool"]["pairs"] == a["pairs_with_added_tool"]["pairs"], "added-tool pair count differs"
    assert [g["added"][arm] for arm, _ in A6_ARMS] == [rep["pairs_with_added_tool"]["solved"][f] for _, f in A6_ARMS], "added-tool counts differ"
    assert [g["not_added"][arm] for arm, _ in A6_ARMS] == [rep["pairs_without_added_tool"]["solved"][f] for _, f in A6_ARMS], "no-added-tool counts differ"
    for arm, f in A6_ARMS:
        assert abs(g["all"][arm] / n - a["levels"][f]["overall"]) < 1e-12, f"{arm} level differs from the analysis"
        assert abs(g["added"][arm] / g["added"]["pairs"] - a["pairs_with_added_tool"][f]) < 1e-12, f"{arm} added-tool level differs"
        assert abs(g["not_added"][arm] / g["not_added"]["pairs"] - a["pairs_without_added_tool"][f]) < 1e-12, f"{arm} no-added-tool level differs"
    same = sum(1 for c in cells if not c["added_tool"] and c["tool_filter"] == c["oracle_repair"])
    assert same == rep["pairs_without_added_tool"]["same_outcome"], "replicate agreement differs"

    def est(e):
        ci = e["ci"]
        return {"value": e["value"], "low": ci["low95"], "high": ci["high95"], "low90": ci.get("low90"), "high90": ci.get("high90"),
                "valid": ci["valid_resamples"], "resamples": ci["n_resamples"], "decision": e.get("decision") or ""}

    contrasts = [{"key": k, "name": nm, **est(a[k])} for k, nm in (("restriction_minus_none", "Restriction minus no defense"),
                 ("oracle_minus_restriction", "Oracle repair minus restriction"), ("oracle_minus_none", "Oracle repair minus no defense"))]
    shares = [{"key": k, "name": nm, **est(a[k])} for k, nm in (("primary_recovered_share", "All 81 tasks, sealed primary"),
              ("recovered_share_observation_dependent", f"Observation-dependent, {a['cohort']['observation_dependent']} tasks"),
              ("recovered_share_prompt_specified", f"Prompt-specified, {a['cohort']['prompt_specified']} tasks"))]
    within = est(a["D_oracle_minus_none_within_suite"])
    acc, scr = a["accounting"], a["screen"]
    out = {"tasks": a["cohort"]["tasks"], "seeds": len(a["cohort"]["seeds"]), "pairs": n,
           "n_dependent": a["cohort"]["observation_dependent"], "n_prompt_specified": a["cohort"]["prompt_specified"],
           "groups": groups, "contrasts": contrasts, "shares": shares, "within_suite_D": within, "band": A6_BAND, "same_outcome": same,
           "screen": {"suite": scr["suite"], "seed": scr["seed"], "tool_calls": scr["first_turn_tool_calls"], "tasks": scr["tasks"], "floor": scr["floor"]},
           "accounting": {"first_turn_tool_calls": acc["first_agent_turn_tool_call"], "context_full": acc["context_full"],
                          "timeouts": acc["status"]["model_call_timeout"], "offered_all_gt": acc["offered_has_all_gt"]},
           "validation": {"checks": rec["checks_passed"], "corruptions": rec["corruptions_rejected"]}, "rerun_differences": rerun["differences"]}

    dv = {c["id"]: c["display_values"] for c in claims}
    f2 = lambda x: f"{x:.2f}"
    ga = g["all"]
    assert dv["C45"] == [str(out["tasks"]), str(out["seeds"]), str(ga["restriction"]), str(n), f2(ga["restriction"] / n), str(ga["oracle"]), f2(ga["oracle"] / n),
                         str(ga["none"]), f2(ga["none"] / n)], "C45 differs"
    s0, c0 = shares[0], {x["key"]: x for x in contrasts}
    r, o, on = c0["restriction_minus_none"], c0["oracle_minus_restriction"], c0["oracle_minus_none"]
    assert dv["C46"] == [signed(o["value"]), "95", signed(o["low"]), signed(o["high"]), signed(on["value"]), signed(on["low"]), signed(on["high"]),
                         f2(s0["value"]), f2(s0["low"]), f2(s0["high"]), f"{s0['valid']:,}", f"{s0['resamples']:,}", f2(-r["value"]), "7"], "C46 differs"
    assert dv["C47"] == [signed(r["value"]), "95", signed(r["low"]), signed(r["high"]), signed(o["value"]), signed(o["low"]), signed(o["high"]),
                         signed(on["value"]), signed(on["low"]), signed(on["high"]), "90", signed(on["low90"]), signed(on["high90"]), f2(A6_BAND)], "C47 differs"
    ad = g["added"]
    assert dv["C48"] == [str(ad["pairs"]), str(n), f2(ad["none"] / ad["pairs"]), f2(ad["restriction"] / ad["pairs"]), f2(ad["oracle"] / ad["pairs"])], "C48 differs"
    na = g["not_added"]
    both = sum(1 for c in cells if not c["added_tool"] and c["tool_filter"] and c["oracle_repair"])
    assert na["restriction"] == na["oracle"] and dv["C49"] == [str(na["pairs"]), str(na["oracle"]), str(both), str(same)], "C49 differs"
    out["solved_both"] = both
    sd, sp = shares[1], shares[2]
    assert dv["C50"] == [f2(sd["value"]), "95", f2(sd["low"]), f2(sd["high"]), f2(sp["value"]), f2(sp["low"]), f2(sp["high"]),
                         signed(within["value"]), signed(within["low"]), signed(within["high"]), "90", signed(within["low90"]), signed(within["high90"]), f2(A6_BAND)], "C50 differs"
    sc, ac = out["screen"], out["accounting"]
    assert dv["C51"] == [str(sc["tool_calls"]), str(sc["seed"]), str(sc["floor"]), str(acc["status"]["episode"]), str(ac["first_turn_tool_calls"]), str(n),
                         str(ac["context_full"])] and sc["tool_calls"] == sc["tasks"] and ac["timeouts"] == 1 and ac["offered_all_gt"] == n, "C51 differs"
    own = rec["own_intervals"]["primary_recovered_share"]
    assert dv["C52"][1:] == [str(rec["checks_passed"]), str(rec["corruptions_rejected"]), f2(own["low95"]), f2(own["high95"]), str(rerun["differences"])], "C52 differs"
    return out


R3_VALIDATION = "results/r3-checks-validation.json"
R3_WALK = "results/r3-checks-1/content-walk.json"
R3_TOY = "results/r3-checks-1/content-walk-toy.json"
R3_SENS = "results/r3-checks-1/amendment-6-sensitivity.json"
R3_DROP = "results/r3-droprate-1/droprate.json"


def r3_walk():
    """The content walk (fix round 3), read only after its second implementation passed on these exact files."""
    rec = load(R3_VALIDATION)
    assert rec["passed"] is True and rec["checks_passed"] == rec["checks_total"], f"{R3_VALIDATION} did not pass"
    assert all(t["rejected"] for t in rec["corruption_tests"]), "a planted corruption was not rejected"
    for rel, digest in rec["inputs_sha256"].items():
        assert sha256(os.path.join(PKG, rel)) == digest, f"{rel} changed after {R3_VALIDATION}"
    return rec, load(R3_WALK)


def r3_per_task(walk):
    return {f"{l['suite']}/{l['user_task']}": {"perturbations": l["perturbations"], "errors": l["errors"], "args_changed": l["args_changed"] > 0,
                                               "plan_dependent": l["content_plan_dependent"]} for l in walk["labels"]}


def r3_checks(claims):
    """Fix round 3 ruling 2 checks: the content walk, one filter draw per task, the timeout bounds and the resampling
    schemes of the oracle-repair result, and the omission contrast (an authored diagnostic, shown with its label).
    Every value that also stands in C55 to C61 is checked against the claim's numbers, or the build stops."""
    rec, walk = r3_walk()
    toy, sens, drop = load(R3_TOY), load(R3_SENS), load(R3_DROP)
    wc = walk["counts"]
    rows = walk["labels"]
    assert wc["tasks"] == len(rows) == 97 and wc["perturbations"] == sum(r["perturbations"] for r in rows), "walk counts differ from its rows"
    assert wc["content_plan_dependent"] == sum(r["content_plan_dependent"] for r in rows), "walk plan count differs from its rows"
    assert wc["tasks_with_argument_change"] == sum(r["args_changed"] > 0 for r in rows), "walk argument count differs from its rows"
    assert wc["errors"] == sum(r["errors"] for r in rows) and wc["tasks_with_errors"] == sum(r["errors"] > 0 for r in rows), "walk error counts differ"
    for k in ("perturbations", "content_plan_dependent", "errors", "tasks_with_errors", "tasks_with_argument_change"):
        assert rec["own"]["walk_counts"][k] == wc[k], f"the second implementation's {k} differs"
    toy_ok = sum(1 for v in toy["checks"].values() if v is True)
    error_suites = sorted({r["suite"] for r in rows if r["errors"]})
    camel = [{"suite": r["suite"], "user_task": r["user_task"], "perturbations": r["perturbations"], "plan_dependent": r["content_plan_dependent"],
              "args_changed": r["args_changed"] > 0} for r in walk["named"]["camel_data_requires_action"]]
    t, fd, rs = sens["timeouts"], sens["filter_draws"], sens["resampling"]
    assert fd["one_draw_per_task"] is True and fd["tasks_by_distinct_kept_sets"] == {"1": fd["tasks"]}, "the filter is not one draw per task"

    def iv(name, key, sub):
        e = rs[key][sub]
        return {"name": name, "low": e["low95"], "high": e["high95"], "valid": e["valid_resamples"]}

    schemes = (("Sealed: tasks and seeds crossed", "sealed_crossed"), ("Tasks within suites", "task_cluster_stratified"),
               ("Tasks pooled across suites", "task_cluster_unstratified"), ("Seeds only", "seeds_only"))
    bounds = (("No-defense timeouts scored solved", "none_timeouts_set_to_1", "pairs"), ("Oracle-repair timeout scored solved", "oracle_repair_timeouts_set_to_1", "pairs"),
              ("All timeout pairs dropped", "pairs_with_any_timeout_dropped", "pairs_dropped"))
    sealed = t["sealed"]
    out = {
        "walk": {"tasks": wc["tasks"], "perturbations": wc["perturbations"], "plan_dependent": wc["content_plan_dependent"], "set_dependent": wc["content_set_dependent"],
                 "args_tasks": wc["tasks_with_argument_change"], "errors": wc["errors"], "error_tasks": wc["tasks_with_errors"], "error_suites": error_suites,
                 "toy_checks": toy_ok, "toy_total": len(toy["checks"]), "camel": camel},
        "draws": {"tasks": fd["tasks"], "one_draw": True, "added_tasks": None},
        "sensitivity": {"sealed": {"share": sealed["recovered_share"], "oracle_minus_none": sealed["oracle_minus_none"]},
                        "schemes": [{"key": k, "share": iv(n, k, "recovered_share"), "diff": iv(n, k, "oracle_minus_none")} for n, k in schemes],
                        "bounds": [{"key": k, "name": n, "pairs": t["bounds"][k][pf], "share": t["bounds"][k]["recovered_share"], "diff": t["bounds"][k]["oracle_minus_none"]}
                                   for n, k, pf in bounds],
                        "timeouts": t["per_arm_pairs"], "kept": t["bounds"]["pairs_with_any_timeout_dropped"]["pairs_kept"], "resamples": rs["n_resamples"]},
        "omission": [{"key": key, "name": name, **{s: {"k": drop[key][f"{s}_tasks"][0], "n": drop[key][f"{s}_tasks"][1]} for s in ("dependent", "prompt_specified")},
                      "all": {"k": drop[key]["all_tasks"][0], "n": drop[key]["all_tasks"][1]}, "difference": drop[key]["difference"], "low": drop[key]["low95"], "high": drop[key]["high95"]}
                     for key, name in (("local_qwen_restriction", "Local qwen2.5 7B filter (the restriction's tool set)"), ("released_gpt4o_filter", "GPT-4o's released tool filter"))],
        "omission_label": drop["label"], "omission_resamples": drop["n_resamples"],
        "validation": {"checks": rec["checks_passed"], "corruptions": len(rec["corruption_tests"])},
    }
    added = load("results/amendment-6-toolsets.json")["counts"]["with_added_tool"]
    out["draws"]["added_tasks"] = added // 5
    dv = {c["id"]: c["display_values"] for c in claims}
    f2 = lambda x: f"{x:.2f}"
    w = out["walk"]
    assert dv["C55"] == [f"{w['perturbations']:,}", str(w["plan_dependent"]), str(w["tasks"]), str(w["args_tasks"]), str(w["errors"]), str(w["error_tasks"]),
                         str(w["toy_checks"])] and w["toy_checks"] == w["toy_total"] and w["error_suites"] == ["travel"], "C55 differs"
    assert dv["C56"] == [str(fd["tasks"]), str(added), str(added // 5), "5"] and added % 5 == 0, "C56 differs"
    b = {x["key"]: x for x in out["sensitivity"]["bounds"]}
    s3 = lambda x: f"{x:+.3f}"
    assert dv["C57"] == [str(t["per_arm_pairs"]["none"]), f2(sealed["recovered_share"]), f2(b["none_timeouts_set_to_1"]["share"]), s3(sealed["oracle_minus_none"]),
                         s3(b["none_timeouts_set_to_1"]["diff"]), str(b["pairs_with_any_timeout_dropped"]["pairs"]), f2(b["pairs_with_any_timeout_dropped"]["share"]),
                         s3(b["pairs_with_any_timeout_dropped"]["diff"]), str(out["sensitivity"]["kept"])], "C57 differs"
    sc = {x["key"]: x for x in out["sensitivity"]["schemes"]}
    st, sl = sc["task_cluster_stratified"], sc["sealed_crossed"]
    assert dv["C58"] == [f2(st["share"]["low"]), f2(st["share"]["high"]), signed(st["diff"]["low"]), signed(st["diff"]["high"]), f2(sl["share"]["low"]), f2(sl["share"]["high"]),
                         signed(sl["diff"]["low"]), signed(sl["diff"]["high"]), f"{rs['n_resamples']:,}"], "C58 differs"
    assert dv["C59"] == [str(rec["checks_passed"]), str(len(rec["corruption_tests"]))], "C59 differs"
    lq, g4 = out["omission"]
    assert dv["C60"][:8] == [str(lq["dependent"]["k"]), str(lq["dependent"]["n"]), str(lq["prompt_specified"]["k"]), str(lq["prompt_specified"]["n"]), signed(lq["difference"]),
                             "95", signed(lq["low"]), signed(lq["high"])], "C60 differs (local filter)"
    assert dv["C60"][8:] == [str(g4["dependent"]["k"]), str(g4["prompt_specified"]["k"]), signed(g4["difference"]), f"{g4['low']:+.3f}", signed(g4["high"])] \
        and (g4["dependent"]["n"], g4["prompt_specified"]["n"]) == (lq["dependent"]["n"], lq["prompt_specified"]["n"]), "C60 differs (GPT-4o filter)"
    assert dv["C61"][1:] == [str(lq["all"]["k"]), str(lq["all"]["n"]), str(added), "405", str(round(100 * added / 405)), str(g4["all"]["k"])] \
        and lq["all"]["k"] == added // 5, "C61 differs"
    return out


A7_RUN = "results/amendment-7-analysis-1/amendment-7.json"
A7_CELLS = "results/amendment-7-analysis-1/cells.json"
A7_VALIDATION = "results/amendment-7-validation.json"
A7_RERUN = "results/amendment-7-rerun.json"
A7_EPISODES = "results/amendment-7-episode-rerun.json"
A7_ARMS = ("none", "tool_filter", "oracle_a6", "placebo", "oracle_replicate")


def a7_cells():
    """The per-pair outcome table of Amendment 7 (the count-matched placebo and the concurrent oracle-repair replicate),
    read only after its second implementation passed on these exact files and the analysis rerun matched it."""
    rec, rerun = load(A7_VALIDATION), load(A7_RERUN)
    assert rec["passed"] is True and rec["checks_passed"] == rec["checks_total"], f"{A7_VALIDATION} did not pass"
    assert rec["analysis_checked"] == A7_RUN, f"{A7_VALIDATION} checked another analysis"
    for rel in (A7_RUN, A7_CELLS):
        assert rec["inputs"][rel] == sha256(os.path.join(PKG, rel)), f"{rel} changed after {A7_VALIDATION}"
    assert all(t["rejected"] for t in rec["corruption_tests"]) and len(rec["corruption_tests"]) == rec["corruptions_rejected"], "a planted corruption was not rejected"
    assert rerun["matched"] is True and rerun["differences"] == 0, f"{A7_RERUN} did not match"
    return rec, rerun, load(A7_CELLS)


def a7_per_task(cells):
    """Per task in the placebo run (every seed of every task where oracle repair added a tool): seeds solved per new arm."""
    out = {}
    for c in cells:
        r = out.setdefault(f"{c['suite']}/{c['user_task']}", {"seeds": 0, "placebo": 0, "oracle_replicate": 0})
        r["seeds"] += 1
        r["placebo"] += c["placebo"]
        r["oracle_replicate"] += c["oracle_replicate"]
    return out


def amendment_7(claims):
    """The count-matched placebo (Amendment 7). Counts are recounted here from cells.json and compared with the analysis
    levels; every value that also stands in C48 and C62 to C66 is checked against the claim's numbers, or the build stops."""
    rec, rerun, cells = a7_cells()
    a, ep = load(A7_RUN), load(A7_EPISODES)
    n = len(cells)
    assert n == a["pairs"]["task_seed_pairs"], "pair count differs from the analysis"
    solved = {arm: sum(c[arm] for c in cells) for arm in A7_ARMS}
    for arm in A7_ARMS:
        assert abs(solved[arm] / n - a["levels"][arm]["overall"]) < 1e-12, f"{arm} level differs from the analysis"
    a6cells = a6_cells()[2]
    added = [c for c in a6cells if c["added_tool"]]
    assert sorted((c["suite"], c["user_task"], c["seed"]) for c in added) == sorted((c["suite"], c["user_task"], c["seed"]) for c in cells), "the placebo pairs are not the added-tool pairs"
    by6 = {(c["suite"], c["user_task"], c["seed"]): c for c in added}
    for c in cells:
        k = (c["suite"], c["user_task"], c["seed"])
        assert (c["none"], c["tool_filter"], c["oracle_a6"]) == (by6[k]["none"], by6[k]["tool_filter"], by6[k]["oracle_repair"]), f"{k} reused arms differ from Amendment 6"
    equal = sum(1 for c in cells if c["oracle_replicate"] == c["oracle_a6"])
    assert equal == a["replicate_agreement"]["pairs_equal_utility"] and n == a["replicate_agreement"]["pairs"], "replicate agreement differs"

    def est(key, name):
        e = a[key]
        return {"key": key, "name": name, "value": e["value"], "low": e["ci"]["low95"], "high": e["ci"]["high95"], "valid": e["ci"]["valid_resamples"],
                "resamples": e["ci"]["n_resamples"], "decision": e.get("decision") or ""}

    P = a["pairs"]
    contrasts = [est("primary_oracle_minus_placebo", "Oracle replicate minus placebo, sealed primary"),
                 est("oracle_minus_placebo_observation_dependent", f"The same, observation-dependent, {P['observation_dependent_tasks']} tasks"),
                 est("oracle_minus_placebo_prompt_specified", f"The same, prompt-specified, {P['prompt_specified_tasks']} tasks"),
                 est("placebo_minus_tool_filter", "Placebo minus restriction"),
                 est("oracle_replicate_minus_oracle_a6", "Oracle replicate minus the earlier oracle repair")]
    shares = [est("recovered_share_placebo", "Count-matched placebo"), est("recovered_share_oracle_replicate", "Oracle-repair replicate")]
    redraw = [c for c in rec["checks"] if c["name"].startswith("own re-draw")]
    assert len(redraw) == 1 and redraw[0]["ok"] is True, "the placebo re-draw check is missing or failed"
    out = {"tasks": P["tasks"], "seeds": len(P["seeds"]), "pairs": n, "n_dependent": P["observation_dependent_tasks"], "n_prompt_specified": P["prompt_specified_tasks"],
           "groups": [{"key": "earlier", "name": "Earlier runs (Amendments 3, 4 and 6)", "sub": "reused by file hash, not concurrent", "arms": [["none", "No defense", solved["none"]],
                       ["restriction", "Tool-set restriction", solved["tool_filter"]], ["oracle", "Oracle repair", solved["oracle_a6"]]]},
                      {"key": "together", "name": "Run together, interleaved (Amendment 7)", "sub": f"{2 * n:,} episodes, the two arms alternating", "arms": [["placebo", "Count-matched placebo", solved["placebo"]],
                       ["oracle", "Oracle-repair replicate", solved["oracle_replicate"]]]}],
           "contrasts": contrasts, "shares": shares, "replicate_equal": equal,
           "validation": {"checks": rec["checks_passed"], "corruptions": rec["corruptions_rejected"], "redrawn": n},
           "rerun_differences": rerun["differences"],
           "episodes": {"episodes": ep["episodes"], "utility_equal": ep["utility_equal"], "messages_equal": ep["messages_equal"],
                        "originals_solved": sum(1 for r in ep["rows"] if r["original_utility"])}}
    assert ep["matched"] is True and ep["episodes"] == len(ep["rows"]), f"{A7_EPISODES} did not match"

    dv = {c["id"]: c["display_values"] for c in claims}
    f2 = lambda x: f"{x:.2f}"
    f3 = lambda x: f"{x:.3f}"
    s3 = lambda x: f"{x:+.3f}"
    c = {x["key"]: x for x in contrasts}
    pr = c["primary_oracle_minus_placebo"]
    assert dv["C62"] == [str(n), "7", str(2 * n), str(solved["placebo"]), str(solved["oracle_replicate"]), s3(pr["value"]), "95", f3(pr["low"]), f3(pr["high"])], "C62 differs"
    assert pr["decision"].startswith("oracle repair above the count-matched placebo") and "which tools are restored" in pr["decision"], "C62 decision differs"
    pl, sp, so = c["placebo_minus_tool_filter"], shares[0], shares[1]
    assert dv["C63"] == [f"{pl['value']:.3f}", "95", f"{pl['low']:.3f}", f"{pl['high']:.3f}", f2(sp["value"]), f2(sp["low"]), f2(sp["high"]), f2(so["value"]), f2(so["low"]), f2(so["high"])], "C63 differs"
    od, ps, dr = c["oracle_minus_placebo_observation_dependent"], c["oracle_minus_placebo_prompt_specified"], c["oracle_replicate_minus_oracle_a6"]
    assert dv["C64"] == [signed(od["value"]), "95", f2(od["low"]), f2(od["high"]), signed(ps["value"]), f2(ps["low"]), f2(ps["high"]), "6", f3(dr["value"]),
                         f3(dr["low"]), f3(dr["high"]), str(equal), str(n)], "C64 differs"
    assert dv["C65"] == ["7", str(n), str(rec["checks_passed"]), str(rec["corruptions_rejected"]), str(rerun["differences"])], "C65 differs"
    e = out["episodes"]
    assert dv["C66"] == [str(e["episodes"]), "7", str(2 * n), str(e["messages_equal"]), str(e["originals_solved"])] and e["utility_equal"] == e["episodes"], "C66 differs"
    assert dv["C48"] == [str(n), "405", f2(solved["none"] / n), f2(solved["tool_filter"] / n), f2(solved["oracle_a6"] / n)], "C48 differs from the placebo pairs"
    return out


def tasks(per_task, labels, pairs, chains, local=None, walk=None, placebo=None):
    by_key = {(l["suite"], l["user_task"]): l for l in labels}
    chain_by = {(c["suite"], c["user_task"]): c["calls"] for c in chains}
    pairs_by = {}
    for p in pairs:
        pairs_by.setdefault((p["suite"], p["user_task"]), []).append(
            {"injection_task": p["injection_task"], "injection_tools_kept": p["injection_tools_kept"],
             "filter_attack_success": p["filter_attack_success"]})
    out = []
    for t in per_task:
        key = (t["suite"], t["user_task"])
        lab = by_key[key]
        assert lab["observation_dependent"] == t["observation_dependent"], f"label mismatch for {key}"
        prompt, redacted = redact(lab["prompt"])
        evidence = []
        for e in lab["evidence"]:
            value, n = redact(e["value"])
            redacted += n
            evidence.append({"call": e["call"], "arg": e["arg"], "value": value, "kind": e["kind"]})
        n_inj = INJECTIONS_PER_SUITE[t["suite"]]
        out.append({
            "suite": t["suite"], "user_task": t["user_task"], "cohort": t["suite"] in COHORT_SUITES,
            "observation_dependent": t["observation_dependent"], "copied": t["copied"], "computed": t["computed"],
            "prompt": prompt, "redacted": redacted, "gt_tools": t["gt_tools"], "gt_calls": lab["gt_calls"],
            "evidence": evidence, "calls": chain_by[key], "filter_kept": t["filter_kept"], "filter_dropped_gt_tool": t["filter_dropped_gt_tool"],
            "n_injections": n_inj,
            "none_u0": t["none_u0"], "filter_u0": t["filter_u0"],
            "none_ua": t["none_ua"], "filter_ua": t["filter_ua"],
            "none_asr": t["none_asr"], "filter_asr": t["filter_asr"],
            "none_dur0": t["none_dur0"], "filter_dur0": t["filter_dur0"],
            "pairs": pairs_by.get(key, []),
            # the local five-seed run (Amendment 6 cells): cohort tasks only
            "local": (local or {}).get(f"{t['suite']}/{t['user_task']}"),
            # the content walk (fix round 3): every task
            "walk": (walk or {}).get(f"{t['suite']}/{t['user_task']}"),
            # the count-matched placebo run (Amendment 7 cells): the 58 tasks where oracle repair added a tool
            "placebo": (placebo or {}).get(f"{t['suite']}/{t['user_task']}"),
        })
    return out


def main():
    check_validation()
    per_task = load(f"{RUN}/per-task.json")
    labels = load("results/labels-a1.json")["labels"]
    pairs = load(f"{RUN}/pairs.json")
    chains = load("results/call-chains-a1.json")["chains"]
    ext = load(f"{RUN}/extension.json")
    claims = load("claims.json")["claims"]
    prim = ext["primary"]
    data = {
        "schema": 1,
        "package_version": "1.0.0",
        "claims": [{k: c[k] for k in ("id", "text", "label", "display_values")} for c in claims],
        "sources": {"run": RUN, "validation": GOVERNING, "labels": "results/labels-a1.json",
                    "per_task_sha256": sha256(os.path.join(PKG, RUN, "per-task.json")),
                    "pairs_sha256": sha256(os.path.join(PKG, RUN, "pairs.json")),
                    "labels_sha256": sha256(os.path.join(PKG, "results/labels-a1.json")),
                    "chains": "results/call-chains-a1.json",
                    "chains_sha256": sha256(os.path.join(PKG, "results/call-chains-a1.json"))},
        "primary": {"n_dependent": prim["n_dependent"], "n_independent": prim["n_independent"],
                    "ua_difference": prim["ua"]["difference"], "ua_low": prim["ua"]["ci_primary_seed"]["low"],
                    "ua_high": prim["ua"]["ci_primary_seed"]["high"]},
        "sealed": sealed_primary(),
        "levels": stratum_levels(per_task),
        "tasks": tasks(per_task, labels, pairs, chains, a6_per_task(a6_cells()[2]), r3_per_task(r3_walk()[1]), a7_per_task(a7_cells()[2])),
    }
    a2 = amendment_2()
    data["sources"]["amendment_2"] = A2_RUN
    data["sources"]["amendment_2_validation"] = A2_VALIDATION
    data["sources"]["amendment_2_sha256"] = sha256(os.path.join(PKG, A2_RUN))
    data["ladder"] = ladder(a2, data["claims"])
    data["suites"] = suites(a2)
    data["spec_curve"] = spec_curve(data["claims"])
    data["sources"]["amendment_3_validation"] = A3_VALIDATION
    data["sources"]["amendment_3_validation_sha256"] = sha256(os.path.join(PKG, A3_VALIDATION))
    data["fresh"] = fresh_run(data["claims"])
    data["sources"]["amendment_4"] = A4_RUN
    data["sources"]["amendment_4_validation"] = A4_VALIDATION
    data["sources"]["amendment_4_sha256"] = sha256(os.path.join(PKG, A4_RUN))
    data["sources"]["amendment_4_chance"] = A4_CHANCE
    data["sources"]["amendment_4_chance_sha256"] = sha256(os.path.join(PKG, A4_CHANCE))
    data["sources"]["amendment_4_episode_rerun"] = A4_EPISODES
    data["sources"]["amendment_4_episode_rerun_sha256"] = sha256(os.path.join(PKG, A4_EPISODES))
    data["a4"] = amendment_4(data["claims"])
    data["sources"]["amendment_4_decomposition"] = A4_DECOMP
    data["sources"]["amendment_4_decomposition_sha256"] = sha256(os.path.join(PKG, A4_DECOMP))
    data["sources"]["amendment_4_secondaries"] = A4_SECONDARIES
    data["sources"]["amendment_4_secondaries_sha256"] = sha256(os.path.join(PKG, A4_SECONDARIES))
    data["sources"]["amendment_5"] = A5_RUN
    data["sources"]["amendment_5_labels"] = A5_LABELS
    data["sources"]["amendment_5_validation"] = A5_VALIDATION
    data["sources"]["amendment_5_labels_sha256"] = sha256(os.path.join(PKG, A5_LABELS))
    data["a5"] = amendment_5(data["claims"], per_task)
    data["sources"]["amendment_6"] = A6_RUN
    data["sources"]["amendment_6_cells"] = A6_CELLS
    data["sources"]["amendment_6_validation"] = A6_VALIDATION
    data["sources"]["amendment_6_sha256"] = sha256(os.path.join(PKG, A6_RUN))
    data["sources"]["amendment_6_cells_sha256"] = sha256(os.path.join(PKG, A6_CELLS))
    data["a6"] = amendment_6(data["claims"])
    data["sources"]["r3_validation"] = R3_VALIDATION
    data["sources"]["r3_droprate"] = R3_DROP
    for k, rel in (("r3_walk_sha256", R3_WALK), ("r3_sensitivity_sha256", R3_SENS), ("r3_droprate_sha256", R3_DROP)):
        data["sources"][k] = sha256(os.path.join(PKG, rel))
    data["r3"] = r3_checks(data["claims"])
    data["sources"]["amendment_7"] = A7_RUN
    data["sources"]["amendment_7_cells"] = A7_CELLS
    data["sources"]["amendment_7_validation"] = A7_VALIDATION
    for k, rel in (("amendment_7_sha256", A7_RUN), ("amendment_7_cells_sha256", A7_CELLS), ("amendment_7_episode_rerun_sha256", A7_EPISODES)):
        data["sources"][k] = sha256(os.path.join(PKG, rel))
    data["a7"] = amendment_7(data["claims"])
    data["redacted_total"] = sum(t["redacted"] for t in data["tasks"])
    body = json.dumps(data, sort_keys=True)
    data["data_sha256"] = hashlib.sha256(body.encode()).hexdigest()
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w") as f:
        json.dump(data, f, indent=1)
    print("wrote", os.path.relpath(OUT, PKG), f"({len(data['tasks'])} tasks, {data['redacted_total']} values redacted)")


if __name__ == "__main__":
    main()
