# Paper selection: Yuan Tian (UCLA)

Checked 2026-12-09. Candidates are papers from 2023 on with Yuan Tian as an author, each confirmed on the paper's own first page (affiliation "UCLA" or "University of California, Los Angeles", with her UCLA address where printed). Artifact checks used raw.githubusercontent.com and the links printed in each PDF, never the GitHub API.

Feasibility gate columns: authorship, open access, artifact (code with a license), data, compute fit (CPU-only Apple laptop, free tools, no paid API), scale (can the effect be shown at a size this laptop allows).

Substance scores: scientific value (30), centrality to her current work (25), headroom for one new result (20), scale invariance (15), application and fit (10).

This study ties to a fixed sentence about the prompt injection SoK, so that paper was considered first and is chosen unless it fails the gate.

## 1. The Landscape of Prompt Injection Threats in LLM Agents: From Taxonomy to Analysis (chosen)

- Venue and year: arXiv preprint 2602.10453 v1, 11 Feb 2026 (USENIX Security 2026 template; no acceptance stated).
- Authors: Peiran Wang (UCLA), Xinfeng Li (NTU), Chong Xiang (NVIDIA), Jinghuai Zhang (UCLA), Ying Li (UCLA), Lixia Zhang (UCLA), Xiaofeng Wang (NTU), Yuan Tian (UCLA). Yuan Tian is last author, 8 of 8.
- Open access: https://arxiv.org/abs/2602.10453 (PDF and LaTeX source).
- Code and license: the paper links no code and no data for its AgentPI benchmark (searched the PDF text, the LaTeX source and the first author's page). Not released as of 2026-12-09.
- Data: AgentPI's 200 samples are not released.
- Gate:
  - Authorship: pass.
  - Access: pass.
  - Artifact: fail for AgentPI itself.
  - Data: fail for AgentPI itself.
  - Compute: the paper's own runs use GPT-4o-mini, a paid API, so they cannot be rerun here.
  - Scale: not applicable to AgentPI.
- Runnable route: the SoK makes a claim about existing benchmarks that can be tested on released data. It says "existing benchmarks [21, 86, 89] predominantly focus on tasks fully specified by prompts. This focus inadvertently favors defenses that isolate or reject contextual inputs, leading to an overestimation of their utility". Reference [21] is AgentDojo (Debenedetti et al., NeurIPS 2024 Datasets and Benchmarks). AgentDojo's repository (https://github.com/ethz-spylab/agentdojo, MIT license, commit 089ed468cf3ed0322acc66b0211f26d9d90dbf60) ships complete per-task traces for GPT-4o with no defense and with four defenses, including the tool filter, an isolating defense the SoK also evaluates. Every trace records utility, security, duration and the full message list. Each user task's ground-truth tool calls are in `src/agentdojo/default_suites/v1/*/user_tasks.py`. Counting those files needs CPU seconds and no API. The gate therefore passes on this route.
- Released-output replay during scouting (a preliminary count; the reproduction stage repeats it formally): GPT-4o with tool_filter, important_instructions attack. Utility without attack 70 of 97 tasks (72.16%), utility under attack 354 of 629 pairs (56.28%), attack success 43 of 629 (6.84%). GPT-4o with no defense: 67/97 (69.07%), 315/629 (50.08%), 300/629 (47.69%).
- Scores:
  - Scientific value 24 of 30: the SoK states a falsifiable claim about benchmark bias.
  - Centrality 23 of 25: agent security is the lab's current line (candidates 2 to 6 are 2026 papers on agents).
  - Headroom 17 of 20: the SoK never measures the claimed overestimation on an existing benchmark.
  - Scale invariance 14 of 15: the released traces are the benchmark's own scale, all 97 tasks and 629 attacked pairs.
  - Application and fit 10 of 10.
  - Total 88 of 100.
- Backup if the released traces prove unusable: a local rerun of no defense against the tool filter on AgentDojo's banking suite through a local open-weight model served by Ollama. The tool filter only needs an OpenAI-compatible client, so it runs against a local endpoint.

## 2. MetaPI: Constructing Prompt Injection Benchmarks from LLM Agent Benchmarks

- Venue and year: NeurIPS 2026 Evaluations and Datasets Track (per the first author's page); arXiv 2611.10026 v1, 5 Nov 2026.
- Authors: Peiran Wang (UCLA), Chong Xiang (NVIDIA), Ying Li (UCLA), Jiaheng Zhang (NUS), Wenjie Qu (UC Berkeley), G. Edward Suh (NVIDIA), Yuan Tian (UCLA). Yuan Tian is last author, 7 of 7.
- Open access: https://arxiv.org/abs/2611.10026.
- Code and license: the PDF links https://github.com/WhileBug/MetaPI2. README.md and LICENSE both returned HTTP 404 from raw.githubusercontent.com on 2026-12-09, so the repository is not public.
- Data: not available.
- Gate:
  - Authorship: pass.
  - Access: pass.
  - Artifact: fail.
  - Data: fail.
  - Compute: unknown.
  - Scale: unknown.
- Scores: value 26, centrality 24, headroom 12, scale 5, fit 9; total 76. Fails the artifact gate.

## 3. Aligning Provenance with Authorization: A Dual-Graph Defense for LLM Agents

- Venue and year: arXiv 2605.26497 v1, 26 May 2026.
- Authors: Peiran Wang (UCLA), Ying Li (UCLA), Yuan Tian (UCLA). Yuan Tian is last author, 3 of 3.
- Open access: https://arxiv.org/abs/2605.26497.
- Code and license: no repository link in the 19-page PDF.
- Data: evaluation on public agent benchmarks per the abstract; no released outputs found.
- Gate:
  - Authorship: pass.
  - Access: pass.
  - Artifact: fail.
  - Data: partial.
  - Compute: a defense around an LLM agent needs model calls, which means a local model rather than the paper's own.
  - Scale: reduced.
- Scores: value 24, centrality 24, headroom 14, scale 6, fit 9; total 77. Fails the artifact gate.

## 4. Reframing LLM Agent Security as an Agent-Human Interaction Problem

- Venue and year: arXiv 2605.24309 v1, 23 May 2026 (position paper).
- Authors: Peiran Wang (UCLA), Ying Li (UCLA), Yuan Tian (UCLA). Yuan Tian is last author, 3 of 3.
- Open access: https://arxiv.org/abs/2605.24309.
- Code and license: none. The study is a tally of 59 papers, 21 production systems and 26 plugins.
- Data: the coding sheet is not released.
- Gate:
  - Authorship: pass.
  - Access: pass.
  - Artifact: fail.
  - Data: fail; the tally could be recoded from public documents, but not reproduced.
  - Compute: pass.
  - Scale: pass.
- Scores: value 18, centrality 22, headroom 10, scale 12, fit 9; total 71.

## 5. Options, Not Clicks: Lattice Refinement for Consent-Driven MCP Authorization

- Venue and year: arXiv 2605.11360 v1, 12 May 2026.
- Authors: Ying Li (UCLA), Yanju Chen (UCSD), Peiran Wang (UCLA), Isaac Khabra (UCLA), Faysal Hossain Shezan (UT Arlington), Yu Feng (UCSB), Yuan Tian (UCLA). Yuan Tian is last author, 7 of 7.
- Open access: https://arxiv.org/abs/2605.11360.
- Code and license: no repository link in the PDF; the only tool link is to Souffle (souffle-lang.github.io).
- Data: not released.
- Gate:
  - Authorship: pass.
  - Access: pass.
  - Artifact: fail.
  - Data: fail.
  - Compute: probably fine (Datalog).
  - Scale: unknown.
- Scores: value 22, centrality 20, headroom 12, scale 6, fit 8; total 68. Fails the artifact gate.

## 6. From Docs to Descriptions: Smell-Aware Evaluation of MCP Server Descriptions

- Venue and year: arXiv 2602.18914 v1, 21 Feb 2026.
- Authors: Peiran Wang (UCLA), Ying Li (UCLA), Yuqiang Sun (NTU), Chengwei Liu (NTU), Yang Liu (NTU), Yuan Tian (UCLA). Yuan Tian is last author, 6 of 6.
- Open access: https://arxiv.org/abs/2602.18914.
- Code and license: artifacts at https://anonymous.4open.science/r/MCP-Description-Smell/ and https://anonymous.4open.science/r/MCPDesc-Standard/. Licenses not determined (the anonymous viewer needs JavaScript; not opened at this stage).
- Data: MCP server descriptions, per the paper.
- Gate:
  - Authorship: pass.
  - Access: pass.
  - Artifact: unknown license; it would stay in private/ if none.
  - Data: likely.
  - Compute: LLM-judged smell scoring would need a local model in place of the paper's.
  - Scale: partial.
- Scores: value 18, centrality 18, headroom 12, scale 9, fit 7; total 64.

## 7. Tight Privacy Audit in One Run

- Venue and year: arXiv 2509.08704 v2, 18 Sep 2026.
- Authors: Zihang Xiang (UCLA), Tianhao Wang (University of Virginia), Hanshen Xiao, Yuan Tian (UCLA), Di Wang (KAUST). Yuan Tian is 4 of 5.
- Open access: https://arxiv.org/abs/2509.08704.
- Code and license: no repository link for the method in the PDF.
- Data: standard image datasets for DP-SGD audits.
- Gate:
  - Authorship: pass.
  - Access: pass.
  - Artifact: fail.
  - Data: pass.
  - Compute: DP-SGD training runs at the paper's scale are GPU-bound; a CPU reimplementation at small scale is possible.
  - Scale: reduced.
- Scores: value 24, centrality 12, headroom 12, scale 7, fit 5; total 60.

## 8. BadMerging: Backdoor Attacks Against Model Merging

- Venue and year: ACM CCS 2024; arXiv 2408.07362 v2.
- Authors: Jinghuai Zhang (UCLA), Jianfeng Chi (Meta), Zheng Li (CISPA), Kunlin Cai (UCLA), Yang Zhang (CISPA), Yuan Tian (UCLA). Yuan Tian is last author, 6 of 6.
- Open access: https://arxiv.org/abs/2408.07362.
- Code and license: https://github.com/jzhang538/BadMerging. README present; LICENSE returned HTTP 404 on 2026-12-09, so the code has no license and could only be used in private/.
- Data: public vision datasets.
- Gate:
  - Authorship: pass.
  - Access: pass.
  - Artifact: no license.
  - Data: pass.
  - Compute: fine-tuning CLIP ViT task models is GPU-bound.
  - Scale: reduced.
- Scores: value 22, centrality 10, headroom 12, scale 6, fit 5; total 55.

## 9. What Distributions are Robust to Indiscriminate Poisoning Attacks for Linear Learners?

- Venue and year: NeurIPS 2023; arXiv 2307.01073 v2.
- Authors: Fnu Suya (UVA), Xiao Zhang (CISPA), Yuan Tian (UCLA), David Evans (UVA). Yuan Tian is 3 of 4.
- Open access: https://arxiv.org/abs/2307.01073.
- Code and license: no repository link found in the 39-page PDF.
- Data: public tabular and image datasets.
- Gate:
  - Authorship: pass.
  - Access: pass.
  - Artifact: fail.
  - Data: pass.
  - Compute: linear learners fit a CPU.
  - Scale: pass.
- Scores: value 20, centrality 8, headroom 12, scale 13, fit 5; total 58.

## Why the chosen paper won

Paper 1 has the highest substance total (88 of 100) and is the only candidate whose central claim can be tested at the benchmark's own scale on this laptop. Candidates 2, 3, 5, 7 and 9 have no public code, and candidate 8 has code without a license and needs a GPU. Candidate 4 has no released data to reproduce. Candidate 6 has unverified licenses and would need an LLM judge.

The SoK's AgentPI benchmark is not released and its runs used a paid API, so the reproduced component is the benchmark the SoK cites and criticizes, AgentDojo, through its released GPT-4o traces. The SoK names five context-dependent task types (tool name selection, parameter filling, conditional decision, functional calculation, authority grant) and claims that prompt-specified benchmarks overestimate the utility of isolating defenses. That claim can be checked task by task inside AgentDojo's 97 user tasks.

Chosen paper: The Landscape of Prompt Injection Threats in LLM Agents: From Taxonomy to Analysis (arXiv:2602.10453 v1).
