# Intent

Bring an existing repository up to the user's current project baseline and standards in one run, with full latitude to restructure and rewrite, while keeping its functional behavior unchanged.

## Goals

1. A stored, reusable form of the upgrade prompt, so the user invokes it in any repository instead of copying and pasting it.
2. "Reduce the controls on this. Give agents agency. Allow them to rewrite code for style, for example."
3. "Agents must ensure that functional behavior is not broken."
4. "Ideally, agents should validate test coverage before any modifications."
5. "Ensure that this is user-invocable only, not model-invocable."

## Requirements

- The baseline and standards come from whatever skills and instructions the user has installed. The skill names none of them and defines no baseline of its own.
- Measure coverage and add characterization tests for current behavior before changing any code they cover.
- Every existing and new test passes before and after each change. Tests are never weakened, skipped, or deleted to get green.
- Skip only work that needs the user's accounts, secrets, or a product decision, and list it in the report.
- Merge only under the user's own merge and review rules, with green CI.
- Enforce user-only invocation in every harness that supports it: `disable-model-invocation: true` (Claude Code, VS Code) and `agents/openai.yaml` with `allow_implicit_invocation: false` (Codex). State it in the description for harnesses with no flag.

## Log

- 2026-11-28: Created from the user's revised upgrade prompt. User-only invocation via frontmatter and the Codex sidecar. [agent] GitHub Copilot CLI documents no flag that blocks model invocation; the description's "Run only when the user explicitly invokes it" is the only guard there. Isolating the skill per harness would not help, because Copilot CLI and Codex share `~/.agents/skills`.
- 2026-11-28: [agent] Codex review (gpt-6.2-astra) fixes: a red starting suite blocks rewriting the code it touches; the full suite passes between changes, not only before a pull request; "only X" focus is an allowlist; mutation baseline captured before production changes; recorded fixtures must be sanitized and read before staging.
- 2026-11-28: [agent] Codex round 2 fixes: any production change needs a green full baseline; coverage tooling is added only when the focus allows; automated refactors are not proof of equivalence for untestable code; a lower mutation score triggers survivor inspection rather than an automatic regression verdict.
- 2026-11-28: [agent] Codex round 3 fixes: the safety net and green baseline gate any change to what users receive, including packaging; packaging changes compare the installed artifact before and after; whitespace-only diffs are not proof of equivalence.
- 2026-11-28: [agent] Codex round 4 fixes: red-baseline fallback is limited by effect (release workflows stay blocked); the baseline records collected tests and test-tooling changes reconcile against it; artifacts are compared from separate clean installs. Stopped after 4 rounds (4/4/2/3 findings, all fixed).
- 2026-11-29: [agent] From the reference-project upgrade report (approved by the operator): when the mutation tool cannot run locally (POSIX-only tools on Windows), run the project's mutation workflow on the branch before merging rather than after.
- 2026-12-21: [agent] Library-wide review: no rule changes. First eval cases added. They check that requests to modernize a repository, or to upgrade one dependency, do not start the skill, since only the user may invoke it.
