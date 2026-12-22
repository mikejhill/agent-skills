# Agent Skills

[![CI](https://github.com/mikejhill/agent-skills/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/mikejhill/agent-skills/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

Reusable skills, instructions, agents, and prompts for AI coding assistants that follow the open [Agent Skills](https://agentskills.io) format and work across harnesses (Claude Code, Codex, and any other agent that reads `SKILL.md` folders).

The library is a [SkillSinc](https://github.com/mikejhill/skillsinc) source: SkillSinc converts and distributes each item into every configured harness.

## Structure

| Directory       | Contents                                                     |
| --------------- | ------------------------------------------------------------ |
| `skills/`       | One folder per skill: `SKILL.md`, `README.md`, `INTENT.md`, and optional `references/`, `scripts/`, `assets/` (standards: `skills/agent-skill-standards`) |
| `instructions/` | Always-on instruction files (`<name>.instructions.md`) |
| `agents/`       | Custom agent definitions (`<name>.agent.md`)                 |
| `prompts/`      | Explicit, repeatable prompt files (`<name>.prompt.md`)       |
| `harnesses/<harness>/` | Items for one harness only, in the same kind folders (`skills/`, `instructions/`, `agents/`, `prompts/`); see [Harness-specific items](#harness-specific-items) |
| `plugins/`      | Claude Code plugins, installed from this repository's marketplace instead of SkillSinc; see [Plugins](#plugins) |
| `evals/`        | Behavioral evals for skills (trigger, no-trigger, outcome) and their runner; not distributed. See [Evals](#evals) |

## Usage

With [SkillSinc](https://github.com/mikejhill/skillsinc) 0.5.0 or later, add this repository as a remote source in `~/.config/skillsinc/config.json`. SkillSinc keeps a cached checkout current (one `git ls-remote` per run) and keeps serving the last good copy if GitHub is unreachable:

```jsonc
{
  "version": 1,
  "sources": {
    "public": { "github": "mikejhill/agent-skills" },
  },
  // destinations and routes as usual
}
```

Pin a branch, tag, or commit with `"ref"`, and check the remote less often with `"refresh": "1h"`. See [remote sources](https://github.com/mikejhill/skillsinc/blob/main/docs/guides/configuration.md#remote-sources).

To sync a local clone instead (for example while editing it), use `"path": "~/path/to/agent-skills"`.

### Harness-specific items

Everything at the root is harness-neutral and goes to every harness. An item that only works in, or only applies to, one harness lives under `harnesses/<harness>/` instead, using the same kind folders as the root. `<harness>` is the SkillSinc profile name: `claude`, `codex`, `copilot`, or `vscode`.

| Folder | Holds today |
| --- | --- |
| `harnesses/claude/` | `instructions/claude-file-links`, `instructions/codex-via-cross-harness`, `prompts/codex-*` (the Codex review gate and commands run from Claude Code) |
| `harnesses/codex/` | `instructions/codex-attribution` |

SkillSinc reads only the kind folders at a source's root, so the main source never sees `harnesses/`. Add one source per harness folder and route it to that harness's destination alone. Adding or removing a harness-specific item then needs no configuration change:

Merge this fragment into your config, using your own destination names:

```jsonc
{
  "sources": {
    "public": { "github": "mikejhill/agent-skills" },
    "public-claude": { "github": "mikejhill/agent-skills", "subdirectory": "harnesses/claude" },
    "public-codex": { "github": "mikejhill/agent-skills", "subdirectory": "harnesses/codex" },
  },
  "routes": [
    { "sources": ["public"], "destinations": ["claude", "codex", "copilot", "vscode", "agents"], "allow_lossy": true },
    { "sources": ["public-claude"], "destinations": ["claude"], "allow_lossy": true },
    { "sources": ["public-codex"], "destinations": ["codex"], "allow_lossy": true },
  ],
}
```

With a local clone, use `"path": "~/path/to/agent-skills/harnesses/claude"`. Add a harness source only once its folder exists: a missing folder fails the source.

**Migrating a config that used per-item excludes:**

1. Keep the existing routes for `public`. Add the harness sources and routes beside them, and copy onto them any `disabled` selectors, route excludes, and `profiles` that applied to the moved items.
2. If `public` is pinned with `ref`, give the harness sources the same `ref`, and move all three to a commit that has `harnesses/`. With an older pin, keep the old setup.
3. Remove only the excludes the move made redundant.
4. Before syncing the real destinations, check that each harness item is selected: point a copy of the config at disposable `generic` destinations (one per real destination, same routes), sync it, and look for each item. For Codex, confirm the attribution rule is in the rendered `AGENTS.md` block; a missing instruction there shows as a changed block, not a `delete`.

Limits:

- Routing picks the destination folder, not every harness that reads it. Shared discovery paths:
  - Codex, Copilot CLI, and VS Code all load skills from `~/.agents/skills`, so a skill cannot be isolated to one of them.
  - VS Code also reads `~/.claude/skills` (unless its `chat.agentSkillsLocations` setting turns that off), `~/.copilot/skills`, `~/.copilot/instructions`, `~/.copilot/agents`, and the Claude Code and Copilot CLI user hooks. Skills and hooks under `harnesses/claude/`, and skills, instructions, agents, and hooks under `harnesses/copilot/`, also reach VS Code.
  - Prefer a harness-neutral item and state any harness limit in its README or description.
- Use only the kinds the harness's SkillSinc profile writes (`skillsinc harnesses` on 0.9.0 and later, `skillsinc profiles` on earlier versions): `claude` takes every kind; `codex` takes `instructions`, `agents`, `mcp`; `copilot` takes `skills`, `instructions`, `agents`, `mcp`, `resources`, `hooks`; `vscode` takes `instructions`, `agents`, `prompts`, `mcp`. CI rejects other combinations.
- An item for several harnesses but not all stays at the root and is excluded per route.
- Harness sidecar files inside a neutral skill, such as `agents/openai.yaml`, stay with the skill; they are ignored by other harnesses.

Then preview and apply:

```bash
skillsinc plan
skillsinc sync
skillsinc status   # remote check and error state for each source
```

Without SkillSinc, copy a skill folder into your harness's skills directory (for example `~/.claude/skills/` or `~/.agents/skills/`).

### Plugins

SkillSinc does not distribute plugins, so Claude Code installs them from this repository, which is also a marketplace named `mikejhill`:

```bash
claude plugin marketplace add mikejhill/agent-skills
claude plugin install coordinator-workers@mikejhill
```

| Plugin | What it does |
| --- | --- |
| [coordinator-workers](plugins/coordinator-workers/README.md) | Shows a `project-coordinator` session's workers in the terminal |

## Checks

[CI](.github/workflows/ci.yml) runs on every pull request and on `main`. The `ci-pass` job aggregates the others; it and `pr-title` ([pr-title.yml](.github/workflows/pr-title.yml)) are the required checks for merging.

| Job | What it checks |
| --- | --- |
| Skill format | Every skill (`skills/` and `harnesses/*/skills/`) against the [skills-ref](https://github.com/agentskills/agentskills/tree/main/skills-ref) reference validator and the `agent-skill-standards` checker |
| Code lint | Python (ruff), shell (shellcheck), PowerShell (PSScriptAnalyzer), YAML (yamllint), and workflows (actionlint) |
| Markdown lint | markdownlint-cli2 with [.markdownlint-cli2.jsonc](.markdownlint-cli2.jsonc) |
| Tests | Layout checks for `harnesses/` and always-on instruction scope, eval case-file checks and runner unit tests, skill unit tests and script smoke tests on Linux (Python 3.10 and latest), Windows, and macOS |
| Plugins | `claude plugin validate --strict` on the marketplace and each plugin, which also type-checks mods, and `claude plugin test` |
| Action pins | Every `owner/repo@vN` in a skill doc matches the trusted-actions table (`skills/github-actions/references/actions.md`) |
| Language coverage | Fails when a skill adds a script in a language no job lints or tests (for example Go or TypeScript); add a job for it first |
| PR title | Conventional Commits |

A weekly [Action pins](.github/workflows/action-pins.yml) workflow compares that table with each action's newest release and keeps one `action-pins` issue open while any pin is stale.

Run them locally from the repository root (needs Python 3.11+, Node.js, and PowerShell 7):

```bash
pip install -r .github/ci/requirements.txt -r .github/ci/requirements-test.txt
python .github/ci/check_skills.py   # skills-ref + agent-skill-standards checker on skills/ and harnesses/*/skills/
.github/ci/lint.sh   # ruff, shellcheck, PSScriptAnalyzer, yamllint, actionlint (same as CI)
npx markdownlint-cli2
python -m pytest
claude plugin validate . --strict   # the marketplace; then for each plugin:
claude plugin validate plugins/coordinator-workers --strict
claude plugin test plugins/coordinator-workers
```

## Evals

[evals/](evals/README.md) runs each skill's cases through Claude Code and Codex headless (outcome cases also without the skill, as a comparison) and records scores, whether the skill loaded, and tokens per run. Evals use your own CLI logins, so run them locally before merging a skill change (`python evals/run.py --changed --tier full --allow-unsandboxed`); CI only validates the case files.

## License

[MIT](LICENSE)
