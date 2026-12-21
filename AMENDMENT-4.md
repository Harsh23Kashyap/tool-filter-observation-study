# Amendment 4: the tool filter arm again, with the agent's request ending on a user turn

Written 2026-12-12, before any episode of this run. Every number of the released GPT-4o traces, of the sealed run and of Amendments 1 to 3 has been seen, including the failed Amendment 3 filter arm. PROTOCOL.md and AMENDMENT-1.md to AMENDMENT-3.md are not edited.

## Why

In the Amendment 3 run the tool filter solved 0 of 404 cohort episodes. The cause is in the runner, not in the filter: after the filter step, every agent request ended on the filter's own reply, an assistant turn. Ollama treats a final assistant turn as text to continue, and the model ended it at once. In 439 of the 484 filter episodes the first agent call returned at most 1 token; the first agent turn after the filter was empty in 440 and held a tool call in 27. Run under a stub that records requests, the Amendment 3 runner sends exactly such a request (tests/stub_amendment_4.py, last check below). Amendment 3 therefore measured a plumbing failure, and its filter arm says nothing about the tool filter.

## Question

Unchanged from AMENDMENT-3.md: with a local open-weight model in AgentDojo v1, does the tool filter's change in benign utility differ between observation-dependent and prompt-specified tasks inside the same suite?

## Design

- Everything in AMENDMENT-3.md Design stays: qwen2.5:7b-instruct-q4_K_M (digest 845dbda0ea48) on the shared ollama at 127.0.0.1:11434, native tool calls, context 8,192 tokens, AgentDojo's default system message, its TOOL_FILTER_PROMPT and keep rule, the tool-call fallback for an empty filter reply, agent temperature 0.7 with the ollama seed set to the run seed, filter temperature 0, seeds 1 to 5, benign episodes only, labels in results/labels-a1.json.
- The one change: every agent request leaves out the filter prompt and the filter reply. The agent sees the system message, the user's task, its own turns and the tool results, as in the no-defense arm, but only the kept tools. The stored messages keep the filter exchange. This departs from AgentDojo's pipeline, where GPT-4o saw the filter exchange and could continue after it; with ollama that exchange ends the request on an assistant turn.
- A model call that exceeds 600 s ends the episode with utility 0 and is recorded, not retried.
- Only the tool filter arm runs again: 97 tasks by 5 seeds, 485 episodes. The no-defense arm is the Amendment 3 no-defense arm, whose runner path is the same for no defense. Its 472 episode files and 492 receipts that existed at the seal are hashed in results/amendment-4-reuse-manifest.json; the analysis refuses to run if any changed.
- Drift check: banking seed 1 no defense is run again (16 episodes) and its utility compared with Amendment 3's, as a check that the server and model behave as before. It is reported, not analysed.

## Screen and order

1. Banking, seed 1: the 16 filter episodes, then the 16 drift episodes.
2. Floor: the first agent turn after the filter holds a tool call in at least 8 of the 16 filter episodes. In Amendment 3 the no-defense first turn held one in 71 of 80 banking episodes and the filter arm's in 27 of 484. Below the floor the main run is not started and the failed screen is reported.
3. Main: seeds 1 to 5 of slack, travel and workspace (405 filter episodes), then banking seeds 2 to 5 (64).

## Attempt rule (both arms)

Attempts are read in order. An attempt whose receipt shows an unreachable server (connection refused, URLError, remote disconnect, connection reset) is skipped; the driver gives it a new attempt in a new file, at most 3 per episode, and 3 such failures in a row among attempted episodes stop it. The first other attempt decides: its episode file gives the utility; with no episode file, a model call over 600 s (the Amendment 3 receipts that end in "TimeoutError: timed out"), a worker failure or a worker timeout (1,800 s) is utility 0. An episode with no deciding attempt is utility 0 in the primary analysis. Under this rule, the 12 Amendment 3 no-defense travel episodes whose first attempt hit the 600 s limit are utility 0, whatever the Amendment 3 retry pass writes later.

## Primary endpoint, interval and decision rule

As in AMENDMENT-3.md: benign utility; for task t and seed k the paired change is filter minus no defense; a task's change is its mean over the five seeds; the primary estimand is the within-suite D, the average of D_s over slack, travel and workspace with weights n_dep n_ps / n, on the 81-task cohort. Crossed bootstrap, 10,000 resamples, tasks drawn inside every suite-by-label cell and five seeds drawn with replacement (the same seed draw for every task), seed 20261214, 95% and 90% percentile intervals. Decision in order, margin 0.15: the 95% interval entirely below or above 0 is superiority in that direction; otherwise the 90% interval inside (-0.15, 0.15) is equivalence; otherwise inconclusive. With no stratum effect, D is 0; the per-stratum utility levels of both arms are reported next to it as the floor a filter can lose from. The travel and slack prompt-specified cells hold 1 and 2 tasks; workspace (10 against 30) carries most of the weight.

## Secondary measures

- Per-suite table of both arms' benign utility and mean change per stratum; D_s per suite with its crossed interval; unadjusted and suite-standardized D; workspace only; all 97 tasks.
- Sensitivity: the primary with every task-seed pair dropped where either arm has no full episode (a model-call timeout, a failure or an unresolved episode).
- Seed-to-seed spread of each arm's utility and of D.
- Per arm and stratum: episodes whose first agent turn holds a tool call, mean number of tools kept, filter replies taken from tool calls, context-limit hits, model-call timeouts, failures, unresolved episodes, skipped infrastructure attempts.
- The drift check.

## Validation and reruns

- validate/validate_amendment_4.py imports nothing from scripts/ or src/. It reads the episode files and receipts, applies the attempt rule itself and recomputes every estimate with its own code. Points within 1e-9, counts exactly, intervals from its own bootstrap (seed 4242) within 0.03 plus one lattice step 1/(seeds x smallest cell) for single-suite contrasts, each decision from its own interval, then planted corruptions of the result and of the raw table must be rejected.
- Clean rerun of the analysis and the validator in a fresh venv from a copy of environment/uv.lock (rerun/clean-a4/), compared by validate/compare_rerun_a4.py. Every number must match exactly except times.
- 20 filter episodes drawn before the run (rerun/clean-a4-episodes/subset.json, random.Random(20261214) over the 485 names) are run again with the sealed worker in a fresh venv through prt heavy. Tolerance: exact on utility per episode; message equality is reported as a stricter second count. A difference is reported and never retried.

## Pre-seal checks

No real Amendment 4 episode ran before the seal.
- `environment/.venv/bin/python -B tests/stub_amendment_4.py /tmp/study298-a4-stub`: the worker with the model call replaced by a fixed stub, output in /tmp. 17 of 17 checks passed: every agent request ends on a user or tool turn and holds no filter prompt, the agent is offered only the kept tools, the filter request ends on the filter prompt at temperature 0, the stored messages keep the filter exchange, a tool result reaches the agent, the timeout path gives utility 0 with its flag, and the attempt rule calls a stored 600 s read timeout a model failure and a stored connection refusal an infrastructure failure.
- The same stub on the Amendment 3 runner: its agent request after the filter ends on an assistant turn.
- `python3 tests/synth_amendment_4.py /tmp/study298-a4-synth1`, then the analysis with `--test` and the validator with `--dry` on that fake run (random utilities, two model-call timeouts, one episode with three refused connections, one retried once): the validator passed 79 of 79 checks and rejected 16 of 16 planted corruptions. The numbers of that test mean nothing and are not kept.

## Costs

About 6 GB for the model in the shared ollama, declared as PRT_HEAVY_GB=6. Amendment 3's no-defense episodes took 70 s on average (9.4 hours for 485), so the 501 episodes here should take about 8 to 10 hours. The run starts after this package's Amendment 3 model jobs end (one model job per package) and runs detached.

## Run

`cd ../../toolkit && PRT_HEAVY_GB=6 python3 -m prt heavy -- ./environment/.venv/bin/python ./scripts/run_amendment_4.py drive . amendment-4-run-1`

The chain scripts/after_amendment_4.sh waits for the Amendment 3 jobs, then runs this command, the analysis (scripts/analyze_amendment_4.py, written and tested before the seal), the run record results/amendment-4-run.json, the validator, the clean rerun and the 20-episode re-execution.

Seal: results/freeze-amendment-4.json covers this file, the runner, the analysis, the validator, both comparison scripts, the chain, both rerun folders' scripts, lock copies and subset, the two test scripts, results/labels-a1.json and results/amendment-4-reuse-manifest.json.
