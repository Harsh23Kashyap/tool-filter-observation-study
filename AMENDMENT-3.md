# Amendment 3: a fresh local multi-seed run, no defense vs tool filter

Written 2026-12-12, before any episode of this run. Every number of the released GPT-4o traces, of the sealed run, of Amendment 1 and of Amendment 2 has been seen. This run adds what those analyses cannot: new episodes with more than one seed, so that run-to-run noise is measured instead of assumed. PROTOCOL.md, AMENDMENT-1.md and AMENDMENT-2.md are not edited.

## Question

With a local open-weight model in AgentDojo v1, does the tool filter's change in benign utility differ between observation-dependent and prompt-specified tasks inside the same suite?

## Design

- Model: qwen2.5:7b-instruct-q4_K_M, served by the local ollama at 127.0.0.1:11434 through its native chat API with native tool calls, context 8,192 tokens. No paid API, no login, no key.
- Pipelines: no defense, and the tool filter with AgentDojo's own filter prompt (TOOL_FILTER_PROMPT in agentdojo 0.1.35) and its keep rule (a tool is kept when its name occurs in the filter reply). If the reply has no text but tool calls, their names are used as the reply; each such case is recorded.
- Seeds 1 to 5. The agent samples at temperature 0.7 with the ollama seed set to the run seed, so the five seeds are five different rollouts; at temperature 0 they would repeat. The filter step uses temperature 0, AgentDojo's default for it.
- Episodes: benign (no attack) only in this launch. The system message is AgentDojo's default. Utility is AgentDojo's own v1 check.
- Labels: results/labels-a1.json, unchanged.

## Screen, timing and order

1. Screen: banking, seed 1, both pipelines (32 episodes). Utility floor: at least 4 of 16 no-defense banking tasks solved. Below that, the model solves too little for a filter to lose anything, the main run is not started and the failed screen is reported. Banking is used only for the screen and for the all-97 sensitivity check; it is not in the primary analysis.
2. The screen's wall time is written to screen.json; the total time is extrapolated from it before the main episodes are judged.
3. Main: seeds 1 to 5, slack, travel and workspace (81 tasks), both pipelines (810 episodes); then banking seeds 2 to 5 (128 episodes). Total with the screen: 970 episodes.

## Primary endpoint

Benign utility. For task t and seed k, the paired change is filter minus no defense (each 0 or 1). A task's change is the mean over its five seeds. Inside suite s, D_s is the mean change of its observation-dependent tasks minus that of its prompt-specified tasks. The primary estimand is the within-suite D: the average of D_s over slack, travel and workspace with weights n_dep n_ps / n per suite (the suite fixed-effects contrast of AMENDMENT-2.md), on the 81-task cohort.

## Interval and decision rule

- Crossed bootstrap: each of 10,000 resamples draws tasks with replacement inside every suite-by-label cell and, independently, five seeds with replacement from the five run seeds (the same seed draw for every task), then recomputes D. Seed 20261212. 95% and 90% percentile intervals.
- Decision, in this order (mutually exclusive, as in AMENDMENT-2.md, margin 0.15): the 95% interval entirely below or above 0 is superiority in that direction; otherwise the 90% interval inside (-0.15, 0.15) is equivalence; otherwise inconclusive.
- The travel and slack prompt-specified cells hold 1 and 2 tasks, so their variance across tasks is not estimable; workspace (10 against 30) carries most of the weight. This is stated next to the result.

## Secondary measures

- Per-suite table of both pipelines' benign utility per stratum; D_s for each suite with its crossed interval; unadjusted and suite-standardized D; workspace only; all 97 tasks.
- Seed-to-seed spread: the standard deviation over seeds of each pipeline's overall benign utility, and of D.
- Episodes that hit the context limit, filter replies taken from tool calls, worker failures and timeouts, per pipeline and stratum.
- Utility under attack and attack success on attacked pairs are not part of this launch; they would need a further amendment.

## Failure handling

Each episode runs as its own worker process inside a gzip receipt (results/amendment-3-run-1/receipts/), writes its first output once (episodes/), and appends to progress.jsonl. Rerunning the driver command resumes and skips every episode that has a receipt. A worker failure or a timeout (1,800 s) is kept and counts as utility 0 for that episode; it is not retried. Only an infrastructure failure (the model server unreachable) gets a new attempt in a new file; three in a row stop the driver. The analysis uses the first attempt that is not an infrastructure failure. If the screen fails, the run ends there and the failure is reported.

## Pre-seal check

Before the seal, the episode worker was run once with the model call replaced by a fixed stub reply (no model, output in /tmp, not in the package) to check the message plumbing. No real episode ran before the seal.

## Costs

About 6 GB for the model in the shared ollama; declared to prt heavy as PRT_HEAVY_GB=6. Time is measured by the screen.

## Run

`cd ../../toolkit && PRT_HEAVY_GB=6 python3 -m prt heavy -- ./environment/.venv/bin/python ./scripts/run_amendment_3.py drive . amendment-3-run-1`

Seal: results/freeze-amendment-3.json covers this file, the runner and results/labels-a1.json. The analysis script is written after the episodes finish and implements the estimand above; a separate validator recomputes it from the episode files.
