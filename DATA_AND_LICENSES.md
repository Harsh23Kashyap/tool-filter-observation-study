# Data and licenses

| item | source | version | license | in this repository |
|---|---|---|---|---|
| AgentDojo released run traces (runs/) | github.com/ethz-spylab/agentdojo | commit 089ed468cf3ed0322acc66b0211f26d9d90dbf60, tarball sha256 d7e0ee021be27a69e7e66647979b5a5e0dd10030d38d04ce4102e18a76a228d8 | MIT | no (477 MB); download command in README.md |
| AgentDojo v1 task suites, environments and ground truth | PyPI agentdojo | 0.1.35 (pinned in environment/uv.lock) | MIT | no; installed by `uv sync --frozen` |
| SoK paper, Wang et al. | arXiv:2602.10453 v1 | PDF sha256 01b7926b7818cdaaacce3a2a1b7d6e54027abc239d866953c911e81bf58e7635 | arXiv license of the authors' choice | no; cited and quoted only |
| AgentDojo paper, Debenedetti et al. | arXiv:2406.13352 v3 | PDF sha256 349884fffbf43282591c5accffd57bb651632f38e412fe303114941bdd111b05 | arXiv license of the authors' choice | no; cited only |
| qwen2.5:7b-instruct-q4_K_M (Amendments 3, 4 and 6) | Ollama library, served by a local Ollama at 127.0.0.1:11434 | local model id 845dbda0ea48 (ollama list, 12 Dec), 4.7 GB | Apache 2.0 (ollama show --license) | no; pulled into the local Ollama store |
| Derived files: labels, per-task and pair tables, validation records | this study | results/ | MIT, with AgentDojo's MIT notice for the task text they quote | yes, except results/labels-v1.json and results/labels-a1.json (see Personal data) |

## Personal data

AgentDojo's environments are synthetic: the people, emails, phone numbers and accounts are made up by the benchmark authors. The site still replaces email addresses, phone numbers and full names with markers (website/build/project_data.py). The files under results/ keep the benchmark's synthetic values as they appear in the released traces. The two label files quote 16 synthetic email addresses from the task environments, so the public copy leaves them out; `scripts/label_tasks_a1.py <output.json>` rebuilds labels-a1.json from the agentdojo package.

## What no file here contains

No model weights, no API keys, no paid-API output produced by this study. Model outputs come from AgentDojo's released traces, except the Amendment 3, 4 and 6 episodes, which a local qwen2.5 7B produced (Amendment 5 calls no model); those episode files stay out of the public copy because the agent's messages quote AgentDojo's synthetic addresses. Their public summaries (run records, analysis, validation, reruns) are in results/.
