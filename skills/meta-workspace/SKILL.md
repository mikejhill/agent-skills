---
name: meta-workspace
description: >-
  Dated _meta/ folder at the projects root for generated files that belong to no
  project: one-off reports, spreadsheets, exports, notes, specs, scripts. Use
  when saving one with no location named, before creating a projects-root folder
  for it, or when the user names _meta/. Not for a project's own files.
---

# Meta workspace

`<projects-root>/_meta/` is the default home for content an agent generates that is not part of a project's own files: documents, reports, notes, specs, scripts, and supporting files. The projects root is the folder that holds the individual project folders, such as `~/Projects`. The underscore sorts it first without hiding it.

Treat everything here as transient working material. It is dated so the user can see at a glance how stale it is, and it loses relevance quickly. Nothing here is a source of truth: anything that must last moves into the project it concerns.

## Where content goes

1. A location the user named.
2. A clearly more appropriate home, such as a project's own docs, code, or tests when the content ships with that project.
3. Otherwise `_meta/`, even when the content concerns only one project.

Never create a folder at the projects root for this content other than `_meta/` itself, even for a one-off result that is a single file: the projects root holds only projects and `_meta/`. Files that serve only the current task, such as review logs, clones, worktrees, and throwaway trials, follow the user's temporary-file rules, not `scratch/`.

Use the projects root you know: the user's instructions, an existing `_meta/`, or the folder that holds the user's project checkouts. A checkout's parent is only a candidate, because worktrees and review clones often sit in temporary folders; never create `_meta/` there. If the root cannot be established, ask once. If it is not reachable from this session, put the file where the session can deliver it and tell the user.

## Structure

```text
<projects-root>/_meta/
├── README.md   # purpose of _meta/ and a table of its folders
├── files/      # supporting material: downloads, exports, data, images, attachments
├── notes/      # informal working notes: plans, ideas, findings, research, meeting notes
├── reports/    # finished output for reading: status reports, reviews, audits, analyses, comparisons
├── scratch/    # experiments the user wants to revisit across tasks, deletable once finished
├── scripts/    # runnable automation and one-off scripts, often across projects
└── specs/      # designs, requirements, and proposals for work not yet in a project
```

- Pick the folder by what the content is, not which project it concerns. A finished write-up is a report; working thoughts toward it are notes; a script that produced it is a script; its raw data is files.
- If `_meta/` or a folder is missing, create it. Create `README.md` with the table above if it is missing. If it exists, add rows for any missing standard folders and keep existing rows and descriptions.
- Conform to these folders. Add another top-level folder only when content recurs that clearly fits none of them, and add it to the `README.md` table with a one-line purpose.

## Naming

Every file and folder you add under the top-level folders is named `YYYY-MM-DD-<label>`, using today's local date (ISO 8601).

- Label: two to five lowercase-kebab-case words that say what it is about: `2026-11-25-uv-migration-plan.md`, `2026-11-25-pull-all-projects.ps1`.
- The date is the creation date. Keep it when you later edit the item.
- Before creating, check for an item on the same subject. Update it if it is the same piece of work; otherwise choose a more specific label.
- Create new files exclusively, failing if the path exists, because other sessions write here too. On a clash, choose a more specific label.
- Only `_meta/README.md`, the top-level folders themselves, and paths a tool requires are undated.

## Subfolders

Use a subfolder inside a top-level folder when a piece of work has several files, such as a report with its data and charts, or a spec with diagrams. Name the subfolder and every file in it with the same convention, and keep nesting shallow. Inside a dated folder, keep any file or directory path a tool requires unchanged, such as `pyproject.toml` or `src/main/java/`.

```text
reports/2026-11-25-dependency-audit/
├── 2026-11-25-dependency-audit.md
└── 2026-11-25-outdated-packages.csv
```

## Examples

| Request | Location |
| --- | --- |
| Summarize open PRs across my repos | `_meta/reports/2026-11-25-open-pr-summary.md` |
| Plan migrating all projects to uv | `_meta/notes/2026-11-25-uv-migration-plan.md` |
| Spec a CLI tool that has no project yet | `_meta/specs/2026-11-25-backup-cli/` with its files |
| Script that pulls every project | `_meta/scripts/2026-11-25-pull-all-projects.ps1` |
| Prototype a library API the user wants to revisit | `_meta/scratch/2026-11-25-httpx-retry-test/` |
| Spreadsheet totaling a one-off set of expenses | `_meta/reports/2026-11-25-expense-totals.xlsx`, not a new projects-root folder |
| Log, clone, or throwaway trial for the current task only | The task's temp folder, not `_meta/` |
| Add a section to a project's README | The project's README, not `_meta/` |
