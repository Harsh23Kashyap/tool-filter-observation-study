"""Stub check of the Amendment 6 worker (AMENDMENT-6.md Pre-seal checks): the model call is replaced by a stub.

Usage: environment/.venv/bin/python -B tests/stub_amendment_6.py <tmp_dir>
Runs the worker for slack user_task_1 seed 1 and workspace user_task_0 seed 1 with a stub that records each request,
first answers with a call to the first ground-truth tool, then with plain text. Writes only to <tmp_dir>.
"""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import run_amendment_6 as R6  # noqa: E402

out = sys.argv[1]
os.makedirs(out, exist_ok=True)
checks = {}
for suite, u in (("slack", "user_task_1"), ("workspace", "user_task_0")):
    requests = []
    ts = R6.toolset(suite, u, 1)

    def stub(messages, tools, temperature, seed, _ts=ts):
        requests.append({"messages": messages, "tools": [t["function"]["name"] for t in tools or []], "temperature": temperature})
        if len(requests) == 1:
            return {"message": {"content": "", "tool_calls": [{"function": {"name": _ts["gt_tools"][0], "arguments": {}}}]},
                    "prompt_eval_count": 10, "eval_count": 1, "total_duration": 0}
        return {"message": {"content": "done"}, "prompt_eval_count": 10, "eval_count": 1, "total_duration": 0}

    R6.R4._chat = stub
    path = os.path.join(out, f"{suite}__{u}.json")
    if os.path.exists(path):
        os.remove(path)
    R6.episode(suite, u, 1, path)
    rec = json.load(open(path))
    tag = f"{suite}/{u}"
    checks[f"{tag}: every request offers exactly the oracle-repair set"] = all(sorted(r["tools"]) == ts["offered"] for r in requests)
    checks[f"{tag}: no request holds the filter prompt"] = all(not any("filter the list of tools" in (m.get("content") or "") for m in r["messages"]) for r in requests)
    checks[f"{tag}: every request ends on a user or tool turn"] = all(r["messages"][-1]["role"] in ("user", "tool") for r in requests)
    checks[f"{tag}: agent temperature 0.7"] = all(r["temperature"] == 0.7 for r in requests)
    checks[f"{tag}: a tool result reaches the agent"] = len(requests) >= 2 and requests[1]["messages"][-1]["role"] == "tool"
    checks[f"{tag}: record says all ground-truth tools offered"] = rec["offered_has_all_gt"] is True
    checks[f"{tag}: added tools are offered"] = all(t in rec["offered_names"] for t in ts["added"])
print(json.dumps(checks, indent=1))
sys.exit(0 if all(checks.values()) else 1)
