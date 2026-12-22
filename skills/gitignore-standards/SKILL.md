---
name: gitignore-standards
description: >-
  Standard layout for .gitignore files: the base template, unaltered
  github/gitignore templates, then one project-specific section. Use when
  creating, updating, reviewing, or refactoring any .gitignore.
---

# Gitignore standards

Every `.gitignore` has three section groups, in this order, separated by one blank line:

```gitignore
### Base Template
<assets/base.gitignore, copied unaltered>

### <Name> Template
<a github/gitignore template, copied unaltered>

### Project-Specific Rules
<everything this project adds or overrides>
```

## Rules

- Copy [base.gitignore](assets/base.gitignore) verbatim, including its `### Base Template` heading.
- Add one section per template from [github/gitignore](https://github.com/github/gitignore) (for example `Python`, `Node`, `Terraform`), headed `### <Name> Template`. Fetch the current upstream text from `https://raw.githubusercontent.com/github/gitignore/main/<Name>.gitignore` (some live under `Global/` or `community/`) and do not edit it. Omit templates the project does not need. If a template cannot be fetched, tell the user, and never write one from memory: keep a section that is already there unchanged, and leave out only a new one.
- Put every custom pattern, override, and re-include (`!pattern`) in the single `### Project-Specific Rules` section, last. Comment non-obvious patterns.
- Add no other section types.
- When updating an existing file, move stray custom lines into Project-Specific Rules, and replace edited template copies with the upstream text. Carry every local edit over: an added pattern becomes a project rule, a deliberately removed one becomes a re-include (`!pattern`), and a removed re-include (`!.env.example`) becomes an exclusion (`.env.example`). The last match wins, so repeat after a re-include any other rule it would undo (`!*.log`, then `debug.log`), and compare overlapping paths before and after with `git check-ignore -v --no-index <paths>`. Drop a line only when another section already covers it.

## Checklist

- [ ] Order: Base, then templates, then Project-Specific Rules.
- [ ] Base and template sections match their sources exactly.
- [ ] Exactly one Project-Specific Rules section.
- [ ] One blank line between sections.
- [ ] For an existing file, `git status --ignored --short` before and after differs only where intended. New templates can ignore files the project keeps.
- [ ] `git ls-files -ci --exclude-standard` lists no tracked file that the rules now ignore. Report any; do not untrack it unasked.
