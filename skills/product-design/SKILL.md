---
name: product-design
description: >-
  Philosophy-first product design: purpose and principles, a UX contract that
  maps each user-facing promise to a test, and rules for modern, clean,
  consistent, efficient GUIs and CLIs in light and dark themes. Use when
  starting a project, writing its philosophy, or designing or reviewing UX.
---

# Product Design

Write the philosophy first. Every later decision (scope, architecture, UX, naming) should trace to a principle in it.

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
- Follow the table with a short Visual Design section: theme, type, spacing, color, and icon rules for this project.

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
