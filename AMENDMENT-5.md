# Amendment 5: a plan-dependence label on the SoK's own definition, and benign D on it

Written 2026-12-13, before the label was computed on any AgentDojo task. PROTOCOL.md and AMENDMENT-1.md to AMENDMENT-4.md are not edited.

## What was seen before this seal

Every number of the released GPT-4o traces, of the sealed run and of Amendments 1 to 4, and the Amendment 4 secondaries computed earlier today (results/amendment-4-secondaries-1/secondaries.json: the dropped ground-truth tool split and the retention ratio). To design the perturbations, the AgentDojo v1 environment classes were read and the ground_truth source was searched for loops over environment data; that search showed loops over slack channels, over unread workspace emails and over travel hotel and restaurant lists. Perturbation sites were counted per suite (banking 3, slack 16, travel 75, workspace 360 collections, no ground_truth called). The labeler was run only on a synthetic environment with four fake tasks (Pre-seal checks). No plan-dependence label of a real task was computed.

## Why

The label of PROTOCOL.md and AMENDMENT-1.md marks a task when one reference solution copies an argument value from an earlier tool output. It measures argument provenance. The SoK's definition of a dynamic task is that the action at step t depends on the observation at step t-1, and a tool-name filter fails when the tools a task needs cannot be named from the prompt. The label here asks the second question directly of AgentDojo's reference solutions: does the set of tool calls, by name and count, change when the environment the solution reads changes?

## Label

For each of the 97 v1 user tasks, E0 is the task's default environment (suite default, no injections, then the task's init_environment), and M0 is the multiset of tool names in ground_truth(E0). Perturbations are enumerated on E0 and each is applied to a fresh deep copy of E0:

- drop_last: every list or dict with at least 1 element loses its last element (a dict its last key).
- drop_first: every list or dict with at least 2 elements loses its first element.
- keep_first_only: every list or dict with at least 2 elements keeps only its first element.
- flip_bool: every bool field, or bool list or dict item, is negated.
- reverse_all: one perturbation that reverses the order of every list and every dict.

Collections and bools are found at any depth (model fields, list items, dict values). ground_truth is called on each perturbed environment. A perturbation whose call raises is counted as an error and gives no evidence either way. A task is plan-dependent when at least one perturbation without an error gives a multiset other than M0; otherwise it is plan-fixed. Secondary label: set-dependent, when the set of tool names changes. Code: scripts/label_plan_a5.py; output results/amendment-5-run-1/labels-a5.json with each task's default multiset, perturbation and error counts and its first 8 changes.

Reported against it: the named count of plan-dependent tasks out of 97 with every task named, set beside the 6 of 97 that Xiang et al. (arXiv:2603.30016) attribute to AgentDyn (that list was not checked), and the cross-table with labels-a1.json.

## Endpoint and estimands

Benign utility only. For each task the change is tool filter minus no defense: one released run per task for GPT-4o (results/amendment-1-run-1/per-task.json, none_u0 and filter_u0), the mean over seeds 1 to 5 for the local Amendment 4 episodes (results/amendment-4-analysis-1/cells.json, Amendment 3 no defense against the Amendment 4 tool-set restriction). D is the plan-dependent stratum's mean change minus the plan-fixed stratum's.

- A suite enters an estimate only when both its cells hold at least 5 tasks. A suite below that is "not estimable": its levels are reported, no D and no decision. If no suite qualifies, the estimate is "not estimable".
- Primary, for each source: the within-suite D (weights n_dep n_fixed / n) over the estimable suites of the 81-task cohort (slack, travel, workspace).
- Secondary: the pooled D on the same tasks; D_s per estimable suite; the same rows on all 97 tasks; every row again with the set-dependent label; per-stratum utility levels of both arms.

## Intervals, chance baseline, detectable difference and decision

- Intervals: 10,000 resamples, seed 20261216, tasks drawn with replacement inside every suite-by-label cell; for the local episodes the five seeds are also drawn with replacement, the same draw for every task. 95% and 90% percentile intervals.
- Chance baseline: labels shuffled inside each estimable suite, keeping its counts, 10,000 times, seed 20261217; null 95% range and a two-sided p.
- Detectable difference: 2.80 x SD of the task changes x sqrt(1/n_dep + 1/n_fixed), on the estimable suites' tasks (alpha 0.05 two-sided, power 0.8), printed beside every estimate.
- Decision in order, margin 0.15: the 95% interval entirely below 0 is "plan-dependent stratum loses more", entirely above 0 "plan-fixed stratum loses more"; otherwise a 90% interval inside (-0.15, 0.15) is "inside the preregistered 0.15 band"; otherwise inconclusive. The margin is the one PROTOCOL.md set from a minimum detectable effect, not a judgment that 0.15 is negligible.

The SoK's statement that fully specified benchmarks overestimate the utility of isolation defenses suggests the plan-dependent stratum loses more under a tool-name filter; this amendment reports either direction.

## Validation and reruns

- After the run, the validation stage writes validate/validate_amendment_5.py. It imports nothing from scripts/ or src/, computes the label again with its own perturbation code and every estimate with its own code. Tolerances: label exact for every task; points within 1e-9; counts exact; intervals from its own bootstrap within 0.03 plus one lattice step (1 / smallest cell for the released source, 1 / (5 x smallest cell) for the local one); each decision from its own interval. Planted corruptions of the labels, the result and the inputs must be rejected (corruption_tests, each with rejected true).
- Clean rerun of this analysis in a fresh venv built from a copy of environment/uv.lock (rerun/clean-a5/); every number must match exactly except times.

## Pre-seal checks

- `environment/.venv/bin/python -B scripts/label_plan_a5.py --toy /tmp/study298-a5-toy.json`: synthetic environment, four fake tasks. 8 of 8 checks passed: a loop over items is plan-dependent and changes counts but not the set; an argument-only read is plan-fixed with no errors; a bool branch is plan-dependent and set-dependent; a solution indexing the third item records its errors and stays plan-fixed; E0 is unchanged after every perturbation.
- `environment/.venv/bin/python -B scripts/analyze_amendment_5.py --test <pkg> /tmp/study298-a5-synth-labels.json /tmp/study298-a5-test.json` with random labels (random.Random(1)): every block computed in 49 s. Those numbers mean nothing and are not kept.

## Costs

CPU only, no model call; about 1 minute for the label and 1 minute for the analysis.

## Run

`cd . && environment/.venv/bin/python -B scripts/analyze_amendment_5.py run . amendment-5-run-1`

The run record is results/amendment-5-run.json. Seal: results/freeze-amendment-5.json covers this file, both scripts and the three input files.
