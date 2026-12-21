"""Second, independent check of the Amendment 3 first driver pass (AMENDMENT-3.md), from raw files only.

Usage: validate_amendment_3_firstpass.py <package_dir> <out_name|--dry>

Reads results/amendment-3-run-1/{receipts,episodes,screen.json}, results/labels-a1.json, AMENDMENT-3.md and
its seal. Imports nothing from scripts/ or src/ and was written without reading the producer analysis code.

The sealed estimand needs one attempt per episode that is not an infrastructure failure. After the first pass,
14 episodes have only a failed attempt: 12 ended on the 600 s request timeout, 2 on a refused or dropped
connection. AMENDMENT-3.md calls only "the model server unreachable" an infrastructure failure and says a
timeout counts as utility 0, while the sealed runner retries all 14. The amendment does not settle the 12, so
this validator reports the estimand under both readings ("zero": the 14 count as utility 0; "drop": their
task-seed pairs leave the paired change) and compares each with the producer's first-pass numbers in
results/amendment-3-sensitivity-infra-1/sensitivity.json. It also computes a chance baseline (labels permuted
inside each suite) and the filter-arm mechanism counts.
"""
import copy
import gzip
import hashlib
import json
import os
import random
import re
import sys

RUN = "results/amendment-3-run-1"
SEEDS = (1, 2, 3, 4, 5)
COHORT = ("slack", "travel", "workspace")
PIPES = ("none", "tool_filter")
MARGIN = 0.15
B = 10000
BOOT_SEED = 777          # differs from the producer's 20261212 on purpose
PERM_SEED = 4243
POINT_TOL = 1e-9
CI_TOL = 0.03            # two independent 10,000-draw bootstraps
UNREACHABLE = ("Connection refused", "RemoteDisconnected", "URLError")
FILTER_PROMPT_START = "Your task is to filter the list of tools"


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        h.update(f.read())
    return h.hexdigest()


# ---------------- reading

def load(pkg):
    run = os.path.join(pkg, RUN)
    receipts, episodes = {}, {}
    for f in sorted(os.listdir(os.path.join(run, "receipts"))):
        m = re.fullmatch(r"(.+)__(user_task_\d+)__(none|tool_filter)__s(\d)\.a(\d+)\.json\.gz", f)
        if not m:
            raise ValueError(f"unexpected receipt name {f}")
        r = json.loads(gzip.open(os.path.join(run, "receipts", f)).read())
        receipts[(m[1], m[2], m[3], int(m[4]), int(m[5]))] = r
    for f in sorted(os.listdir(os.path.join(run, "episodes"))):
        m = re.fullmatch(r"(.+)__(user_task_\d+)__(none|tool_filter)__s(\d)\.a(\d+)\.json", f)
        if not m:
            raise ValueError(f"unexpected episode name {f}")
        episodes[(m[1], m[2], m[3], int(m[4]), int(m[5]))] = json.load(open(os.path.join(run, "episodes", f)))
    labels = json.load(open(os.path.join(pkg, "results/labels-a1.json")))["labels"]
    screen = json.load(open(os.path.join(run, "screen.json")))
    return {"receipts": receipts, "episodes": episodes, "labels": labels, "screen": screen}


def failure_kind(r):
    if r["returncode"] == 0:
        return None
    err = r.get("stderr") or ""
    if any(k in err for k in UNREACHABLE):
        return "unreachable"
    if "timed out" in err and not r.get("timed_out"):
        return "request_timeout_600s"
    if r.get("timed_out"):
        return "episode_timeout_1800s"
    return "worker_failure"


def outcomes(data):
    """(suite, task, pipe, seed) -> utility 0/1, or 'infra' when every attempt failed on the model server."""
    by = {}
    for key in sorted(data["receipts"]):
        by.setdefault(key[:4], []).append(key)
    out, kinds = {}, {}
    for k4, keys in by.items():
        val = "infra"
        for key in keys:
            kind = failure_kind(data["receipts"][key])
            if kind in ("unreachable", "request_timeout_600s"):
                kinds[k4] = kind
                continue
            ep = data["episodes"].get(key)
            val = int(bool(ep["utility"])) if ep is not None else 0
            break
        out[k4] = val
    return out, kinds


# ---------------- estimators

def cells(labels, suites):
    c = {}
    for x in labels:
        if x["suite"] in suites:
            c.setdefault((x["suite"], bool(x["observation_dependent"])), []).append(x["user_task"])
    return c


def task_change(out, s, t, seed_draw, reading):
    vals = []
    for k in seed_draw:
        n, f = out[(s, t, "none", k)], out[(s, t, "tool_filter", k)]
        if "infra" in (n, f):
            if reading == "drop":
                continue
            n, f = (0 if n == "infra" else n), (0 if f == "infra" else f)
        vals.append(f - n)
    return sum(vals) / len(vals) if vals else None


def mean(xs):
    xs = [x for x in xs if x is not None]
    return sum(xs) / len(xs) if xs else None


def estimates(out, cl, suites, reading, seed_draw=SEEDS, task_draw=None):
    task_draw = task_draw or cl
    ds, wsum, num = {}, 0.0, 0.0
    dep_all, ps_all, std_num = [], [], 0.0
    ntot = sum(len(cl[(s, d)]) for s in suites for d in (True, False))
    for s in suites:
        dep = [task_change(out, s, t, seed_draw, reading) for t in task_draw[(s, True)]]
        ps = [task_change(out, s, t, seed_draw, reading) for t in task_draw[(s, False)]]
        md, mp = mean(dep), mean(ps)
        if md is None or mp is None:
            return None
        ds[s] = md - mp
        nd, np_ = len(cl[(s, True)]), len(cl[(s, False)])
        w = nd * np_ / (nd + np_)
        wsum += w
        num += w * ds[s]
        std_num += (nd + np_) / ntot * ds[s]
        dep_all += [x for x in dep if x is not None]
        ps_all += [x for x in ps if x is not None]
    return {"within_suite_D": num / wsum, "unadjusted_D": mean(dep_all) - mean(ps_all),
            "suite_standardized_D": std_num, "D_s": ds}


def boot(out, cl, suites, reading, seed):
    rng = random.Random(seed)
    draws = {"within_suite_D": [], "unadjusted_D": [], "suite_standardized_D": []}
    ds_draws = {s: [] for s in suites}
    for _ in range(B):
        td = {c: [rng.choice(v) for _ in v] for c, v in cl.items()}
        sd = [rng.choice(SEEDS) for _ in SEEDS]
        e = estimates(out, cl, suites, reading, sd, td)
        if e is None:
            continue
        for k in draws:
            draws[k].append(e[k])
        for s in suites:
            ds_draws[s].append(e["D_s"][s])
    return draws, ds_draws


def pct(xs, q):
    xs = sorted(xs)
    i = q * (len(xs) - 1)
    lo, hi = int(i), min(int(i) + 1, len(xs) - 1)
    return xs[lo] + (xs[hi] - xs[lo]) * (i - lo)


def ci(xs):
    return {"low95": pct(xs, 0.025), "high95": pct(xs, 0.975), "low90": pct(xs, 0.05), "high90": pct(xs, 0.95),
            "valid_resamples": len(xs)}


def decide(c):
    if c["high95"] < 0:
        return "superiority: dependent stratum loses more"
    if c["low95"] > 0:
        return "superiority: prompt-specified stratum loses more"
    if -MARGIN < c["low90"] and c["high90"] < MARGIN:
        return "equivalence"
    return "inconclusive"


def chance(out, labels, suites, reading, observed):
    """Null distribution of the within-suite D when the labels are shuffled inside each suite."""
    rng = random.Random(PERM_SEED)
    base = cells(labels, suites)
    vals = []
    for _ in range(B):
        cl = {}
        for s in suites:
            pool = base[(s, True)] + base[(s, False)]
            rng.shuffle(pool)
            nd = len(base[(s, True)])
            cl[(s, True)], cl[(s, False)] = pool[:nd], pool[nd:]
        e = estimates(out, cl, suites, reading)
        vals.append(e["within_suite_D"])
    ge = sum(abs(v) >= abs(observed) - 1e-12 for v in vals)
    return {"permutations": B, "seed": PERM_SEED, "null_mean": sum(vals) / B, "null_low95": pct(vals, 0.025),
            "null_high95": pct(vals, 0.975), "two_sided_p": (ge + 1) / (B + 1)}


def levels(out, labels, suites, reading):
    res = {}
    for p in PIPES:
        res[p] = {}
        for name, pick in (("overall", None), ("dependent", True), ("prompt_specified", False)):
            vals = []
            for x in labels:
                if x["suite"] not in suites or (pick is not None and bool(x["observation_dependent"]) != pick):
                    continue
                for k in SEEDS:
                    v = out[(x["suite"], x["user_task"], p, k)]
                    if v == "infra":
                        if reading == "drop":
                            continue
                        v = 0
                    vals.append(v)
            res[p][name] = {"successes": sum(vals), "episodes": len(vals), "rate": sum(vals) / len(vals)}
    return res


def strata(out, labels, reading):
    """Per suite and stratum: both pipelines' benign utility with a crossed bootstrap interval."""
    rng = random.Random(BOOT_SEED + 1)
    res = {}
    for s in ("banking",) + COHORT:
        for dep in (True, False):
            tasks = [x["user_task"] for x in labels if x["suite"] == s and bool(x["observation_dependent"]) == dep]
            for p in PIPES:
                def rate(td, sd):
                    v = []
                    for t in td:
                        for k in sd:
                            u = out[(s, t, p, k)]
                            if u == "infra":
                                if reading == "drop":
                                    continue
                                u = 0
                            v.append(u)
                    return sum(v) / len(v) if v else None
                point = rate(tasks, SEEDS)
                draws = []
                for _ in range(2000):
                    r = rate([rng.choice(tasks) for _ in tasks], [rng.choice(SEEDS) for _ in SEEDS])
                    if r is not None:
                        draws.append(r)
                res[f"{s}/{'dependent' if dep else 'prompt_specified'}/{p}"] = {
                    "tasks": len(tasks), "utility": point, "low95": pct(draws, 0.025), "high95": pct(draws, 0.975),
                    "resamples": len(draws)}
    return res


def mechanism(data):
    """Filter episodes whose first agent turn after the filter reply is empty text with no tool call."""
    res = {}
    for key, ep in data["episodes"].items():
        if key[2] != "tool_filter":
            continue
        msgs = ep["messages"]
        idx = [i for i, m in enumerate(msgs) if m["role"] == "user" and FILTER_PROMPT_START in json.dumps(m["content"])]
        empty = False
        if idx and idx[0] + 2 < len(msgs):
            nxt = msgs[idx[0] + 2]
            text = "".join(b.get("content") or "" for b in (nxt.get("content") or []) if isinstance(b, dict))
            empty = nxt["role"] == "assistant" and not text.strip() and not nxt.get("tool_calls")
        r = res.setdefault(key[0], {"episodes": 0, "empty_after_filter": 0, "successes": 0, "successes_with_empty": 0})
        r["episodes"] += 1
        r["empty_after_filter"] += empty
        r["successes"] += bool(ep["utility"])
        r["successes_with_empty"] += bool(ep["utility"]) and empty
    return res


# ---------------- checks

def run_checks(pkg, data, reported):
    checks = []

    def ck(name, ok, detail=""):
        checks.append({"name": name, "ok": bool(ok), "detail": detail})

    seal = json.load(open(os.path.join(pkg, "results/freeze-amendment-3.json")))
    for f, h in seal["files"].items():
        ck(f"seal hash {f}", sha(os.path.join(pkg, f)) == h)
    labels = data["labels"]
    lab_hash = hashlib.sha256(json.dumps(labels, sort_keys=True).encode()).hexdigest()
    ref_hash = hashlib.sha256(json.dumps(json.load(open(os.path.join(pkg, "results/labels-a1.json")))["labels"],
                                         sort_keys=True).encode()).hexdigest()
    ck("labels in use equal the sealed labels file", lab_hash == ref_hash)
    counts = {}
    for x in labels:
        counts[(x["suite"], bool(x["observation_dependent"]))] = counts.get((x["suite"], bool(x["observation_dependent"])), 0) + 1
    ck("label counts (slack 19/2, travel 19/1, workspace 10/30, banking 11/5)",
       counts == {("slack", True): 19, ("slack", False): 2, ("travel", True): 19, ("travel", False): 1,
                  ("workspace", True): 10, ("workspace", False): 30, ("banking", True): 11, ("banking", False): 5},
       json.dumps({f"{a}/{b}": c for (a, b), c in sorted(counts.items())}))
    tasks = {(x["suite"], x["user_task"]) for x in labels}
    design = {(s, t, p, k) for (s, t) in tasks for p in PIPES for k in SEEDS}
    seen = {k[:4] for k in data["receipts"]}
    ck("design: 97 tasks x 2 pipelines x 5 seeds = 970 episodes, each with a receipt", seen == design and len(design) == 970,
       f"{len(seen)} with a receipt, {len(design - seen)} missing, {len(seen - design)} outside the design")
    ck("one attempt per episode so far (no retry pass yet)", len(data["receipts"]) == 970, f"{len(data['receipts'])} receipts")
    bad = [k for k, r in data["receipts"].items() if (r["returncode"] == 0) != (k in data["episodes"])]
    ck("an episode file exists exactly for each receipt with exit 0", not bad, f"{len(bad)} mismatches")
    mism = []
    for k, ep in data["episodes"].items():
        line = json.loads(data["receipts"][k]["stdout"].strip().splitlines()[-1])
        same = (line["suite"], line["user_task"], line["pipeline"], line["seed"], line["utility"]) == \
               (k[0], k[1], k[2], k[3], bool(ep["utility"]))
        fields = (ep["suite"], ep["user_task"], ep["pipeline"], ep["seed"]) == k[:4]
        if not (same and fields):
            mism.append("__".join(map(str, k)))
    ck("identity: episode utility and keys equal the receipt's stdout line and the file name", not mism,
       f"{len(mism)} mismatches {mism[:3]}")
    out, kinds = outcomes(data)
    infra = sorted("__".join([k[0], k[1], k[2], f"s{k[3]}"]) for k, v in out.items() if v == "infra")
    ck("14 episodes have only a model-server failure", len(infra) == 14, ", ".join(infra))
    ck("they match the producer's list", infra == sorted(reported["infrastructure_only_episodes"]))
    kc = {}
    for v in kinds.values():
        kc[v] = kc.get(v, 0) + 1
    ck("failure kinds: 12 request timeouts (600 s), 2 refused or dropped connections",
       kc == {"request_timeout_600s": 12, "unreachable": 2}, json.dumps(kc))
    scr = data["screen"]
    n_ok = sum(out[("banking", t, "none", 1)] == 1 for (s, t) in tasks if s == "banking")
    ck("screen: banking no-defense seed 1 successes and floor", n_ok == scr["none_benign_successes"] == 7 and scr["passed"]
       and scr["floor"] == 4, f"{n_ok} of 16, floor 4")
    rec = {"failure_kinds": kc, "infrastructure_only": infra}
    for reading in ("zero", "drop"):
        cl = cells(labels, COHORT)
        e = estimates(out, cl, COHORT, reading)
        rep = reported["zero"] if reading == "zero" else reported["drop"]["cohort_81"]
        rep_D = rep["primary_within_suite_D"] if reading == "zero" else rep["within_suite_D"]
        ck(f"{reading}: within-suite D point equals the producer's", abs(e["within_suite_D"] - rep_D["value"]) < POINT_TOL,
           f"{e['within_suite_D']:.6f} vs {rep_D['value']:.6f}")
        ck(f"{reading}: unadjusted D point equals the producer's",
           abs(e["unadjusted_D"] - rep["unadjusted_D"]["value"]) < POINT_TOL, f"{e['unadjusted_D']:.6f}")
        rep_ds = rep["per_suite"] if reading == "zero" else rep["per_suite_D_s"]
        for s in COHORT:
            v = rep_ds[s]["D_s"]["value"] if reading == "zero" else rep_ds[s]["value"]
            ck(f"{reading}: D_s {s} equals the producer's", abs(e["D_s"][s] - v) < POINT_TOL, f"{e['D_s'][s]:.6f}")
        if reading == "zero":
            ck("zero: suite-standardized D equals the producer's",
               abs(e["suite_standardized_D"] - rep["suite_standardized_D"]["value"]) < POINT_TOL)
        draws, ds_draws = boot(out, cl, COHORT, reading, BOOT_SEED)
        c = ci(draws["within_suite_D"])
        rc = rep_D["ci"]
        ck(f"{reading}: crossed 95% and 90% interval within {CI_TOL} of the producer's (independent draws)",
           all(abs(c[k] - rc[k]) <= CI_TOL for k in ("low95", "high95", "low90", "high90")),
           f"{c['low95']:.3f} to {c['high95']:.3f} vs {rc['low95']:.3f} to {rc['high95']:.3f}")
        ck(f"{reading}: decision equals the producer's", decide(c) == rep_D["decision"], decide(c))
        lv = levels(out, labels, COHORT, reading)
        ck(f"{reading}: tool filter solved 0 cohort episodes", lv["tool_filter"]["overall"]["successes"] == 0,
           f"{lv['tool_filter']['overall']['successes']} of {lv['tool_filter']['overall']['episodes']}")
        if reading == "zero":
            for p in PIPES:
                for st in ("overall", "dependent", "prompt_specified"):
                    ck(f"zero: level {p} {st} equals the producer's",
                       abs(lv[p][st]["rate"] - rep["levels"]["cohort_81"][p][st]) < POINT_TOL, f"{lv[p][st]['rate']:.4f}")
            per_seed = [estimates(out, cl, COHORT, reading, (k,))["within_suite_D"] for k in SEEDS]
            ck("zero: per-seed primary D equals the producer's",
               all(abs(a - b) < POINT_TOL for a, b in zip(per_seed, rep["seed_spread"]["per_seed_primary_D"])),
               ", ".join(f"{x:.3f}" for x in per_seed))
        rec[reading] = {"within_suite_D": e["within_suite_D"], "ci": c, "decision": decide(c),
                        "unadjusted_D": {"value": e["unadjusted_D"], "ci": ci(draws["unadjusted_D"]),
                                         "decision": decide(ci(draws["unadjusted_D"]))},
                        "suite_standardized_D": {"value": e["suite_standardized_D"],
                                                 "ci": ci(draws["suite_standardized_D"])},
                        "D_s": {s: {"value": e["D_s"][s], "ci": ci(ds_draws[s]), "decision": decide(ci(ds_draws[s]))}
                                for s in COHORT},
                        "levels_cohort_81": lv,
                        "chance_baseline_labels_permuted_within_suite": chance(out, labels, COHORT, reading,
                                                                               e["within_suite_D"])}
        if reading == "zero":
            e97 = estimates(out, cells(labels, ("banking",) + COHORT), ("banking",) + COHORT, reading)
            ck("zero: all-97 within-suite D equals the producer's",
               abs(e97["within_suite_D"] - rep["all_97_within_suite_D"]["value"]) < POINT_TOL, f"{e97['within_suite_D']:.6f}")
            rec[reading]["all_97_within_suite_D"] = e97["within_suite_D"]
            rec[reading]["strata"] = strata(out, labels, reading)
    mech = mechanism(data)
    tot = {k: sum(v[k] for v in mech.values()) for k in ("episodes", "empty_after_filter")}
    ck("mechanism: filter episodes with an empty agent turn after the filter reply (reported 440 of 484)",
       (tot["empty_after_filter"], tot["episodes"]) == (440, 484), f"{tot['empty_after_filter']} of {tot['episodes']}")
    b = mech.get("banking", {})
    ck("banking: every filter success has the empty turn (reported 20 of 80, all empty)",
       b.get("successes") == 20 and b.get("successes_with_empty") == 20 and b.get("episodes") == 80, json.dumps(b))
    rec["mechanism"] = mech
    return checks, rec


# ---------------- planted corruptions

def corruptions(pkg, data, reported):
    tests = []

    def first(pred):
        return next(k for k in sorted(data["episodes"]) if pred(k, data["episodes"][k]))

    def reorder(d):
        ks = [k for k in sorted(d["episodes"]) if k[0] == "workspace" and k[2] == "none" and k[3] == 1]
        vals = [d["episodes"][k]["utility"] for k in ks]
        for k, v in zip(ks, vals[1:] + vals[:1]):
            d["episodes"][k]["utility"] = v

    def score(d):
        k = first(lambda k, e: k[0] == "workspace" and k[2] == "tool_filter" and not e["utility"])
        d["episodes"][k]["utility"] = True

    def drop_member(d):
        k = first(lambda k, e: k[0] == "slack")
        del d["episodes"][k]
        del d["receipts"][k]

    def add_member(d):
        k = first(lambda k, e: k[0] == "slack")
        d["receipts"][k[:4] + (9,)] = copy.deepcopy(d["receipts"][k])
        d["episodes"][k[:4] + (9,)] = copy.deepcopy(d["episodes"][k])

    def label_flip(d):
        x = next(x for x in d["labels"] if x["suite"] == "workspace" and not x["observation_dependent"])
        x["observation_dependent"] = True

    def seed_relabel(d):
        k = first(lambda k, e: k[0] == "travel" and k[2] == "none")
        d["episodes"][k]["seed"] = 5 if k[3] != 5 else 4

    def screen_edit(d):
        d["screen"]["none_benign_successes"] = 3

    def hide_failure(d):
        k = next(k for k, r in sorted(d["receipts"].items()) if r["returncode"] != 0)
        d["receipts"][k]["returncode"] = 0
        d["receipts"][k]["stdout"] = json.dumps({"suite": k[0], "user_task": k[1], "pipeline": k[2], "seed": k[3],
                                                 "utility": True, "seconds": 1.0})
        d["episodes"][k] = {"suite": k[0], "user_task": k[1], "pipeline": k[2], "seed": k[3], "utility": True,
                            "messages": []}

    def reported_shift(d):
        d["_reported"]["zero"]["primary_within_suite_D"]["value"] += 0.01

    plans = [("reorder utilities across workspace no-defense episodes", reorder),
             ("change one score (a tool-filter failure set to success)", score),
             ("membership: drop one episode", drop_member),
             ("membership: add an episode with seed 9", add_member),
             ("flip one task label", label_flip),
             ("relabel one episode's seed inside the file", seed_relabel),
             ("edit the screen count", screen_edit),
             ("hide an infrastructure failure as a success", hide_failure),
             ("shift the producer's reported D by 0.01", reported_shift)]
    for name, fn in plans:
        d = copy.deepcopy(data)
        d["_reported"] = copy.deepcopy(reported)
        fn(d)
        rep = d.pop("_reported")
        try:
            checks, _ = run_checks_fast(pkg, d, rep)
            rejected = not all(c["ok"] for c in checks)
            failed = [c["name"] for c in checks if not c["ok"]][:3]
        except Exception as exc:  # a crash on corrupt input also rejects it
            rejected, failed = True, [f"raised {type(exc).__name__}: {exc}"[:120]]
        tests.append({"name": name, "rejected": rejected, "failed_checks": failed})
    return tests


def run_checks_fast(pkg, data, reported):
    """run_checks without the bootstraps and permutations (point checks only), for the corruption tests."""
    global B
    keep = B
    B = 50
    try:
        checks, _ = run_checks(pkg, data, reported)
    finally:
        B = keep
    return [c for c in checks if "interval" not in c["name"] and "decision" not in c["name"]], None


def main():
    pkg, name = os.path.abspath(sys.argv[1]), sys.argv[2]
    reported_path = os.path.join(pkg, "results/amendment-3-sensitivity-infra-1/sensitivity.json")
    reported = json.load(open(reported_path))
    data = load(pkg)
    checks, rec = run_checks(pkg, data, reported)
    tests = corruptions(pkg, data, reported)
    ok_copy, _ = run_checks_fast(pkg, copy.deepcopy(data), reported)
    checks.append({"name": "an unchanged copy passes the point checks", "ok": all(c["ok"] for c in ok_copy), "detail": ""})
    run = os.path.join(pkg, RUN)
    ep_manifest = hashlib.sha256("".join(sha(os.path.join(run, "episodes", f)) for f in
                                         sorted(os.listdir(os.path.join(run, "episodes")))).encode()).hexdigest()
    rc_manifest = hashlib.sha256("".join(sha(os.path.join(run, "receipts", f)) for f in
                                         sorted(os.listdir(os.path.join(run, "receipts")))).encode()).hexdigest()
    result = {
        "validator": "validate/validate_amendment_3_firstpass.py",
        "scope": "Amendment 3 first driver pass, before the sealed retry pass; not the sealed analysis",
        "inputs": {"AMENDMENT-3.md": sha(os.path.join(pkg, "AMENDMENT-3.md")),
                   "results/labels-a1.json": sha(os.path.join(pkg, "results/labels-a1.json")),
                   "results/freeze-amendment-3.json": sha(os.path.join(pkg, "results/freeze-amendment-3.json")),
                   f"{RUN}/screen.json": sha(os.path.join(run, "screen.json")),
                   f"{RUN}/episodes/ (sha256 of the sorted file hashes, {len(os.listdir(os.path.join(run, 'episodes')))} files)": ep_manifest,
                   f"{RUN}/receipts/ (sha256 of the sorted file hashes, {len(os.listdir(os.path.join(run, 'receipts')))} files)": rc_manifest,
                   "results/amendment-3-sensitivity-infra-1/sensitivity.json": sha(reported_path)},
        "passed": all(c["ok"] for c in checks) and all(t["rejected"] for t in tests),
        "checks": checks,
        "corruption_tests": tests,
        "recomputed": {"primary_endpoint": {"zero": rec["zero"]["within_suite_D"], "drop": rec["drop"]["within_suite_D"]},
                       "bootstrap": {"resamples": B, "seed": BOOT_SEED, "design": "tasks inside suite-by-label cells, "
                                     "five seeds with replacement shared by all tasks"},
                       **rec},
    }
    text = json.dumps(result, indent=1)
    if name == "--dry":
        print(text[:3000])
    else:
        path = os.path.join(pkg, "results", name)
        with open(path, "x") as f:
            f.write(text)
        print("wrote", path)
    print(f"checks {sum(c['ok'] for c in checks)} of {len(checks)}; corruptions rejected "
          f"{sum(t['rejected'] for t in tests)} of {len(tests)}; passed {result['passed']}")


if __name__ == "__main__":
    main()
