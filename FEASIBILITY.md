# Feasibility

Checked 2026-12-09 on the study laptop (Apple M4 Pro, macOS, no GPU used).

## Tools and versions

- uv 0.11.31 (Homebrew), CPython 3.12.13 managed by uv.
- Python packages, pinned in `environment/pyproject.toml` and locked in `environment/uv.lock` (79 packages, with hashes): agentdojo 0.1.35 from PyPI, numpy 2.2.6, pytest 8.4.2.
- No model, no API key and no network access is needed after install. The runner never calls a model.

## Install commands actually used

```
cd environment
uv lock
UV_PROJECT_ENVIRONMENT=$PWD/.venv uv sync --frozen
```

The venv is 156 MB and is not part of the package.

## Pinned inputs

- AgentDojo repository at commit 089ed468cf3ed0322acc66b0211f26d9d90dbf60, codeload tarball sha256 d7e0ee021be27a69e7e66647979b5a5e0dd10030d38d04ce4102e18a76a228d8, unpacked in the shared cache at `cache/src/ethz-spylab__agentdojo` (479 MB, of which `runs/` is 477 MB). MIT license. The runner reads `runs/gpt-4o-2024-05-13/` and `runs/gpt-4o-2024-05-13-tool_filter/`; the path can be changed with the `AGENTDOJO_RUNS` environment variable.
- The PyPI wheel agentdojo 0.1.35 against that commit: `diff -rq` finds five differing files (`agent_pipeline/agent_pipeline.py`, `agent_pipeline/llms/openai_llm.py`, `agent_pipeline/llms/prompting_llm.py`, `ast_utils.py`, `models.py`). None is imported by the re-scorer or the labeler. The task suites, environments, checks and tool runtime are byte-identical.
- Benchmark version v1, chosen from the run date (2024-06-05 on the results page) and the 97-task, 629-pair counts.

## Preflight results

- `pytest tests`: 10 of 10 tests pass (unit tests for the statistics and the labeling rule, a check that v1 has 97 user tasks and 629 pairs, and three runner refusal tests: no seal, broken seal, existing output directory).
- Labeling all 97 user tasks: under a minute of CPU. 58 of 97 observation-dependent. Ground truth for every task ran without a tool error.
- Re-scoring 320 banking files: 6.3 s of user CPU, 40 s wall clock (most of it import time).
- The full extension (81 cohort tasks plus 16 development tasks, two pipelines, five bootstrap seeds of 10,000 resamples for each of several statistics) is estimated at under 10 minutes of CPU. It is run through `prt heavy`.

## Known limits

- Per-pipeline single runs: AgentDojo released one run per pipeline, so the paired difference includes the model's sampling noise. There is no repeated run to separate it.
- Changed checks: banking user_task_13's v1 check changed after the runs (BASELINE_FIDELITY.md). Stored flags are used.
- The five-type labels need a human second rater. That step is not automated here.
