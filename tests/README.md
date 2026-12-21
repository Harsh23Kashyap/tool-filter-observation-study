# tests

`environment/.venv/bin/python -m pytest -q tests` from the package folder: 15 tests, both files sealed.

- test_study.py (10): McNemar against known values, a deterministic bootstrap, outcome classes, number matching, labels on known banking tasks, the 97 tasks and 629 pairs of v1, filter reply parsing, and the runner's refusals (no seal, broken seal, existing output).
- test_amendment_1.py (5): AgentDojo's keep rule, the YAML apostrophe match, the label fix changing only workspace user_task_15, and the amended runner's refusals.

Pre-seal scripts (not pytest; each writes only to the tmp folder it is given): stub_amendment_6.py and synth_amendment_6.py (AMENDMENT-6.md), stub_amendment_7.py and synth_amendment_7.py (AMENDMENT-7.md).
