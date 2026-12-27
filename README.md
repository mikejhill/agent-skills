# Agent Skills

[![CI](https://github.com/mikejhill/agent-skills/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/mikejhill/agent-skills/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

Reusable skills, instructions, agents, and prompts for AI coding assistants that follow the open [Agent Skills](https://agentskills.io) format and work across harnesses (Claude Code, Codex, and any other agent that reads `SKILL.md` folders).

The library is a [SkillSinc](https://github.com/mikejhill/skillsinc) source: SkillSinc distributes the items to each harness you configure.

## Structure

| Directory       | Contents                                                     |
| --------------- | ------------------------------------------------------------ |
| `skills/`       | One folder per skill: `SKILL.md`, `README.md`, `INTENT.md`, and optional `references/`, `scripts/`, `assets/` (standards: `skills/agent-skill-standards`) |
| `instructions/` | Always-on instruction files (`<name>.instructions.md`) |
| `agents/`       | Custom agent definitions (`<name>.agent.md`)                 |
| `prompts/`      | Explicit, repeatable prompt files (`<name>.prompt.md`)       |
| `hooks/`, `mcp/`, `resources/` | Hooks (`<name>.json`), MCP servers (`<name>.json`), and reference files (`<name>.md`). None at the root today |
| `harnesses/<harness>/` | Items for one harness only, in the same kind folders; see [Harness-specific items](#harness-specific-items) |
| `plugins/`      | Claude Code plugins; see [Plugins](#plugins) |
| `evals/`        | Behavioral evals for skills (trigger, no-trigger, outcome) and their runner; not distributed. See [Evals](#evals) |

## Usage

With [SkillSinc](https://github.com/mikejhill/skillsinc), add this repository as a source in its configuration file:

```jsonc
{
  "version": 1,
  "sources": {
    "public": { "github": "mikejhill/agent-skills" },
  },
  // destinations and routes as usual
}
```

For pinning, refresh, and failures, see [remote sources](https://github.com/mikejhill/skillsinc/blob/main/docs/guides/configuration.md#remote-sources).

To sync a local clone instead (for example while editing it), use `"path": "~/path/to/agent-skills"`.

### Harness-specific items

Everything at the root is harness-neutral and goes to every harness. An item that only works in, or only applies to, one harness lives under `harnesses/<harness>/` instead, using the same kind folders as the root. `<harness>` is the name of the harness's [SkillSinc profile](https://github.com/mikejhill/skillsinc/blob/main/docs/guides/harness-profiles.md), such as `claude`.

| Folder | Holds today |
| --- | --- |
| `harnesses/claude/` | `instructions/claude-file-links`, `instructions/codex-via-cross-harness`, `prompts/codex-*` (the Codex review gate and commands run from Claude Code) |
| `harnesses/codex/` | `instructions/codex-attribution` |

Add one source per harness folder, beside the main source, and route it to that harness's destination alone. Adding or removing a harness-specific item then needs no configuration change:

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

With a local clone, use `"path": "~/path/to/agent-skills/harnesses/claude"`. Add a source only for a harness folder that exists.

Limits:

- Routing picks the destination folder, not every harness that reads it. Some harnesses also read another harness's folders, so a skill cannot always be isolated to one harness. Prefer a harness-neutral item and state any harness limit in its README or description. For the folders each harness reads, see [harness profiles](https://github.com/mikejhill/skillsinc/blob/main/docs/guides/harness-profiles.md).
- Use only the kinds that the harness's profile supports. `skillsinc harnesses` lists them, and CI fails when SkillSinc would skip an item.
- An item for several harnesses but not all stays at the root and is excluded per route.
- Harness sidecar files inside a neutral skill, such as `agents/openai.yaml`, stay with the skill; they are ignored by other harnesses.

Then preview and apply:

```bash
skillsinc plan
skillsinc sync
skillsinc status
```

Without SkillSinc, copy a skill folder into your harness's skills directory (for example `~/.claude/skills/` or `~/.agents/skills/`).

### Plugins

With SkillSinc, see [copy whole plugins](https://github.com/mikejhill/skillsinc/blob/main/docs/guides/configuration.md#copy-whole-plugins). Without it, install them from this repository, which is also a Claude Code marketplace named `mikejhill`:

```bash
claude plugin marketplace add mikejhill/agent-skills
claude plugin install coordinator-workers@mikejhill
```

| Plugin | What it does |
| --- | --- |
| [coordinator-workers](plugins/coordinator-workers/README.md) | Shows a `project-coordinator` session's workers in the terminal and VS Code, and compacts an idle coordinator before its prompt cache expires |
| `agent-skills` | The skills that work without your own machine, for claude.ai; see [Claude.ai](#claudeai) |

### Claude.ai

SkillSinc writes to folders, which claude.ai does not have. The `agent-skills` plugin covers it from the same `skills/` folder, for chat, Cowork, and cloud sessions:

1. On each machine that SkillSinc covers, set `"syncClaudeAiPlugins": false` in `~/.claude/settings.json`. Otherwise Claude Code also downloads the plugins of your claude.ai account, and every skill appears twice. This setting turns off all plugins synced from the account, not only this one.
2. In claude.ai, open **Customize > Plugins > Add > Add marketplace** and enter `mikejhill/agent-skills`.
3. Turn on **Sync automatically** for the marketplace, so merged changes arrive without another step.
4. Install **Agent Skills**.

The plugin has no `version`, so every commit counts as an update. Skills appear with the plugin's name in front, such as `agent-skills:html-report`.

Skills that need your own machine are left out:

| Skill | Needs |
| --- | --- |
| `browser-control` | Your running browser |
| `cross-harness` | Another agent's CLI, installed and signed in |
| `meta-workspace` | Your projects folder |
| `project-coordinator` | Local worker sessions |

A new skill goes either in the plugin's `skills` list in [marketplace.json](.claude-plugin/marketplace.json) or in this table. CI fails when it is in neither or in both.

## Checks

[CI](.github/workflows/ci.yml) runs on every pull request and on `main`. The `ci-pass` job aggregates the others; it and `pr-title` ([pr-title.yml](.github/workflows/pr-title.yml)) are the required checks for merging.

| Job | What it checks |
| --- | --- |
| Skill format | Every skill (`skills/` and `harnesses/*/skills/`) against the [skills-ref](https://github.com/agentskills/agentskills/tree/main/skills-ref) reference validator and the `agent-skill-standards` checker |
| Code lint | Python (ruff), shell (shellcheck), PowerShell (PSScriptAnalyzer), YAML (yamllint), and workflows (actionlint) |
| Markdown lint | markdownlint-cli2 with [.markdownlint-cli2.jsonc](.markdownlint-cli2.jsonc) |
| Tests | Layout checks for `harnesses/` (with a pinned SkillSinc), always-on instruction scope, and the claude.ai skill list, eval case-file checks and runner unit tests, skill unit tests and script smoke tests on Linux (Python 3.10 and latest), Windows, and macOS |
| Plugins | `claude plugin validate --strict` on the marketplace and each plugin, which also type-checks mods, and `claude plugin test` |
| Action pins | Every `owner/repo@vN` in a skill doc matches the trusted-actions table (`skills/github-actions/references/actions.md`) |
| Language coverage | Fails when a skill adds a script in a language no job lints or tests (for example Go or TypeScript); add a job for it first |
| PR title | Conventional Commits |

A weekly [Action pins](.github/workflows/action-pins.yml) workflow compares that table with each action's newest release and keeps one `action-pins` issue open while any pin is stale.

Run them locally from the repository root (needs Python 3.12+, Node.js, and PowerShell 7):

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
