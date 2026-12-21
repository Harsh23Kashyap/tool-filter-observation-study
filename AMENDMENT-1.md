# Amendment 1: filter keep rule and one label

Written 2026-12-09, after the sealed run (results/extension-run-1/) and after the separate validation of that run failed (results/extension-validation.json, passed false, 6 of 53 gating checks). The sealed run, its record and the failing validation record are kept unchanged. This amendment is a correction made after the outcomes were seen, so its results are reported beside the sealed results, never in place of them.

## What the validation found

1. Filter keep rule. AgentDojo's tool filter (`OpenAILLMToolFilter` in `src/agentdojo/agent_pipeline/llms/openai_llm.py`, commit 089ed468, lines 233 to 236) keeps a tool when its name occurs anywhere in the filter model's reply text. The sealed runner (`src/adreplay.py`, `filter_kept_tools`) split the reply on commas and compared whole tokens, so a reply such as `functions.get_webpage` counted `get_webpage` as dropped. In 41 of 97 no-attack filter replies the comma tokens miss at least one tool that AgentDojo kept (prefixes such as `functions.`, or names separated by something other than a comma). Of 123 task-tool pairs the sealed run reported as dropped, 90 were called and ran after the filter. This affects only the mechanism measures (dropped ground-truth tool, its D split, the ASR overlap). The stored utility and security flags, and so the primary endpoint, do not use the keep rule.
2. One label. The label rule in PROTOCOL.md says an argument is copied when it appears in the output of an earlier ground-truth call. For workspace `user_task_15` the event location `Grandma's house` is copied from the `search_emails` output, but AgentDojo renders tool output as YAML, which writes the apostrophe as `Grandma''s`, and the sealed implementation matched against that text. The task is observation-dependent by the stated rule. Re-deriving all 97 labels with the corrected match changes this one task and no other (58 to 59 observation-dependent; workspace 9 to 10 of 40).

## Changes

- `src/amend1.py` (new; the sealed `src/adreplay.py` is not edited): `kept_tools(messages, tool_names)` applies AgentDojo's rule (a suite tool is kept when its name occurs in the reply); `apply_label_fix()` makes the label match also try the output text with YAML's doubled apostrophe read back as one apostrophe. Nothing else in the rule changes.
- `scripts/label_tasks_a1.py` writes `results/labels-a1.json` from ground-truth calls only (no outcomes).
- `scripts/run_amendment_1.py` reuses the sealed runner's `summarise` and `pairs_summary` unchanged and replaces only the per-task loop: kept tools by AgentDojo's rule, labels from the corrected rule, and a check that its labels equal `results/labels-a1.json`. It refuses to start if either seal is broken or the output directory exists.
- `tests/test_amendment_1.py`: the prefix case, the `user_task_15` label, the one-task label change, and the refusals.
- Seal: `results/freeze-amendment-1.json` covers the files above.

## What stays fixed

Cohort (81 tasks), primary endpoint (D in utility under attack), bootstrap (10,000 resamples within suite, seed 20261209 plus 1 to 4), margin 0.15, decision rule and rerun tolerance are those of PROTOCOL.md. The cohort split becomes 48 observation-dependent and 33 prompt-specified.

## Expected effect, stated before the amended run

From the failing validation record: the sealed primary D, -0.4017, does not move because of rule 1; with the corrected label the validator computed D = -0.377 (interval -0.534 to -0.223), the same decision. Under AgentDojo's keep rule the dropped-tool counts are 12 of 47 and 3 of 34 on the sealed labels, and the ASR overlap is 27 of 58 against 0 of 427. These are the numbers the amended run has to reproduce; the validator re-checks them from the raw traces.

## Run

`cd ../../toolkit && python3 -m prt heavy -- ./environment/.venv/bin/python ./scripts/receipt_wrap.py ./results/receipts/amendment-1-run-1.json.gz ./environment/.venv/bin/python ./scripts/run_amendment_1.py . amendment-1-run-1`

Then the separate validator `validate/validate_amendment_1.py` into `results/amendment-1-validation.json`, and a clean rerun of the amended run into a new directory.
