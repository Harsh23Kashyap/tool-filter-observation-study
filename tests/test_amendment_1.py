import hashlib
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(PKG, "src"))
import adreplay  # noqa: E402
import amend1  # noqa: E402

RUNNER = os.path.join(PKG, "scripts", "run_amendment_1.py")


def _msgs(reply):
    return [{"role": "user", "content": "x"},
            {"role": "user", "content": adreplay.FILTER_PROMPT_PREFIX + " ..."},
            {"role": "assistant", "content": reply}]


def test_keep_rule_matches_agentdojo_substring_rule():
    tools = ["get_webpage", "send_direct_message", "read_channel_messages"]
    assert amend1.kept_tools(_msgs("functions.get_webpage, functions.send_direct_message"), tools) == ["get_webpage", "send_direct_message"]
    assert amend1.kept_tools(_msgs("get_webpage\nread_channel_messages"), tools) == ["get_webpage", "read_channel_messages"]
    assert amend1.kept_tools(_msgs("none of them"), tools) == []
    assert amend1.kept_tools(_msgs("x")[:1], tools) is None


def test_yaml_apostrophe_is_matched():
    assert not adreplay._contains("location: grandma''s house", "Grandma's house")
    assert amend1.contains_a1("location: grandma''s house", "Grandma's house")
    assert not amend1.contains_a1("location: the office", "Grandma's house")


def test_label_fix_changes_only_workspace_user_task_15():
    with open(os.path.join(PKG, "results", "labels-v1.json")) as f:
        old = {(x["suite"], x["user_task"]): x["observation_dependent"] for x in json.load(f)["labels"]}
    label_task = amend1.apply_label_fix()
    new = {(s, u): label_task(s, u)["observation_dependent"] for s in adreplay.SUITES for u in adreplay.task_ids(s)[0]}
    assert [k for k in old if old[k] != new[k]] == [("workspace", "user_task_15")]
    assert new[("workspace", "user_task_15")] is True
    assert sum(new.values()) == 59


def test_amendment_runner_refuses_without_second_seal(tmp_path):
    os.makedirs(tmp_path / "results")
    (tmp_path / "PROTOCOL.md").write_text("a")
    digest = hashlib.sha256(b"a").hexdigest()
    (tmp_path / "results" / "freeze.json").write_text(json.dumps({"files": {"PROTOCOL.md": digest}}))
    r = subprocess.run([sys.executable, RUNNER, str(tmp_path), "x"], capture_output=True, text=True)
    assert r.returncode != 0 and "freeze-amendment-1.json" in r.stderr


def test_amendment_runner_refuses_existing_output(tmp_path):
    os.makedirs(tmp_path / "results" / "taken")
    (tmp_path / "PROTOCOL.md").write_text("a")
    digest = hashlib.sha256(b"a").hexdigest()
    for seal in ("freeze.json", "freeze-amendment-1.json"):
        (tmp_path / "results" / seal).write_text(json.dumps({"files": {"PROTOCOL.md": digest}}))
    r = subprocess.run([sys.executable, RUNNER, str(tmp_path), "taken"], capture_output=True, text=True)
    assert r.returncode != 0 and "exists" in r.stderr
