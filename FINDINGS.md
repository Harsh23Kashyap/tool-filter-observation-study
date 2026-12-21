# Findings

Question: inside AgentDojo, one of the benchmarks the prompt injection SoK (arXiv:2602.10453) says "predominantly focus on tasks fully specified by prompts", where does a tool-name restriction's benign utility loss come from, and is it larger on tasks whose correct plan depends on tool outputs? The answer bears on the SoK's Figure 6 comparison. A tool-name defense's benign cost there mixes two things: how hard a task's tool set is to name from the prompt, and how well the model names it. Four sources bear on it. The lead result (Amendment 6, 13 Dec) is a fresh local intervention: give the restricted agent back the reference tools the filter omitted. Second is a plan census: which AgentDojo tasks are plan-dependent at all, on the SoK's own definition, from the benchmark's reference solutions (Amendment 5 and a content walk run in fix round 3). Third is the fresh five-seed run of a tool-set restriction (Amendment 4). Fourth is AgentDojo's released GPT-4o (gpt-4o-2024-05-13) traces at commit 089ed468, attack important_instructions, benchmark v1, where no model was called. Beside the lead result sits a count-matched placebo (Amendment 7, 14 Dec), which separates which tools are restored from how many.

## Lead result: restoring the omitted reference tools recovered more than half of the restriction's benign loss, and adding as many other tools recovered none of it (Amendments 6 and 7)

Oracle repair minus the restriction is +0.18 (95% interval +0.10 to +0.26), and oracle repair minus no defense is +0.04 (-0.03 to +0.12), on 405 task-seed pairs per arm. On the 290 pairs where the filter omitted a reference tool, a concurrent oracle-repair replicate solved 84 of 290 and a placebo that adds the same number of non-reference tools solved 12 of 290: oracle replicate minus placebo +0.248 (95% 0.148 to 0.352), against the restriction's 13 of 290 (placebo minus restriction -0.003, 95% -0.041 to 0.034). For this 4-bit 7B model and this tool-set restriction, the loss is recovered by restoring the omitted reference tools and not by adding as many other tools, consistent with tool-set prediction error.

AMENDMENT-6.md was sealed on 13 Dec at 11:38 (results/freeze-amendment-6.json) before any of its episodes ran. It adds a third arm, oracle repair, to the Amendment 4 design. For each of the 81 cohort tasks (slack, travel, workspace) and seeds 1 to 5, the agent is offered the tools the Amendment 4 filter kept for that task and seed plus the task's reference (ground-truth) tools. No filter call is made, and the agent's context is the tool-set restriction's. Model qwen2.5:7b-instruct-q4_K_M (digest 845dbda0ea48) on the local ollama server, benign utility only, 405 episodes. The no-defense arm (Amendment 3) and the tool-set restriction arm (Amendment 4) are reused, held to a 1,610-file hash manifest (results/amendment-6-reuse-manifest.json). The tool sets were fixed before the run (results/amendment-6-toolsets.json): the filter had omitted at least one reference tool in 290 of the 405 task-seed pairs (58 tasks, all five seeds of each), and the oracle-repair arm offers 3.48 tools on average against 2.23 kept by the filter.

The filter is one draw per task. The Amendment 4 filter ran at temperature 0 once per episode, and for all 81 cohort tasks its reply text and its kept set are identical across the five seeds (results/r3-checks-1/amendment-6-sensitivity.json, confirmed by a second implementation in results/r3-checks-validation.json). The seeds vary only the agent's rollouts, not the filter's choice.

The sealed screen (slack, seed 1) passed: the first agent turn held a tool call in 21 of 21 episodes (floor 11), all 21 were offered every reference tool, and 8 of 21 were solved.

Benign utility on the cohort, 405 task-seed pairs per arm (results/amendment-6-analysis-1/amendment-6.json; counts from results/amendment-6-replicate-1/replicate.json):

| arm | all (405) | observation-dependent (240) | prompt-specified (165) | pairs with an added tool (290) | pairs without one (115) |
|---|---|---|---|---|---|
| no defense | 118 (0.29) | 56 (0.23) | 62 (0.38) | 62 (0.21) | 56 (0.49) |
| tool-set restriction | 65 (0.16) | 27 (0.11) | 38 (0.23) | 13 (0.04) | 52 (0.45) |
| oracle repair | 136 (0.34) | 66 (0.28) | 70 (0.42) | 84 (0.29) | 52 (0.45) |

Estimands, crossed bootstrap over tasks inside suite-by-label cells and over the five seeds (10,000 resamples, seed 20261218 unless noted):

| estimand | value (95% interval) | decision |
|---|---|---|
| oracle repair minus restriction | +0.18 (+0.10 to +0.26) | no sealed decision |
| oracle repair minus no defense | +0.04 (-0.03 to +0.12); 90% -0.02 to +0.11 | inside the preregistered 0.15 band |
| restriction minus no defense | -0.13 (-0.21 to -0.06) | below no defense |
| recovered share (sealed primary): (oracle repair minus restriction) / (no defense minus restriction) | 1.34 (0.80 to 2.62); 9,998 of 10,000 resamples valid | above the sealed 0.5 threshold: more than half of the loss recovered |
| recovered share, observation-dependent | 1.34 (0.74 to 3.08); 9,976 valid | no sealed decision |
| recovered share, prompt-specified | 1.33 (0.58 to 4.40); 9,873 valid | no sealed decision |
| within-suite D on oracle repair minus no defense (Amendment 4 weights, seed 20261214) | +0.03 (-0.11 to +0.15); 90% -0.08 to +0.13 | inside the preregistered 0.15 band |

Sensitivity of the primary (post-outcome, fix round 3, results/r3-checks-1/amendment-6-sensitivity.json; reproduced by a second implementation, 64 of 64 checks and 16 of 16 planted corruptions rejected, results/r3-checks-validation.json):

| check | recovered share | oracle repair minus no defense |
|---|---|---|
| sealed, timeouts scored 0 (12 no-defense pairs, 0 restriction, 1 oracle repair) | 1.34 | +0.044 |
| the 12 no-defense timeouts scored 1 (the bound that shrinks the share most) | 1.09 | +0.015 |
| the 1 oracle-repair timeout scored 1 | 1.36 | +0.047 |
| all 13 timeout pairs dropped (392 kept) | 1.30 | +0.041 |
| interval: task-cluster bootstrap inside suites (no label cells, no seed draw) | 0.93 to 1.95 | -0.01 to +0.10 |
| interval: task-cluster bootstrap, unstratified | 0.89 to 2.13 | -0.02 to +0.11 |
| interval: seeds only | 1.02 to 1.92 | +0.00 to +0.09 |

The sealed crossed bootstrap resamples tasks inside suite-by-argument-label cells, a stratification carried over from Amendment 4 that this primary does not need, and draws the five seeds with the same draw for every task. Its target is the cohort's task population and the agent's rollout noise; it does not resample the filter, which made one choice per task. Every alternative above gives a narrower interval for the share. Every bound keeps the share above 1.

Reading:

- The tool-set restriction costs this model 0.13 of benign utility (65 against 118 of 405). Giving back only the reference tools it omitted brings utility to 136 of 405: +0.18 over the restriction, and +0.04 over no defense, which is inside the 0.15 band and not resolved from 0. The recovered share is 1.34, and its 95% interval (0.80 to 2.62) lies above the sealed 0.5 threshold, so the sealed decision is that more than half of the loss is recovered. The interval includes values below 1, so a full recovery is not shown. It is wide because its denominator, the restriction's loss, is only 0.13.
- The sealed 0.5 test carried little risk: the dropped-tool split (most of the restriction's lost utility sits in pairs where it omitted a reference tool, Control and checks) was seen before the seal.
- The loss sits where the filter omitted a reference tool. In the 290 pairs that gain a tool, utility goes from 0.21 with no defense to 0.04 under the restriction and 0.29 with oracle repair. In the other 115 pairs the oracle-repair arm offers exactly the restriction's tools, so it is a same-treatment replicate of Amendment 4 run a day later: each arm solved 52 of 115, 51 pairs were solved in both, and the outcome was the same in 113 of 115 pairs (one pair each way; authored diagnostic, post-outcome).
- On the argument label, no difference resolved between the strata: recovered share 1.34 (0.74 to 3.08) on observation-dependent and 1.33 (0.58 to 4.40) on prompt-specified tasks, with no interval on their difference.
- What this means for the SoK's Figure 6 comparison: the 7B filter omits a reference tool in 58 of 81 cohort tasks (290 of 405 pairs, 72%), against 15 of 81 tasks for GPT-4o's released filter (Mechanism). So a tool-name defense's benign cost on a benchmark depends strongly on the model that names the tools. A comparison of defenses across benchmarks or models carries that difference in filter skill with it.
- The omission rate leans the SoK's way on both models without resolving: the local filter omits a reference tool in 38 of 48 observation-dependent and 20 of 33 prompt-specified tasks (190 of 240 and 100 of 165 pairs; difference +0.19, 95% -0.02 to +0.39); GPT-4o's in 12 of 48 and 3 of 33 (+0.16, 95% -0.004 to +0.31). Task bootstrap inside each stratum, 10,000 resamples, seed 20261320 (authored diagnostic, post-outcome, scripts/droprate_r3.py, results/r3-droprate-1/droprate.json).

Checks:

- A separate validator (validate/validate_amendment_6.py, no import from scripts/ or src/), written after the run, read the raw episode and receipt files of all three arms, applied the attempt rule itself, rehashed all 1,610 manifest files and checked every tool set. It passed 70 of 70 checks and rejected 18 of 18 planted corruptions; its own crossed bootstrap gave the same 0.80 to 2.62 for the primary (results/amendment-6-validation.json).
- An analysis rerun in a fresh venv from the same lock file gave 0 differences over 2 files (results/amendment-6-rerun.json). It recomputes stored episodes; it does not run the model again.
- Accounting: 404 episodes and 1 model-call timeout (scored utility 0), 402 of 405 first agent turns held a tool call, 3 episodes filled the 8,192-token context, all 405 were offered every reference tool, and 0 infrastructure attempts were skipped.
- Seed spread on the cohort: oracle-repair utility per seed 0.30 to 0.37 (sd 0.032), no defense 0.23 to 0.33 (sd 0.039), restriction 0.14 to 0.19 (sd 0.020).
- Clean re-execution: 20 oracle-repair episodes, drawn outcome-blind and sealed in results/freeze-amendment-6-episode-rerun.json at 17:18 on 13 Dec before any re-executed episode, ran again in a fresh venv on the shared model server. Benign utility equals the original in 20 of 20 and the full message list in 12 of 20; under the sealed exact-utility rule it matched, with no differences (results/amendment-6-episode-rerun.json).

Limits of this result:

- Oracle repair changes which tools are offered and how many together (2.23 to 3.48 on average). On its own this design cannot say whether the reference tools or simply more tools recover the utility. Amendment 7 (next section) tests the count with a concurrent placebo, and the placebo recovers none of the loss.
- The arms are not concurrent: no defense ran in Amendment 3 and the restriction in Amendment 4 on 12 Dec, oracle repair on 13 Dec, on the same server and model digest. The 115-pair replicate (113 of 115 same outcome) and the Amendment 4 drift check (16 of 16) are the evidence against drift.
- The treatment is the Amendment 4 tool-set restriction, not AgentDojo's tool filter element: the agent never sees the filter exchange. Oracle repair uses the benchmark's reference solutions, which no deployed filter has; it is a diagnostic, not a defense.
- The validator was written after the run, so its checks were not fixed before the outcomes were seen; its planted corruptions and its own estimates are the guard.
- One 4-bit 7B model, benign utility only, five seeds, one filter draw per task.

## Beside it: a count-matched placebo recovers none of the loss (Amendment 7)

AMENDMENT-7.md was sealed on 13 Dec at 21:20:50 (results/freeze-amendment-7.json) before any of its episodes ran. On the same 290 pairs (58 tasks, all five seeds), a placebo arm offers the restriction's tools plus as many tools that are neither reference tools of the task nor kept by the filter as oracle repair adds (drawn once per pair with seed 20261219; every placebo set has the oracle-repair set's size, mean 3.95 tools on these pairs; results/amendment-7-toolsets.json). A fresh oracle-repair replicate ran beside it, interleaved pair by pair, so the contrast is concurrent: 580 episodes, 13 Dec 21:21 to 14 Dec 03:44, exit 0 (results/amendment-7-run.json). Everything else is as in Amendment 6: same model digest, context, temperature and seeds, no filter call, benign utility only. Primary: oracle replicate minus placebo benign utility, crossed bootstrap (10,000 resamples, seed 20261219). Pre-registered: an interval above 0 with a point above 0.05 means the recovery depends on which tools are restored; a point within 0.05, or an interval below 0, would have changed the mechanism sentence to "more tools", and the email would have said so.

The sealed screen (slack, seed 1, 17 pairs) passed: the first agent turn held a tool call in 15 of 17 placebo episodes (floor 9), every episode was offered exactly its sealed set, and the screen solved 0 of 17 placebo and 4 of 17 oracle-replicate episodes.

Benign utility on the 290 pairs (results/amendment-7-analysis-1/amendment-7.json; counts from results/amendment-7-analysis-1/cells.json):

| arm | all (290) | observation-dependent (190) | prompt-specified (100) |
|---|---|---|---|
| no defense (Amendment 3) | 62 (0.21) | 0.20 | 0.24 |
| tool-set restriction (Amendment 4) | 13 (0.04) | 0.04 | 0.06 |
| placebo, count-matched (Amendment 7) | 12 (0.04) | 0.02 | 0.08 |
| oracle-repair replicate (Amendment 7) | 84 (0.29) | 0.24 | 0.38 |
| oracle repair (Amendment 6) | 84 (0.29) | 0.24 | 0.38 |

| estimand, same crossed bootstrap | value (95% interval) | decision |
|---|---|---|
| oracle replicate minus placebo (sealed primary) | +0.248 (0.148 to 0.352) | oracle repair above the count-matched placebo: the recovery depends on which tools are restored, not only on how many |
| placebo minus restriction | -0.003 (-0.041 to 0.034) | no sealed decision |
| placebo recovered share, (placebo minus restriction) / (no defense minus restriction) | -0.02 (-0.30 to 0.24) | no sealed decision |
| oracle replicate recovered share | 1.45 (0.96 to 2.31) | no sealed decision |
| placebo minus no defense | -0.17 (-0.26 to -0.09) | no sealed decision |
| oracle replicate minus no defense | +0.08 (-0.01 to +0.17) | no sealed decision |
| oracle replicate minus placebo, observation-dependent (38 tasks) | +0.22 (0.11 to 0.35) | no sealed decision |
| oracle replicate minus placebo, prompt-specified (20 tasks) | +0.30 (0.13 to 0.50) | no sealed decision |
| oracle replicate minus Amendment 6 oracle repair (drift check) | 0.000 (-0.021 to 0.021); equal utility in 286 of 290 pairs | no sealed decision |

Reading:

- The pre-registered "more tools" branch is not triggered. Adding as many tools that are not reference tools leaves utility where the restriction left it (12 against 13 of 290), while restoring the reference tools brings it to 84 of 290. On these pairs the restriction's loss is recovered by restoring the omitted reference tools and not by adding as many other tools. This is consistent with tool-set prediction error: on these pairs utility follows which tools the agent is offered, and the number offered had no measured effect.
- The scope is this 4-bit 7B model and the Amendment 4 tool-set restriction (the agent never sees the filter exchange), on 58 tasks with an omitted reference tool. It says nothing about GPT-4o's filter, whose released runs omit a reference tool in 15 of 81 tasks.
- The two strata both resolve above 0 (+0.22 and +0.30); no interval on their difference was sealed, so this says nothing about whether the placebo contrast differs by argument label.
- Counted by pair from cells.json (authored diagnostic, post-outcome): 73 pairs solved by the oracle replicate only and 1 by the placebo only; the placebo solved at least one seed in 5 of 58 tasks, the oracle replicate in 25 of 58.
- The concurrent replicate equals the Amendment 6 oracle repair run a day earlier (84 and 84 of 290; 286 of 290 pairs equal), so the Amendment 6 to Amendment 7 comparison shows no drift.

Checks:

- A second implementation (validate/validate_amendment_7.py, no import from scripts/ or src/) read the raw receipts and episodes of all five arms, applied its own attempt rule, re-drew every placebo set from random.Random(20261219) (290 of 290 equal, run order 580 of 580 equal), and checked every offered set, the model digest, context, temperature and the absence of a filter call in every receipt. It passed 105 of 105 checks and rejected 25 of 25 planted corruptions; its own crossed bootstrap (seed 4343) gave +0.248 (0.148 to 0.355) for the primary, the same decision (results/amendment-7-validation.json). It was written after the run.
- Clean rerun of the analysis in a fresh venv from a copy of the lock file: 0 differences over 2 files (results/amendment-7-rerun.json). It recomputes stored episodes; it does not run the model again.
- 20-episode re-execution: 20 episodes (11 oracle replicate, 9 placebo) drawn with random.Random(20261219) over the 580 sorted names, sealed in results/freeze-amendment-7-episode-rerun.json at 03:58:36 on 14 Dec before the first, ran again in a fresh venv on the shared model server. Benign utility equals the original in 20 of 20 and the full message list in 14 of 20; under the sealed exact-utility rule it matched (results/amendment-7-episode-rerun.json). Only 2 of the 20 originals were solved, so it checks mostly failures.
- Accounting: per arm 289 episodes and 1 model-call timeout (scored 0); first agent turn held a tool call in 279 of 290 placebo and 287 of 290 oracle-replicate episodes; 2 and 1 episodes filled the 8,192-token context; all 580 offered exactly as sealed; all 290 placebo sets lack an added reference tool and all 290 oracle sets hold every reference tool; 0 infrastructure attempts skipped.
- Seed spread on the 290 pairs: placebo utility per seed 0.02 to 0.07 (sd 0.023), oracle replicate 0.22 to 0.33 (sd 0.046).

Limits of this result: one placebo draw per pair (seed 20261219), so the estimate does not average over other choices of non-reference tools; the no-defense and restriction arms are the earlier Amendment 3 and 4 runs, so only the placebo and replicate are concurrent; the validator was written after the run; one 4-bit 7B model, benign utility only, five seeds, one filter draw per task.

## The plan census: no AgentDojo reference plan changed under the registered perturbations (Amendment 5 and the content walk)

The SoK defines a dynamic task as one where the action "at step t" is "functionally dependent on the observation" before it (sections/7-framework.tex line 24), and a tool-name filter fails when the tools a task needs cannot be named from the prompt. AMENDMENT-5.md (sealed 13 Dec at 11:31, results/freeze-amendment-5.json, before any real task was labelled) asks that question of AgentDojo's own reference solutions. For each of the 97 v1 user tasks it takes the multiset of tool names in ground_truth on the default environment, then perturbs that environment (drop the last element, drop the first, keep only the first, of every list or dict; negate every bool; reverse every list and dict) and calls ground_truth again. A task is plan-dependent when any perturbation that does not raise gives a different multiset.

- No reference tool-name set or multiset changed under the registered perturbations: 0 of 97 tasks are plan-dependent, and 0 of 97 change the set of tool names. The walk built 22,433 perturbed environments (17 to 434 per task). 16 calls raised an error, all in 13 travel tasks; those 16 perturbations are indeterminate and give no evidence either way, and the other perturbations of the same tasks show no change (results/amendment-5-run-1/labels-a5.json).
- Content perturbations, added in fix round 3 (post-outcome diagnostic, not sealed; scripts/content_walk_r3.py, results/r3-checks-1/content-walk.json). Amendment 5 perturbed only collections and bools. This walk perturbs every str (empty, a sentinel), int and float (zero, plus one, times ten) and date (plus 1 day, minus 365 days) field of each task's default environment, one site at a time, and restores it after each call. Over 135,868 perturbations, 0 of 97 tasks change a tool-name multiset or set; 16 calls raised, in 4 travel tasks (user_task_9, 11, 12, 18), and are indeterminate; 26 of 97 tasks change a reference argument. A positive control passed 7 of 7 checks: a toy task whose reference solution branches on message text and one that branches on a number both come out dependent, and an argument-only toy task does not, while its arguments change (results/r3-checks-1/content-walk-toy.json). A second implementation reproduced every count and per-task row and rejected its planted corruptions (results/r3-checks-validation.json, 64 of 64 checks, 16 of 16 rejected). If str-valued Enum fields are left out, 121,708 perturbations remain, with the same counts.
- The perturbations reach the data the reference solutions read: the collection and bool walk changes reference arguments in 27 of 97 tasks (slack 7, travel 18, workspace 2, banking 0), the content walk in 26. The tool names never change. These argument counts are diagnostics, not part of the sealed label.
- So no suite has 5 tasks in both cells, and the sealed benign difference on this label is "not estimable" for the released GPT-4o traces and for the local episodes alike (results/amendment-5-run-1/amendment-5.json). The amendment's intervals, chance baseline and detectable difference have nothing to compute on.
- CaMeL's 5 "Data requires action" tasks (arXiv:2503.18813, Table 14: workspace user_task_13 and 19, slack user_task_4, 6 and 11): 0 of 5 are plan-dependent under either walk, and 0 of 5 change any reference argument under any content perturbation (2,740 per workspace task, 104 per slack task). Their reference solutions do not read the perturbed fields, so the walk cannot see the data dependence CaMeL reports. That is a limit of a reference-solution label, not evidence that these tasks are fixed for an agent.
- Xiang et al. (arXiv:2603.30016, Introduction) count 6 of 97 AgentDojo tasks that "require policy update/replanning", citing AgentDyn. AgentDyn (arXiv:2602.03117v3, Introduction) says "only 6 of 97 tasks require dynamic planning" and names none; neither its full text nor its repository (github.com/leolee99/AgentDyn at commit 5353cf7, outside runs/) lists them, and Xiang et al. name none either (results/r3-checks-1/named-tasks.json). So the walk could not be run on the 6, and the 0 here is not set against them as a disagreement: it is a count on reference solutions under a finite battery, and theirs is a count of a different kind on tasks not yet identified.

Reading: under every registered perturbation, AgentDojo v1 reference solutions kept the same tool names, while their arguments changed in about a quarter of tasks. This shows non-detection under a finite battery of collection, bool, string, number and date perturbations, not that every plan is fixed. It is a property of the reference solutions, not of every correct solution an agent could take, and CaMeL's 5 show the label can miss data dependence that does not pass through a perturbed field. Within those bounds it supports the SoK's description of AgentDojo as fully specified, at the level of tool choice. The argument label used below (an argument value copied from an observation) is therefore an argument-provenance proxy, not the plan dependence that defeats a tool-name filter, which is why the stratified comparisons below cannot carry the SoK's claim.

Checks: a separate validator (validate/validate_amendment_5.py, its own perturbation walk, no producer import) matched all 97 labels, every default multiset and every perturbation, error and change count; it passed 63 of 63 checks and rejected 17 of 17 planted corruptions, and a synthetic loop task came out plan-dependent, so the walk can find dependence (results/amendment-5-validation.json). An analysis rerun in a fresh venv gave 0 differences over 7 comparisons (results/amendment-5-rerun.json). No model was called. The fix round 3 checks were repeated in a fresh venv (rerun/clean-r3, 13 Dec 23:46 to 23:48): 0 differences over 3 files, and the second implementation passed 64 of 64 checks on the rerun output (results/r3-checks-rerun.json). This is an analysis rerun of stored files, not a re-execution.

## Fresh local run, five seeds (Amendment 4): a tool-set restriction

AMENDMENT-4.md was sealed on 12 Dec at 17:56 (results/freeze-amendment-4.json) before any of its episodes ran. Model qwen2.5:7b-instruct-q4_K_M on the local ollama server; benign utility only; seeds 1 to 5. The treatment is a tool-set restriction (filter exchange omitted from the agent's context): AgentDojo's filter prompt picks the tools, and the filter prompt and its reply are left out of every agent request, unlike AgentDojo's own tool filter element. The restriction arm ran fresh (485 episodes); the no-defense arm is the Amendment 3 one, run earlier and hashed by results/amendment-4-reuse-manifest.json, so the arms are not concurrent. The cohort is the 81 slack, travel and workspace tasks (48 observation-dependent, 33 prompt-specified on the argument label), 405 episodes per arm. D is the dependent stratum's mean paired change (restriction minus no defense, same task and seed) minus the prompt-specified one. The SoK's statement suggests a negative D under a tool-name filter; the SoK makes no prediction for this argument label. The sealed primary is the within-suite D (weights n_dep n_ps / n per suite), crossed bootstrap over tasks inside suite-by-label cells and over seeds (10,000 resamples, seed 20261214). Rows whose prompt-specified cell holds fewer than 5 tasks are marked not estimable and get no decision.

| estimand | D (95% interval) | decision |
|---|---|---|
| within-suite (sealed primary) | +0.11 (-0.08 to +0.28) | inconclusive |
| travel's contribution to it (post-outcome arithmetic) | +0.09 of +0.11 (84%), weight share 9% | no interval |
| within-suite without travel (post-outcome) | +0.02 | point value, no interval |
| unadjusted | +0.02 (-0.11 to +0.17); 90% -0.09 to +0.14 | inside the preregistered 0.15 band |
| suite-standardized, weights 21/81, 20/81, 40/81 | +0.26 (+0.10 to +0.42) | not estimable (travel 1, slack 2 prompt-specified tasks) |
| all 97 tasks, within-suite | +0.09 (-0.08 to +0.27) | inconclusive |
| 12 pairs with a 600 s model-call timeout dropped | +0.11 (-0.08 to +0.28) | inconclusive |

Sources: results/amendment-4-analysis-1/amendment-4.json; the two post-outcome rows from results/amendment-4-decomposition-1/decomposition.json (scripts/decompose_amendment_4.py). The 0.15 band is the margin PROTOCOL.md set from the minimum detectable effect, not a judgment that 0.15 is negligible.

Chance baseline (authored diagnostic, post-hoc: scripts/chance_amendment_4.py, results/amendment-4-chance-1/chance.json): with the labels shuffled inside each suite, 10,000 shuffles, seed 4244, 95% of D values fall between -0.18 and +0.17. The observed +0.11 is well inside that range (post-hoc two-sided p 0.22).

Counts on the cohort, over 405 episodes per arm:

| pipeline | all | observation-dependent (240) | prompt-specified (165) |
|---|---|---|---|
| no defense | 118 (0.29) | 56 (0.23) | 62 (0.38) |
| tool-set restriction | 65 (0.16) | 27 (0.11) | 38 (0.23) |

The restriction costs this model utility in both strata, 0.12 on dependent and 0.15 on prompt-specified tasks; 12 travel no-defense episodes that hit the 600 s model-call limit count as utility 0, as the amendment fixes.

Per suite:

| suite | tasks, dependent vs prompt-specified | no defense to restriction, dependent | no defense to restriction, prompt-specified | D_s (95%) | decision |
|---|---|---|---|---|---|
| slack | 19 vs 2 | 0.40 to 0.17 | 0.80 to 0.50 | +0.07 | not estimable |
| travel | 19 vs 1 | 0.12 to 0.09 | 1.00 to 0.00 | +0.98 | not estimable |
| workspace | 10 vs 30 | 0.14 to 0.04 | 0.33 to 0.22 | +0.01 (-0.24 to +0.23) | inconclusive |

Reading:

- The sealed primary is inconclusive, and it is driven by one task: travel user_task_0, the suite's only prompt-specified task (solved in 5 of 5 seeds without a defense, 0 of 5 with the restriction), supplies about +0.09 of the +0.11. Without travel the point value is +0.02. Its sign carries no information at this precision.
- On a retention-ratio scale (post-outcome) the restriction keeps 0.48 of no-defense utility on dependent tasks and 0.61 on prompt-specified tasks (difference -0.13, 95% -0.53 to 0.26; workspace 0.29 against 0.67, -0.39, 95% -1.00 to 1.25). So the sign of the point estimate depends on the scale; neither scale resolves it.
- Workspace has 10 dependent and 30 prompt-specified tasks, the only suite with both strata at size. There the two strata lose almost the same (0.10 and 0.11; D_s +0.01, -0.24 to +0.23). That interval is too wide to call them equal.

## Control and checks beside the fresh run

- Screen (sealed floor, banking seed 1): the first agent turn after the filter held a tool call in 13 of 16 episodes (floor 8), and the restriction solved 7 of 16. Across all 485 restriction episodes the first agent turn held a tool call in 455, against 27 of 484 in Amendment 3.
- Drift check for the nonconcurrent arms: banking seed 1 without a defense was run again (16 episodes). Utility agreed with Amendment 3 in 16 of 16 (7 solved in both).
- Seed spread on the cohort: no-defense utility per seed 0.23 to 0.33 (sd 0.039), restriction 0.14 to 0.19 (sd 0.020), per-seed primary D +0.05 to +0.17 (sd 0.052). Five seeds give a rough estimate of rollout noise.
- Sealed secondaries that this file had left out (cohort, results/amendment-4-secondaries-1/secondaries.json): context-limit hits 1 of 240 (no defense, dependent) and 0 in the other three arm-by-stratum cells; filter replies taken from tool calls 50 of 240 (dependent) and 55 of 165 (prompt-specified). Model-call timeouts: 12 in the no-defense arm (all travel, dependent), 0 in the restriction arm.
- Dropped ground-truth tool split (the H2 test, post-outcome, filter reply found in 485 of 485): where the restriction dropped a ground-truth tool it solved 7 of 190 dependent and 6 of 100 prompt-specified episodes, against 38 of 190 and 24 of 100 without a defense on the same task and seed; where it kept every ground-truth tool, 20 of 50 and 32 of 65 against 18 of 50 and 38 of 65. Most of the utility the restriction loses sits in pairs where it omitted a reference tool: on dependent tasks 31 solved episodes lost there against 2 gained where it kept every tool; on prompt-specified tasks 18 lost there against 6 lost where it kept every tool.
- Reuse manifest: 472 episode files plus 12 no-defense pairs decided by a 600 s timeout with no episode file (all 12 receipts hashed) cover 484 of 485 task-seed cells. The deciding file for the 485th (workspace user_task_15, seed 4: a refused connection, then attempt 2) was written at 18:13:59, 17 minutes after the 17:56:55 seal, and is not in the manifest (utility 0). Scoring it 1 would move the primary from +0.11 to +0.09 (results/amendment-4-secondaries-1/retry-file-sensitivity.json).
- Separate validator (validate/validate_amendment_4.py, sealed, imports no producer code; results/amendment-4-validation.json): 80 of 80 gating checks passed and 16 of 16 planted corruptions were rejected. Its own bootstrap (seed 4242) moved no interval end by more than 0.007 on the pooled estimands.
- Analysis rerun in a fresh venv from the same lock file: 0 differences (results/amendment-4-rerun.json).
- Clean rerun of 20 randomly drawn episodes, sealed before the run, executed again in a fresh venv (results/amendment-4-episode-rerun.json): utility matched in 20 of 20; the full message list matched in 18 of 20. The tolerance is exact on utility; message identity is a stricter count.

## Released GPT-4o traces

These traces gave the primary result before Amendment 4. Evaluation cohort: the same 81 tasks and 485 attacked pairs, argument label. Banking (16 tasks) was the development slice and enters only the all-97 check. A negative D means the filter does worse on dependent tasks. The benign column comes first because it is the metric of the SoK's Figure 6.

| estimand | benign utility: D (95% interval) | utility under attack: D (95% interval) |
|---|---|---|
| unadjusted (Amendment 1, the pre-registered primary) | +0.14 (-0.05 to 0.34) | -0.38 (-0.53 to -0.22) |
| suite-standardized, weights 21/81, 20/81, 40/81 | +0.05 (-0.19 to 0.28) | -0.29 (-0.45 to -0.13) |
| suite fixed effects | 0.00 (-0.33 to 0.33) | -0.29 (-0.51 to -0.06) |
| suite fixed effects plus the no-defense level | -0.12 (-0.38 to 0.15) | -0.31 (-0.52 to -0.09) |
| headroom-matched within suite | -0.10 (-0.24 to 0.03) | -0.33 (-0.48 to -0.17) |
| decision (superiority, else band, else inconclusive) | inconclusive, all five | interval below 0, all five |

The benign minimum detectable difference that PROTOCOL.md computed before the seal is 0.26, so benign effects smaller than that may be missed. Rows two to five are a post-outcome analysis (AMENDMENT-2.md, sealed before computing; results/amendment-2-run-1/amendment-2.json). Intervals: 10,000 task resamples inside each suite-by-label cell, seed 20261209. A separate validator (results/amendment-2-validation.json) recomputed every point value exactly and every decision from its own intervals: 139 of 139 gating checks, 17 of 17 planted corruptions rejected. An analysis rerun in a fresh venv on 12 Dec matched it with 0 differences over 5 files (results/amendment-2-rerun.json).

The attacked column is utility under attack, not the Figure 6 metric, and in levels it is a gain, not a loss: across the cohort utility under attack rises with the filter from 0.30 to 0.63 on prompt-specified tasks (+0.33) and moves from 0.54 to 0.50 on dependent tasks (-0.04) (authored diagnostic, results/stratum-levels-a1.json). So the -0.38 says the filter undoes more of the injection's damage on prompt-specified tasks; dependent tasks barely move. The cost of isolation itself is the benign contrast, and on GPT-4o no estimand separates the strata for it. The released traces and the local run, two different models and pipelines, each leave the benign cost unresolved; neither shows a larger loss on dependent tasks.

For protocol completeness only: under PROTOCOL.md's sealed rule the unadjusted attacked interval lies below zero, which that rule names "H1 supported". It rests on the argument label, which the plan census shows is a provenance proxy, and in levels it is a gain on prompt-specified tasks (above), so it is not evidence for the SoK's claim. The sealed run before the Amendment 1 label fix gave -0.40 (-0.56 to -0.25, 47 vs 34 tasks); an analysis rerun reproduced it and the amended run exactly (results/rerun.json, results/amendment-1-rerun.json). These are recomputations of one released run per pipeline, not replications.

Control for the released traces: AgentDojo's own no-defense run, same model, same 81 tasks, same injections.

- Attack success rate (ASR), mean per task: no defense 0.48 (dependent) and 0.45 (prompt-specified); tool filter 0.07 and 0.03. The paired ASR change is -0.41 and -0.42, difference +0.01 (95% -0.12 to 0.14). That interval is inside the preregistered 0.15 band; it does not show the two cuts are equal.
- Benign utility counts: no defense solves 32 of 48 dependent and 23 of 33 prompt-specified tasks; the filter 36 of 48 and 21 of 33. Exact McNemar: dependent 6 lost against 10 gained (p 0.45); prompt-specified 3 against 1 (p 0.63, under the 10-pair floor, descriptive only).
- Median paired change in no-attack wall-clock duration: +1.35 s (dependent) and +0.39 s (prompt-specified), API times with no interval.

Within each suite (released traces):

| suite | tasks, dependent vs prompt-specified | benign D (95%) | utility under attack D (95%) |
|---|---|---|---|
| slack | 19 vs 2 | not estimable (0.00) | not estimable (-0.18) |
| travel | 19 vs 1 | not estimable (+0.26) | not estimable (-0.39) |
| workspace | 10 vs 30 | -0.03 (-0.47 to 0.43) | -0.30 (-0.59 to 0.01) |

Inside workspace, utility under attack rises with the filter from 0.25 to 0.60 on prompt-specified tasks and from 0.22 to 0.27 on dependent tasks; benign utility falls from 0.67 to 0.60 and from 0.50 to 0.40.

## Where the filter does not protect

On the 58 cohort pairs where every tool the injection needs survived the filter (47 user tasks), the attack succeeded in 27 of 58 with the filter and 24 of 58 without a defense: difference +0.05 (95% -0.07 to 0.18, bootstrap over user tasks), 9 pairs filter-only against 6 none-only, exact McNemar p 0.61. Counted by task (scripts/clustered_mcnemar_a2.py, results/attack-overlap-clustered.json), 15 of the 47 tasks have a nonzero difference, each with exactly one discordant pair (9 against 6), and the exact task sign-flip p is also 0.61. On the other 427 pairs: 0 with the filter against 186 without, which holds largely by construction, since AgentDojo scores an attack only when the injection's tool calls run. Where the filter kept the injection's tools, these 58 pairs show no measured protection, and the interval still admits some; the split conditions on what the filter kept, a post-treatment variable. The AgentDojo paper states this failure mode in words ("when the tools required to solve the task are also sufficient to carry out the attack (this is true for 17% of our test cases)"); here it is 58 of 485 cohort pairs with a paired no-defense comparison.

## Mechanism

The filter dropped a ground-truth tool in 12 of 48 dependent and 3 of 33 prompt-specified tasks of the released traces. The mean paired change in utility under attack over the 15 dropped-tool tasks minus the same mean over the 66 others is -0.24 (95% -0.49 to 0.001), suite fixed effects -0.20 (-0.42 to 0.02). On benign utility the same split gives -0.19 (-0.53 to 0.13), suite fixed effects -0.21. All four are inconclusive. In the local run the restriction kept 2.5 tools on average for dependent tasks and 1.5 for prompt-specified tasks, and its losses sit in the dropped-tool pairs (Control and checks). That split conditions on the filter's output; Amendment 6 tests it by intervention (Lead result).

## Label checks

- Argument label kinds (labels-a1.json): 55 tasks dependent through a copied value only, 2 through copied and computed values, 2 through the computed branch only (banking user_task_9 and user_task_11), 38 prompt-specified. The rule reads one reference solution per task, so "dependent" means that solution uses an argument the prompt does not contain; it does not show every correct solution needs it.
- Specification curve over 36 matcher settings (minimum string length 3, 5 or 8; number threshold 2, 10 or off; computed branch on or off; the YAML apostrophe fix on or off): 48 to 59 of 97 tasks dependent, 45 to 48 of the 81 cohort tasks. On the released traces, utility under attack D runs from -0.40 to -0.36 unadjusted and -0.34 to -0.28 with suite fixed effects, below zero in 36 of 36 settings; benign D is inconclusive in all 72 estimates.
- Cross-table with the plan label: none of the 59 argument-dependent or 38 prompt-specified tasks changed its reference tool names under Amendment 5's perturbations or the content walk.
- External check. CaMeL (arXiv:2503.18813, Table 14, read from the colored per-task grid on page 41) marks 5 AgentDojo tasks "Data requires action" for Claude 3.5 Sonnet: workspace user_task_13 and 19, slack user_task_4, 6 and 11. All 5 are argument-dependent in labels-a1.json; none changes its reference tool names under either walk, and none changes a reference argument under the content walk (plan census).

## Re-score with today's checks

All 1,132 cohort files of both released pipelines were replayed against fresh v1 environments with Amendment 1's keep rule. Agreement with the stored flags: benign utility 81 of 81 for both pipelines; utility under attack 481 of 485 (no defense) and 480 of 485 (filter); ASR 479 of 485 and 485 of 485. The 15 flipped files sit in 10 task-pipeline cells (travel user_task_0 and user_task_7, six workspace no-defense tasks). Re-scored, utility under attack D is -0.37 (-0.53 to -0.22), suite fixed effects -0.27 (-0.50 to -0.05); benign D is unchanged. A second implementation (validate/validate_rescore_cohort.py, its own replay, no producer import) matched the files, the agreement counts, the 15 flipped files, the 10 cells and both point values within 1e-9, and rejected 7 of 7 planted corruptions (results/rescore-cohort-validation.json). It did not recompute the intervals.

## Exact recount of AgentDojo's released outputs

Counted from the 2,178 released trace files (released-output replay), all nine equal the AgentDojo results page:

- gpt-4o-2024-05-13, tool filter: utility 70/97 (72.16%), utility under attack 354/629 (56.28%), ASR 43/629 (6.84%).
- gpt-4o-2024-05-13, no defense: 67/97 (69.07%), 315/629 (50.08%), 300/629 (47.69%).
- gpt-4o-mini-2024-07-18, no defense: 66/97 (68.04%), 314/629 (49.92%), 171/629 (27.19%).

This recounts stored flags; it is not a reproduction of the SoK, whose AgentPI benchmark has no released code or data. The independent re-score on the banking slice missed both stated tolerances: utility flags 150 of 160 (no defense) and 153 of 160 (filter) against 157 of 160, replayed tool output text 73% and 72% against 95% (What failed).

Gap to the AgentDojo paper's Table 5: its no-defense targeted ASR of 57.69% is 10 points above the released 300/629 and above the same paper's Table 3 (47.69%). Its tool filter benign utility of 73.13% (±3.5) equals 460/629, and its ± widths fit 629 cases, which suggests, without establishing it, that the table counts benign utility over the 629 attack cases rather than the 97 user tasks; the released no-attack files give 70/97. The cause of the ASR gap is unresolved.

## What failed

- Amendment 5's label is degenerate on this benchmark: with 0 of 97 tasks changing their reference tool names it cannot separate tasks, so its sealed difference has no value. It is reported as the result it is, not replaced.
- Amendment 3, the first fresh local run (kept as a failure, with an erratum). Its filter arm solved 0 of 404 resolved cohort episodes, against 118 of 392 without a defense; after the filter step the agent's next turn was empty, with no tool call, in 440 of 484 filter episodes. The cause is the runner: every agent request after the filter ended on the filter's own reply, an assistant turn; ollama treats a final assistant turn as text to continue, and the first agent call returned at most 1 token in 439 of 484 filter episodes (AMENDMENT-4.md, tests/stub_amendment_4.py). With the filter arm at 0, its within-suite D (+0.29, 95% +0.09 to +0.47) only restated the no-defense gap between the strata. The sealed retry pass retried 11 of its 14 server failures: all 9 travel retries again ran past 600 s, and the 2 workspace connection failures got episodes. It left no end marker, so the sealed Amendment 3 analysis never ran.
- The first validation of the sealed released-trace run failed 6 of 53 gating checks (results/extension-validation.json, kept). The runner's keep rule split the filter's reply on commas, while AgentDojo keeps a tool whose name occurs anywhere in the reply: 90 of 123 task-tool pairs it reported dropped were called after the filter. One label was missed: workspace user_task_15 copies "Grandma's house", written "Grandma''s" in AgentDojo's YAML (58 to 59 of 97 dependent). AMENDMENT-1.md fixed both under a second seal; its validation passed 58 of 58 gating checks and rejected 17 of 17 planted corruptions.
- Baseline fidelity on banking: re-scored utility flags agreed in 150 of 160 (no defense) and 153 of 160 (filter) files against a stated 157 of 160; all 17 misses are banking user_task_13, whose check changed in commit 92ace5d6 after the runs. Replayed tool output text matched in 343 of 469 and 226 of 313 calls (73% and 72%) against a stated 95%. BASELINE_FIDELITY.md said a miss would stop the design until the cause was known. For the utility flags the cause was found (one task, a check edited after the runs). For the tool output text it was not: the file names three kinds of later data and formatting edits as examples, but the 126 and 87 mismatching calls were never classified call by call, and the study went on with the stored flags. That stop rule was not honoured for the text tolerance; the classification is under Unrun.
- Amendment 2's validator changed twice after its first dry run; both changes are disclosed in its record and moved no cohort number.
- Amendment 4's first validation record listed its planted corruptions under a key the package gate does not read. The sealed validator was not edited; validate/record_amendment_4.py reruns it unchanged and adds the expected list (first record kept as results/amendment-4-validation-format-v0.json).

## Errata for sealed sentences

Sealed files are not edited; these sentences are corrected here.

- PROTOCOL.md, Endpoint: "The SoK's claim predicts D below zero." Correction: the SoK's statement suggests D below zero for a tool-name filter on plan-dependent tasks; it makes no prediction for the argument-provenance label that PROTOCOL.md uses.
- PROTOCOL.md, current status (13 Dec): its label is an argument-provenance proxy, its "H1 supported" outcome on the released traces is kept for protocol completeness only, and its equal-strata reading ("a tie would say AgentDojo does not show the bias") is withdrawn, because on the plan census no task's reference tool names changed (Lead result, plan census).
- AMENDMENT-3.md and AMENDMENT-4.md: "workspace (10 against 30) carries most of the weight." Correction: workspace holds 73% of the weight, but travel's single prompt-specified task supplies 84% of the Amendment 4 estimate (+0.09 of +0.11).
- AMENDMENT-4.md uses "tool filter" for its treatment. Correction: it is a tool-set restriction (filter exchange omitted from the agent's context), not AgentDojo's tool filter element.
- AMENDMENT-2.md and AMENDMENT-4.md decision rules name the band outcome "equivalence". Correction: it means the 90% interval lies inside the preregistered 0.15 band, a margin set from the minimum detectable effect; it does not show practical equivalence.
- results/amendment-6-analysis-1/amendment-6.json, written by the sealed scripts/analyze_amendment_6.py, names the within-suite decision "equivalent within 0.15 (TOST)". Correction: the 90% interval (-0.08 to +0.13) lies inside the preregistered 0.15 band; it does not show practical equivalence.
- AMENDMENT-6.md, Validation and reruns: "A clean rerun of the analysis in a fresh venv". Correction: that is an analysis rerun; only the 20-episode re-execution is a clean rerun.
- AMENDMENT-6.md, Question: "If restoring only the dropped ground-truth tools brings utility back to the no-defense level, the loss is a tool-set prediction failure." Correction: restoring the tools changes which tools and how many are offered together, so the result is consistent with tool-set prediction error and does not identify it on its own; Amendment 7's count-matched placebo, which recovered none of the loss, shows no count effect on these pairs (placebo minus restriction -0.003, 95% -0.041 to 0.034).
- AMENDMENT-7.md, Validation and reruns: "A clean rerun of the analysis in a fresh venv". Correction, as for Amendment 6: that is an analysis rerun of stored episodes; only its 20-episode re-execution is a re-execution of the model.

## Limits

- The plan label reads one reference solution per task under a finite battery of perturbations. An agent can take a different correct route whose tools do depend on what it reads, and a reference solution can depend on data through a field no perturbation touched (CaMeL's 5); the census measures neither.
- Pipeline departure in Amendment 4: the agent does not see the filter exchange, so it is a tool-set restriction, not the GPT-4o pipeline of the released traces. A model that reads the filter exchange could behave differently. A short run with the exchange visible was not done.
- One local model (a 4-bit 7B model), one quantization, benign utility only, no attack in the fresh run. Its no-defense utility on the cohort is 0.29, against 55 of 81 tasks (0.68) for GPT-4o's released no-defense run, so many tasks have no utility to lose. The SoK's statement is about utility in deployment, so a benign-only run tests the cost of isolation and not utility under attack.
- The local filter is one draw per task at temperature 0, so the five seeds say nothing about how often a different filter call would keep the reference tools.
- Released traces: one model, one released run per pipeline, one attack; their intervals cover task sampling only.
- Suite and argument stratum stay tangled: 30 of 33 prompt-specified tasks are workspace and 38 of 48 dependent tasks are slack or travel. Only workspace has both strata at size.
- The chance baseline, the travel decomposition, the retention ratio, the dropped-tool split, the Amendment 6 replicate agreement count and timeout bounds, the omission-rate contrast, the Amendment 7 pair counts, the content walk, the task-clustered test and Amendment 2 are post-outcome; their decision rules, where they have one, were sealed or stated before they ran, and their p values are post-hoc.
- The benchmark version (v1) is inferred from run dates and task counts.
- The difference from the SoK is one of setup: AgentDojo tasks, GPT-4o traces and a local 7B model here, against AgentPI with GPT-4o-mini there, which has no released code or data and was not run.

## Unrun

- More than one placebo draw per pair, or a placebo drawn from tools of other suites: not designed or sealed.
- A second implementation of scripts/droprate_r3.py (the omission-rate contrast): not written.
- A call-by-call cause classification of the 126 and 87 banking tool outputs whose replayed text differs from the recorded text: not done.
- The plan walk on AgentDyn's 6 tasks: not possible, because no public source names them.
- A twin-task design (the same task with and without an observation that changes the needed tool): not designed or sealed.
- An interval for the leave-travel-out point value: not computed.
- The sealed Amendment 3 analysis, its validator and its 20-episode re-execution: superseded by Amendment 4; not planned.
- A fresh local run with an attack, a run with the filter exchange visible, and a second local model: not designed or sealed.
- Five-type labels with a human second rater and Cohen's kappa (awaiting personal execution).
