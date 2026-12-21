# Gap

## Demonstrated

The SoK (arXiv:2602.10453 v1) evaluates 8 defenses plus an undefended baseline on its own 200-sample AgentPI benchmark with one model, GPT-4o-mini, and reports ASR and no-attack utility per attack type (Figure 6) plus time and token cost (Table 5). Its runs have no repeated seeds, no intervals and no per-bar sample counts. On AgentPI the tool filter loses no-attack utility on all five task types (largest drop 0.752 to 0.450 on action switching) and leaves ASR at the baseline level on parameter manipulation (0.450) and reasoning corruption (0.363).

From this and its literature review the SoK claims that existing benchmarks, AgentDojo first among them, "predominantly focus on tasks fully specified by prompts", which "inadvertently favors defenses that isolate or reject contextual inputs, leading to an overestimation of their utility". The SoK does not measure this inside any existing benchmark. AgentPI is not released, so the claim rests on a comparison across two different benchmarks, two different models (GPT-4o-mini on AgentPI; the AgentDojo literature mostly reports GPT-4o) and different task sets.

## Reproducible here

- Not reproducible: AgentPI (no code, no data, paid model).
- Reproducible: AgentDojo's released GPT-4o traces for no defense and the tool filter, all 97 user tasks and 629 attacked pairs, under the attack the SoK also uses as a template attack. The headline counts match the AgentDojo results page exactly (BASELINE_FIDELITY.md). Each user task has ground-truth tool calls, so whether a task's correct actions depend on tool observations can be decided from code, without a model.
- Deterministic label from the ground truth (no outcomes read): 59 of 97 v1 user tasks need at least one tool argument that is absent from the prompt and was either copied from an earlier tool output or computed (58 of 97 before the Amendment 1 label fix of workspace user_task_15). 57 of the 59 carry a copied value; 2 (banking user_task_9 and user_task_11) rest on the computed branch alone (AMENDMENT-2.md). The SoK says existing benchmarks "predominantly focus on tasks fully specified by prompts" and defines a dynamic task as one where the action "at step t" is "functionally dependent on the observation" before it (sections/7-framework.tex line 24). The copied branch is direct evidence of that dependence, the computed branch is not, and the label reads arguments only, not tool choice, so it is not the SoK's five task types. The split is uneven by suite: banking 11/16, slack 19/21, travel 19/20, workspace 10/40.

## Weakness

1. The overestimation claim is untested where it is made. If the tool filter's utility loss is no larger on AgentDojo's plan-dependent tasks (tasks whose needed tools change with the observations) than on its prompt-specified ones, the claim does not hold inside AgentDojo. Current status (13 Dec): that inference is withdrawn. On the argument-provenance label it does not follow, and on the plan-dependence label no AgentDojo v1 reference plan changed under the registered perturbations (0 of 97, FINDINGS.md), so no stratum difference can be computed on it.
2. The SoK's mechanism and the tool filter's mechanism differ. The tool filter fixes the tool set from the prompt but still reads every tool output. It should fail when the needed tool cannot be predicted from the prompt, not when an argument comes from an observation. The AgentDojo paper says this in words ("fails, however, when the list of tools to use cannot be planned in advance") but does not count it per task.
3. One model, one run and no intervals in the SoK; AgentDojo's released runs are also one run per pipeline.
4. The SoK's text and figures disagree in places (READ_COVERAGE.json open questions), and AgentDojo's Table 5 disagrees with its own Table 3 and with its released files on the no-defense ASR.

## Prior work

- AgentDojo (arXiv:2406.13352, Section 4) describes the two failure modes of the tool filter in words and states that the needed tools suffice for the attack in 17% of test cases. It reports no per-task or per-type utility split.
- Xiang et al., "Architecting Secure AI Agents" (arXiv:2603.30016, position paper; Chong Xiang is also an SoK author). Read in full (6 pages). The Introduction says AgentDojo "only contains 6 (out of 97) tasks that require policy update/replanning", citing AgentDyn (arXiv:2602.03117), and Section IV says existing benchmarks cover short tasks of 3 to 4 steps "that can be planned ahead" and "can create a false sense of security and utility". It argues the point and reports no per-task utility change for any defense.
- CaMeL (arXiv:2503.18813). Read Sections 6.1 and 6.3 and Appendix G. It reports CaMeL's own utility per suite and model and sorts Claude 3.5 Sonnet's failures into eight modes (Table 1, Table 14); "Data requires action" covers 5 tasks (workspace 13 and 19, slack 4, 6 and 11), all observation-dependent under this study's label. It does not split the tool filter's paired utility change by task type; the tool filter appears only as an aggregate baseline (Section 6.3, Figure 11: utility and successful attacks per suite with Claude 3.5 Sonnet).
- PACT (arXiv:2605.11039). Read Sections 1, 4.2 and 4.3. It argues that whole-call quarantine "discards many legitimate retrieval-then-act actions" and reports aggregate AgentDojo utility and security for NoDefense, FIDES, CaMeL and PACT over all 97 tasks on five models (Table 2). No tool filter and no per-task split.
- Ajar (arXiv:2609.26900). Read Sections 1 and 6. It measures privilege a defense leaves open, reusing AgentDojo's reference solutions; its tool-name allowlist baseline (each task's required tool names, no argument constraint) is the closest thing to an ideal tool filter, and it reports benign-task completion cost per defense (Section 6.3.2), not split by observation dependence.
- None of the five papers reports the tool filter's paired utility change on AgentDojo split by whether ground-truth arguments come from observations, with or without an attack. The search stops at these five papers plus the SoK, so the claim of newness is limited to them.

## Outcomes

- Useful: an interval for the difference in paired utility change (tool filter minus no defense) between observation-dependent and prompt-specified tasks that excludes zero in either direction, plus the mechanism check (did the filter drop a needed tool) that says why.
- Tie: the interval sits inside the pre-stated margin of plus or minus 0.15. That would say AgentDojo does not show the bias the SoK predicts for this defense, at this resolution. Current status (13 Dec): withdrawn; the argument label is a provenance proxy, so a tie on it says nothing about plan dependence (FINDINGS.md, plan census).
- Failure: the interval is wider than the margin on both sides (inconclusive), or the labels prove unreliable against a second rater. Either is reported as is.
