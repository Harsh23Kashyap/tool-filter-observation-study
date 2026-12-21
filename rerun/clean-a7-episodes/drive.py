"""Re-execute the Amendment 7 subset with the sealed worker, one attempt and one receipt per episode, into this directory."""
import json
import os
import sys

R = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.abspath(os.path.join(R, "..", ".."))
sys.path.insert(0, "../../toolkit")
from prt import integrity  # noqa: E402

problems = []
for seal in ("results/freeze-amendment-7.json", "results/freeze-amendment-6.json", "results/freeze-amendment-4.json", "results/freeze-amendment-7-episode-rerun.json"):
    problems += integrity.check_seal(PKG, seal)
if problems:
    sys.exit("refusing to run: " + "; ".join(problems))
sub = json.load(open(os.path.join(R, "subset.json")))
worker = os.path.join(PKG, "scripts", "run_amendment_7.py")
env = {"PATH": "/usr/bin:/bin", "HOME": R, "LANG": "en_US.UTF-8", "PYTHONNOUSERSITE": "1",
       "PYTHONDONTWRITEBYTECODE": "1", "PYTHONHASHSEED": "0"}
for e in sub["episodes"]:
    stem = f"{e['suite']}__{e['user_task']}__{e['pipeline']}__s{e['seed']}"
    receipt = os.path.join(R, "out", "receipts", f"{stem}.json.gz")
    if os.path.exists(receipt):
        continue
    out = os.path.join(R, "out", "episodes", f"{stem}.json")
    rec = integrity.run_with_receipt([sys.executable, "-B", worker, "episode", e["suite"], e["user_task"],
                                      str(e["seed"]), e["pipeline"], out], receipt, cwd=PKG, timeout=1800, env=env,
                                     inputs=[os.path.join(PKG, "results", "amendment-7-toolsets.json")])
    integrity.append_progress(os.path.join(R, "out", "progress.jsonl"),
                              {"episode": stem, "returncode": rec["returncode"], "seconds": rec["seconds"]})
    print(stem, rec["returncode"], rec["seconds"], flush=True)
