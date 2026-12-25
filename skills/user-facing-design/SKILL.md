---
name: user-facing-design
description: >-
  Design rules for anything users see in a GUI or CLI: labels, statuses,
  messages, command output, and layout, plus a product's philosophy and tested
  UX promises. Use when adding or changing a command, screen, or message,
  reviewing UX or wording, or starting a project.
---

# User-Facing Design

Match the work to the request:

- **New project or product direction:** write the philosophy first, then, for a tool with users, the UX contract. Every later decision (scope, architecture, UX, naming) should trace to a principle.
- **New or changed command, screen, or message:** read the philosophy and UX contract if the project has them, then apply the Experience, Visual or CLI, and Interface Text rules. Update the contract if there is one. Do not add these documents to a project that lacks them unless the user asks.

## Philosophy

`docs/design/philosophy.md`, written before implementation and kept current:

1. **Core purpose:** who it is for, the problem, and the one-sentence promise.
2. **Principles:** five to eight, numbered `P1`..., each a short imperative title and two or three sentences on what it means in practice and what it rules out. Include principles for the experience (speed, honesty about limits, safe defaults), not only the code.
3. **Architecture:** the layer or package table and the main flow.
4. **Prior art:** existing tools, what this project takes from each, and why it is still needed.
5. **Out of scope:** what it will not do, so requests can be declined by pointing here.

Revise a principle explicitly, with a decision record, rather than drifting from it.

## UX Contract

For any tool with users, `docs/design/ux-contract.md` lists every promise as a table row:

| ID | Promise | Evidence |
| --- | --- | --- |
| UX-01 | With nothing selected, the window invites the user to add files, and shows how. | `test_empty_window_invites_targets` |

- One observable promise per row, in the user's words. The evidence column names the tests that prove it.
- Add the row and its test in the same change as the behavior. A promise without a test is a bug in the contract.
- Follow the table with a short Visual Design section: theme, type, spacing, color, icon, and interface text rules for this project, including product names and acronyms with fixed casing.

## Experience Rules

- **Answer first:** the result or state leads; detail follows on demand.
- **Never freeze:** long work runs in the background with progress; every blocking call has a timeout.
- **Safe actions:** destructive actions name their target and ask first, with Cancel as the default; risky ones live behind an advanced menu.
- **Every state designed:** empty, loading, success, partial, error (with the reason and a retry), and permission-limited.
- **Keyboard complete:** every main action has a key; focus order is logical.
- **Consistent:** one term per concept, one place per action, platform conventions over invention.
- **Efficient:** fewest steps for the common path; remember the last choice; no confirmations for safe actions.
- **Honest:** say what the tool cannot see or did not do.

## Visual Rules

- Follow the OS light or dark mode, including live changes. Test both.
- One accent color plus neutrals; meet WCAG AA contrast in both themes.
- A small type scale and a spacing scale (for example 4/8/12/16/24); align to it.
- Native or platform-neutral controls and icons; one icon family.
- Capture key screens in both themes in CI so changes are reviewed visually.

## CLI Rules

- Human-readable output by default, `--json` for machines, and stable exit codes documented in `--help`.
- Errors say what failed, why, and what to do next, on stderr.
- Quiet on success unless output is the point; progress only on a terminal.

## Interface Text

Apply casing to every string the product shows, wherever it is defined: inline in a widget, a key binding, a table definition, help text, or a template.

| Casing | Applies to |
| --- | --- |
| Title Case | Window, tab, panel, border, and dialog titles; headings; buttons; menu items; column headers; field and check labels; key-binding descriptions; status labels and status values the product defines (`Ready`, `Missing`) |
| Sentence case | Text that tells the user something, even short and without a period: input placeholders, tooltips, hints, errors, explanations, notifications, empty-state text, progress and result headings (`Loading updates…`, `3 of 5 finished`), and log lines |
| As typed | Data from outside the product: catalog text, package names, versions, paths, key names, quoted commands, module and dotted identifiers |
| Unchanged | Machine output (`--json`, exit codes), flags, config keys, and enum values a script may match |

Decide by asking whether the text names something or tells the user something. A label names a thing, a state, or an action the user picks: Title Case. A message tells the user something: sentence case. Short length or a missing period does not make text a label; an instruction (`Type to…`, `Press…`, `Expect…`) or a statement (`3 of 5 finished`) is a message. Buttons and key-binding descriptions stay Title Case although they start with a verb (`Copy Command`), because they name an action.

- Lowercase articles, conjunctions, and prepositions of four letters or fewer (`per`, `via`, `from`, `with`) unless first or last, or first after a colon. A word that belongs to a phrasal verb is capitalized: `Set Up`, `Sign In`.
- Capitalize both parts of a hyphenated word: `Read-Only`.
- Status tags are not all caps: `Fail`, `Warn`, `Info`, never `FAIL`, `WARN`, `INFO`.
- Acronyms stay uppercase: `OK`, `UAC`, `CLI`, `ID`, `URL`. Product names keep their official casing, even first in a line: `PowerShell`, `WinGet`, `GitHub`, `macOS`.
- A hint names the action: `run 'tool broker install' to install`, not `'tool broker install' adds it`.
- One term per concept: a label and the status line, docs, and help that refer to it use the same words and casing.

| Wrong | Right |
| --- | --- |
| `ok    windows: Windows-11-10.0.26300` | `OK    Windows: Windows-11-10.0.26300` |
| `ok    powershell 5.1: C:\Windows\...\powershell.exe` | `OK    PowerShell 5.1: C:\Windows\...\powershell.exe` |
| `ok    broker: ready (optional; 'tool broker install' adds it)` | `OK    Broker: Ready (optional; run 'tool broker install' to install)` |
| `Config file: found` (check line) | `Config File: Found` |
| `Broker ready: one UAC prompt per run` (status label) | `Broker Ready: One UAC Prompt per Run` |
| `Loading Updates…` (progress sentence) | `Loading updates…` |
| `Type to Search Files (/)` (placeholder) | `Type to search files (/)` |
| `Running 5 Steps · Expect 2 Restarts` (progress heading) | `Running 5 steps · Expect 2 restarts` |
| `All 5 Steps Succeeded` (result) | `All 5 steps succeeded` |

Review rendered output, not only source: run the command or open each screen, and check every label and status word by word against the casing table. When making the change, fix each mismatch and look again before you finish; when asked only to review, report each one. Text snapshot tests make each wording change visible in review; no casing script replaces reading it.
