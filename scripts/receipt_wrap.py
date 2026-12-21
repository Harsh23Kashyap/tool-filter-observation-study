"""Run the sealed extension command once inside a gzip receipt, with no credentials in the environment.

Usage: receipt_wrap.py <receipt_path> <command ...>
"""
import json
import os
import sys
import time

sys.path.insert(0, "../../toolkit")
from prt import integrity  # noqa: E402

PKG = "."
INPUTS = [os.path.join(PKG, rel) for rel in json.load(open(os.path.join(PKG, "results", "freeze.json")))["files"]]
CLEAN_ENV = {"PATH": "/usr/bin:/bin", "HOME": os.environ.get("HOME", "/tmp"), "LANG": "en_US.UTF-8"}


def main():
    receipt_path, cmd = sys.argv[1], sys.argv[2:]
    started = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    r = integrity.run_with_receipt(cmd, receipt_path, cwd=PKG, timeout=7200, env=CLEAN_ENV, inputs=INPUTS)
    finished = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    print(json.dumps({"started": started, "finished": finished, "returncode": r["returncode"],
                      "timed_out": r["timed_out"], "seconds": r["seconds"]}))
    print(r["stdout"])
    print(r["stderr"][-4000:], file=sys.stderr)
    sys.exit(124 if r["returncode"] is None else r["returncode"])


if __name__ == "__main__":
    main()
