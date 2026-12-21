# src

Library code the runners import. No model is called.

- adreplay.py (sealed, results/freeze.json): counts stored flags in AgentDojo's released traces, re-scores recorded tool calls against a fresh v1 environment, and labels each user task as observation-dependent or prompt-specified from its ground-truth calls. The traces are read from `AGENTDOJO_RUNS`; the fallback default is a path on the build laptop.
- analysis.py (sealed): the stratum difference D, the suite-stratified task bootstrap and the exact McNemar test.
- amend1.py (sealed, results/freeze-amendment-1.json): the two Amendment 1 corrections, AgentDojo's keep rule for the tool filter and the YAML apostrophe fix in the label match. adreplay.py stays unchanged.
