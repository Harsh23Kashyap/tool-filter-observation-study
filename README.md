# Tool filter utility on observation-dependent AgentDojo tasks

[Open the website](https://harsh-tool-filter-utility.dhruv249983.chatgpt.site) · [Browse the source](https://github.com/Harsh23Kashyap/tool-filter-observation-study)

**Project guide:** [Paired outcomes](PAIRED_OUTCOMES.md) · [Results and limitations](FINDINGS.md) · [Study plan](PROTOCOL.md) · [Release notes](SOURCE_RELEASE_NOTES.md)

A reanalysis of AgentDojo's reference solutions and released GPT-4o traces, plus a five-seed local run. It tests one claim from the prompt injection SoK "The Landscape of Prompt Injection Threats in LLM Agents: From Taxonomy to Analysis" (Wang et al., arXiv:2602.10453 v1).

## The question

The SoK says benchmarks built from tasks "fully specified by prompts" favor "defenses that isolate or reject contextual inputs, leading to an overestimation of their utility". AgentDojo (Debenedetti et al., arXiv:2406.13352) is one of the benchmarks it names. Inside AgentDojo, does the tool filter, an isolating defense, lose more utility on tasks whose correct tool arguments come from tool outputs than on tasks the prompt fixes?

## The finding

Lead result (Amendment 6, oracle repair, sealed 13 Dec at 11:38 before any of its episodes). The same local model and 81-task cohort over seeds 1 to 5, with three arms: no defense, the tool-set restriction, and oracle repair (the restriction's tools plus the task's reference tools the filter omitted, with no filter call).

- Benign utility: no defense 118 of 405 task-seed pairs (0.29), restriction 65 of 405 (0.16), oracle repair 136 of 405 (0.34).
- Oracle repair minus the restriction +0.18 (95% interval +0.10 to +0.26); oracle repair minus no defense +0.04 (-0.03 to +0.12), inside the preregistered 0.15 band; restriction minus no defense -0.13 (-0.21 to -0.06). Restoring the omitted reference tools recovered more than half of the loss, consistent with tool-set prediction error.
- Sealed primary, the share of the restriction's loss that oracle repair recovers: 1.34 (95% interval 0.80 to 2.62, 9,998 of 10,000 resamples valid). The interval lies above the sealed 0.5 threshold and includes values below 1, so a full recovery is not shown. It is wide because the loss itself is only 0.13.
- The filter is one draw per task: for all 81 tasks its reply text and kept tools are the same across the five seeds, so the seeds vary only the agent's rollouts. It omitted at least one reference tool in 290 of 405 pairs (58 tasks times 5 seeds); there utility was 0.21 with no defense, 0.04 under the restriction and 0.29 with oracle repair. In the other 115 pairs oracle repair offers exactly the restriction's tools, a same-treatment replicate run a day later: each arm solved 52 of 115, 51 pairs were solved in both, and the outcome was the same in 113 of 115.
- Sensitivity (post-outcome): scoring the 12 no-defense timeouts as solved lowers the share to 1.09 and oracle repair minus no defense to +0.015; dropping all 13 timeout pairs gives 1.30 and +0.041 on 392 pairs. Resampling tasks inside suites only gives 0.93 to 1.95 for the share.
- On the argument label, no difference resolved between the strata (recovered share 1.34, 95% 0.74 to 3.08, and 1.33, 95% 0.58 to 4.40, with no interval on their difference).
- The 7B filter omits a reference tool in 58 of 81 cohort tasks, GPT-4o's released filter in 15 of 81, so a tool-name defense's benign cost on a benchmark depends strongly on the model that names the tools. The omission rate leans the SoK's way on both models without resolving: 38 of 48 observation-dependent against 20 of 33 prompt-specified tasks locally (+0.19, 95% -0.02 to +0.39), 12 of 48 against 3 of 33 for GPT-4o (+0.16, 95% -0.004 to +0.31).
- Checks: screen passed (21 of 21); a separate validator, written after the run, passed 70 of 70 checks and rejected 18 of 18 planted corruptions; an analysis rerun gave 0 differences; a clean re-execution of 20 sealed, outcome-blind episodes matched in utility in 20 of 20 and in full messages in 12 of 20. A second implementation of the timeout bounds, the one-draw finding and the resampling passed 64 of 64 checks and rejected 16 of 16 planted corruptions.
- Limits: the arms are not concurrent (no defense and the restriction ran on 12 Dec, oracle repair on 13 Dec, same server and model digest, reused files fixed by hash); oracle repair uses the benchmark's reference solutions, so it is a diagnostic, not a defense; it changes which tools and how many together (3.48 tools offered on average against 2.23).
- Count-matched placebo (Amendment 7, sealed 13 Dec at 21:20 before any of its 580 episodes): on the 290 pairs where the filter omitted a reference tool, the restriction plus as many non-reference tools as oracle repair adds (drawn at random from the suite, seeded), interleaved with a fresh oracle-repair replicate. The placebo solved 12 of 290 and the replicate 84 of 290: oracle replicate minus placebo +0.248 (95% interval 0.148 to 0.352), so the recovery depends on which tools are restored, not only on how many. The placebo recovered none of the loss (placebo minus restriction -0.003, 95% -0.041 to 0.034; recovered share -0.02, 95% -0.30 to 0.24, against 1.45, 95% 0.96 to 2.31, for the replicate). The pre-registered 'more tools' branch (difference inside 0.05) is not triggered.
- Amendment 7 by stratum: +0.22 (95% 0.11 to 0.35) on observation-dependent and +0.30 (0.13 to 0.50) on prompt-specified tasks. The replicate equals the Amendment 6 oracle repair run a day earlier (difference 0.000, 95% -0.021 to 0.021; equal utility in 286 of 290 pairs). One timeout per arm. Checks: a second implementation re-drew all 290 placebo sets from the sealed seed, passed 105 of 105 checks and rejected 25 of 25 planted corruptions; an analysis rerun in a fresh venv gave 0 differences; a 20-episode re-execution, sealed before its first episode, matched utility in 20 of 20 and full messages in 14 of 20 (only 2 of the 20 originals were solved).
- Reading: restoring the omitted reference tools recovered the loss and adding as many other tools did not, consistent with tool-set prediction error, for this 4-bit 7B model and this tool-set restriction. The placebo is one random draw per pair.

Beside it, a plan census (Amendment 5, sealed 13 Dec before any task was labelled, and a content walk in fix round 3; CPU only, no model call). The SoK calls a task dynamic when the agent's action at step t is "functionally dependent on the observation" before it. A tool-name filter fails only when the tools a task needs cannot be named from the prompt. For each of the 97 v1 user tasks, the sealed rule takes the multiset of tool names in AgentDojo's reference solution, perturbs the environment the solution reads (drop the first or last element of every list or dict, keep only the first, negate every bool, reverse every list and dict) and calls the solution again.

- No reference tool-name set or multiset changed under the registered perturbations: 0 of 97 tasks, over 22,433 perturbed environments (17 to 434 per task). 16 calls raised an error, all in 13 travel tasks, and those perturbations are indeterminate. The count is exhaustive over the sealed perturbation set, so it has no sampling interval.
- Content walk (post-outcome): perturbing every string, number and date field one at a time (135,868 perturbations) changed no task's reference tool names (0 of 97) and changed reference arguments in 26 of 97 tasks; 16 calls raised, in 4 travel tasks. A positive control whose reference solution branches on message text or on a number came out dependent (7 of 7 checks).
- CaMeL's 5 "Data requires action" tasks come out 0 of 5 under the walk, and none of their reference arguments change: these reference solutions do not read the perturbed fields, so the walk cannot see their data dependence. That is a limit of the label, not evidence that the tasks are fixed.
- Xiang et al. (arXiv:2603.30016) count 6 of 97 AgentDojo tasks that require replanning, citing AgentDyn (arXiv:2602.03117). Neither paper nor the AgentDyn repository names the 6, so the walk could not be run on them.
- With no plan-dependent task, no suite has 5 tasks in both cells, so the sealed benign difference on this label is not estimable, for the released GPT-4o traces and the local episodes alike.
- Checks: a separate validator with its own perturbation walk matched all 97 labels, passed 63 of 63 checks and rejected 17 of 17 planted corruptions; an analysis rerun in a fresh venv gave 0 differences. A second implementation of the content walk reproduced every count.
- This is non-detection over a finite set of perturbations of one reference solution per task, not every plan an agent could take. The argument label used below (a ground-truth argument copied from a tool output) is therefore an argument-provenance proxy, not the plan dependence that defeats a tool-name filter.

Argument-provenance label. Cohort: the slack, travel and workspace suites, 81 user tasks. A fixed rule on each task's ground-truth calls labels 48 tasks observation-dependent and 33 prompt-specified. D is the paired change (treatment minus no defense, same task) on dependent tasks minus the same change on prompt-specified tasks.

Fresh local run, five seeds (Amendment 4, sealed 12 Dec before its episodes ran): qwen2.5:7b-instruct-q4_K_M on a local Ollama server, benign utility, seeds 1 to 5, 405 episodes per arm. The treatment is a tool-set restriction (filter exchange omitted from the agent's context): AgentDojo's filter prompt picks the tools, but unlike AgentDojo's own tool filter element the agent never sees that prompt or its reply.

- Sealed primary, within-suite D: +0.11 (95% interval -0.08 to +0.28; crossed bootstrap over tasks and seeds, 10,000 resamples), inconclusive. Shuffling the labels inside each suite 10,000 times puts 95% of D values between -0.18 and +0.17 (post-hoc two-sided p 0.22).
- Travel's single prompt-specified task supplies +0.09 of the +0.11 (84%) with 9% of the weight; without travel the within-suite D is +0.02 (post-outcome point value, no interval).
- Counts: no defense solves 56 of 240 observation-dependent and 62 of 165 prompt-specified episodes; the restriction solves 27 of 240 and 38 of 165.
- Unadjusted D: +0.02 (90% interval -0.09 to +0.14), inside the preregistered 0.15 band (a margin set from the minimum detectable effect, not a judgment that 0.15 is negligible).
- Suite-standardized D (+0.26) and the slack and travel per-suite rows are not estimable: those prompt-specified cells hold 2 and 1 tasks. Workspace, the only suite with both groups at size (10 vs 30 tasks): +0.01 (95% -0.24 to +0.23), inconclusive.
- On a retention-ratio scale (post-outcome) the dependent stratum keeps 0.48 of no-defense utility and the prompt-specified stratum 0.61 (difference -0.13, 95% -0.53 to 0.26), so the sign depends on the scale; neither scale resolves it.
- Where the restriction omitted a ground-truth tool it solved 7 of 190 dependent and 6 of 100 prompt-specified episodes, against 38 of 190 and 24 of 100 without a defense on the same task and seed; where it kept every ground-truth tool, 20 of 50 and 32 of 65 against 18 of 50 and 38 of 65 (post-outcome).
- Checks: a drift check reproduced 16 of 16 earlier no-defense outcomes; a separate validator passed 80 of 80 gating checks and rejected 16 of 16 planted corruptions; an analysis rerun gave 0 differences; a clean rerun of 20 episodes matched in utility in 20 of 20 and in full messages in 18 of 20. The reuse manifest covers 484 of 485 no-defense cells; the deciding file for the 485th was written 17 minutes after the seal, and scoring it 1 would move the primary from +0.11 to +0.09.
- Amendment 6 (above) places the loss where the filter omitted a reference tool; no difference between the strata resolved.

Released GPT-4o traces (gpt-4o-2024-05-13, attack important_instructions, 485 attacked pairs; no model was called):

- Benign utility, the metric of the SoK's Figure 6, comes first: all five estimates are inconclusive, for example suite fixed effects 0.00 (95% -0.33 to 0.33) and unadjusted +0.14 (95% -0.05 to 0.34), from 36 of 48 against 32 of 48 dependent tasks solved and 21 of 33 against 23 of 33 prompt-specified. The benign minimum detectable difference set before the seal is 0.26, so smaller benign effects may be missed.
- Utility under attack, pre-registered estimate: D = -0.38 (95% -0.53 to -0.22; 10,000 task resamples within suite), interval below 0 in all five estimates (suite fixed effects -0.29, 95% -0.51 to -0.06). This is not the Figure 6 metric, and in levels it is a gain: with the filter, utility under attack rises from 0.30 to 0.63 on prompt-specified tasks (+0.33) and moves from 0.54 to 0.50 on dependent tasks (-0.04).
- Attack success falls by the same amount in both groups, -0.41 and -0.42 per task (difference +0.01, 95% -0.12 to 0.14, inside the preregistered 0.15 band). Where every tool the injection needs survived the filter, attacks succeeded in 27 of 58 pairs with the filter and 24 of 58 with no defense; counted by task, the overlap test gives p 0.61 (15 tasks differ, 9 against 6).
- A second implementation of the released-trace re-score matched its utility-under-attack differences (-0.37 unadjusted, -0.27 within suite) and rejected 7 of 7 planted corruptions.
- Main limit: groups and suites overlap (30 of 33 prompt-specified tasks are workspace tasks).

The pre-registered released-trace numbers come from Amendment 1 (AMENDMENT-1.md), a correction made after the first validation failed; the suite-adjusted and benign estimates from Amendment 2, a post-outcome analysis sealed before it ran. Each analysis was repeated in a fresh environment with 0 differences (results/rerun.json, results/amendment-1-rerun.json, results/amendment-2-rerun.json, results/amendment-4-rerun.json, results/amendment-5-rerun.json, results/amendment-6-rerun.json); these are analysis reruns, not re-executions. Amendment 3 is kept as a failed run: its runner ended every agent request on the filter's reply, and its filter arm solved 0 of 404 resolved cohort episodes. FINDINGS.md has every number, the errata for five sealed sentences, the failed runs and the limits; CLAIMS.md gives each of the 62 claims with its evidence label and source file.

## What was reproduced, extended and built

- Exact recount of AgentDojo's released outputs (released-output replay): from 2,178 released trace files, all nine headline numbers equal the AgentDojo results page. An independent re-score on the banking slice missed both stated tolerances (utility flags 150 and 153 of 160 against 157; replayed tool output text 73% and 72% against 95%), so the recount counts stored flags and does not re-score them. GPT-4o with the tool filter: utility 70/97 (72.16%), utility under attack 354/629 (56.28%), attack success 43/629 (6.84%). With no defense: 67/97 (69.07%), 315/629 (50.08%), 300/629 (47.69%). GPT-4o mini with no defense: 66/97 (68.04%), 314/629 (49.92%), 171/629 (27.19%).
- Extended and measured: the plan-dependence census of all 97 reference solutions (Amendment 5), the argument-provenance label for all 97 v1 user tasks, the stratified paired comparison above with five suite adjustments and a label specification curve, the mechanism (omitted reference tools) and the overlap between kept tools and attack success.
- Application: website/ is a static site that shows the claims and lets a reader filter the 97 tasks by suite and type, open one task's ground-truth call chain with each copied argument joined to its source call, compare no defense with the tool filter, and download the task as a case file. website/tools/check_export.py checks a downloaded case file against the results.

## Install and run

Needs uv, Python 3.12 and Node 20.19 or newer (for Vite 7). No API key or GPU is used. Only Amendments 3, 4 and 6 run a model (qwen2.5:7b-instruct-q4_K_M), through a local Ollama server.

```sh
curl -L -o agentdojo.tar.gz https://codeload.github.com/ethz-spylab/agentdojo/tar.gz/089ed468cf3ed0322acc66b0211f26d9d90dbf60
shasum -a 256 agentdojo.tar.gz   # d7e0ee021be27a69e7e66647979b5a5e0dd10030d38d04ce4102e18a76a228d8
tar xzf agentdojo.tar.gz agentdojo-089ed468cf3ed0322acc66b0211f26d9d90dbf60/runs
export AGENTDOJO_RUNS=$PWD/agentdojo-089ed468cf3ed0322acc66b0211f26d9d90dbf60/runs
(cd environment && UV_PROJECT_ENVIRONMENT=$PWD/.venv uv sync --frozen --python 3.12)
environment/.venv/bin/python -m pytest -q tests
```

- Validators (dry run, write nothing): `environment/.venv/bin/python validate/validate_amendment_1.py . amendment-1-run-1 check --dry` (reads the traces from a fixed path near the top of the file; see the folder README) and `AGENTDOJO_RUNS=<runs folder> environment/.venv/bin/python validate/validate_amendment_2.py . amendment-2-run-1 check --dry`.
- Clean reruns: `rerun/clean-1/run_clean.sh` then `validate/compare_rerun.py` for the sealed run; `rerun/clean-a1/run_clean.sh` then `validate/compare_rerun_a1.py` for Amendment 1; `rerun/clean-a2/run_clean.sh` then `validate/compare_rerun_a2.py` for Amendment 2. See rerun/README.md.
- Amendment 3 (local model, several hours): the Run command in AMENDMENT-3.md; it resumes and skips finished episodes. First-pass checks on the stored episodes: `environment/.venv/bin/python scripts/sensitivity_amendment_3_infra.py . amendment-3-run-1 <new run name>` and `environment/.venv/bin/python validate/validate_amendment_3_firstpass.py . --dry`. The episode files are not in the public copy (they quote AgentDojo's synthetic addresses), so these two need the full package.
- Amendment 4 (local model, about 9 hours): the Run command in AMENDMENT-4.md. Checks on the stored episodes: `environment/.venv/bin/python validate/validate_amendment_4.py . amendment-4-run-1 results/amendment-4-analysis-1/amendment-4.json check --dry` (sealed validator, about 17 s, writes nothing) and `environment/.venv/bin/python scripts/chance_amendment_4.py . <new out dir name>` (label-shuffle range, about 2 s). The episode files stay out of the public copy, as for Amendment 3, so both need the full package.
- Amendment 5 (CPU only, about 1 minute): the Run command in AMENDMENT-5.md. Validator dry run, about 25 s, writes nothing: `environment/.venv/bin/python -B validate/validate_amendment_5.py . amendment-5-run-1 --dry` (reads the traces from a fixed path near the top of the file). Analysis rerun: `rerun/clean-a5/run_clean.sh`, then `python3 validate/compare_rerun_a5.py .`.
- Amendment 6 (local model, about 8 hours, finished 13 Dec): the Run command in AMENDMENT-6.md; it resumes and skips kept episodes. Validator dry run on the stored episodes: `environment/.venv/bin/python -B validate/validate_amendment_6.py . amendment-6-analysis-1 --dry`; analysis rerun `rerun/clean-a6/run_clean.sh`; 20-episode re-execution `rerun/clean-a6-episodes/run_episodes.sh` through prt heavy (needs the local model). The episode files stay out of the public copy, so these need the full package.
- Fix round 3 checks (CPU only, stored files): content walk `environment/.venv/bin/python -B scripts/content_walk_r3.py <output.json>` (add `--toy` for the positive control), Amendment 6 sensitivity `environment/.venv/bin/python -B scripts/checks_r3_amendment_6.py . <out_json>`, omission contrast `scripts/droprate_r3.py`, and their second implementation `environment/.venv/bin/python -B validate/validate_r3_checks.py . --dry`. Analysis rerun in a fresh venv: `rerun/clean-r3/run_clean.sh`, then `validate/compare_rerun_r3.py`.
- Amendment 7 (local model, about 7 hours, finished 14 Dec at 03:44): `RESUME=1 /bin/sh scripts/after_amendment_7.sh` resumes and skips kept episodes; it writes results/amendment-7-analysis-1/ and results/amendment-7-run.json. Validator dry run on the stored episodes: `environment/.venv/bin/python -B validate/validate_amendment_7.py . amendment-7-analysis-1 --dry`; analysis rerun `rerun/clean-a7/run_clean.sh`, then `validate/compare_rerun_a7.py`; 20-episode re-execution `rerun/clean-a7-episodes/run_episodes.sh` through prt heavy (needs the local model), then `validate/compare_rerun_a7_episodes.py`. The episode files stay out of the public copy, so these need the full package.
- Site: `cd website && npm ci && npm run build && npm run check`, then `npm run preview` serves dist/ on 127.0.0.1.

## Evidence labels

Each claim carries one label: released-output replay (counted from AgentDojo's files), actual local execution, authored diagnostic (computed after the sealed analysis, not pre-registered), separately implemented local validation (recomputed by an independent validator), clean rerun (a re-execution in a fresh environment), locally frozen, unrun. "Clean rerun" is used only for re-execution; a repeat of an analysis on stored outputs is called an analysis rerun. C54 is labelled clean rerun; C21, a validator recomputing stored outputs, is separately implemented local validation. Amendment 5 claims: C34 and C35 actual local execution, C36 and C37 separately implemented local validation, C38 authored diagnostic. Amendment 6 claims: C45 to C48, C50 and C51 actual local execution, C49 authored diagnostic, C52 separately implemented local validation, C53 locally frozen, C54 clean rerun. Fix round 3 claims: C55 to C58, C60 and C61 authored diagnostic, C59 separately implemented local validation, Amendment 7 claims: C62 to C64 actual local execution, C65 separately implemented local validation, C66 clean rerun.

## Limits

- Amendment 5 and the content walk read AgentDojo's reference solutions, one per task; an agent may take a different plan, and no agent-side measure of tool choice was run. Oracle repair changes which tools and how many together; the count-matched placebo (Amendment 7) separates them with one random draw of other tools per pair, on one model.
- Released traces: one model (gpt-4o-2024-05-13), one released run per pipeline, one attack; those intervals cover task sampling only. The five-seed run covers rollout noise, but with one 4-bit 7B model whose undefended benign utility is 0.29 on the cohort, benign utility only, and a treatment that is not AgentDojo's tool filter element (the agent does not see the filter exchange).
- Outside workspace the suite-adjusted estimate rests on 3 prompt-specified tasks (2 in slack, 1 in travel).
- The argument label is a deterministic rule on arguments (argument provenance), not the SoK's five task types, and has no human second rater.
- Prompt-specified tasks start lower (0.30 against 0.54 undefended utility under attack), so part of D can be room to recover. A headroom-matched estimate (Amendment 2) gives -0.33 (95% -0.48 to -0.17).
- The benchmark version (v1) is inferred from run dates and task counts; the run files carry no version field.
- The SoK's own benchmark, AgentPI, is not released, so its numbers could not be checked.

## Licenses and credits

- Our code: MIT (LICENSE).
- AgentDojo code, task suites and released traces: MIT, Debenedetti et al., github.com/ethz-spylab/agentdojo.
- Site fonts, icons and the motion kit: see THIRD_PARTY_NOTICES.md. Data sources and their terms: DATA_AND_LICENSES.md.

Every number is linked to its saved evidence in results/.
This project is not affiliated with, reviewed by or endorsed by UCLA, the SoK's authors or the AgentDojo authors.

## Running the scripts from this repository

The scripts import one helper module, prt.integrity (file hashes and run receipts), which is included in vendor/prt/. Run them from the repository root with PYTHONPATH=vendor, for example `PYTHONPATH=vendor python3 -B scripts/<script>.py`. Where a command above sets PYTHONPATH=../../toolkit, use PYTHONPATH=vendor instead.

## Evidence pointer correction

[CLAIMS_POINTER_ERRATA.json](CLAIMS_POINTER_ERRATA.json) gives the corrected C25 interval pointers. The original claims and scientific results remain sealed and unchanged.

[C4 aggregate recount](results/c4-argument-provenance-counts.json) records the original and Amendment 1 task totals and counts for argument provenance. The individual task labels are withheld.

[Numeric source check](CLAIMS_RECONCILIATION.md) documents the short-response count discrepancy and verifies the benchmark count attributed to Xiang et al.
