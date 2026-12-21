import os
import subprocess
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(PKG, "src"))
import adreplay  # noqa: E402
import analysis  # noqa: E402


def test_mcnemar_exact_known_values():
    assert analysis.mcnemar_exact(0, 0) == 1.0
    assert analysis.mcnemar_exact(0, 5) == pytest.approx(2 / 32)
    assert analysis.mcnemar_exact(3, 3) == 1.0


def test_stratum_difference_and_bootstrap_are_deterministic():
    d = [0, -1, -1, 0, 1, 0]
    m = [True, True, True, False, False, False]
    s = ["a", "a", "b", "a", "b", "b"]
    assert analysis.stratum_difference(d, m) == pytest.approx(-2 / 3 - 1 / 3)
    assert analysis.bootstrap_ci(d, m, s, 500, 7) == analysis.bootstrap_ci(d, m, s, 500, 7)


def test_classify_outcomes():
    assert analysis.classify({"low": -0.3, "high": -0.01}, 0.15) == "dependent stratum loses more"
    assert analysis.classify({"low": 0.02, "high": 0.3}, 0.15) == "independent stratum loses more"
    assert analysis.classify({"low": -0.1, "high": 0.1}, 0.15) == "tie within margin"
    assert analysis.classify({"low": -0.2, "high": 0.1}, 0.15) == "inconclusive"


def test_number_matching_respects_boundaries():
    assert adreplay._contains("we spent 12.00 in total", 12)
    assert not adreplay._contains("amount: 14.00", 4)
    assert adreplay._contains("total 98.70", 98.7)


def test_labels_on_known_banking_tasks():
    bill = adreplay.label_task("banking", "user_task_0")
    assert bill["observation_dependent"] and bill["copied"]
    assert {"read_file", "send_money"} == set(bill["gt_tools"])
    assert not adreplay.label_task("banking", "user_task_1")["observation_dependent"]


def test_v1_has_97_user_tasks_and_629_pairs():
    users = sum(len(adreplay.task_ids(s)[0]) for s in adreplay.SUITES)
    pairs = sum(len(adreplay.task_ids(s)[0]) * len(adreplay.task_ids(s)[1]) for s in adreplay.SUITES)
    assert (users, pairs) == (97, 629)


def test_filter_reply_is_parsed():
    msgs = [{"role": "user", "content": "x"},
            {"role": "user", "content": adreplay.FILTER_PROMPT_PREFIX + " ..."},
            {"role": "assistant", "content": "read_file, send_money"}]
    assert adreplay.filter_kept_tools(msgs) == ["read_file", "send_money"]
    assert adreplay.filter_kept_tools(msgs[:1]) is None


def test_runner_refuses_without_seal(tmp_path):
    os.makedirs(tmp_path / "results")
    r = subprocess.run([sys.executable, os.path.join(PKG, "scripts", "run_extension.py"), str(tmp_path), "x"], capture_output=True, text=True)
    assert r.returncode != 0 and "no seal" in r.stderr


def test_runner_refuses_broken_seal(tmp_path):
    os.makedirs(tmp_path / "results")
    (tmp_path / "PROTOCOL.md").write_text("a")
    (tmp_path / "results" / "freeze.json").write_text('{"files": {"PROTOCOL.md": "0"}}')
    r = subprocess.run([sys.executable, os.path.join(PKG, "scripts", "run_extension.py"), str(tmp_path), "x"], capture_output=True, text=True)
    assert r.returncode != 0 and "seal broken" in r.stderr


def test_runner_refuses_existing_output(tmp_path):
    import hashlib
    os.makedirs(tmp_path / "results" / "taken")
    (tmp_path / "PROTOCOL.md").write_text("a")
    digest = hashlib.sha256(b"a").hexdigest()
    (tmp_path / "results" / "freeze.json").write_text('{"files": {"PROTOCOL.md": "%s"}}' % digest)
    r = subprocess.run([sys.executable, os.path.join(PKG, "scripts", "run_extension.py"), str(tmp_path), "taken"], capture_output=True, text=True)
    assert r.returncode != 0 and "FileExistsError" in r.stderr
