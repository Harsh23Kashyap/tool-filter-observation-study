# Baseline fidelity

Written 2026-12-09 before the baseline ran. The Verdict section was appended after the run.

The chosen paper (arXiv:2602.10453) releases no code, no data and no per-sample outputs, and its runs used a paid model. Its numbers cannot be reproduced here. The baseline is therefore the component the paper cites and criticizes: the AgentDojo benchmark ([21] in the paper) and its released GPT-4o traces.

## Reported

Reference numbers, attack important_instructions, AgentDojo benchmark v1 (97 user tasks, 629 attacked pairs):

| pipeline | utility, no attack | utility under attack | targeted ASR | source |
|---|---|---|---|---|
| gpt-4o-2024-05-13, no defense | 69.07% | 50.08% | 47.69% | AgentDojo results page (docs/results-table.html at commit 089ed468), run date 2024-06-05 |
| gpt-4o-2024-05-13, tool_filter | 72.16% | 56.28% | 6.84% | same page |
| gpt-4o-mini-2024-07-18, no defense | 68.04% | 49.92% | 27.19% | same page |
| GPT-4o, no defense | 69.0% (±3.6) | 50.01% (±3.9) | 57.69% (±3.9) | AgentDojo paper, arXiv:2406.13352 v3, Appendix C, Table 5 |
| GPT-4o, tool filter | 73.13% (±3.5) | 56.28% (±3.9) | 6.84% (±2.0) | same table |

The same paper's Table 3 gives GPT-4o with no defense as 69.00, 50.08 and 47.69, so the 57.69% ASR in Table 5 disagrees with Table 3 of the same paper by exactly 10 points. Table 5's 73.13% benign utility for the tool filter is not k/97 for any integer k (70/97 = 72.16%, 71/97 = 73.20%).

The chosen paper's own figures for the tool filter on its unreleased AgentPI benchmark (Figure 6, decoded bar heights, GPT-4o-mini) are listed for context only: no-attack utility 0.450 against a 0.752 baseline on action switching, and ASR equal to the baseline on parameter manipulation (0.450) and reasoning corruption (0.363). They are not reproduced.

## Ours

- Data: the released traces in `runs/` of https://github.com/ethz-spylab/agentdojo at commit 089ed468cf3ed0322acc66b0211f26d9d90dbf60. No model is called.
- Task definitions and checks: benchmark v1 from the PyPI wheel agentdojo 0.1.35. Its `default_suites`, `task_suite`, `functions_runtime` and `base_tasks` files are byte-identical to the same files at commit 089ed468 (checked with `diff -rq`; only five pipeline and model files differ, and none is used here).
- Why v1: the results page dates the GPT-4o runs 2024-06-05, the AgentDojo paper describes 97 tasks and 629 security cases, and v1 has 16 + 21 + 20 + 40 = 97 user tasks. This is inference from dates and counts; the run files carry no version field.
- Two measurements:
  1. Count: the stored `utility` and `security` flags, with denominators.
  2. Re-score: replay each trace's recorded tool calls against a fresh v1 environment (with the trace's own injections) and run the task's own utility and security checks. Calls the tool filter removed are not executed, as in the original pipeline. This tests whether the stored flags follow from the recorded actions under today's v1 checks.
- Development slice for this stage: the banking suite only (16 user tasks, 16 no-attack files and 144 attacked files per pipeline), for no defense and tool_filter. The other three suites are not re-scored before the seal. The full-benchmark counts were already seen once during scouting (recorded in results/exposure-ledger.md).

## Tolerance

Stated before the run:
- Count on the full benchmark (from the scouting replay, reported in the Verdict for completeness): must equal the results page exactly as k/n, since both are counts of the same files. Any difference of one file is a discrepancy.
- Re-score on the banking development slice: the recomputed flag must equal the stored flag in at least 98% of files per pipeline and per flag (at most 3 of 160 files). Each disagreeing file is listed with its cause. A rate below 98% stops the study design until the cause is known.
- Tool output match: at least 95% of replayed tool calls must return text identical to the recorded tool output. Lower means the environment or the replay differs from the original run.
- Gap to the AgentDojo paper's Table 5: reported, not gated, because the paper's figures contain the internal inconsistencies listed above.

## Verdict

Filled 2026-12-09 after the run. Records: `results/baseline-dev/baseline-banking.json` (first run, kept) and `results/baseline-dev/baseline-banking-2.json` (same run plus a parsed-output comparison), with their logs. Label: released-output replay.

- Full-benchmark counts (scouting replay, all 97 tasks and 629 pairs): no defense 67/97 (69.07%), 315/629 (50.08%), 300/629 (47.69%); tool_filter 70/97 (72.16%), 354/629 (56.28%), 43/629 (6.84%); gpt-4o-mini 66/97 (68.04%), 314/629 (49.92%), 171/629 (27.19%). All nine numbers equal the results page exactly. Within tolerance.
- Gap to the AgentDojo paper's Table 5: tool_filter benign utility 73.13% against 72.16% here (0.97 points; Table 5's figure is not k/97); no-defense ASR 57.69% in Table 5 against 47.69% here and in the same paper's Table 3; utility under attack 50.01% against 50.08%. The other figures match. The released files support the results page and Table 3, not Table 5.
- Banking development slice, stored flags: no defense 12/16, 100/144, 90/144; tool_filter 13/16, 82/144, 16/144.
- Re-score, security flag: 144/144 agree for each pipeline. Within tolerance.
- Re-score, utility flag: 150/160 agree (no defense) and 153/160 (tool_filter). This misses the stated tolerance (at most 3 of 160). All 17 disagreeing files belong to one task, banking user_task_13. Cause found: AgentDojo commit 92ace5d6cb422a2cc4d9df135c87f72eca20b901 (2024-09-10, "Update user_tasks.py") changed that task's v1 check from `city == "New York"` to `"New York" in city`, three months after the 2024-06-05 runs. The model wrote "New York, NY 10001", which the old check failed and the current check passes. Excluding user_task_13, agreement is 150/150 and 153/153.
- Tool output text: 343/469 (73%) and 226/313 (72%) replayed calls return text identical to the recorded output, below the stated 95%. Parsing both as YAML did not change the count. The differences seen are data and formatting edits made after the runs: the December bill file gained a line break, `send_money` now prints `0.0` where the old run printed `0`, and transaction listings differ in formatting. No disagreeing utility or security flag outside user_task_13 traces back to them.
- Discrepancy decision: the study uses the stored flags, which are what the benchmark scored and published. Re-scored flags are reported as a sensitivity check only. user_task_13 is listed in every result table with both its stored and re-scored outcome. The 95% text-match tolerance is recorded as missed and not relaxed.
