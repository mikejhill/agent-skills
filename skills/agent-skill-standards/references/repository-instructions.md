# Repository instructions

`AGENTS.md` at the repository root is the portable file for rules that apply to every task in that repository. Current versions of the major harnesses read it directly, though a harness's own file can take its place.

## AGENTS.md

Plain Markdown, no frontmatter. Include only what an agent cannot infer from the code and would otherwise get wrong:

| Include | Example |
| --- | --- |
| Commands to build, test, lint, and run | `uv run pytest -q`; which checks CI requires |
| Layout that is not obvious | Where generated code lives, which folders are vendored |
| Conventions no tool enforces | Naming, placement, review or merge rules |
| Boundaries | Files never to edit, actions that need the owner |

- Keep it under about 150 lines. Link to longer docs in the repository instead of copying them.
- Do not restate what a formatter, linter, or CI check enforces; name the check.
- Give a fact an agent can check: "handlers live in `src/api/handlers/`", not "keep files organized".
- Do not include personal preferences or rules for all repositories. Those belong in the user's instruction files.
- Commands must work from a fresh clone. Update them in the same change that changes the build.
- In a large repository, add an `AGENTS.md` in a subfolder for rules that apply only there. The nearest file wins, so a subfolder file adds to or overrides the root, without repeating it.

## CLAUDE.md

Claude Code reads `AGENTS.md` itself from version 2.1.277, but only when no `CLAUDE.md` or `CLAUDE.local.md` exists in the working folder or above it. Any such file replaces `AGENTS.md` unless it imports it. So either have no `CLAUDE.md`, or make it a thin pointer:

```markdown
@AGENTS.md
```

- Use the pointer when the repository needs Claude-only rules, or must support older versions. A missing import silently drops every shared rule.
- Add lines below the import only for rules that apply to Claude Code alone.
- Never copy `AGENTS.md` content into it. Two copies drift.
- In a repository that uses the pointer, put one beside each subfolder `AGENTS.md` whose rules Claude Code must follow. The root import loads only the root rules.
- The same pattern applies to any harness that reads its own file name: point it at `AGENTS.md`, plus that harness's deltas.

## Checklist

- [ ] Every line is repository-specific and not inferable from the code or tooling.
- [ ] Commands run from a fresh clone.
- [ ] The repository has no `CLAUDE.md`, and no `CLAUDE.md` or `CLAUDE.local.md` in the working folder or above it hides `AGENTS.md` from Claude Code. Otherwise, each `CLAUDE.md` imports the `AGENTS.md` beside it and holds only Claude-only deltas, including in subfolders whose rules Claude Code must follow.
