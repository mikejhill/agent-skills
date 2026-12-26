# Intent

Make `<projects-root>/_meta/` the primary home for generated documents, reports, notes, and similar transient content, in a predictable, dated structure outside any single project.

## Goals

1. The meta workspace is used as the primary home for generated documents, reports, notes, and similar types of content, unless there is another clearly more appropriate destination.
2. Content is placed in a specified directory structure, with clear rules for when to use each directory.
3. All added content is consistently dated and labeled.
4. The purpose and intent of the directory and its contents are clear: these files are generally transient in nature and lose relevance quickly over time.

## Requirements

- Use the `<projects-root>/_meta/` directory for notes, documents, scripts, and other generally transient content spanning across projects.
- Directory structure: `files/`, `notes/`, `reports/`, `scratch/`, `scripts/`, `specs/`. Extensible if additional patterns arise, but agents should prefer conformance absent a clear justification.
- Content uses the current ISO-8601 date as a prefix, such as `2026-11-25-<label>`. Labels are concise but meaningful.
- Encourage subdirectories under the top-level directories where useful. They follow the same dating and labeling conventions.
- Not a hidden dot-directory; not scattered at the projects root.
- One-off output never becomes a new projects-root folder; task-only files (review logs, clones, worktrees) go to temp storage, not `scratch/`.

## Log

- 2026-11-10: Imported into the SkillSinc library layout. Requirements above are taken from the existing skill.
- 2026-11-14: The operator confirmed the skill is still in use and must be kept.
- 2026-11-22: [agent] Migrated to the `skill-development` standard. `SKILL.md` cut from 121 to about 40 lines; examples condensed into a table, MUST/MAY lists replaced with rules.
- 2026-11-25: Operator redefined the skill: `_meta/` becomes the primary home for generated content (not only cross-project work), with folders `files/`, `notes/`, `reports/`, `scratch/`, `scripts/`, `specs/`, `YYYY-MM-DD-<label>` names on all content including subdirectories, and an explicit transient purpose. Goals and requirements rewritten from that request.
- 2026-11-25: [agent] Placement order: a user-named location, then a clearly better home (content that ships with a project), then `_meta/`. Dates are creation dates and survive edits; same-subject items are updated rather than duplicated. `_meta/README.md` is the only undated file and lists any added top-level folder. Replaced the lowercase-kebab-only naming and the one-level nesting limit.
- 2026-11-25: [agent] Codex review (gpt-6.2-astra) fixes: the projects root comes from the main checkout, never a worktree folder; tool-required file names (such as `pyproject.toml`) are kept inside dated folders; an existing `_meta/README.md` gains rows for missing standard folders.
- 2026-11-25: [agent] Codex round 2: the projects root must be known (user instructions, an existing `_meta/`, or the folder of project checkouts), not inferred from a checkout parent, which may be a temp review clone; tool-required directory paths are kept too.
- 2026-11-25: [agent] Codex round 4 (final): the skill also loads when the user names `_meta/`; new files are created exclusively; scratch is deletable only once finished. Stopped after four rounds, as with earlier PRs.
- 2026-12-19: [operator] "Claude and Codex have been creating projects in my ~/Projects/ folder too readily over time, including for temporary work which should live under a temp directory of some sort." Example: a projects-root folder holding one spreadsheet for a simple one-off. [agent] The skill never said not to create projects-root folders, and its description did not cover spreadsheets or the moment an agent is about to make such a folder, so it did not load. `scratch/` had also collected dozens of code-review logs that belong in temp storage. Added the rule, widened the description, and added two examples.
- 2026-12-19: [agent] Astra round 1 (gpt-6.3-astra; 3 P2, all fixed): `_meta/` itself is exempt from the projects-root ban; `scratch/` is for experiments the user revisits, throwaway trials go to temp; the description keeps a catch-all for other generated files and excludes a project's own files, after Codex loaded the skill for a README edit and missed a one-off spreadsheet.
- 2026-12-22: [agent] Reviewed against the current standards; no change to the skill. Added an outcome eval: a report across projects lands in `_meta/reports/` with a dated name.
