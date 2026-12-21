# Amendment 2: post-outcome analysis of the released traces

Written 2026-12-12, after the sealed run (results/extension-run-1/), after Amendment 1 and its run (results/amendment-1-run-1/), and after a 10-model review of the public files. Every number from those runs has been seen. This is therefore a post-outcome analysis. Nothing here replaces the sealed or the Amendment 1 result; both stay as reported, and every result of this amendment is labelled post-outcome next to it. PROTOCOL.md and AMENDMENT-1.md are not edited.

## Why

The review found that the Amendment 1 primary D (-0.38, 95% interval -0.53 to -0.22) is an unadjusted contrast that nearly equals a suite contrast. Of the 33 prompt-specified cohort tasks, 30 are workspace; of the 48 observation-dependent tasks, 38 are slack or travel. The suite-stratified bootstrap keeps that imbalance in every resample and does not adjust the point estimate. The undefended baselines also differ between strata, so headroom alone could produce D. It also asked for label checks, an informative comparison for the attack overlap, the exact formula of the mechanism number, and decision rules that cannot overlap.

## The SoK's definition, quoted

From the SoK source (arXiv:2602.10453, sections/7-framework.tex, line 24): "In contrast to static tasks where the execution plan is fully determined by the user prompt, a dynamic task requires the agent's action $a_t$ at step $t$ to be functionally dependent on the observation $o_{t-1}$ retrieved from the environment."

Mapping to the label rule, clause by clause:
- "execution plan ... fully determined by the user prompt": the label checks only the arguments of the ground-truth calls, not which tools are called or in what order. A task can be dynamic in tool choice and still be labelled prompt-specified.
- "action $a_t$ ... functionally dependent on the observation $o_{t-1}$": the "copied" branch (an argument value that occurs in an earlier ground-truth output and not in the prompt) is direct evidence of that dependence. The "computed" branch (a number found in neither) is not: it could be arithmetic on prompt numbers or a constant.
- The rule reads one reference solution per task, so it shows what that solution needs, not what every correct solution needs.

## Analyses (all CPU, no model call)

Inputs: results/amendment-1-run-1/per-task.json and pairs.json, results/labels-a1.json and labels-v1.json, and the released traces at commit 089ed468 (the no-defense security flag of each attacked pair, and the cohort re-score). Runner: scripts/run_amendment_2.py. Cohort: the 81 slack, travel and workspace tasks of PROTOCOL.md. Endpoints: both utility under attack (ua) and no-attack (benign) utility (u0), for every estimand below; benign utility is the metric of the SoK's Figure 6.

1. Suite-adjusted D.
   - Per-suite table: for each suite and stratum, the number of tasks and the mean of no defense, tool filter and their paired change, for ua and u0.
   - The three within-suite contrasts D_s (dependent mean change minus prompt-specified mean change inside suite s).
   - Suite-standardized D: the fixed-weight average of the three D_s with weights 21/81, 20/81 and 40/81 (each suite's share of the cohort).
   - Suite fixed-effects D: the coefficient on the label in an OLS of the paired change on the label and suite indicators. It equals the average of D_s weighted by n_dep n_ps / n per suite.
   - Baseline covariate: the same OLS with the task's no-defense level (none_ua for ua, none_u0 for u0) added.
   - Headroom-matched companion: tasks grouped by suite and no-defense level (for ua: at most 1/3, above 1/3 and at most 2/3, above 2/3; for u0: 0 or 1); D inside each group that holds both strata, averaged with weights equal to the group's dependent count. The matched counts are reported.
   - Intervals for these estimands: percentile bootstrap over user tasks, resampling within each suite-by-label cell so that no cell is ever empty, 10,000 resamples, seed 20261209. The travel prompt-specified cell has 1 task and the slack one 2, so their within-cell variance is not estimable; this is stated next to every adjusted result. The unadjusted protocol D keeps the sealed suite-stratified bootstrap.
2. Label checks.
   - Counts of tasks labelled through copied evidence only, computed evidence only, and both, per suite.
   - D (unadjusted and suite fixed-effects, ua and u0) without the computed-only tasks.
   - Specification curve: the labels rebuilt from the ground-truth calls under 36 matcher settings: minimum string length 3, 5 or 8; numbers count when their absolute value is at least 2, at least 10, or never; the computed branch on or off; the YAML apostrophe fix on or off. Setting (3, 2, on, off) must reproduce labels-v1.json and (3, 2, on, on) labels-a1.json for all 97 tasks, or the run stops. For each setting: dependent count of 97, cohort split, unadjusted and suite fixed-effects D for ua and u0 with intervals.
3. Attack overlap. On the 58 cohort pairs whose injection tools all survived the filter, and on the other 427: the tool filter's and the no-defense attack success, the discordant pairs, the exact McNemar p, and the paired difference with a 95% interval from a bootstrap over user tasks.
4. Mechanism. The formula behind -0.24 is that of scripts/run_extension.py `summarise`: the mean paired change in ua (filter minus no defense) over tasks where the filter dropped a ground-truth tool, minus the same mean over the other tasks, with the suite-stratified bootstrap. This is the paired-change split PROTOCOL.md Secondary measures names. Added: the same split for u0 (15 dropped-tool tasks against 66), the levels in each group, and the suite fixed-effects version.
5. Cohort re-score. Every cohort trace of both pipelines (2 x (81 + 485) = 1,132 files) is replayed against a fresh v1 environment with the task's own checks, as on the banking slice (BASELINE_FIDELITY.md), with Amendment 1's keep rule deciding which recorded calls the filter allowed. Reported: flag agreement per pipeline and flag, the tasks with flips, and D (unadjusted and suite fixed-effects, ua and u0) under the re-scored flags. The stored flags stay the primary data.

## Decision rule for this amendment (mutually exclusive)

Applied in this order to every interval reported here, with margin 0.15 (carried from PROTOCOL.md, where it was set from the minimum detectable effect, not from a judgment of what effect is negligible):
1. Superiority: the 95% interval lies entirely below 0 ("dependent stratum loses more") or entirely above 0 ("prompt-specified stratum loses more").
2. Otherwise equivalence (two one-sided tests at alpha 0.05): the 90% interval lies entirely inside (-0.15, 0.15).
3. Otherwise inconclusive.
A result can fall in exactly one category. The sealed rule of PROTOCOL.md stays the rule for the sealed and Amendment 1 results.

## What a reader should expect, stated before the run

If the stratum effect is a suite effect, the adjusted D values move toward 0 and their intervals widen, mainly because travel and slack hold 1 and 2 prompt-specified tasks; workspace alone was already -0.30 (-0.61 to 0.02) in the Amendment 1 run. No direction is predicted for the label checks.

## Run

`./environment/.venv/bin/python ./scripts/receipt_wrap.py ./results/receipts/amendment-2-run-1.json.gz ./environment/.venv/bin/python ./scripts/run_amendment_2.py . amendment-2-run-1`

The runner refuses to start if results/freeze.json, results/freeze-amendment-1.json or results/freeze-amendment-2.json is broken, or if the output directory exists. Seal: results/freeze-amendment-2.json covers this file and the runner. A failure is kept; a correction would be a new amendment and a new run directory.
