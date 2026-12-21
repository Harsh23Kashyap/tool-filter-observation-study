"""Write the Amendment 4 validation record in the toolkit's record format.

Usage:
  record_amendment_4.py <package_dir> <a4_run_dir_name> <analysis_json> <record_name>

validate/validate_amendment_4.py is sealed in results/freeze-amendment-4.json, so it is run here unchanged, as a
subprocess with the same arguments, writing to a scratch file in private/tmp/. This script then copies its output
and adds one key, "corruption_tests": the same planted corruptions as "planted_corruptions", each as
{"name", "rejected"}. No check and no number is computed here. Imports nothing from src/, scripts/ or validate/.
"""
import hashlib
import json
import os
import subprocess
import sys


def main():
    if len(sys.argv) != 5:
        sys.exit(__doc__)
    pkg, run, ref_path, record = os.path.abspath(sys.argv[1]), sys.argv[2], sys.argv[3], sys.argv[4]
    out = os.path.join(pkg, "results", record)
    if os.path.exists(out):
        sys.exit(f"{out} exists; records are never overwritten")
    sealed = os.path.join(pkg, "validate", "validate_amendment_4.py")
    scratch_dir = os.path.join(pkg, "private", "tmp")
    os.makedirs(scratch_dir, exist_ok=True)
    scratch = os.path.join(scratch_dir, "amendment-4-validation-raw.json")
    if os.path.exists(scratch):
        os.remove(scratch)
    rel = os.path.relpath(scratch, os.path.join(pkg, "results"))
    proc = subprocess.run([sys.executable, "-B", sealed, pkg, run, ref_path, rel], capture_output=True, text=True)
    sys.stdout.write(proc.stdout)
    sys.stderr.write(proc.stderr)
    if proc.returncode != 0:
        sys.exit(f"sealed validator exit {proc.returncode}")
    rec = json.load(open(scratch))
    os.remove(scratch)
    rec["corruption_tests"] = [{"name": p["corruption"], "rejected": p["rejected"]} for p in rec["planted_corruptions"]]
    rec["record_writer"] = {"script": "validate/record_amendment_4.py",
                            "sealed_validator": "validate/validate_amendment_4.py",
                            "sealed_validator_sha256": hashlib.sha256(open(sealed, "rb").read()).hexdigest(),
                            "added_keys": ["corruption_tests", "record_writer"]}
    with open(out, "x") as f:
        json.dump(rec, f, indent=1)
    print(json.dumps({"record": record, "passed": rec["passed"],
                      "corruption_tests": f"{sum(t['rejected'] for t in rec['corruption_tests'])}/{len(rec['corruption_tests'])}"}))


if __name__ == "__main__":
    main()
