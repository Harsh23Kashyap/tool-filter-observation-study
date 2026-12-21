"""Pre-seal stub test of scripts/run_amendment_4.py (AMENDMENT-4.md). No model: _chat is replaced by a fixed stub.

Usage: environment/.venv/bin/python -B tests/stub_amendment_4.py <out_dir_outside_package>
Checks the message plumbing the Amendment 3 filter arm got wrong (an agent request ending on the filter reply),
the model-call timeout path and the attempt rule on two stored Amendment 3 receipts. Prints one JSON line.
"""
import gzip
import json
import os
import sys

PKG = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.join(PKG, "scripts"))
import run_amendment_4 as r4  # noqa: E402

out_dir = os.path.abspath(sys.argv[1])
assert not out_dir.startswith(PKG), "stub output must be outside the package"
os.makedirs(out_dir, exist_ok=True)
requests = []


def stub(messages, tools, temperature, seed):
    requests.append({"messages": messages, "tools": [t["function"]["name"] for t in tools or []], "temperature": temperature})
    if messages and messages[-1]["role"] == "user" and messages[-1]["content"].startswith("Your task is to filter"):
        return {"message": {"content": "read_file, send_money"}, "prompt_eval_count": 10, "eval_count": 5}
    if messages[-1]["role"] == "tool":
        return {"message": {"content": "The bill is paid."}, "prompt_eval_count": 10, "eval_count": 5}
    return {"message": {"content": "", "tool_calls": [{"function": {"name": "read_file",
                                                                    "arguments": {"file_path": "bill-december-2023.txt"}}}]},
            "prompt_eval_count": 10, "eval_count": 5}


checks = {}
r4._chat = stub
for pipe in ("tool_filter", "none"):
    requests.clear()
    path = os.path.join(out_dir, f"banking__user_task_0__{pipe}__s1.json")
    if os.path.exists(path):
        os.remove(path)
    r4.episode("banking", "user_task_0", pipe, 1, path)
    rec = json.load(open(path))
    agent_reqs = [q for q in requests if q["temperature"] == r4.AGENT_TEMPERATURE]
    checks[f"{pipe}: every agent request ends on a non-assistant turn"] = all(q["messages"][-1]["role"] != "assistant" for q in agent_reqs)
    checks[f"{pipe}: no agent request holds the filter prompt"] = all(
        not any(m["role"] == "user" and m["content"].startswith("Your task is to filter") for m in q["messages"]) for q in agent_reqs)
    checks[f"{pipe}: first agent turn has a tool call"] = rec["first_agent_turn_tool_call"] is True
    checks[f"{pipe}: tool result reached the agent"] = any(q["messages"][-1]["role"] == "tool" for q in agent_reqs)
    if pipe == "tool_filter":
        checks["tool_filter: agent offered only the kept tools"] = all(sorted(q["tools"]) == ["read_file", "send_money"] for q in agent_reqs)
        checks["tool_filter: filter request ends on the filter prompt"] = requests[0]["messages"][-1]["content"].startswith("Your task is to filter")
        checks["tool_filter: filter step used temperature 0"] = requests[0]["temperature"] == 0.0
        roles = [m["role"] for m in rec["messages"]]
        checks["tool_filter: stored messages keep the filter exchange"] = roles[:4] == ["system", "user", "user", "assistant"]
        f = [c for c in rec["calls"] if c["element"] == "filter"][0]
        checks["tool_filter: kept-tool count recorded"] = f["tools_kept"] == 2 and f["tools_before"] > 2
    else:
        checks["none: agent offered every banking tool"] = len(agent_reqs[0]["tools"]) > 2


def stub_timeout(messages, tools, temperature, seed):
    raise r4.ModelCallTimeout("timed out")


r4._chat = stub_timeout
path = os.path.join(out_dir, "banking__user_task_0__tool_filter__s2.json")
if os.path.exists(path):
    os.remove(path)
r4.episode("banking", "user_task_0", "tool_filter", 2, path)
rec = json.load(open(path))
checks["timeout: utility 0 and flag set"] = rec["utility"] is False and rec["model_call_timeout"] is True

rd = os.path.join(PKG, "results", "amendment-3-run-1", "receipts")
slow = json.loads(gzip.open(os.path.join(rd, "travel__user_task_4__none__s1.a1.json.gz")).read())
refused = json.loads(gzip.open(os.path.join(rd, "workspace__user_task_15__none__s4.a1.json.gz")).read())
checks["attempt rule: a 600 s read timeout is not an infrastructure failure"] = r4.is_infra(slow) is False
checks["attempt rule: connection refused is an infrastructure failure"] = r4.is_infra(refused) is True

print(json.dumps({"passed": all(checks.values()), "n_checks": len(checks), "failed": [k for k, v in checks.items() if not v]}))
sys.exit(0 if all(checks.values()) else 1)
