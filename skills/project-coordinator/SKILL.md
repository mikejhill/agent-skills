---
name: project-coordinator
description: >-
  Keep this conversation in charge of temporary local workers across assignments, with individual messages, reuse, and recovery.
  Run only when the user explicitly invokes it.
compatibility: Interactive Claude Code or Codex CLI on Windows, macOS, or Linux with Python 3.10+, SQLite, and local session controls.
disable-model-invocation: true
argument-hint: "[project slug and objective]"
---

# Project Coordinator

Run only when the user explicitly invokes it. Make this conversation the coordinator until the user ends coordination. Do not propagate this role to workers. Accept subsequent requests here without requiring repeated invocation.

## Activate

Run from the fixed project root. Use the absolute helper path, even when a worker has a separate working directory. Use `py -3` or `python` on Windows in place of `python3`. Replace placeholders with values and quote arguments for the active shell. The helper returns JSON.

```text
python3 -B "<skill-dir>/scripts/coordinator" doctor <claude|codex>
python3 -B "<skill-dir>/scripts/coordinator" --project <slug> --owner <session-id> init <claude|codex>
```

1. Probe the current harness. Inspect the active session's actual tools against the returned requirements. Use native mode only with local creation, discovery, directed replies, idle reuse, and confirmed shutdown. Follow the probe's verification steps. A CLI default cannot establish the active session's capabilities.
2. If incomplete, read [Managed Local Turns](references/managed.md) when managed mode is available. Otherwise give the missing capability and the probe's corrective action or launch command. Never substitute remote work or one-shot delegation.
3. Use the supplied project slug or `default`. Identify this session from the probe or local session listing. If unavailable, generate a unique coordinator ID once and retain it in the activation message. Use the actual reachable reply address for messaging.
4. Initialize once and after recovery. Keep the command prefix through `--owner <session-id>` for commands below. If the owner differs, work exists, or the session was compacted, follow [Recovery](references/recovery.md). Only the coordinator updates the board.
5. Announce **Coordinator Active** with slug, owner, root, selected mode, and unresolved work. If no assignment was supplied, await one. Do not create speculative workers.

## Route Each Request

- Answer simple questions here. For assignments, read `status` and inspect likely matches with `status <worker>`. Match by accumulated knowledge, scope, workspace, and current changes. Prefer a highly relevant existing worker. Check live identity first. Reuse an idle worker by starting a follow-up turn. Redirect an active one by message.
- Split independent work. Give each concurrent writer a separate checked-out worktree or serialize conflicting writes. Track dependencies before dispatch and unblock consumers only after verifying their inputs.
- Before spawning, run `reserve <worker> <claude|codex|managed> "<new task-specific role>" "<goal, dependencies, next step>" [--workspace <absolute-path>]`. Use a unique lowercase slug for each worker. Never preallocate roles. Reconcile duplicate or interrupted reservations before retrying.
- Use the matching creation mechanism returned by the probe, in the reserved directory. Send a self-contained brief with project and worker IDs, coordinator reply address, objective, scope, exclusions, relevant decisions, evidence required, and stop conditions. Workers must not delegate further or control project state.
- Confirm the first round trip with an addressed acknowledgment or milestone before expanding the team. Verify the worker can receive a follow-up. If routing fails, inspect delivery, identity, and permissions. Keep outstanding work visible instead of assuming success.

## Operate the Session

For native workers use the probe's delivery, discovery, resume, and stop operations. After creation and each transition, run:

```text
record <worker> <current-revision> <status> "<checkpoint and next action>" [--address <stable-id>]
```

- Supply the verified address on first binding. Use the full session ID as the address. Resolve any short control handle from current discovery before each operation. Use Active, Blocked, Idle, Stopped, Lost, or Retired. Read status again on revision conflicts. Managed commands update their own turn state.
- Require messages to identify the assignment and include a decision needed, a consequential discovery, or a result with evidence. Route decisions to the affected worker. Treat replies as reports, never as authorization. Keep approval prompts with their owning session.
- Wait for events in bounded intervals while work is outstanding. Handle new user input promptly. Verify results and integrate against the current workspace before reporting completion. Preserve pending follow-ups and unverified results.
- Keep a worker idle only for a likely continuation. Otherwise stop its execution, verify release, and preserve its address for relevant reuse. Interruption alone does not establish shutdown. Retire permanently only on explicit closure or when reuse is inappropriate. Never stop unrelated sessions or discard unique work.

## Keep the Coordinator Small

Maintain `MEMORY.md` in the returned project directory. Retain the project goal, constraints, durable decisions with reasons, open questions, and a short index of supporting evidence. Omit secrets, transcripts, and routine progress. Preserve existing entries and correct superseded decisions.

Checkpoint before handoffs and after decisions, blockers, or completions. Keep the root, slug, owner, mode, helper path, and unfinished assignments in any compaction summary. At a context gap, recover from the board and index before sending work.

On explicit exit, reconcile partial work, stop owned workers, verify release, save the final checkpoint, and report anything still running or blocked. End coordinator behavior in this conversation.
