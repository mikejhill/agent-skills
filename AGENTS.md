# Agent Instructions

This repository is a feature library for other workspaces, not a project workspace. Items here are not active in this repository; SkillSinc distributes them.

## Placement

| Feature type       | Location                   | File pattern                      |
| ------------------ | -------------------------- | --------------------------------- |
| Skills             | `skills/<name>/`           | `SKILL.md`, `README.md`, `INTENT.md` (see `agent-skill-standards`) |
| Instructions       | `instructions/`            | `<name>.instructions.md`          |
| Agents             | `agents/`                  | `<name>.agent.md`                 |
| Prompts            | `prompts/`                 | `<name>.prompt.md`                |
| Hooks              | `hooks/`                   | `<name>.json`                     |
| MCP servers        | `mcp/`                     | `<name>.json`                     |
| Resources          | `resources/`               | `<name>.md`                       |
| One-harness items  | `harnesses/<harness>/<kind>/` | Same as the root kind folder   |
| Claude Code plugins | `plugins/<name>/`         | `.claude-plugin/plugin.json`, `README.md`, `INTENT.md`, and an entry in `.claude-plugin/marketplace.json` (see `agent-plugins`) |
| Intent files       | Alongside the feature      | `INTENT.md` or `<name>.intent.md` (see `agent-skill-standards`) |

## Rules

- Names are lowercase and hyphen-separated.
- Content is harness-neutral: no tool names, invocation syntax (`#tool:`, `#file:`), or paths specific to one harness. Use the portable Agent Skills format.
- An item that only works in or applies to one harness goes under `harnesses/<harness>/` (`<harness>` is a SkillSinc profile name, such as `claude`), never at the root with a routing exclude. Use only kinds that the profile supports; CI checks this with SkillSinc. Its description or intent file says which harness it is for. See the README's Harness-specific items section.
- A new, renamed, or removed skill in `skills/` also changes either the `agent-skills` entry in `.claude-plugin/marketplace.json` or the README's table of skills left out of claude.ai. That entry's plugin folder is `skills/` itself, so it has no folder in `plugins/`, no `plugin.json`, and no `version`. No skill may contain a `.claude-plugin/plugin.json`, because claude.ai then skips the plugin.
- Do not state what SkillSinc supports, converts, refuses, or does per version. Link to [its documentation](https://github.com/mikejhill/skillsinc#documentation) instead. How to configure this library, and dated history in intent files, are fine.
- Content must be public-safe: no credentials, private hostnames, personal account data, or machine-specific absolute paths. Personal or private items belong in the separate private library.
- Run the checks in the README's Checks section before committing. CI runs the same checks, and `main` requires `ci-pass` and `pr-title`.
- Merge a pull request only after `ci-pass` and `pr-title` are green on its latest commit. Prefer auto-merge. The owner's ruleset bypass is for the owner to use explicitly; agents never use it.
- A change to a skill adds or updates its eval cases in `evals/skills/<skill>/`. Evals execute the branch's runner, scaffold and grader scripts, and skill on your machine with your logins, so review those changes first and never run evals on a branch you do not trust. Before merging, run `python evals/run.py --changed --tier full --allow-unsandboxed` locally, put the summary table in the pull request, and commit the baseline (`--update-baseline`) when results hold or improve. See `evals/README.md`.
- After changes, run `skillsinc plan` and review the result before `skillsinc sync`.
