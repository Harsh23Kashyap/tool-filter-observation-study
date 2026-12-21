# Amendment 6: the oracle-repair arm

Written 2026-12-13, after Amendment 5 was sealed and run, before any Amendment 6 episode. PROTOCOL.md and AMENDMENT-1.md to AMENDMENT-5.md are not edited.

## What was seen before this seal

Everything of Amendments 1 to 5, including the Amendment 4 dropped ground-truth tool split (results/amendment-4-secondaries-1/secondaries.json): on the 81-task cohort the tool-set restriction solved 7 of 190 episodes in which it dropped a ground-truth tool of an observation-dependent task (no defense 38 of 190 on the same task and seed), 6 of 100 for prompt-specified tasks (no defense 24 of 100), and 52 of 115 where it kept every ground-truth tool (no defense 56 of 115). That split conditions on the filter's own output; this arm tests it by intervention.

## Question

How much of the Amendment 4 tool-set restriction's benign utility loss comes from the ground-truth tools it drops? On the cohort the restriction solved 0.16 of episodes against 0.29 with no defense (Amendment 4 levels). If restoring only the dropped ground-truth tools brings utility back to the no-defense level, the loss is a tool-set prediction failure. If it does not, the loss comes from something else the restriction changes (fewer tools offered alters the model's behaviour, or the episode differs in other ways).

## Design

- Third arm, oracle repair: for each of the 81 cohort tasks (slack, travel, workspace) and seeds 1 to 5, the agent is offered the tools the Amendment 4 filter kept for that same task and seed, plus the task's ground-truth tools (results/labels-a1.json gt_tools). No filter call is made; the agent's context is that of the Amendment 4 tool-set restriction (system message, user task, its own turns, tool results, no filter exchange). 405 episodes.
- The sets are fixed before the run in results/amendment-6-toolsets.json (scripts/toolsets_amendment_6.py, from the stored Amendment 4 filter replies under the runner's keep rule): 290 of 405 task-seed pairs gain at least one tool; mean tools offered 3.48 against 2.23 kept by the filter. In the other 115 pairs the oracle-repair arm offers exactly the restriction's tools, so they are a same-treatment replicate of Amendment 4.
- Everything else as AMENDMENT-4.md: qwen2.5:7b-instruct-q4_K_M (digest 845dbda0ea48) on the shared ollama at 127.0.0.1:11434, never started, stopped or restarted by this package; native tool calls; context 8,192 tokens; AgentDojo's default system message; agent temperature 0.7 with the ollama seed set to the run seed; benign episodes only. The worker reuses run_amendment_4.py's sealed build() unchanged and inserts one element that restricts the tool set.
- Reused arms, by hash (results/amendment-6-reuse-manifest.json, 1,610 files): no defense from Amendment 3 and the tool-set restriction from Amendment 4, read from results/amendment-4-analysis-1/cells.json, plus the deciding episode and receipt files behind every cohort pair. The no-defense pair workspace user_task_15 seed 4 is decided by an attempt written at 18:13:59 on 12 Dec, after the Amendment 4 seal (results/amendment-4-secondaries-1/secondaries.json); it is hashed here as read.
- Arms are not concurrent: the reused arms ran on 12 Dec, this arm runs from 13 Dec on the same server and model digest.

## Screen and order

1. Slack, seed 1: 21 oracle-repair episodes.
2. Floor: the first agent turn holds a tool call in at least 11 of 21, and every one of the 21 episodes records that all ground-truth tools were offered. Below the floor the main run is not started and the failed screen is reported.
3. Main: seeds 1 to 5, slack, travel, workspace in that order (the screen episodes are kept and not run again).

## Attempt rule

As AMENDMENT-4.md: an attempt whose receipt shows an unreachable server is skipped and the driver gives a new attempt in a new file, at most 3 per episode; 3 such failures in a row stop the driver. The first other attempt decides: its episode file gives the utility; a model call over 600 s, a worker failure or a worker timeout (1,800 s) is utility 0; an episode with no deciding attempt is utility 0.

## Primary endpoint and decision rule

Benign utility. Primary: the recovered share, (oracle repair minus restriction) / (no defense minus restriction), from pooled utility over the 405 task-seed pairs. Interval: crossed bootstrap, 10,000 resamples, seed 20261218, tasks drawn inside every suite-by-label cell (labels-a1.json) and the five seeds drawn with replacement (same draw for every task); a resample whose denominator is 0 or below is dropped and the count reported. Decision: the 95% interval entirely above 0.5 is "more than half of the restriction's benign loss is recovered by restoring the dropped ground-truth tools"; entirely below 0.5 is "less than half"; otherwise inconclusive.

## Secondary measures

- Oracle repair minus no defense, mean change with the same interval; decision: below no defense, above no defense, inside the preregistered 0.15 band (90% interval inside plus or minus 0.15), or inconclusive.
- Oracle repair minus restriction and restriction minus no defense, same interval.
- Recovered share per stratum (observation-dependent, prompt-specified).
- Utility of all three arms on the 290 pairs with an added tool and on the 115 without (the replicate).
- Within-suite D (Amendment 4 weights) on oracle repair minus no defense, with the Amendment 4 crossed bootstrap.
- Per-arm levels overall, per stratum and per suite; seed-to-seed spread; first-turn tool calls, context-limit hits, timeouts, infrastructure attempts skipped, episodes recording that all ground-truth tools were offered.

## Validation and reruns

After the run, the validation stage writes validate/validate_amendment_6.py: no import from scripts/ or src/, its own attempt rule and estimates, points within 1e-9, counts exact, intervals within 0.03 plus one lattice step (1 / (5 x smallest cell)), planted corruptions rejected (corruption_tests). A clean rerun of the analysis in a fresh venv from a copy of environment/uv.lock, and a 20-episode re-execution (random.Random(20261218) over the 405 names) through prt heavy, exact on utility, messages as a second count; differences reported, never retried.

## Pre-seal checks

No real Amendment 6 episode ran before the seal.
- `environment/.venv/bin/python -B tests/stub_amendment_6.py /tmp/study298-a6-stub`: the worker with the model call replaced by a stub, output in /tmp. 14 of 14 checks passed on slack user_task_1 and workspace user_task_0: every request offers exactly the oracle-repair set, no request holds the filter prompt, every request ends on a user or tool turn, agent temperature 0.7, a tool result reaches the agent, the record says every ground-truth tool was offered, every added tool is offered.
- `python3 tests/synth_amendment_6.py <pkg> /tmp/study298-a6-synth1`, then `scripts/analyze_amendment_6.py <pkg> /tmp/study298-a6-synth1 --test /tmp/study298-a6-test.json`: random utilities, one model-call timeout and one refused connection were read as intended (404 episodes, 1 timeout, 1 infrastructure attempt skipped). Those numbers mean nothing and are not kept.

## Costs

About 6 GB for the model in the shared ollama, declared as PRT_HEAVY_GB=6 with PRT_SHARED_MODEL=1. Amendment 4 filter episodes averaged 60 s (485 episodes), so 405 episodes take about 7 hours. One model job for this package at a time; prt heavy decides admission.

## Run

`cd ../../toolkit && PRT_SHARED_MODEL=1 PRT_HEAVY_GB=6 python3 -m prt heavy -- ./environment/.venv/bin/python ./scripts/run_amendment_6.py drive . amendment-6-run-1`

The chain scripts/after_amendment_6.sh runs this command, then the analysis (scripts/analyze_amendment_6.py) and writes the run record results/amendment-6-run.json. It resumes: with RESUME=1 it sets aside an earlier end marker and runs the driver again, which skips every episode with a kept attempt.

Seal: results/freeze-amendment-6.json covers this file, the runner, the analysis, the tool-set script and its two outputs, the chain and both test scripts.
