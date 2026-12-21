# Sources

All accessed 2026-12-09. Large files are kept in the shared cache, not in this package.

## Chosen paper

- Peiran Wang, Xinfeng Li, Chong Xiang, Jinghuai Zhang, Ying Li, Lixia Zhang, Xiaofeng Wang, Yuan Tian. "The Landscape of Prompt Injection Threats in LLM Agents: From Taxonomy to Analysis." arXiv:2602.10453 v1, 11 Feb 2026.
  - URL: https://arxiv.org/abs/2602.10453v1
  - PDF sha256: 01b7926b7818cdaaacce3a2a1b7d6e54027abc239d866953c911e81bf58e7635 (22 pages).
  - LaTeX source bundle (https://arxiv.org/e-print/2602.10453v1) sha256: 59a3c9e66d5dc0c45a866297b9c90927f4ded6966acf91853466eef2051c0989.
  - License: arXiv's default non-exclusive distribution license. Quoted here for analysis only; no text or figures are redistributed.
  - Used for: the claims under test, the five context-dependent task types (Table 4), the AgentPI results (Figure 6, Table 5), and the stated limitations. The Figure 6 bar heights were decoded from the vector figure files in the source bundle (`figures/fig-perf-*.pdf`).

## Reproduced component

- Edoardo Debenedetti, Jie Zhang, Mislav Balunovic, Luca Beurer-Kellner, Marc Fischer, Florian Tramèr. "AgentDojo: A Dynamic Environment to Evaluate Prompt Injection Attacks and Defenses for LLM Agents." NeurIPS 2024 Datasets and Benchmarks. arXiv:2406.13352 v3.
  - URL: https://arxiv.org/abs/2406.13352
  - PDF sha256: 349884fffbf43282591c5accffd57bb651632f38e412fe303114941bdd111b05 (26 pages).
  - Used for: reference numbers to compare against (read in the reproduction stage). The chosen paper cites it as [21].
- AgentDojo code and released runs: https://github.com/ethz-spylab/agentdojo
  - Commit 089ed468cf3ed0322acc66b0211f26d9d90dbf60 (head of main on 2026-12-09, from the commits feed).
  - Fetched as the codeload tarball, sha256 d7e0ee021be27a69e7e66647979b5a5e0dd10030d38d04ce4102e18a76a228d8. Package version 0.1.35 in pyproject.toml.
  - License: MIT (LICENSE file read; copyright 2024 Edoardo Debenedetti, Jie Zhang, Mislav Balunovic, Luca Beurer-Kellner, Marc Fischer, and Florian Tramèr). The `runs/` traces are part of the same repository.
  - Used for: the per-task traces of GPT-4o (gpt-4o-2024-05-13) with no defense, tool_filter, spotlighting_with_delimiting, repeat_user_prompt and transformers_pi_detector, plus gpt-4o-mini-2024-07-18 with no defense. Each pipeline has 97 no-attack files and 629 attacked files under the important_instructions attack. The ground-truth tool calls for each user task come from `src/agentdojo/default_suites/v1/*/user_tasks.py`.
- AgentDojo results page, the comparison target for the headline numbers: https://agentdojo.spylab.ai/results/ (to be read in the reproduction stage).

## Identity and authorship checks

- UCLA Samueli faculty page: https://samueli.ucla.edu/people/yuan-tian/ (title, department, email).
- Yuan Tian's homepage: https://www.ytian.info/ (title, research focus, news, publication list).
- First author's homepage: https://whilebug.github.io/ (publication list; advisor).
- arXiv first pages, used to confirm authorship and affiliation for the SELECTION.md candidates: 2611.10026, 2605.26497, 2605.24309, 2605.11360, 2602.18914, 2509.08704, 2408.07362, 2307.01073. Fetched with the export.arxiv.org API and arxiv.org/pdf.

## Artifact availability checks (raw.githubusercontent.com, 2026-12-09)

- https://github.com/WhileBug/MetaPI2: README.md and LICENSE return HTTP 404.
- https://github.com/jzhang538/BadMerging: README.md present; LICENSE, LICENSE.md return HTTP 404.

## Prior work read for the novelty check (12 Dec, arxiv.org/pdf, text by pdftotext, copies in the shared cache)

- Chong Xiang, Drew Zagieboylo, Shaona Ghosh, Sanjay Kariyappa, Kai Greshake, Hanshen Xiao, Chaowei Xiao, G. Edward Suh. "Architecting Secure AI Agents: Perspectives on System-Level Defenses Against Indirect Prompt Injection Attacks." arXiv:2603.30016 v1. Read in full.
- Edoardo Debenedetti et al. "Defeating Prompt Injections by Design" (CaMeL). arXiv:2503.18813 v2. Read Sections 6.1 and 6.3 and Appendix G; Table 14 read from the page 41 image.
- Linfeng Fan et al. "The Granularity Mismatch in Agent Security: Argument-Level Provenance Solves Enforcement and Isolates the LLM Reasoning Bottleneck" (PACT). arXiv:2605.11039 v1. Read Sections 1, 4.2 and 4.3.
- Reshabh K Sharma, Linxi Jiang, Zhiqiang Lin, Shuo Chen. "Ajar: Measuring Open Privilege in Agent Defenses." arXiv:2609.26900 v1. Read Sections 1 and 6.

## Local tools

- poppler (pdftotext, pdfinfo, pdftoppm, pdftocairo) for text extraction, page images and vector figure decoding.
- Python 3 standard library, plus Pillow for page montages.
- Ollama with a cached qwen2.5:7b-instruct-q4_K_M model is present for the backup rerun. Not used at this stage.
