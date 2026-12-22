# Reviews

## Modes

| Mode | When | Codex | Claude Code |
|---|---|---|---|
| Native (default) | Plain review, optionally with `--native-args` | `codex exec review --base/--commit/--uncommitted` with Codex's own sandbox config | `/code-review [native args] [--fix] [--comment] [target]` over stdin to `claude -p` |
| Prompt | `--adversarial`, `--focus`, or `--no-native` (also Claude with `--commit`) | `codex exec -s read-only` with `assets/prompts/` | `claude -p` with the same prompt, read-only tools |

The native mode follows each harness's own review behavior. Claude's native review
runs with Bash allowed, because `/code-review` uses shell pipelines, and edit tools
denied unless `--fix` is given. That isn't a hard read-only boundary. Use
`--no-native` when the review must not be able to change anything. The skill passes the
arguments in `--native-args` through verbatim (for example `"high"`, `"xhigh
--max-findings all"`), so new review levels and flags work without changes here.
The skill does not validate them. Codex's `exec review` takes scope flags only and
no custom instructions, so custom instructions need the prompt mode. Set
`CROSS_HARNESS_CLAUDE_REVIEW_CMD` to use a different Claude command name (for
example `/review`) if it is renamed.

Verified on 2026-11-18 with codex-cli 0.159 and 0.170, and Claude Code 2.1.322
and 2.1.327.

## Scope

| Want | Options |
|---|---|
| A PR or MR | `--pr N`. It looks up the base with `gh` or `glab` and uses `origin/<base>` |
| The current branch's PR or MR | `--post` alone finds it |
| A branch against its base | `--base main` (for Claude native, the current branch is the target and `/code-review` picks its base) |
| One commit | `--commit SHA` |
| Uncommitted work | default, or `--uncommitted` |
| A different repository | `--cwd PATH` |

For a PR, fetch first, so the base is current, and fetch the PR head into a
remote-tracking ref rather than only `FETCH_HEAD`: on GitHub
`git fetch origin refs/pull/<n>/head:refs/remotes/origin/pr/<n>`, on GitLab
`git fetch origin refs/merge-requests/<n>/head:refs/remotes/origin/mr/<n>`. Review from a
checkout of that ref, preferably a worktree of the user's existing clone. On every round,
confirm the checkout's `HEAD` equals the fetched ref before starting the job; if it is
behind and clean, move it to the ref, and if it has local edits, stop and report.

With no local clone, put the clone wherever the user's scratch or temporary-file rules say.
If they have none, ask the user where to clone rather than picking a location.

When the review loop ends, also when it fails, remove only a clone or worktree you
created, and only after confirming it holds no unique work, in it and in every nested
checkout (submodules): no working-tree edits, untracked files, stashes, or unpushed
commits (`git log HEAD --branches --not --remotes`). After a `--fix` run, move the fixes to
the intended checkout first. If any check finds unique work or cannot run, keep it and
report its path.

## Fixing: `--fix`

- Claude native: `/code-review --fix`. Claude applies the fixes it judges sound
  inside its own review (edit permission is granted for this run).
- Every other case: after a successful review, a second step runs the same target
  with write access (`codex exec -s workspace-write`, or Claude with
  `acceptEdits`). Its brief is `assets/prompts/fix.txt` plus the findings. The step
  verifies each finding before fixing it, runs the tests, and never commits or
  pushes. `xh.py result JOB --fix-report` prints its report.

Edits land in `--cwd`. Use a worktree when you don't want them mixed with your own work.

## Posting: `--post`

- Claude native: `/code-review --comment <pr>`. Claude posts in its own format.
- Every other case: the skill posts one summary comment, the review plus the fix
  report if there was one, with `gh pr comment` (GitHub) or `glab mr note` (GitLab).
  The host comes from the `origin` remote. Set `CROSS_HARNESS_REVIEW_HOST` to
  override it.
- The poster's CLI must be installed and signed in. Posting is public and can't be
  quietly undone, so post only when the user or their instructions ask for it.

## Handling findings

The reviewer's output is a claim, not a fact.

1. Read every finding against the code. Confirm or refute it from the source, and
   run a test when that is cheap.
2. Report confirmed, refuted (with the reason), and unclear findings to the user.
   Don't drop a finding silently.
3. If the review also fixed or posted, say what changed and where it was posted.
4. A clean review is weak evidence. Name the scope that was reviewed, and don't
   present it as proof of correctness.

## Review loops

When the user or their instructions ask for repeated rounds (review, fix, review the
fixes), the loop needs an end the user can predict. Reviewers rarely return nothing,
and each fix is new code for the next round to question.

- **Keep the reviewer fixed.** Use the same target, `--model`, and `--effort` in every
  round. If the user named a model or effort, reuse it. If not, leave both unset in
  every round so the configured default applies throughout. A different model
  changes what counts as a repeat and makes rounds hard to compare. If the model is
  rejected mid-loop, stop and tell the user instead of switching.
- **Cap the rounds.** At most 3 rounds, unless the user or their instructions give a
  different number. "Until it's clean" or "keep going" is a goal, not a number: tell the
  user the cap up front, stop there, and offer to continue. A round is one review plus the fixes for its confirmed findings.
- **Review the current code each round.** Never reuse an earlier round's
  `--commit SHA`: it reviews the old snapshot. With uncommitted fixes, use
  `--uncommitted`. With committed fixes, use `--commit <fix sha>` for the fixes alone,
  or `--base <original base>` for the whole change. For Claude, add `--no-native` with
  `--base`, because its native review picks its own base. Fixes stay local: commit or
  push them only when the user or their instructions allow it. For a PR, the checkout
  check above applies to the first round. Later rounds review your local fixes on top
  of the fetched head, unless you pushed them and fetched the head again. Drop `--pr`
  and `--post` for those local rounds: with them, Claude's native review targets the
  published PR, not your local fixes.
- **Stop early** when a round has any of these:
  - No confirmed finding that blocks shipping: incorrect behavior, a security or
    data-loss risk, or a broken stated requirement. Judge severity yourself; the
    reviewer's labels (P0, P1, and so on) are part of its claim.
  - Only findings that repeat, or reword, ones refuted or declined in an earlier
    round.
  - Only findings about conditions the change can't reasonably control, such as
    races against the agent itself or misuse by the user.
- **Carry declined findings forward.** In prompt mode (`--adversarial` or `--focus`),
  list each one in `--focus` with the reason, and ask the reviewer to raise it again
  only with new evidence. Codex's native review takes no instructions, so filter
  repeats yourself. After a round has declined anything, don't use `--fix` in either
  mode: its fixer gets every finding, including declined ones the reviewer repeated.
  Review without `--fix`, then fix the confirmed findings yourself.
- **Prefer the smallest fix.** A fix that adds a new mechanism gives the next round
  more to find. Decline a finding when its fix costs more than the risk it removes,
  and say why.

When the loop stops, report the rounds run, the reviewer's model and effort (or "the
configured default"), why it stopped (clean, repeats only, or the cap), and every
finding still open with your verdict.

## Recurring review instructions

An instruction such as "run a Codex review on every PR before marking it ready, and
post it" means:

```text
xh.py review -t codex --pr <n> --post --label "PR #<n>"
xh.py wait <job> --timeout 90          # repeat while the exit code is 3
```

Then verify the findings, address the confirmed ones if the instruction says to, and
mark the PR ready.
