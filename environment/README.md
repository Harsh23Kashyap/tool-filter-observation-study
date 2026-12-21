# Environment

Setup on a fresh macOS or Linux machine with uv installed:

1. Get the AgentDojo released runs at commit 089ed468cf3ed0322acc66b0211f26d9d90dbf60:
   `curl -L -o agentdojo.tar.gz https://codeload.github.com/ethz-spylab/agentdojo/tar.gz/089ed468cf3ed0322acc66b0211f26d9d90dbf60`
   Check `shasum -a 256 agentdojo.tar.gz` gives d7e0ee021be27a69e7e66647979b5a5e0dd10030d38d04ce4102e18a76a228d8, then unpack it.
2. Point the code at the runs: `export AGENTDOJO_RUNS=<unpacked dir>/runs`.
3. From this directory: `UV_PROJECT_ENVIRONMENT=$PWD/.venv uv sync --frozen` (Python 3.12, packages from `uv.lock`).
4. Run the tests from the package root: `environment/.venv/bin/python -m pytest -q tests`.

No API key, model or GPU is needed. Unset any provider keys before running; nothing here calls a model.
