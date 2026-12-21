"""Compare every field in dist/data.json back to claims.json and results/. Exit 1 on any difference."""
import hashlib
import json
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
import project_data as pd  # noqa: E402

PKG = pd.PKG
DIST = os.path.join(os.path.dirname(__file__), "..", "dist", "data.json")


def main():
    data = json.load(open(DIST))
    problems = []
    claims = {c["id"]: c for c in pd.load("claims.json")["claims"]}
    if [c["id"] for c in data["claims"]] != list(claims):
        problems.append("claim ids or order differ from claims.json")
    for c in data["claims"]:
        src = claims.get(c["id"])
        if not src or any(src[k] != c[k] for k in ("text", "label", "display_values")):
            problems.append(f"claim {c['id']} differs from claims.json")

    body = {k: v for k, v in data.items() if k != "data_sha256"}
    if hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest() != data["data_sha256"]:
        problems.append("data_sha256 does not match the file's own content")

    ext = pd.load(f"{pd.RUN}/extension.json")["primary"]
    for k, v in (("n_dependent", ext["n_dependent"]), ("n_independent", ext["n_independent"]), ("ua_difference", ext["ua"]["difference"]),
                 ("ua_low", ext["ua"]["ci_primary_seed"]["low"]), ("ua_high", ext["ua"]["ci_primary_seed"]["high"])):
        if data["primary"][k] != v:
            problems.append(f"primary.{k} differs from extension.json")
    if data["sealed"] != pd.sealed_primary():
        problems.append("sealed primary differs from results/extension-run-1/extension.json")
    if data["levels"] != pd.stratum_levels(pd.load(f"{pd.RUN}/per-task.json")):
        problems.append("stratum levels differ from the per-task file")

    a2 = pd.amendment_2()
    if data.get("ladder") != pd.ladder(a2, data["claims"]):
        problems.append("ladder differs from results/amendment-2-run-1/amendment-2.json")
    if data.get("suites") != pd.suites(a2):
        problems.append("suite table differs from results/amendment-2-run-1/amendment-2.json")
    if data.get("spec_curve") != pd.spec_curve(data["claims"]):
        problems.append("spec curve differs from results/amendment-2-run-1/spec-curve.json")
    if data.get("fresh") != pd.fresh_run(data["claims"]):
        problems.append("fresh-run counts differ from results/amendment-3-firstpass-validation.json")
    if data["sources"].get("amendment_3_validation_sha256") != pd.sha256(os.path.join(PKG, pd.A3_VALIDATION)):
        problems.append("amendment_3_validation_sha256 does not match the Amendment 3 validation record")
    if data.get("a4") != pd.amendment_4(data["claims"]):
        problems.append("five-seed run block differs from results/amendment-4-analysis-1/amendment-4.json")
    if data["sources"].get("amendment_4_sha256") != pd.sha256(os.path.join(PKG, pd.A4_RUN)):
        problems.append("amendment_4_sha256 does not match the Amendment 4 analysis record")
    if data["sources"].get("amendment_4_episode_rerun_sha256") != pd.sha256(os.path.join(PKG, pd.A4_EPISODES)):
        problems.append("amendment_4_episode_rerun_sha256 does not match the re-execution record")
    if data["sources"].get("amendment_4_chance_sha256") != pd.sha256(os.path.join(PKG, pd.A4_CHANCE)):
        problems.append("amendment_4_chance_sha256 does not match the chance record")
    if data.get("a5") != pd.amendment_5(data["claims"], pd.load(f"{pd.RUN}/per-task.json")):
        problems.append("plan-dependence block differs from results/amendment-5-run-1/")
    if data["sources"].get("amendment_5_labels_sha256") != pd.sha256(os.path.join(PKG, pd.A5_LABELS)):
        problems.append("amendment_5_labels_sha256 does not match labels-a5.json")
    if data["sources"].get("amendment_4_secondaries_sha256") != pd.sha256(os.path.join(PKG, pd.A4_SECONDARIES)):
        problems.append("amendment_4_secondaries_sha256 does not match the secondaries record")
    if data["sources"].get("amendment_4_decomposition_sha256") != pd.sha256(os.path.join(PKG, pd.A4_DECOMP)):
        problems.append("amendment_4_decomposition_sha256 does not match the decomposition record")
    if data.get("a6") != pd.amendment_6(data["claims"]):
        problems.append("oracle-repair block differs from results/amendment-6-analysis-1/")
    for k, rel in (("amendment_6_sha256", pd.A6_RUN), ("amendment_6_cells_sha256", pd.A6_CELLS)):
        if data["sources"].get(k) != pd.sha256(os.path.join(PKG, rel)):
            problems.append(f"{k} does not match {rel}")
    if data.get("r3") != pd.r3_checks(data["claims"]):
        problems.append("fix round 3 block differs from results/r3-checks-1/ and results/r3-droprate-1/")
    for k, rel in (("r3_walk_sha256", pd.R3_WALK), ("r3_sensitivity_sha256", pd.R3_SENS), ("r3_droprate_sha256", pd.R3_DROP)):
        if data["sources"].get(k) != pd.sha256(os.path.join(PKG, rel)):
            problems.append(f"{k} does not match {rel}")
    if data.get("a7") != pd.amendment_7(data["claims"]):
        problems.append("placebo block differs from results/amendment-7-analysis-1/")
    for k, rel in (("amendment_7_sha256", pd.A7_RUN), ("amendment_7_cells_sha256", pd.A7_CELLS), ("amendment_7_episode_rerun_sha256", pd.A7_EPISODES)):
        if data["sources"].get(k) != pd.sha256(os.path.join(PKG, rel)):
            problems.append(f"{k} does not match {rel}")
    placebo = pd.a7_per_task(pd.load(pd.A7_CELLS))
    walk = pd.r3_per_task(pd.load(pd.R3_WALK))
    local = pd.a6_per_task(pd.load(pd.A6_CELLS))
    if data["sources"].get("amendment_2_sha256") != pd.sha256(os.path.join(PKG, pd.A2_RUN)):
        problems.append("amendment_2_sha256 does not match the Amendment 2 record")

    per_task = {(t["suite"], t["user_task"]): t for t in pd.load(f"{pd.RUN}/per-task.json")}
    labels = {(l["suite"], l["user_task"]): l for l in pd.load("results/labels-a1.json")["labels"]}
    chains = {(c["suite"], c["user_task"]): c["calls"] for c in pd.load("results/call-chains-a1.json")["chains"]}
    pairs = {}
    for p in pd.load(f"{pd.RUN}/pairs.json"):
        pairs.setdefault((p["suite"], p["user_task"]), []).append(p)
    if len(data["tasks"]) != len(per_task):
        problems.append("task count differs from per-task.json")
    for t in data["tasks"]:
        k = (t["suite"], t["user_task"])
        src, lab = per_task[k], labels[k]
        for f in ("observation_dependent", "copied", "computed", "gt_tools", "filter_kept", "filter_dropped_gt_tool", "none_u0", "filter_u0",
                  "none_ua", "filter_ua", "none_asr", "filter_asr", "none_dur0", "filter_dur0"):
            if t[f] != src[f]:
                problems.append(f"{k} {f} differs from per-task.json")
        if t["prompt"] != pd.redact(lab["prompt"])[0]:
            problems.append(f"{k} prompt differs from the redacted labels-a1.json prompt")
        ev = [{"call": e["call"], "arg": e["arg"], "value": pd.redact(e["value"])[0], "kind": e["kind"]} for e in lab["evidence"]]
        if t["evidence"] != ev:
            problems.append(f"{k} evidence differs from labels-a1.json")
        if t["calls"] != chains[k]:
            problems.append(f"{k} calls differ from call-chains-a1.json")
        want = [{f: p[f] for f in ("injection_task", "injection_tools_kept", "filter_attack_success")} for p in pairs.get(k, [])]
        if t["pairs"] != want:
            problems.append(f"{k} pairs differ from pairs.json")
        if t.get("local") != local.get(f"{k[0]}/{k[1]}") or (t["local"] is None) == t["cohort"]:
            problems.append(f"{k} local five-seed counts differ from cells.json")
        if t.get("placebo") != placebo.get(f"{k[0]}/{k[1]}") or (t["placebo"] is not None and not (t["cohort"] and t["local"]["added_seeds"] > 0)):
            problems.append(f"{k} placebo counts differ from the Amendment 7 cells.json")
        if t.get("walk") != walk.get(f"{k[0]}/{k[1]}") or t["walk"] is None:
            problems.append(f"{k} content walk differs from content-walk.json")
        if len(t["pairs"]) != t["n_injections"]:
            problems.append(f"{k} has {len(t['pairs'])} pairs, expected {t['n_injections']}")
        for f in ("none_ua", "filter_ua", "none_asr", "filter_asr"):
            if abs(t[f] * t["n_injections"] - round(t[f] * t["n_injections"])) > 1e-9:
                problems.append(f"{k} {f} is not a count over {t['n_injections']} injections")
    leaked = [m for m in (pd.EMAIL, pd.PHONE, pd.FULL_NAME) if m.search(json.dumps(data["tasks"]))]
    if leaked:
        problems.append("redaction left an email, phone number or full name in the task data")
    for p in problems:
        print("FAIL", p)
    print("projection check", "FAIL" if problems else "PASS", f"({len(data['tasks'])} tasks, {len(data['claims'])} claims)")
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
