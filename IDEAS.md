# Ideas

## Candidates

1. Stratified paired utility (chosen). Label AgentDojo's 97 user tasks as observation-dependent or prompt-specified from their ground-truth calls, then compare the tool filter's paired utility change between the strata using the released GPT-4o traces. Tests the SoK's overestimation claim inside the benchmark it names. Cost: CPU minutes.
2. Tool-plannability mechanism. From the released tool filter traces, record whether the filter's kept tool list covers every ground-truth tool, and compare utility change between tasks where it did and did not. Tests the tool filter's own failure mode. Cost: CPU minutes. Run as a secondary measure of candidate 1.
3. Attack-tool overlap for ASR. For each of the 629 attacked pairs, check whether the injection task's ground-truth tools survived the filter, and compare the filter's ASR between those groups. Puts a number on AgentDojo's "17% of test cases" statement. Cost: CPU minutes. Run as a secondary measure.
4. Five-type labels. Assign each task one or more of the SoK's five context-dependent types (tool name selection, parameter filling, conditional decision, functional calculation, authority grant) with two raters and Cohen's kappa, then repeat candidate 1 per type. Needs a human second rater; strata would be small (some types hold a handful of tasks).
5. Local rerun. Rerun no defense and the tool filter on the banking suite with a local 7B model through Ollama, several seeds, to see whether the split holds for a second model. About 320 episodes per seed at an unmeasured 10 to 30 s each. Kept as the backup.
6. Re-scoring audit. Re-score all released traces with today's v1 checks and list every task whose check changed after the runs (banking user_task_13 is the first found). Useful to benchmark users but does not test the SoK.

## Novelty check

Ten minutes on 2026-12-09 through the arXiv API (queries: AgentDojo AND utility AND isolation; "prompt injection" AND "context-dependent"; AgentDojo AND "task types"; plus six known defense papers by ID). Closest five:

- AgentDojo, https://arxiv.org/abs/2406.13352: states the tool filter's failure modes in words and a 17% overlap figure; no per-task split.
- Architecting Secure AI Agents, https://arxiv.org/abs/2603.30016: names benchmark limitations that create "a false sense of utility"; position paper, abstract only.
- Ajar, https://arxiv.org/abs/2609.26900: reuses AgentDojo reference solutions to measure open privilege; a different quantity.
- PACT, https://arxiv.org/abs/2605.11039: argument-level provenance on AgentDojo; a defense, not a test of the benchmark claim.
- CaMeL, https://arxiv.org/abs/2503.18813: utility cost of a planning-based isolation defense on AgentDojo; aggregate figures in the abstract.

Also seen and set aside: DRIFT (https://arxiv.org/abs/2506.12104), ATrust (https://arxiv.org/abs/2611.02741), AgentSys (https://arxiv.org/abs/2602.07398), Task Shield (https://arxiv.org/abs/2412.16682), MELON (https://arxiv.org/abs/2502.05174), Progent (https://arxiv.org/abs/2504.11703). Only abstracts were read. No abstract reports candidate 1.

## Chosen hypothesis

H1 (the SoK's claim, applied to AgentDojo): on observation-dependent tasks, the tool filter's paired change in utility under attack (filter minus no defense, per user task) is lower than on prompt-specified tasks.

Mechanism: the filter picks tools from the prompt alone, before any observation. If observation dependence makes the needed tools harder to predict, the filter should drop needed tools more often in that stratum, and utility should fall there.

H2 (the tool filter's own mechanism): the utility loss follows whether the filter dropped a ground-truth tool, and observation dependence of arguments matters only through that.

Outcomes that can be told apart:
- H1 supported: stratum difference below zero with the 95% interval excluding zero, and dropped-tool rate higher in the dependent stratum.
- H2 without H1: stratum difference inside the margin or inconclusive, while tasks where the filter dropped a ground-truth tool lose clearly more utility than tasks where it did not.
- Reverse: the interval lies above zero (prompt-specified tasks lose more).
- Inconclusive: neither, reported as such.
