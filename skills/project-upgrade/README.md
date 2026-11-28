# project-upgrade

Brings an existing repository up to your current project baseline and standards, taken from the skills and instructions you have installed. The agent may restructure and rewrite freely, but first pins current behavior with tests and keeps every test passing.

## Use

Runs only when you invoke it by name, optionally with a focus, for example: "Use project-upgrade, leave the release workflow for later."

## Requirements

- Installed skills or instructions that define your project baseline (repository layout, CI, releases, testing, documentation, language standards). Without them, the agent asks what the baseline is.
- The repository's build and test tooling must run in the agent's environment.

## Results

- Characterization tests for code it changes that lacked them, landed before the changes.
- One or more pull requests closing the baseline gaps, merged only under your own merge and review rules.
- A report of the gaps closed, the pull requests, and what still needs you (accounts, secrets, product decisions).

## Harness limits

User-only invocation is enforced in Claude Code and VS Code (`disable-model-invocation`) and in Codex (`agents/openai.yaml`). GitHub Copilot CLI documents no such flag; there, only the description tells the model not to start it on its own.

## Cost

Long-running: full test suites, coverage runs, and several pull requests.
