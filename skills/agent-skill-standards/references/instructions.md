# Instruction files

An instruction file holds always-on rules: it loads into every request, whether or not the task needs it, so every line costs context on every request. Guidance that only some tasks need, such as a language, file type, or tool, belongs in a skill, which loads on demand from its description.

## Format

```markdown
---
name: Short Title
description: One sentence on what these rules govern.
applyTo: "**"
---

# Short Title

- Rule.
- Rule, with the reason in a clause when it is not obvious.
```

| Field | Use |
| --- | --- |
| `name` | Short human-readable title. |
| `description` | One sentence on what the rules govern. Some harnesses use it to decide relevance, so write it like a skill description. |
| `applyTo` | Always `"**"`. Some harnesses need the field to apply the file at all. |

## Rules

- Keep it under about 50 lines, and make every line a rule. Move procedures, examples, and reference material into a skill.
- Do not scope an instruction to file globs. Harnesses treat path conditions inconsistently: some load the file only after a matching file is read, so it misses work that creates those files; others ignore the glob and load the file in every session. If a rule fits only some files or tasks, write it as a skill instead.
- One subject per file. Split a file that mixes, say, commit conventions and temp paths, so each can be routed or dropped alone.
- Write rules that hold everywhere the file is installed. Machine-specific paths, account names, and private hosts belong in a private library or the user's own config.
- A rule for only one harness goes in its own file, named for that harness, and says so in its description. In a library, keep such files in a folder per harness (for example `harnesses/<harness>/instructions/`) so the distribution tool routes the folder to that harness, not each file.
- Do not restate repository-specific facts here; they belong in that repository's `AGENTS.md`.

## Checklist

- [ ] Under about 50 lines, every line a rule.
- [ ] Every rule applies to all work; anything narrower moved to a skill.
- [ ] A `<name>.intent.md` sits beside the file.
