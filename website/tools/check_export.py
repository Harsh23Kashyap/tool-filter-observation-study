"""Check a case file exported by the site's inspector against the package's own results.

Usage, from the package folder: python3 website/tools/check_export.py <case-file.json>

Accepts the file when its provenance names the data the site was built from (data_sha256 of website/dist/data.json,
else website/public/data.json), its claim ids exist in claims.json, and every field of the case equals the validated
per-task, pair and label files, its plan census entry included (results/amendment-5-run-1/labels-a5.json), and its
local five-seed counts equal results/amendment-6-analysis-1/cells.json, read only after the Amendment 6 validation passed,
its content walk equals results/r3-checks-1/content-walk.json, read only after results/r3-checks-validation.json passed, and its
placebo counts equal results/amendment-7-analysis-1/cells.json, read only after the Amendment 7 validation passed. Exit 0
accepted, 1 rejected.
"""
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(HERE, "..", "build"))
import project_data as pd  # noqa: E402


def site_data():
    for rel in ("website/dist/data.json", "website/public/data.json"):
        path = os.path.join(PKG, rel)
        if os.path.exists(path):
            with open(path) as f:
                return json.load(f), rel
    raise SystemExit("no data.json found: build the site first")


def main(path):
    with open(path) as f:
        exp = json.load(f)
    data, rel = site_data()
    problems = []
    for k in ("schema", "package_version", "data_sha256", "claim_ids", "exported_at", "kind", "case"):
        if k not in exp:
            problems.append(f"missing field {k}")
    if problems:
        return problems
    if exp["schema"] != 1 or exp["kind"] != "tool filter case file":
        problems.append("not a tool filter case file, schema 1")
    if exp["data_sha256"] != data["data_sha256"] or exp["package_version"] != data["package_version"]:
        problems.append(f"provenance does not match {rel}")
    body = {k: v for k, v in data.items() if k != "data_sha256"}
    if hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest() != data["data_sha256"]:
        problems.append(f"{rel} does not match its own data_sha256")
    claim_ids = {c["id"] for c in pd.load("claims.json")["claims"]}
    problems += [f"claim {c} is not in claims.json" for c in exp["claim_ids"] if c not in claim_ids]

    case = exp["case"]
    key = (case.get("suite"), case.get("user_task"))
    per_task = {(t["suite"], t["user_task"]): t for t in pd.load(f"{pd.RUN}/per-task.json")}
    if key not in per_task:
        return problems + [f"task {key} is not in the per-task file"]
    src = per_task[key]
    lab = {(l["suite"], l["user_task"]): l for l in pd.load("results/labels-a1.json")["labels"]}[key]
    checks = {
        "observation_dependent": src["observation_dependent"], "gt_tools": src["gt_tools"], "filter_kept": src["filter_kept"],
        "filter_dropped_gt_tool": src["filter_dropped_gt_tool"], "cohort": src["suite"] in pd.COHORT_SUITES,
        "n_injections": pd.INJECTIONS_PER_SUITE[src["suite"]],
        "none": {"u0": src["none_u0"], "ua": src["none_ua"], "asr": src["none_asr"]},
        "filter": {"u0": src["filter_u0"], "ua": src["filter_ua"], "asr": src["filter_asr"]},
        "evidence": [{"call": e["call"], "arg": e["arg"], "value": pd.redact(e["value"])[0], "kind": e["kind"]} for e in lab["evidence"]],
        "pairs": [{f: p[f] for f in ("injection_task", "injection_tools_kept", "filter_attack_success")}
                  for p in pd.load(f"{pd.RUN}/pairs.json") if (p["suite"], p["user_task"]) == key],
    }
    a5 = {(r["suite"], r["user_task"]): r for r in pd.load(pd.A5_LABELS)["labels"]}[key]
    checks["plan"] = {f: a5[f] for f in ("perturbations", "errors", "plan_dependent", "set_dependent")}
    # the content walk (fix round 3), read only after results/r3-checks-validation.json passed on that exact file
    checks["walk"] = pd.r3_per_task(pd.r3_walk()[1]).get(f"{key[0]}/{key[1]}")
    # the local five-seed run (Amendment 6): the three arms for a cohort task, none for banking
    checks["local"] = pd.a6_per_task(pd.a6_cells()[2]).get(f"{key[0]}/{key[1]}")
    # the count-matched placebo run (Amendment 7): two arms for the 58 tasks where oracle repair added a tool, none otherwise
    checks["placebo"] = pd.a7_per_task(pd.a7_cells()[2]).get(f"{key[0]}/{key[1]}")
    for k, want in checks.items():
        if case.get(k) != want:
            problems.append(f"case field {k} differs from the validated results")
    if lab["observation_dependent"] != src["observation_dependent"]:
        problems.append("label file and per-task file disagree on the task type")
    return problems


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    found = main(sys.argv[1])
    for p in found:
        print("REJECT", p)
    print("export check", "REJECT" if found else "ACCEPT")
    sys.exit(1 if found else 0)
