# Intent

Make every project start from a written philosophy and give users a modern, clean, consistent, and efficient experience whose promises are tested.

## Goals

1. A robust, foundational philosophy exists before implementation, and decisions trace back to it.
2. Every user-facing promise is written down and proven by a test.
3. Interfaces are modern, clean, consistent, and efficient, in light and dark themes.

## Requirements

- "Philosophy: Start with this. Ensure that a robust and foundational philosophy is established for this project before proceeding."
- "Design: Embed a design and UX methodology into our philosophy. Ensure that a modern, clean, consistent, and efficient experience is offered to the user."
- "Design methodology: Modern, clean, consistent, efficient."
- "Make sure that proper capitalization is used in all cases, including UI elements. Many of these should use Title Case. Some should not."
  - Title Case for labels, titles, buttons, headers, and status values; sentence case for sentences; data and identifiers as typed; machine output unchanged.
  - Acronyms uppercase and official product casing, from the user's example: `ok`, `windows`, `powershell 5.1`, `broker: ready (optional; ... adds it)` -> `OK`, `Windows`, `PowerShell 5.1`, `Broker: Ready (optional; run ... to install)`.
  - "Anywhere where full sentences are typically used should use sentence case instead of title case." (2026-12-20)
  - The test is whether text names something (label: Title Case) or tells the user something (message: sentence case). Placeholders, tooltips, notifications, and progress and result headings are messages even when short and without a period. Buttons and key hints stay Title Case: they name an action.
  - Rules apply wherever the string is defined. Requiring one strings module was rejected: many frameworks declare labels inline (key bindings, table definitions, CLI help, templates).
  - Verification is reading rendered output in review. An automated casing checker was rejected: it cannot tell labels from sentences or data, and would be over-trusted.
- Applies to GUIs, CLIs, and services alike. Code structure, branding assets, and test mechanics are out of scope.

## Log

- 2026-11-28: Created from the owner's project prompts and the philosophy and UX contract documents in recent projects.
- 2026-12-09: [agent] Added Interface Text casing rules after agents shipped lowercase CLI and UI labels in a project built with this skill.
- 2026-12-20: [agent] Named placeholders, tooltips, notifications, empty-state text, progress and result headings, and log lines as sentence case, and added the names-or-tells question. Agents had put a filter placeholder, progress headings, and a toolbar hint in Title Case because the rule named only hints, errors, explanations, and progress.
- 2026-12-22: [agent] Reviewed for the owner's request to refine every skill. The description led with philosophy, so an agent adding a command to a CLI did not load the skill (`cli-doctor-labels` fired 0 of 3 on Claude); it now leads with what users see. Said when the philosophy and UX contract documents apply, so a small interface change does not create them.
- 2026-12-22: [operator] Chose to rename `product-design` to `user-facing-design`. [agent] Codex shows the model only skill names by default, and the old name did not suggest a CLI command: `cli-doctor-labels` loaded it in 0 of 5 Codex runs, and in 4 of 5 with the new name. `ux-and-product-design` stayed at 0; `interface-and-wording-design` reached 5 but also loaded once for a variable rename. Added the `project-philosophy` eval, because the new name says less about that part.
- 2026-12-25: [agent] The `casing-judge` rubric now states the lowercase rule for short prepositions; the judge had failed the correct label `Git on PATH`. Measured on Codex with the skill installed outside the workspace, 9 runs per case: `cli-doctor-labels`, `project-philosophy`, and `review-cli-labels` loaded the skill in 0 of 27 runs with descriptions hidden (the Codex default) and 27 of 27 with them shown. `sync-panel-messages` loaded it in 9 of 9 with them hidden.
- 2026-12-25: [agent] Made the last review step concrete and added a two-word label example. In 4 of 12 Claude runs of `cli-doctor-labels` the agent printed one wrongly cased label (`Cache folder`, `git`), saw it in the output, and finished without fixing it.
- 2026-12-25: [agent] Said that status tags are not all caps, and the `casing-judge` rubric now says so too. After the change above, no Claude run of `cli-doctor-labels` printed `Cache folder` or `git`, but 6 of 9 printed tags such as `FAIL` and `INFO` (1 of 9 before).
