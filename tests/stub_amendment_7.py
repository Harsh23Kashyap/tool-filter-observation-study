"""Stub check of the Amendment 7 worker (AMENDMENT-7.md Pre-seal checks): the model call is replaced by a stub.

Usage: environment/.venv/bin/python -B tests/stub_amendment_7.py <tmp_dir>
Runs both arms for slack user_task_1 seed 1 and the first workspace pair of seed 1 with a stub that records each
request, first answers with a call to the first offered tool, then with plain text. Writes only to <tmp_dir>.
"""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import run_amendment_7 as R7  # noqa: E402

out = sys.argv[1]
os.makedirs(out, exist_ok=True)
rows = json.load(open(os.path.join(R7.PKG, R7.TOOLSETS)))["rows"]
first_ws = next(r for r in rows if r["suite"] == "workspace" and r["seed"] == 1)
checks = {}
for suite, u in (("slack", "user_task_1"), ("workspace", first_ws["user_task"])):
    r = R7.row(suite, u, 1)
    for arm in R7.ARMS:
        requests = []
        offered = r["offered"][arm]

        def stub(messages, tools, temperature, seed, _o=offered):
            requests.append({"messages": messages, "tools": [t["function"]["name"] for t in tools or []], "temperature": temperature})
            if len(requests) == 1:
                return {"message": {"content": "", "tool_calls": [{"function": {"name": _o[0], "arguments": {}}}]},
                        "prompt_eval_count": 10, "eval_count": 1, "total_duration": 0}
            return {"message": {"content": "done"}, "prompt_eval_count": 10, "eval_count": 1, "total_duration": 0}

        R7.R4._chat = stub
        path = os.path.join(out, f"{suite}__{u}__{arm}.json")
        if os.path.exists(path):
            sys.exit(f"{path} exists: use a new tmp_dir")
        R7.episode(suite, u, 1, arm, path)
        rec = json.load(open(path))
        tag = f"{suite}/{u}/{arm}"
        checks[f"{tag}: every request offers exactly the sealed set"] = all(sorted(q["tools"]) == offered for q in requests)
        checks[f"{tag}: record says offered exactly as sealed"] = rec["offered_exactly_as_sealed"] is True
        checks[f"{tag}: no request holds the filter prompt"] = all(
            not any("filter the list of tools" in (m.get("content") or "") for m in q["messages"]) for q in requests)
        checks[f"{tag}: agent temperature 0.7"] = all(q["temperature"] == 0.7 for q in requests)
        checks[f"{tag}: a tool result reaches the agent"] = len(requests) >= 2 and requests[1]["messages"][-1]["role"] == "tool"
        if arm == "placebo":
            checks[f"{tag}: lacks an added ground-truth tool"] = rec["offered_lacks_an_added_gt_tool"] is True
            checks[f"{tag}: count matched to oracle"] = len(rec["offered_names"]) == len(r["offered"]["oracle_replicate"])
            checks[f"{tag}: no placebo tool is a ground-truth tool"] = not set(r["placebo_added"]) & set(r["gt_tools"])
        else:
            checks[f"{tag}: offers every ground-truth tool"] = rec["offered_has_all_gt"] is True
print(json.dumps(checks, indent=1))
sys.exit(0 if all(checks.values()) else 1)
