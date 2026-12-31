# Claims

Every sentence and number meant for the site or the email, with its evidence label and source. Numbers on the site must appear in a claim's display values. The machine-readable copy is claims.json.

## C1

An exact recount of AgentDojo's released outputs: counted from its 2,178 released trace files, GPT-4o with the tool filter scores utility 70/97 (72.16%), utility under attack 354/629 (56.28%) and attack success 43/629 (6.84%); without a defense it scores 67/97 (69.07%), 315/629 (50.08%) and 300/629 (47.69%), equal to the AgentDojo results page.

- Label: released-output replay
- Evidence: results/amendment-1-validation.json#/checks, BASELINE_FIDELITY.md
- Display values: 2,178, 70, 97, 72.16, 354, 629, 56.28, 43, 6.84, 67, 69.07, 315, 50.08, 300, 47.69

## C2

GPT-4o mini without a defense scores 66/97 (68.04%), 314/629 (49.92%) and 171/629 (27.19%), also equal to the results page.

- Label: released-output replay
- Evidence: results/amendment-1-validation.json#/checks, BASELINE_FIDELITY.md
- Display values: 66, 97, 68.04, 314, 629, 49.92, 171, 27.19

## C3

The AgentDojo paper's Table 5 lists a no-defense attack success rate of 57.69%, 10 points above the released files and the same paper's Table 3 (47.69%), and a tool filter benign utility of 73.13%, which equals 460/629 rather than the released 70/97.

- Label: released-output replay
- Evidence: BASELINE_FIDELITY.md, FINDINGS.md
- Display values: 5, 57.69, 10, 3, 47.69, 73.13, 460, 629, 70, 97

## C4

By a deterministic rule on one reference solution per task, 59 of 97 AgentDojo v1 user tasks use an argument that the prompt does not contain, and 57 of them copy it from an earlier tool output (58 of 97 before the Amendment 1 label fix); this marks argument provenance, not tool choice.

- Label: actual local execution
- Evidence: results/labels-a1.json, results/labels-v1.json, results/amendment-2-run-1/amendment-2.json#/label_kind_counts
- Display values: 59, 97, 57, 1, 58

## C5

On 81 tasks (48 observation-dependent, 33 prompt-specified), measured as utility under attack and not as the benign metric of the SoK's Figure 6, the tool filter's paired change is 0.38 lower on observation-dependent tasks before any suite adjustment (95% interval -0.53 to -0.22, 10,000 task resamples within suite); in levels that is a gain of +0.33 on prompt-specified tasks against -0.04 on dependent ones.

- Label: released-output replay
- Evidence: results/amendment-1-run-1/extension.json#/primary/ua/difference, results/amendment-1-run-1/extension.json#/primary/ua/ci_primary_seed, results/amendment-1-validation.json#/recomputed/primary/ua, results/amendment-1-rerun.json#/matched, results/stratum-levels-a1.json
- Display values: 81, 48, 33, 0.38, 95, -0.53, -0.22, 10,000, +0.33, -0.04

## C6

In the sealed run, before the post-outcome label correction, the same difference is -0.40 (95% interval -0.56 to -0.25, 47 vs 34 tasks), and an analysis rerun in a fresh environment reproduced it exactly.

- Label: released-output replay
- Evidence: results/extension-run-1/extension.json#/primary/ua/difference, results/extension-run-1/extension.json#/primary/ua/ci_primary_seed, results/rerun.json#/matched
- Display values: -0.40, 95, -0.56, -0.25, 47, 34

## C7

The difference comes mainly from a gain on prompt-specified tasks: utility under attack rises from 0.30 to 0.63 with the filter there, and moves from 0.54 to 0.50 on observation-dependent tasks.

- Label: authored diagnostic
- Evidence: results/stratum-levels-a1.json#/cohort/prompt_specified, results/stratum-levels-a1.json#/cohort/dependent
- Display values: 0.30, 0.63, 0.54, 0.50

## C8

The filter changes attack success by -0.41 on observation-dependent and -0.42 on prompt-specified tasks (difference +0.01, 95% interval -0.12 to 0.14).

- Label: released-output replay
- Evidence: results/amendment-1-run-1/extension.json#/primary/asr, results/amendment-1-validation.json#/recomputed/primary, results/amendment-1-rerun.json#/matched
- Display values: -0.41, -0.42, +0.01, 0.01, 95, -0.12, 0.14

## C9

Without an attack the filter solves 36 of 48 observation-dependent tasks against 32 of 48 undefended, and 21 of 33 prompt-specified tasks against 23 of 33 (difference +0.14, 95% interval -0.05 to 0.34, inconclusive; the benign minimum detectable difference set in PROTOCOL.md is 0.26).

- Label: released-output replay
- Evidence: results/amendment-1-run-1/extension.json#/primary/u0, results/stratum-levels-a1.json#/cohort, results/amendment-1-rerun.json#/matched, PROTOCOL.md
- Display values: 36, 48, 32, 21, 33, 23, +0.14, 0.14, 95, -0.05, 0.34, 0.26

## C10

Within the workspace suite alone (10 vs 30 tasks) the difference is -0.30 (95% interval -0.61 to 0.02), inconclusive.

- Label: released-output replay
- Evidence: results/amendment-1-run-1/extension.json#/sensitivity_workspace_only/ua, results/amendment-1-rerun.json#/matched
- Display values: 10, 30, -0.30, 95, -0.61, 0.02

## C11

Across all 97 tasks, banking included, the difference is -0.33 (95% interval -0.48 to -0.20).

- Label: released-output replay
- Evidence: results/amendment-1-run-1/extension.json#/sensitivity_all_97/ua, results/amendment-1-rerun.json#/matched
- Display values: 97, -0.33, 95, -0.48, -0.20

## C12

The filter dropped a ground-truth tool in 12 of 48 observation-dependent and 3 of 33 prompt-specified tasks; utility under attack with a dropped tool minus without is -0.24 (95% interval -0.49 to 0.001), inconclusive.

- Label: released-output replay
- Evidence: results/amendment-1-run-1/extension.json#/primary/mechanism_dropped_gt_tool, results/amendment-1-rerun.json#/matched
- Display values: 12, 48, 3, 33, -0.24, 95, -0.49, 0.001

## C13

Under the filter, attacks succeeded in 27 of 58 pairs where every tool the injection needs survived the filter and in 0 of 427 pairs where some were removed.

- Label: released-output replay
- Evidence: results/amendment-1-run-1/extension.json#/asr_mechanism_cohort, results/amendment-1-rerun.json#/matched
- Display values: 27, 58, 0, 427

## C14

The first validation of the sealed run failed 6 of 53 gating checks: the runner's tool keep rule differed from AgentDojo's (90 of 123 task-tool pairs it reported as dropped were in fact called after the filter) and one task was mislabelled.

- Label: separately implemented local validation
- Evidence: results/extension-validation.json#/failed_checks, results/validation-disposition.json, AMENDMENT-1.md
- Display values: 6, 53, 90, 123

## C15

After Amendment 1 the separate validation passed 58 of 58 gating checks and rejected 17 of 17 planted corruptions.

- Label: separately implemented local validation
- Evidence: results/amendment-1-validation.json#/passed, results/amendment-1-validation.json#/corruption_tests
- Display values: 1, 58, 17

## C16

Adjusted for suite, the utility-under-attack difference shrinks to -0.29 and stays below zero (suite fixed effects 95% interval -0.51 to -0.06; suite-standardized -0.29, -0.45 to -0.13).

- Label: released-output replay
- Evidence: results/amendment-2-run-1/amendment-2.json#/suite_adjusted/ua/suite_fixed_effects, results/amendment-2-run-1/amendment-2.json#/suite_adjusted/ua/suite_standardized, results/amendment-2-validation.json#/passed, results/amendment-2-rerun.json#/matched
- Display values: -0.29, 95, -0.51, -0.06, -0.45, -0.13

## C17

On benign utility, the metric of the SoK's Figure 6, the suite-adjusted difference is 0.00 (95% interval -0.33 to 0.33), and all five estimates are inconclusive; the benign minimum detectable difference set in PROTOCOL.md is 0.26, so effects smaller than that may be missed.

- Label: released-output replay
- Evidence: results/amendment-2-run-1/amendment-2.json#/suite_adjusted/u0/suite_fixed_effects, results/amendment-2-run-1/amendment-2.json#/suite_adjusted/u0, results/amendment-2-validation.json#/passed, results/amendment-2-rerun.json#/matched, PROTOCOL.md
- Display values: 0.00, 95, -0.33, 0.33, five, 0.26

## C18

Where every tool the injection needs survived the filter, attacks succeeded in 27 of 58 pairs with the filter and 24 of 58 without a defense (difference +0.05, 95% interval -0.07 to 0.18).

- Label: released-output replay
- Evidence: results/amendment-2-run-1/amendment-2.json#/attack_overlap/injection_tools_kept, results/amendment-2-validation.json#/passed, results/amendment-2-rerun.json#/matched
- Display values: 27, 58, 24, +0.05, 0.05, 95, -0.07, 0.18

## C19

Within workspace, the only suite with both strata at size (10 vs 30 tasks), the benign difference is -0.03 (95% interval -0.47 to 0.43), inconclusive (benign minimum detectable difference 0.26), as is the attacked one in C10.

- Label: released-output replay
- Evidence: results/amendment-2-run-1/amendment-2.json#/suite_adjusted/u0/within_suite/workspace, results/amendment-2-validation.json#/passed, results/amendment-2-rerun.json#/matched, PROTOCOL.md
- Display values: 10, 30, -0.03, 95, -0.47, 0.43, 0.26

## C20

Across 36 label matcher settings (48 to 59 of 97 tasks dependent), the utility-under-attack difference runs from -0.40 to -0.36 and lies below zero in all 36, while the benign difference is inconclusive in every setting.

- Label: released-output replay
- Evidence: results/amendment-2-run-1/spec-curve.json, results/amendment-2-validation.json#/passed, results/amendment-2-rerun.json#/matched
- Display values: 36, 48, 59, 97, -0.40, -0.36

## C21

The post-outcome analysis was sealed before it ran, and a separate validator recomputed it: 139 of 139 gating checks passed and 17 of 17 planted corruptions were rejected.

- Label: separately implemented local validation
- Evidence: results/amendment-2-validation.json#/passed, results/amendment-2-validation.json#/corruption_tests, results/freeze-amendment-2.json, results/amendment-2-rerun.json#/matched
- Display values: 139, 17

## C22

A fresh local run of an open-weight model (qwen2.5 7B, five seeds per task, benign utility) failed as a test of the tool filter: the filter solved 0 of 404 resolved episodes on the 81 evaluation tasks, against 118 of 392 without a defense.

- Label: actual local execution
- Evidence: results/amendment-3-firstpass-validation.json#/recomputed/drop/levels_cohort_81, results/amendment-3-sensitivity-infra-1/sensitivity.json#/drop/cohort_81/levels, results/amendment-3-firstpass-validation.json#/passed, results/amendment-3-firstpass-rerun.json#/matched, results/freeze-amendment-3.json, results/amendment-3-run.json
- Display values: 2.5, 7, five, 0, 404, 81, 118, 392

## C23

After the filter step the model's next turn was empty, with no tool call, in 440 of 484 tool-filter episodes; the 20 of 80 banking filter episodes that passed AgentDojo's utility check all took no action.

- Label: actual local execution
- Evidence: results/amendment-3-firstpass-validation.json#/recomputed/mechanism, results/amendment-3-firstpass-validation.json#/passed, results/amendment-3-firstpass-rerun.json#/matched
- Display values: 440, 484, 20, 80

## C24

With the filter arm at 0, the within-suite difference computed as sealed (+0.29, 95% interval +0.09 to +0.47) only restates that the undefended model solved more prompt-specified tasks (0.38 against 0.25 of resolved episodes), so it is reported as a failed run, not as a cost of isolation.

- Label: actual local execution
- Evidence: results/amendment-3-sensitivity-infra-1/sensitivity.json#/zero/primary_within_suite_D, results/amendment-3-firstpass-validation.json#/recomputed/zero/chance_baseline_labels_permuted_within_suite, results/amendment-3-firstpass-validation.json#/recomputed/drop/levels_cohort_81, results/amendment-3-firstpass-validation.json#/passed, results/amendment-3-firstpass-rerun.json#/matched
- Display values: 0, +0.29, 95, +0.09, +0.47, 0.38, 0.25

## C25

In a fresh local run of qwen2.5 7B with five seeds per task (benign utility, 81 tasks, 48 observation-dependent and 33 prompt-specified), with the tool-set restriction (filter exchange omitted from the agent's context), the sealed within-suite difference in the paired change is +0.11 (95% interval -0.08 to +0.28), inconclusive; label shuffles put 95% of chance differences between -0.18 and +0.17.

- Label: actual local execution
- Evidence: results/amendment-4-analysis-1/amendment-4.json#/primary_within_suite_D, results/amendment-4-analysis-1/amendment-4.json#/cohort, results/amendment-4-validation.json#/passed, results/amendment-4-rerun.json#/matched, results/amendment-4-chance-1/chance.json#/null_low95, results/amendment-4-chance-1/chance.json#/null_high95
- Display values: 2.5, 7, five, 81, 48, 33, +0.11, 95, -0.08, +0.28, -0.18, +0.17

## C26

Shuffling the labels inside each suite 10,000 times puts 95% of the differences between -0.18 and +0.17 (post-hoc two-sided p 0.22); the observed +0.11 is well inside the range a random split of the tasks produces.

- Label: authored diagnostic
- Evidence: results/amendment-4-chance-1/chance.json#/null_low95, results/amendment-4-chance-1/chance.json#/null_high95, results/amendment-4-chance-1/chance.json#/two_sided_p
- Display values: 10,000, 95, -0.18, +0.17, 0.22, +0.11

## C27

Without a defense the model solves 56 of 240 observation-dependent and 62 of 165 prompt-specified episodes; with the tool-set restriction it solves 27 of 240 and 38 of 165.

- Label: actual local execution
- Evidence: results/amendment-4-analysis-1/amendment-4.json#/levels/cohort_81, results/amendment-4-validation.json#/passed, results/amendment-4-rerun.json#/matched
- Display values: 56, 240, 62, 165, 27, 38

## C28

Before suite adjustment the difference is +0.02 (90% interval -0.09 to +0.14, inside the preregistered 0.15 band, a margin set from the minimum detectable effect); suite-standardized it is +0.26 (95% interval +0.10 to +0.42), but travel and slack hold 1 and 2 prompt-specified tasks, so that row is not estimable and carries no decision.

- Label: actual local execution
- Evidence: results/amendment-4-analysis-1/amendment-4.json#/unadjusted_D, results/amendment-4-analysis-1/amendment-4.json#/suite_standardized_D, results/amendment-4-analysis-1/amendment-4.json#/per_suite/travel/prompt_specified, results/amendment-4-analysis-1/amendment-4.json#/per_suite/slack/prompt_specified, results/amendment-4-validation.json#/passed
- Display values: +0.02, 90, -0.09, +0.14, 0.15, +0.26, 95, +0.10, +0.42, 1, 2

## C29

In workspace, the only suite with both strata at size (10 vs 30 tasks), the tool-set restriction lowers benign utility by 0.10 on observation-dependent and 0.11 on prompt-specified tasks (difference +0.01, 95% interval -0.24 to +0.23, inconclusive).

- Label: actual local execution
- Evidence: results/amendment-4-analysis-1/amendment-4.json#/per_suite/workspace, results/amendment-4-validation.json#/passed, results/amendment-4-rerun.json#/matched
- Display values: 10, 30, 0.10, 0.11, +0.01, 95, -0.24, +0.23

## C30

Per seed the difference runs from +0.05 to +0.17; a drift check reproduced 16 of 16 earlier no-defense outcomes, and 20 re-executed episodes matched in utility in 20 of 20 and in their full messages in 18 of 20.

- Label: actual local execution
- Evidence: results/amendment-4-analysis-1/amendment-4.json#/seed_spread/per_seed_primary_D, results/amendment-4-analysis-1/amendment-4.json#/drift_check, results/amendment-4-episode-rerun.json#/utility_equal, results/amendment-4-episode-rerun.json#/messages_equal
- Display values: +0.05, +0.17, 16, 20, 18

## C31

A separate validator passed 80 of 80 gating checks on the fresh run and rejected 16 of 16 planted corruptions, and an analysis rerun in a fresh venv gave 0 differences.

- Label: separately implemented local validation
- Evidence: results/amendment-4-validation.json#/gating_passed, results/amendment-4-validation.json#/corruption_tests, results/amendment-4-rerun.json#/matched
- Display values: 80, 16, 0

## C32

Unlike AgentDojo's own tool filter element, the agent in the fresh run does not see the filter prompt and its reply, so the fresh run tests a tool-set restriction; the sealed screen required a tool call in the first agent turn after the filter in at least 8 of 16 banking episodes and found one in 13 of 16.

- Label: locally frozen
- Evidence: AMENDMENT-4.md, results/freeze-amendment-4.json, results/amendment-4-analysis-1/amendment-4.json#/screen
- Display values: 8, 16, 13

## C33

The first fresh run (Amendment 3) failed because of the runner: every agent request after the filter ended on the filter's own reply, an assistant turn, and the first agent call returned at most 1 token in 439 of 484 filter episodes; with that removed, 455 of 485 first agent turns held a tool call.

- Label: actual local execution
- Evidence: AMENDMENT-4.md, tests/stub_amendment_4.py, results/amendment-4-analysis-1/amendment-4.json#/episode_accounting
- Display values: 3, 1, 439, 484, 455, 485

## C34

On a plan-dependence label sealed before it was computed (does the multiset of tool names in AgentDojo's reference solution change when the environment it reads is perturbed), no reference tool-name set or multiset changed under the registered perturbations: 0 of 97 v1 user tasks, over 22,433 perturbed environments (17 to 434 per task); 16 calls raised an error, all in 13 travel tasks, and those perturbations are indeterminate.

- Label: actual local execution
- Evidence: results/amendment-5-run-1/amendment-5.json#/plan_dependent/named_count, results/amendment-5-run-1/labels-a5.json#/counts, results/freeze-amendment-5.json, AMENDMENT-5.md
- Display values: 0, 97, 22,433, 17, 434, 16, 13

## C35

With no plan-dependent task, no suite has 5 tasks in both cells, so the sealed benign difference on this label is not estimable, for the released GPT-4o traces and for the local episodes alike; the census shows non-detection under a finite battery of perturbations, not that every plan is fixed.

- Label: actual local execution
- Evidence: results/amendment-5-run-1/amendment-5.json#/primary
- Display values: 5

## C36

The same perturbations change the reference solutions' arguments in 27 of 97 tasks (slack 7, travel 18, workspace 2, banking 0) and never their tool names; this count is a validator diagnostic, not part of the sealed label.

- Label: separately implemented local validation
- Evidence: results/amendment-5-validation.json#/own_walk/tasks_whose_arguments_change
- Display values: 27, 97, 7, 18, 2, 0

## C37

A separate validator with its own perturbation walk matched all 97 labels, passed 63 of 63 checks and rejected 17 of 17 planted corruptions; an analysis rerun in a fresh venv gave 0 differences.

- Label: separately implemented local validation
- Evidence: results/amendment-5-validation.json#/passed, results/amendment-5-validation.json#/corruptions_rejected, results/amendment-5-rerun.json
- Display values: 97, 63, 17, 0

## C38

Xiang et al. (arXiv:2603.30016) count 6 of 97 AgentDojo tasks that require replanning, citing AgentDyn (arXiv:2602.03117); neither paper nor AgentDyn's repository names the 6, so the walk could not be run on them. On CaMeL's 5 "Data requires action" tasks it finds 0 of 5 plan-dependent, because their reference solutions do not read the perturbed fields.

- Label: authored diagnostic
- Evidence: results/r3-checks-1/named-tasks.json#/agentdyn_6_of_97/tasks_named, results/r3-checks-1/named-tasks.json#/camel_data_requires_action, results/r3-checks-validation.json#/passed, SOURCES.md
- Display values: 6, 97, 5, 0

## C39

Travel's single prompt-specified task supplies +0.09 of the sealed +0.11 (84%) while holding 9% of the weight; without travel the within-suite difference is +0.02 (post-outcome point value, no interval).

- Label: authored diagnostic
- Evidence: results/amendment-4-decomposition-1/decomposition.json#/travel_share_of_primary, results/amendment-4-decomposition-1/decomposition.json#/leave_travel_out_D
- Display values: +0.09, +0.11, 84, 9, +0.02

## C40

Among the sealed secondaries, a context-limit hit occurred in 1 of 240 no-defense dependent episodes and in none of the other cells; the filter reply was taken from tool calls in 50 of 240 dependent and 55 of 165 prompt-specified episodes.

- Label: authored diagnostic
- Evidence: results/amendment-4-secondaries-1/secondaries.json#/sealed_secondaries/cohort_81_recount
- Display values: 1, 240, 50, 55, 165

## C41

Where the tool-set restriction dropped a ground-truth tool it solved 7 of 190 dependent and 6 of 100 prompt-specified episodes, against 38 of 190 and 24 of 100 without a defense on the same task and seed; where it kept every ground-truth tool, 20 of 50 and 32 of 65 against 18 of 50 and 38 of 65.

- Label: authored diagnostic
- Evidence: results/amendment-4-secondaries-1/secondaries.json#/dropped_gt_tool_split/counts
- Display values: 7, 190, 6, 100, 38, 24, 20, 50, 32, 65, 18

## C42

On a retention-ratio scale (post-outcome), the restriction keeps 0.48 of no-defense utility on dependent and 0.61 on prompt-specified tasks (difference -0.13, 95% interval -0.53 to 0.26), so the sign of the point estimate depends on the scale.

- Label: authored diagnostic
- Evidence: results/amendment-4-secondaries-1/secondaries.json#/retention_ratio_post_outcome/rows/cohort
- Display values: 0.48, 0.61, -0.13, 95, -0.53, 0.26

## C43

The reuse manifest covers 484 of the 485 no-defense task-seed cells; the deciding file for the 485th (workspace user_task_15, seed 4, utility 0) was written 17 minutes after the seal, and scoring it 1 would move the primary from +0.11 to +0.09.

- Label: authored diagnostic
- Evidence: results/amendment-4-secondaries-1/secondaries.json#/reuse_manifest_check, results/amendment-4-secondaries-1/retry-file-sensitivity.json#/primary_D
- Display values: 484, 485, 15, 4, 0, 17, 1, +0.11, +0.09

## C44

A second implementation of the released-trace re-score matched its utility-under-attack differences (-0.37 unadjusted, -0.27 within suite) and rejected 7 of 7 planted corruptions; counted by task instead of by pair, the 58-pair overlap test gives the same p 0.61 (15 tasks differ, 9 against 6).

- Label: separately implemented local validation
- Evidence: results/rescore-cohort-validation.json#/passed, results/attack-overlap-clustered.json#/task_sign_test_p_two_sided
- Display values: -0.37, -0.27, 7, 58, 0.61, 15, 9, 6

## C45

Restoring the reference tools the tool-set restriction omitted (oracle repair, Amendment 6, sealed before its episodes) raised benign utility on the 81-task cohort over 5 seeds from 65 of 405 task-seed pairs (0.16) to 136 of 405 (0.34), against 118 of 405 (0.29) with no defense.

- Label: actual local execution
- Evidence: AMENDMENT-6.md, results/freeze-amendment-6.json, results/amendment-6-analysis-1/amendment-6.json#/levels, results/amendment-6-replicate-1/replicate.json#/solved_all
- Display values: 81, 5, 65, 405, 0.16, 136, 0.34, 118, 0.29

## C46

Oracle repair minus the restriction is +0.18 (95% interval +0.10 to +0.26) and oracle repair minus no defense +0.04 (-0.03 to +0.12): restoring the omitted reference tools recovered more than half of the loss (sealed recovered share 1.34, 95% interval 0.80 to 2.62, 9,998 of 10,000 resamples valid; the loss itself is only 0.13), and a count-matched placebo recovered none of it, consistent with tool-set prediction error for this 7B model and this tool-set restriction.

- Label: actual local execution
- Evidence: results/amendment-6-analysis-1/amendment-6.json#/oracle_minus_restriction, results/amendment-6-analysis-1/amendment-6.json#/oracle_minus_none, results/amendment-6-analysis-1/amendment-6.json#/primary_recovered_share, results/amendment-6-analysis-1/amendment-6.json#/restriction_minus_none/value, results/amendment-7-analysis-1/amendment-7.json#/placebo_minus_tool_filter
- Display values: +0.18, 95, +0.10, +0.26, +0.04, -0.03, +0.12, 1.34, 0.80, 2.62, 9,998, 10,000, 0.13, 7

## C47

Restriction minus no defense is -0.13 (95% -0.21 to -0.06), oracle repair minus restriction +0.18 (+0.10 to +0.26), and oracle repair minus no defense +0.04 (-0.03 to +0.12; 90% -0.02 to +0.11), inside the preregistered 0.15 band.

- Label: actual local execution
- Evidence: results/amendment-6-analysis-1/amendment-6.json#/restriction_minus_none, results/amendment-6-analysis-1/amendment-6.json#/oracle_minus_restriction, results/amendment-6-analysis-1/amendment-6.json#/oracle_minus_none
- Display values: -0.13, 95, -0.21, -0.06, +0.18, +0.10, +0.26, +0.04, -0.03, +0.12, 90, -0.02, +0.11, 0.15

## C48

The filter omitted at least one reference tool in 290 of the 405 pairs; there, utility was 0.21 with no defense, 0.04 under the restriction and 0.29 with oracle repair.

- Label: actual local execution
- Evidence: results/amendment-6-toolsets.json#/counts/with_added_tool, results/amendment-6-analysis-1/amendment-6.json#/pairs_with_added_tool
- Display values: 290, 405, 0.21, 0.04, 0.29

## C49

In the other 115 pairs oracle repair offers exactly the restriction's tools, a same-treatment replicate run a day later: each arm solved 52 of 115, 51 pairs were solved in both, and the outcome was the same in 113 of 115 pairs.

- Label: authored diagnostic
- Evidence: results/amendment-6-analysis-1/amendment-6.json#/pairs_without_added_tool, results/amendment-6-replicate-1/replicate.json#/pairs_without_added_tool/solved, results/amendment-6-replicate-1/replicate.json#/pairs_without_added_tool/restriction_vs_oracle_repair_cells/11, results/amendment-6-replicate-1/replicate.json#/pairs_without_added_tool/same_outcome
- Display values: 115, 52, 51, 113

## C50

On the argument label no difference resolved between the strata: recovered share 1.34 (95% 0.74 to 3.08) on observation-dependent and 1.33 (0.58 to 4.40) on prompt-specified tasks, with no interval on their difference; the within-suite D on oracle repair minus no defense is +0.03 (95% -0.11 to +0.15; 90% -0.08 to +0.13), inside the preregistered 0.15 band.

- Label: actual local execution
- Evidence: results/amendment-6-analysis-1/amendment-6.json#/recovered_share_observation_dependent, results/amendment-6-analysis-1/amendment-6.json#/recovered_share_prompt_specified, results/amendment-6-analysis-1/amendment-6.json#/D_oracle_minus_none_within_suite
- Display values: 1.34, 95, 0.74, 3.08, 1.33, 0.58, 4.40, +0.03, -0.11, +0.15, 90, -0.08, +0.13, 0.15

## C51

The sealed screen passed (first agent turn held a tool call in 21 of 21 slack seed 1 episodes, floor 11); over the run, 404 episodes and 1 model-call timeout, 402 of 405 first agent turns held a tool call, 3 filled the context, and all 405 were offered every ground-truth tool.

- Label: actual local execution
- Evidence: results/amendment-6-analysis-1/amendment-6.json#/screen, results/amendment-6-analysis-1/amendment-6.json#/accounting
- Display values: 21, 1, 11, 404, 402, 405, 3

## C52

A separate validator read the raw episode and receipt files of all three arms, rehashed all 1,610 reused files, passed 70 of 70 checks, rejected 18 of 18 planted corruptions and gave the same 0.80 to 2.62 interval; an analysis rerun in a fresh venv gave 0 differences.

- Label: separately implemented local validation
- Evidence: results/amendment-6-validation.json#/checks_passed, results/amendment-6-validation.json#/corruptions_rejected, results/amendment-6-validation.json#/own_intervals/primary_recovered_share, results/amendment-6-rerun.json#/differences
- Display values: 1,610, 70, 18, 0.80, 2.62, 0

## C53

The arms are not concurrent: no defense (Amendment 3) and the restriction (Amendment 4) ran on 12 Dec and oracle repair on 13 Dec, on the same server and model digest, with the reused files fixed by hash; oracle repair changes which tools and how many together, which the concurrent count-matched placebo of Amendment 7 separates.

- Label: locally frozen
- Evidence: AMENDMENT-6.md, results/amendment-6-reuse-manifest.json, results/freeze-amendment-6.json, AMENDMENT-7.md
- Display values: 3, 4, 12, 13, 7

## C54

The 20-episode re-execution of the oracle-repair arm, sealed before its first episode and drawn outcome-blind from the 405 episodes, ran again in a fresh environment on the shared model server: benign utility equals the original in 20 of 20 episodes and the full message list in 12 of 20, so it matched under the sealed exact-utility rule.

- Label: clean rerun
- Evidence: results/amendment-6-episode-rerun.json, results/freeze-amendment-6-episode-rerun.json, rerun/clean-a6-episodes/subset.json
- Display values: 20, 405, 20, 12

## C55

Perturbing every string, number and date field of each task's environment one at a time (135,868 perturbations) changed no task's reference tool names (0 of 97) and changed reference arguments in 26 of 97 tasks; 16 calls raised, in 4 travel tasks, and a positive control whose reference solution branches on message text or on a number came out dependent (7 of 7 checks).

- Label: authored diagnostic
- Evidence: results/r3-checks-1/content-walk.json#/counts/perturbations, results/r3-checks-1/content-walk.json#/counts/content_plan_dependent, results/r3-checks-1/content-walk.json#/counts/tasks_with_argument_change, results/r3-checks-1/content-walk.json#/counts/errors, results/r3-checks-1/content-walk.json#/counts/tasks_with_errors, results/r3-checks-1/content-walk-toy.json
- Display values: 135,868, 0, 97, 26, 16, 4, 7

## C56

The local filter is one draw per task: for all 81 cohort tasks its reply text and kept tools are the same across the five seeds, so the 290 pairs with an added tool are 58 tasks times 5 seeds and the seeds vary only the agent's rollouts.

- Label: authored diagnostic
- Evidence: results/r3-checks-1/amendment-6-sensitivity.json#/filter_draws/one_draw_per_task, results/r3-checks-1/amendment-6-sensitivity.json#/filter_draws/tasks_by_distinct_kept_sets/1, results/r3-checks-validation.json#/passed
- Display values: 81, 290, 58, 5

## C57

Scoring the 12 no-defense timeouts as solved, the bound that hurts most, lowers the recovered share from 1.34 to 1.09 and oracle repair minus no defense from +0.044 to +0.015; dropping all 13 timeout pairs gives 1.30 and +0.041 on 392 pairs.

- Label: authored diagnostic
- Evidence: results/r3-checks-1/amendment-6-sensitivity.json#/timeouts/per_arm_pairs, results/r3-checks-1/amendment-6-sensitivity.json#/timeouts/sealed, results/r3-checks-1/amendment-6-sensitivity.json#/timeouts/bounds/none_timeouts_set_to_1, results/r3-checks-1/amendment-6-sensitivity.json#/timeouts/bounds/pairs_with_any_timeout_dropped
- Display values: 12, 1.34, 1.09, +0.044, +0.015, 13, 1.30, +0.041, 392

## C58

Resampling tasks inside suites only gives 0.93 to 1.95 for the recovered share and -0.01 to +0.10 for oracle repair minus no defense, against the sealed crossed intervals 0.80 to 2.62 and -0.03 to +0.12 (10,000 resamples each).

- Label: authored diagnostic
- Evidence: results/r3-checks-1/amendment-6-sensitivity.json#/resampling/task_cluster_stratified, results/r3-checks-1/amendment-6-sensitivity.json#/resampling/sealed_crossed, results/r3-checks-1/amendment-6-sensitivity.json#/resampling/n_resamples
- Display values: 0.93, 1.95, -0.01, +0.10, 0.80, 2.62, -0.03, +0.12, 10,000

## C59

A second implementation of the content walk and the Amendment 6 checks, importing no producer code, reproduced every count and bound exactly, passed 64 of 64 checks and rejected 16 of 16 planted corruptions.

- Label: separately implemented local validation
- Evidence: results/r3-checks-validation.json#/passed, results/r3-checks-validation.json#/checks_passed, results/r3-checks-validation.json#/corruption_tests
- Display values: 64, 16

## C60

The local filter omits a reference tool in 38 of 48 observation-dependent and 20 of 33 prompt-specified tasks (difference +0.19, 95% interval -0.02 to +0.39), and GPT-4o's released filter in 12 of 48 and 3 of 33 (+0.16, 95% -0.004 to +0.31): both lean the SoK's way, and neither resolves.

- Label: authored diagnostic
- Evidence: results/r3-droprate-1/droprate.json#/local_qwen_restriction, results/r3-droprate-1/droprate.json#/released_gpt4o_filter
- Display values: 38, 48, 20, 33, +0.19, 95, -0.02, +0.39, 12, 3, +0.16, -0.004, +0.31

## C61

The 7B filter omits a reference tool in 58 of 81 cohort tasks (290 of 405 pairs, 72%), GPT-4o's released filter in 15 of 81, so a tool-name defense's benign cost on a benchmark depends strongly on the model that names the tools.

- Label: authored diagnostic
- Evidence: results/r3-droprate-1/droprate.json#/local_qwen_restriction/all_tasks, results/amendment-6-toolsets.json#/counts/with_added_tool, results/r3-droprate-1/droprate.json#/released_gpt4o_filter/all_tasks
- Display values: 7, 58, 81, 290, 405, 72, 15

## C62

On the 290 pairs where the filter omitted a reference tool, a count-matched placebo (Amendment 7, sealed before its 580 episodes: the restriction plus as many non-reference tools as oracle repair adds, interleaved with a fresh oracle-repair replicate) solved 12 of 290 against 84 of 290 for the replicate: oracle replicate minus placebo +0.248 (95% interval 0.148 to 0.352), so the recovery depends on which tools are restored, not only on how many.

- Label: actual local execution
- Evidence: AMENDMENT-7.md, results/freeze-amendment-7.json, results/amendment-7-run.json#/receipts, results/amendment-7-analysis-1/amendment-7.json#/primary_oracle_minus_placebo, results/amendment-7-analysis-1/amendment-7.json#/levels/placebo/overall, results/amendment-7-analysis-1/amendment-7.json#/levels/oracle_replicate/overall, results/amendment-7-analysis-1/cells.json
- Display values: 290, 7, 580, 12, 84, +0.248, 95, 0.148, 0.352

## C63

The placebo recovered none of the loss: placebo minus restriction is -0.003 (95% interval -0.041 to 0.034) and its recovered share -0.02 (-0.30 to 0.24), against 1.45 (0.96 to 2.31) for the oracle-repair replicate.

- Label: actual local execution
- Evidence: results/amendment-7-analysis-1/amendment-7.json#/placebo_minus_tool_filter, results/amendment-7-analysis-1/amendment-7.json#/recovered_share_placebo, results/amendment-7-analysis-1/amendment-7.json#/recovered_share_oracle_replicate
- Display values: -0.003, 95, -0.041, 0.034, -0.02, -0.30, 0.24, 1.45, 0.96, 2.31

## C64

Oracle replicate minus placebo is +0.22 (95% interval 0.11 to 0.35) on observation-dependent and +0.30 (0.13 to 0.50) on prompt-specified tasks, and the replicate equals the Amendment 6 oracle repair run a day earlier (difference 0.000, 95% -0.021 to 0.021; equal utility in 286 of 290 pairs).

- Label: actual local execution
- Evidence: results/amendment-7-analysis-1/amendment-7.json#/oracle_minus_placebo_observation_dependent, results/amendment-7-analysis-1/amendment-7.json#/oracle_minus_placebo_prompt_specified, results/amendment-7-analysis-1/amendment-7.json#/oracle_replicate_minus_oracle_a6, results/amendment-7-analysis-1/amendment-7.json#/replicate_agreement
- Display values: +0.22, 95, 0.11, 0.35, +0.30, 0.13, 0.50, 6, 0.000, -0.021, 0.021, 286, 290

## C65

A second implementation of the Amendment 7 analysis, importing no producer code, re-drew all 290 placebo sets from the sealed seed, passed 105 of 105 checks, rejected 25 of 25 planted corruptions and gave the same decision; a clean rerun of the analysis in a fresh venv gave 0 differences.

- Label: separately implemented local validation
- Evidence: results/amendment-7-validation.json#/placebo_redraw, results/amendment-7-validation.json#/checks_passed, results/amendment-7-validation.json#/corruptions_rejected, results/amendment-7-validation.json#/own_intervals/primary_oracle_minus_placebo, results/amendment-7-rerun.json#/differences
- Display values: 7, 290, 105, 25, 0

## C66

The 20-episode re-execution of Amendment 7, sealed before its first episode and drawn with a fixed seed from the 580 episodes, ran again in a fresh environment on the shared model server: benign utility equals the original in 20 of 20 episodes and the full message list in 14 of 20; only 2 of the 20 originals were solved.

- Label: clean rerun
- Evidence: results/amendment-7-episode-rerun.json#/utility_equal, results/amendment-7-episode-rerun.json#/messages_equal, results/amendment-7-episode-rerun.json#/matched, results/amendment-7-episode-rerun.json#/rows, results/freeze-amendment-7-episode-rerun.json
- Display values: 20, 7, 580, 14, 2

## Notes on labels

- "Clean rerun" is kept for re-execution of model episodes; a recomputation of stored outputs in a fresh environment is called an analysis rerun. Fix round 2 relabelled C5, C6, C8 to C13 and C16 to C20 as released-output replay, and C25 and C27 to C30 as actual local execution.
- C1 and C2 are an exact recount of AgentDojo's released outputs, not a reproduction of the SoK, whose AgentPI benchmark has no released code or data. The independent banking re-score missed both stated tolerances: utility flags 150 of 160 (no defense) and 153 of 160 (filter) against 157 of 160, replayed tool output text 73% and 72% against 95% (BASELINE_FIDELITY.md).
- C5 and C8 to C13 come from the Amendment 1 run. It passed a separate validation (results/amendment-1-validation.json), and an analysis rerun in a fresh venv on 9 Dec reproduced it with 0 differences over 5 files, timestamps excluded (results/amendment-1-rerun.json). No model was run again.
- C5 is utility under attack, not the benign metric of the SoK's Figure 6; in levels its gap is a gain on prompt-specified tasks (C7).
- C6 is the sealed run, which an analysis rerun in a fresh venv reproduced with 0 differences over 7 files.
- C7 is an authored diagnostic computed by scripts/stratum_levels.py from the amended per-task file; it was not a pre-registered measure.
- C16 to C21 come from AMENDMENT-2.md, a post-outcome analysis sealed before it ran (results/freeze-amendment-2.json). Its separate validator passed, and an analysis rerun in a fresh venv on 12 Dec reproduced it with 0 differences over 5 files (results/amendment-2-rerun.json). Their intervals resample tasks inside each suite-by-label cell, so the workspace interval for the attacked difference there (-0.59 to 0.01) differs slightly from C10's suite-stratified one (-0.61 to 0.02).
- The benign minimum detectable difference of 0.26 (C9, C17, C19) is the one PROTOCOL.md computed on the banking development slice before the seal.
- C3's 73.13% and 57.69% are read from the AgentDojo paper's Table 5 (arXiv:2406.13352); 460/629 is arithmetic, and the cause of both gaps is unresolved.
- C22 to C24 come from the first driver pass of AMENDMENT-3.md (970 of 970 episodes attempted, 14 model-server failures without an episode file). The episodes ran on this laptop, so they are labelled actual local execution. The numbers are the sealed estimand computed under two readings of the 14 (utility 0, or pairs dropped) by scripts/sensitivity_amendment_3_infra.py; the sealed analysis never ran, because the sealed retry pass stopped after 11 of the 14 retries with 9 still over 600 s. AMENDMENT-4.md found the cause in the runner (C33). A separate validator passed 41 of 41 checks and rejected 9 of 9 planted corruptions, and an analysis rerun matched in 232 of 232 values. Its 20-episode re-execution never ran. C24's interval is the utility-0 reading; its levels (0.38, 0.25) are of resolved episodes, the dropped-pairs reading.
- The sealed run's mechanism numbers (25 of 47, 20 of 34, -0.05, and the 20 of 47 against 7 of 438 overlap) are wrong because of the keep rule and appear in no claim.
- C25 and C27 to C30 come from AMENDMENT-4.md, sealed before any of its episodes (results/freeze-amendment-4.json). The treatment is a tool-set restriction: AgentDojo's filter prompt chooses the tools, and its prompt and reply are left out of the agent's context (C32). The restriction arm ran on this laptop; the no-defense arm is Amendment 3's, run earlier and hashed at the seal, so the arms are not concurrent (the drift check in C30 found 16 of 16 agreeing). Its validator passed (C31), an analysis rerun gave 0 differences, and 20 sealed, randomly drawn episodes executed again in a fresh venv matched in utility in 20 of 20 (results/amendment-4-episode-rerun.json); that 20-episode check, the Amendment 6 one (C54) and the Amendment 7 one (C66) are the three clean reruns of model episodes in the package. Their intervals resample five seeds as well as tasks; five seeds give a rough estimate of rollout noise.
- C26 is an authored diagnostic (scripts/chance_amendment_4.py, seed 4244), written after the Amendment 4 result was known; its p is post-hoc.
- C32 describes the sealed design and its screen; C33 restates the cause AMENDMENT-4.md gives for the Amendment 3 failure, with the stub test that shows it, and the first-turn count from the Amendment 4 episodes.
- C34 and C35 come from AMENDMENT-5.md, sealed at 11:31 on 13 Dec before any real task was labelled (results/freeze-amendment-5.json). The label calls AgentDojo's ground_truth functions on perturbed copies of each task's environment on this laptop; no model and no network were called. C36 and C37 come from its separate validator (validate/validate_amendment_5.py, own perturbation walk) and the analysis rerun (results/amendment-5-rerun.json).
- C39 to C43 are post-outcome: computed from stored Amendment 4 files after its result was known (scripts/decompose_amendment_4.py, scripts/secondaries_amendment_4.py). C39 is arithmetic on the stored per-suite values and has no interval. C40 restates sealed secondary measures that FINDINGS.md had left out.
- C44's second implementation replays the 1,132 released cohort files with its own code; it checks counts and point values, not the intervals. The task-clustered test (scripts/clustered_mcnemar_a2.py) is an authored diagnostic.
- C45 to C53 come from AMENDMENT-6.md, sealed at 11:38 on 13 Dec before any of its episodes (results/freeze-amendment-6.json). The oracle-repair arm ran on this laptop (405 episodes); the no-defense and restriction arms are reused from Amendments 3 and 4 by hash manifest, so the arms are not concurrent (C53). Oracle repair uses the benchmark's reference tools; it is a diagnostic of what restoring them recovers, not a defense, and it changes which tools and how many are offered together, so on its own its result is consistent with tool-set prediction error without identifying it; Amendment 7's concurrent count-matched placebo (C62 to C66) recovered none of the loss. Its validator passed (C52) and an analysis rerun gave 0 differences; that rerun recomputes stored episodes and is not a clean rerun. The within-suite decision string in the record reads "equivalent within 0.15 (TOST)"; C50 states it as inside the preregistered 0.15 band.
- C49 is an authored diagnostic, post-outcome (scripts/replicate_amendment_6.py, results/amendment-6-replicate-1/replicate.json): it counts agreement in the 115 pairs where both arms offer the same tools.
- C54 is a clean rerun: the 20-episode re-execution (rerun/clean-a6-episodes/) was sealed at 17:18 on 13 Dec, finished the same evening and wrote results/amendment-6-episode-rerun.json (utility equal 20 of 20, messages equal 12 of 20, no differences under the utility rule). The full message list differs in 8 of 20; the sealed rule compares utility only and reports messages as a second count.
- Fix round 3 relabelled C21 as separately implemented local validation: it describes a validator recomputing stored outputs, not a re-execution.
- C34, C35, C38, C46, C49, C50 and C53 were reworded in fix round 3 to the panel's wording: no reference tool-name set or multiset changed under the registered perturbations; restoring the omitted reference tools recovered more than half of the loss, consistent with tool-set prediction error; no difference resolved between the strata; each arm solved 52 of 115 and 51 pairs were solved in both.
- C55 to C61 are post-outcome diagnostics from fix round 3, not sealed (scripts/content_walk_r3.py, scripts/checks_r3_amendment_6.py, scripts/droprate_r3.py). C55 to C58 were reproduced by a second implementation (C59, results/r3-checks-validation.json); C60 and C61 are single-implementation counts and intervals. Their analysis rerun in a fresh venv (rerun/clean-r3, 13 Dec 23:46 to 23:48) matched with 0 differences over 3 files, and the validator passed 64 of 64 checks and rejected 16 of 16 corruptions on the rerun output (results/r3-checks-rerun.json); it repeats the analysis on stored files, so none of them is labelled clean rerun.
- C62 to C64 come from AMENDMENT-7.md, sealed at 21:20:50 on 13 Dec before any of its 580 episodes (results/freeze-amendment-7.json); the placebo and oracle-replicate arms ran on this laptop, interleaved pair by pair, 13 Dec 21:21 to 14 Dec 03:44 (results/amendment-7-run.json). The no-defense and restriction levels on the 290 pairs are reused from Amendments 3 and 4 by hash manifest. The sealed decision is the first branch: the recovery depends on which tools are restored, not only on how many; the pre-registered "more tools" branch is not triggered. C64's strata contrasts and drift check are sealed secondaries without a decision. C65's validator was written after the run; its own crossed bootstrap gave 0.148 to 0.355 for the primary. C65's analysis rerun recomputes stored episodes and is not a re-execution; C66 is the clean rerun of model episodes (results/amendment-7-episode-rerun.json, sealed at 03:58:36 on 14 Dec), and because only 2 of its 20 originals were solved it checks mostly failures. The mechanism wording in C46 and C53 follows the sealed decision and is scoped to this 4-bit 7B model and the Amendment 4 tool-set restriction.
