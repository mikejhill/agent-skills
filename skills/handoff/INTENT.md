# Intent

Let the user pass the current session's work to any recipient without this conversation (a fresh session, another agent, or a person) without losing its goals, context, progress, or next steps, by writing one handoff document.

## Goals

1. The recipient can resume from the document alone, without re-asking anything the previous session settled.
2. Runs when the user asks for a handoff, or when unfinished work must pass to another session, agent, or person; not merely because a session is long.
3. Covers the session goals, key paths and URLs, critical context, steps taken, artifacts, blockers, and next steps.
4. Accepts an optional description of the recipient and focus that shapes the document; the default recipient is a fresh agent session.
5. Writes to the user's temp directory on Windows, macOS, and Linux, and returns a link to the file.
6. Efficient: compact enough to read in one pass, with no padding.

## Requirements

- Invocable by the user and the model, with an optional recipient and focus argument.
- Output goes to the platform temp directory, and the reply links to the file.
- Covers session goals, key paths and URLs, critical context, steps taken, artifacts, blockers, and next steps.
- Compact enough to read in one pass.

## Log

- 2026-11-22: Created. User-invocable only, optional focus argument, output in the platform temp directory with a link.
- 2026-11-22: [agent] Files go under `<temp>/agent-handoffs/` with timestamped, never-overwritten names; the reply gives both the native path and a `file://` URI, and warns when the environment is ephemeral.
- 2026-11-22: [agent] Codex review (gpt-6.2-astra) fixes: `scripts/new_handoff.py` reserves the file (verified temp dir, never the cwd; per-user `0700` directory on Unix; exclusive `0600` create with suffix retry); `agents/openai.yaml` sets `allow_implicit_invocation: false` because Codex ignores `disable-model-invocation`; remote sessions get a copy-out step instead of a bare `file://` link.
- 2026-11-22: [agent] Codex round 2 fixes: Windows temp roots must sit inside `%USERPROFILE%`, the handoff directory gets a user-only ACL via `icacls` (fail closed), junctions are rejected; script path resolves from the skill directory; manual fallback requires absolute roots, reuses the chosen root, and retries only on name clashes (max 99).
- 2026-11-22: [agent] Codex round 3 fixes, simplifying instead of adding layers: dropped `icacls` (trust the profile's owner-only ACL, roots must sit inside `%USERPROFILE%`); Unix roots must be user-owned and private or sticky; unwritable roots fall through to the next candidate while privacy failures stop; slug capped at 60 chars; Unix fallback uses `mktemp`. Threat model: a personal machine or single-user container; the goal is no accidental exposure or overwrite, not defense against a hostile local admin.
- 2026-11-22: [agent] Codex round 4 fixes: Unix fallback binds `dir` before use; read-only, full, or denied roots (including at file creation) fall through to the next root; sticky roots must be owned by the user or root. Declined: verifying Windows ACLs under `%USERPROFILE%` (needs a deliberately misconfigured profile; outside the threat model above).
- 2026-11-22: Keep `agents/openai.yaml` in the skill: an inert sidecar elsewhere and the only way to enforce explicit-only invocation on Codex. Harness sidecar files are acceptable; harness-specific content is not.
- 2026-11-22: [agent] Migrated to the `skill-development` standard: README added, Requirements section added from the goals and log. The handoff directory moved from `agent-handoffs` (Windows) and `agent-handoffs-<uid>` (Unix) to the standard `agent-skills\session-handoff` and `agent-skills-<uid>/session-handoff`, with both Unix levels created `0700` and checked, so this skill matches the path convention that `skill-development` cites it for. Older handoffs stay in the old folder.
- 2026-11-22: [agent] Codex review fixes on the migration: the no-Python fallback verifies the parent directory before creating the child.
- 2026-12-07: Made model-invocable (user request). Removed `disable-model-invocation` and the Codex `agents/openai.yaml` sidecar (implicit invocation is Codex's default, and the library standard adds no sidecar for default invocation). The description and a "When to start it" scope list say when the model may start it; it still never starts only because a session is long. Added trigger and no-trigger eval cases.
- 2026-12-07: [agent] Codex review (gpt-6.2-astra) fixes: a pause only counts when the work resumes without this conversation; the finished-work and long-session exclusions apply only when nobody asked, so an explicit request always runs; the `stopping-for-today` eval no longer asks for a write-up, so it tests automatic invocation.
- 2026-12-07: [agent] Codex round 2 fixes: only a takeover of the work triggers it, not a delegated subtask this session still owns; added the `pause-same-chat` no-trigger eval; eval runs now point TMPDIR, TEMP, and TMP at the disposable run folder so test handoffs never land in the user's temp directory.
- 2026-12-07: [agent] Codex round 3: the eval temp folder inherits the run directory's ACL on Windows (a `0700` folder locked out Codex's sandbox, so no handoff file was written). Documented that Windows eval roots must stay inside the user profile instead of adding a runtime check.
- 2026-12-07: [agent] Codex round 4: an implicit handoff no longer replaces the answer to the user's other request; recorded full-tier baselines for the four cases (all pass; 6 of 6 Codex trigger runs wrote their file in the run folder). Declined: a README note on removing the old Codex sidecar when overlaying a manual copy (installs go through SkillSinc, not manual copies). Review rounds stopped here.
- 2026-12-20: Renamed `session-handoff` to `handoff` (user request) and generalized the recipient: any target without this conversation, such as a fresh session, another agent, or a person, named in an optional description alongside the focus. Default stays a fresh agent session. A takeover by a person now triggers it; a status report for someone not taking over still does not. The temp folder moved to `agent-skills/handoff`; older handoffs stay in the old folder. Added the `colleague-takes-over` trigger eval. The `session-handoff` eval baselines were renamed, not re-recorded.
- 2026-12-20: [agent] Codex review (gpt-6.3-astra) fix: local paths in a cross-machine handoff name the environment they are on, not always the user's machine. Evals on gpt-6.2-sol: `pause-same-chat` and `status-report-for-manager` also fail on `main` (Codex reads SKILL.md, decides it does not apply, writes no handoff); two trigger failures were a runner miscount (a SKILL.md read chained with a failing command is not credited), left for a separate runner change.
- 2026-12-22: [agent] Shortened `SKILL.md`: the no-Python steps moved to `references/without-python.md`, the script's internal guarantees are left to the script, and the overlapping Objective, Scope, Input, Final response, and Validation sections were merged into the procedure. No rule was dropped. The link target may be the absolute path in a harness that links files by path, as Codex does. Added an outcome eval that checks the linked document exists and holds the decisions.
- 2026-12-22: Improve the skill so it loads reliably (user request). In 9 clean Claude runs of `file-and-link` it was not loaded twice: asked to "write everything down" for a new session, the agent saved the state to its own project memory, which a new session loads by itself, and gave no link. The description now names that situation, says to use the skill instead of memory or notes, and states the two near misses. Added the `notes-for-next-session` trigger eval with different wording, so the fix is not fitted to one prompt.
