# scripts

Command-line steps, run with environment/.venv/bin/python from the package folder. Each one refuses to overwrite its output.

- label_tasks.py, label_tasks_a1.py: write the label file for all 97 v1 user tasks (sealed rule; Amendment 1 rule). They read no run outcomes.
- baseline_dev.py, dev_power.py: the banking development slice: stored-flag counts, re-scoring, and the power check used to pick the primary endpoint.
- run_extension.py (sealed): the pre-registered stratified comparison. Usage `run_extension.py <package_dir> <out_dir_name>`. Refuses to start if the seal is broken.
- run_amendment_1.py (sealed under the second seal): the same analysis with the Amendment 1 corrections. Same usage.
- receipt_wrap.py: runs one command inside a gzip receipt with an empty environment.
- stratum_levels.py, call_chains.py: authored diagnostics written after the sealed analysis (per-stratum levels; ordered ground-truth call chains for the site).

run_extension.py and receipt_wrap.py hold absolute paths of the build laptop (toolkit and package folder). They are sealed, so they were left as they ran; HANDOFF.md says how to run them elsewhere.

## Amendments 2 and 3

- `run_amendment_2.py <pkg> <run>`: the post-outcome analysis sealed in AMENDMENT-2.md (suite-adjusted and benign D, 36 label settings, attack overlap, cohort re-score). About 80 s, no model.
- `run_amendment_3.py drive <pkg> <run>`: the fresh local run sealed in AMENDMENT-3.md (no defense vs tool filter, seeds 1 to 5, local Ollama model). Several hours; resumable, one receipt per episode.
- analyze_amendment_3.py: the Amendment 3 analysis (within-suite D on benign utility, crossed task-by-seed bootstrap, secondary measures). Refuses to run until every one of the 970 episodes has an attempt that is not an infrastructure failure. `--partial <out>` writes a plumbing check outside the package.
- sensitivity_amendment_3_infra.py: not the sealed analysis. Computes the Amendment 3 estimand on the first pass under two readings of the 14 infrastructure failures (utility 0, or the task-seed pair dropped), because AMENDMENT-3.md calls only an unreachable server an infrastructure failure. Output results/amendment-3-sensitivity-infra-1/sensitivity.json; light, a few seconds.
- after_amendment_3.sh: detached follow-on chain for Amendment 3 (driver retry, analysis, record, validator, clean rerun, comparison).

## Amendment 4

- `run_amendment_4.py drive <pkg> <run>`: the sealed rerun of the tool filter arm (AMENDMENT-4.md). Agent requests leave out the filter prompt and reply, so they never end on an assistant turn; the no-defense arm is reused from Amendment 3. 501 episodes, about 8 to 10 hours; resumable.
- analyze_amendment_4.py: the Amendment 4 analysis, written and tested on synthetic episodes before the seal. `--test` writes a plumbing check outside the package.
- after_amendment_4.sh: detached chain (waits for the Amendment 3 jobs, then driver, analysis, run record, validator, clean rerun, 20-episode re-execution). Ran 12 Dec 18:23 to 13 Dec 08:33, every step exit 0 (results/logs/after-amendment-4.log).
- chance_amendment_4.py: authored diagnostic, written after the Amendment 4 result. Shuffles the labels inside each suite 10,000 times (seed 4244) and reports the range of the within-suite D. `chance_amendment_4.py <pkg> <out dir name>`; light, about 2 s. Output results/amendment-4-chance-1/chance.json: 95% of shuffles between -0.18 and +0.17, p 0.22.

## Fix round 2 (13 Dec)

- secondaries_amendment_4.py: the sealed Amendment 4 secondaries left out of FINDINGS.md (context-limit hits, filter replies taken from tool calls), the dropped-ground-truth-tool split, the retention ratio (post-outcome) and the reuse-manifest check, from stored files only. `secondaries_amendment_4.py <pkg> <out dir name>`; output results/amendment-4-secondaries-1/secondaries.json.
- retry_file_sensitivity_a4.py: the Amendment 4 primary with the one post-seal deciding file scored 0 and 1 (+0.11 and +0.09). Output results/amendment-4-secondaries-1/retry-file-sensitivity.json.
- decompose_amendment_4.py: each suite's contribution to the sealed within-suite D and the D without travel; arithmetic on stored values, no interval. `decompose_amendment_4.py <pkg>`; output results/amendment-4-decomposition-1/decomposition.json.
- clustered_mcnemar_a2.py: task-clustered alternative to the attack-overlap McNemar (exact task sign-flip and sign test, p 0.607 each). Output results/attack-overlap-clustered.json.
- label_plan_a5.py: the Amendment 5 plan-dependence label (tool-name multiset of each reference solution under the sealed environment perturbations). Reads no outcome, calls no model.
- analyze_amendment_5.py: the Amendment 5 analysis; `run <pkg> <run name>` (the Run command in AMENDMENT-5.md, CPU, about 1 minute). Output results/amendment-5-run-1/.
- toolsets_amendment_6.py: the Amendment 6 tool sets (the Amendment 4 filter's kept tools plus the ground-truth tools it dropped), from stored filter replies. Output results/amendment-6-toolsets.json.
- run_amendment_6.py: the Amendment 6 oracle-repair runner on the local Ollama; `drive <pkg> <run name>`; resumable.
- analyze_amendment_6.py: the Amendment 6 three-arm analysis, tested on synthetic episodes before the seal. Calls no model.
- after_amendment_6.sh: detached chain (driver through `prt heavy` with PRT_SHARED_MODEL=1, then analysis and run record); `RESUME=1` resumes. Started 13 Dec 11:38; still running at handoff.

## Fix round 3 (13 Dec)

- content_walk_r3.py: post-outcome diagnostic, not sealed. Perturbs every str, number and date field of each task's default environment one site at a time (135,868 perturbations over 97 tasks) and checks whether the reference solution's tool-name multiset changes; `--toy` is the positive control (tasks that branch on message text and on a number come out dependent, an argument-only task does not). CPU, about 30 s. Output results/r3-checks-1/content-walk.json and content-walk-toy.json.
- checks_r3_amendment_6.py: post-outcome Amendment 6 checks from stored files: timeout bounds, whether the filter is one draw per task, task-cluster and seed-only resampling. Output results/r3-checks-1/amendment-6-sensitivity.json.
- toolsets_amendment_7.py: the Amendment 7 placebo draws (count-matched non-reference tools, random.Random(20261219)) and the interleaved run order. Output results/amendment-7-toolsets.json and results/amendment-7-reuse-manifest.json.
- run_amendment_7.py: the Amendment 7 runner (placebo and oracle-repair replicate arms); `drive <pkg> <run name>`; resumable.
- analyze_amendment_7.py: the Amendment 7 analysis, tested on synthetic episodes before the seal. Calls no model.
- after_amendment_7.sh: detached chain (driver through `prt heavy` with PRT_SHARED_MODEL=1, then analysis and run record); `RESUME=1` resumes. Started 13 Dec 21:21.
