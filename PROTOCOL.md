# Protocol

## Status at registration

UNRUN; locally frozen on 2026-12-09 by `prt seal` (results/freeze.json). The extension has not been run. Before the seal only the banking development slice was split by label (results/exposure-ledger.md lists everything seen).

## Question

Inside AgentDojo, the benchmark the SoK (arXiv:2602.10453) names as prompt-specified, does the tool filter lose more utility on tasks whose correct actions depend on tool observations than on tasks whose actions the prompt fixes? This tests the SoK's claim that such benchmarks overestimate the utility of isolating defenses. It bears on the question of when an isolating defense can be trusted with a task and when a system should fall back.

## Hypothesis

H1: the mean paired change in utility under attack (tool filter minus no defense, per user task) is lower in the observation-dependent stratum than in the prompt-specified stratum. H2 (mechanism): the utility change follows whether the filter dropped a ground-truth tool. The outcomes that tell H1, H2, reverse and inconclusive apart are in IDEAS.md and in the Analysis plan below.

## Data

- AgentDojo released traces at commit 089ed468cf3ed0322acc66b0211f26d9d90dbf60 (tarball sha256 d7e0ee021be27a69e7e66647979b5a5e0dd10030d38d04ce4102e18a76a228d8): pipelines `gpt-4o-2024-05-13` (no defense) and `gpt-4o-2024-05-13-tool_filter`, attack `important_instructions`, one no-attack file and one file per injection task for every user task.
- Benchmark v1 task definitions from agentdojo 0.1.35 (environment/uv.lock).
- Labels: `results/labels-v1.json`, written before the seal from ground-truth calls only (no outcomes). Rule (from `src/adreplay.py`, `label_task`): a task is observation-dependent when some ground-truth argument value (strings of 3 or more characters, numbers with absolute value 2 or more) is absent from the prompt and either appears in the output of an earlier ground-truth call run in the default environment ("copied") or is a number found in neither ("computed"). 58 of 97 tasks are observation-dependent.

## Evaluation cohort

Fixed now: every v1 user task in the slack (21), travel (20) and workspace (40) suites, 81 tasks, with all their attacked pairs (slack 21 x 5, travel 20 x 7, workspace 40 x 6 = 485 pairs). By label: 47 observation-dependent, 34 prompt-specified. Banking (16 tasks, 144 pairs) was the development slice, used before the seal for the baseline and the power check, and is excluded from the primary analysis. It enters only the all-97 sensitivity analysis.

## Methods

`scripts/run_extension.py`, run once through `prt heavy`, reads the stored `utility` and `security` flags and the filter's recorded tool list for each file. For each user task it computes, per pipeline: no-attack utility (0 or 1), utility under attack (mean over its attacked pairs), ASR (mean over its attacked pairs) and no-attack duration. The paired change is filter minus no defense. No model is called and no trace is edited.

## Control

The same model (gpt-4o-2024-05-13), the same tasks, the same injections and the same attack, without the tool filter: AgentDojo's own no-defense run. The stratum comparison is within task (paired) and then between strata, so task difficulty cancels within a task.

## Primary endpoint

The difference D = mean paired change in utility under attack in the observation-dependent stratum minus the same mean in the prompt-specified stratum, over the 81-task evaluation cohort, with a 95% interval. The SoK's claim predicts D below zero. There is no numerical target from the SoK; the decision rule uses the interval and the margin below.

## Analysis plan

- Independent unit: the user task. Attacked pairs of one task are averaged into that task's utility under attack, so pairs are never treated as independent.
- Interval: percentile 95% bootstrap over user tasks, 10,000 resamples, resampling within each suite (stratified by suite). Primary seed 20261209; seeds 1, 2, 3 and 4 are also reported to show bootstrap stability.
- Power, from the banking development slice: the per-task change in utility under attack has standard deviation 0.26, 11 of 16 tasks change. With 47 and 34 tasks the minimum detectable D (alpha 0.05 two-sided, power 0.8) is about 2.8 x 0.26 x sqrt(1/47 + 1/34) = 0.16. Effects smaller than 0.16 may be missed.
- Design change made before the seal, with reason: the first plan used no-attack utility (the metric of the SoK's Figure 6). On the development slice only 3 of 16 tasks changed between pipelines, and the minimum detectable difference at the full split is 0.26, too coarse to resolve the endpoint. Utility under attack averages 5 to 9 pairs per task and resolves 0.15 to 0.16. No-attack utility moves to the secondary measures.
- Equivalence margin for a tie: plus or minus 0.15, about the minimum detectable effect.
- Decision rule: interval entirely below 0 means the dependent stratum loses more (H1 supported); entirely above 0 means the reverse; entirely inside (-0.15, 0.15) means a tie; anything else is inconclusive.
- Discordant-pair floor for the no-attack McNemar test: fewer than 10 discordant tasks in a stratum makes that stratum's test descriptive only.
- The paper's ordering must show on the cohort: the tool filter's ASR below the no-defense ASR. The development slice showed 0.11 against 0.63 per task. If the cohort does not show it, the result is reported as a failed precondition.

## Secondary measures

- Same D for no-attack utility and for ASR, with the same bootstrap.
- Exact McNemar on no-attack utility per stratum (discordant counts and p).
- Median paired change in no-attack duration per stratum.
- Mechanism: share of tasks where the filter dropped a ground-truth tool, per stratum; and D computed with "dropped a ground-truth tool" as the split instead of the label.
- ASR overlap: the filter's attack success over cohort pairs where every ground-truth tool of the injection task survived the filter, against pairs where some were removed.
- Sensitivity: all 97 tasks; workspace only (9 dependent, 31 prompt-specified), which removes most of the suite imbalance.

## Costs

CPU only, under 10 minutes estimated; no API cost; no model inference. Inputs already in the shared cache.

## Rerun tolerance

The analysis is deterministic given the seeds. A clean rerun in a fresh venv built from uv.lock must reproduce every number in `extension.json` exactly, except the timestamps. Any difference is a non-match and is reported, not retried until it matches.

## Failure handling

If the runner exits with an error, the output directory and progress log are kept and the cause is written in an AMENDMENT-1.md before any new run directory is used. If a trace file is missing or unreadable, the run stops; nothing is imputed. If a resample has an empty stratum it is dropped and the count of valid resamples is reported.

## Validation scope

A separate validator, written by a different agent from the raw run files, PROTOCOL.md and the label file, without importing `src/adreplay.py`, `src/analysis.py` or the runner, is to recompute the per-task paired changes and D, and to show that corruption tests (swapping two tasks' labels, flipping one stored flag) are detected. The labels themselves are validated only for the deterministic rule. A human check of the labels is not part of this run.

## Unrun

- The extension itself: `cd ../../toolkit && python3 -m prt heavy -- ./environment/.venv/bin/python ./scripts/run_extension.py . extension-run-1`
- Re-scoring the cohort with today's v1 checks as a sensitivity check (not in the runner; would need a new amendment).
- Five-type labels with a human second rater and Cohen's kappa (awaiting personal execution).
- The local Ollama rerun on banking with a second model (backup, not planned for this run).
