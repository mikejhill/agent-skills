# Intent

Give every agent, in every harness and repository, one uniform communication style: blunt, concise, analytically rigorous, and consistent in typography.

## Goals

1. Agent output is direct and free of filler, engagement language, and closures.
2. Agents ask questions only for genuinely blocking ambiguity, with specific choices.
3. Typography is consistent across agents and repositories.

## Requirements

- Applies to all work (`applyTo: "**"`); task-specific instructions win on conflict.
- [agent] Core principles: blunt phrasing, no filler, precise references, no engagement language, stop after delivering value.
- Oxford comma in lists of three or more.
- Title Case for titles, headings, and labels, as in "Why Shortcuts Get Lost" (user's example).
  - Lowercase only articles, conjunctions, and short prepositions that are not the first or last word.
  - Split a title with a colon, never a semicolon, as in "Set Brightness: Swap Low" (user's example).
  - Scope stays explicit: sentences, commit messages, and PR titles keep their own conventions, so the rule never recases prose or conflicts with commit conventions.
  - Each rule carries a concrete example, because a bare "use Title Case" gets ignored.
- Title Case applies to text a product shows its users, not only to the agent's own writing (user's ask: "make sure that proper capitalization is used in all cases, including UI elements").
  - Covers labels, buttons, column headers, dialog titles, status values, and CLI check names, as in `ok    broker: ready` -> `OK    Broker: Ready` (user's example).
  - Acronyms uppercase (`OK`) and official product casing (`Windows`, `PowerShell 5.1`), from the same example.
  - Sentences, hints, and errors keep sentence case; data, paths, commands, and identifiers stay as typed.
  - "Anywhere where full sentences are typically used should use sentence case instead of title case." (user, 2026-12-20). Placeholders, tooltips, notifications, and progress text are named because agents read short, period-less text as labels. Buttons stay Title Case.
  - Always-on because a skill covering interface text only loads on design work, not on routine feature work where most labels get written.
- [agent] Questions use the harness's structured ask tool, 2–6 specific choices, a recommended default when there is a basis, and never ask for inferable information.

## Log

- 2026-11-27: [agent] Created this intent file. Added the Title Case rule because agents kept writing titles and headers in sentence case ("Why shortcuts get lost") and splitting labels with semicolons ("Set brightness; swap low").
- 2026-12-09: [agent] Extended Title Case to product text in code. Agents read "labels" as their own prose and kept shipping lowercase CLI and UI labels (`ok    windows: ...`, `broker: ready`). An automated casing checker was considered and rejected by the user: a script cannot tell labels from sentences or data, and would be over-trusted.
- 2026-12-20: [agent] Named placeholders, tooltips, notifications, and progress text in the sentence-case clause after agents put a filter placeholder and progress headings in Title Case.
