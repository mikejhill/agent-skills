# Intent

Keep one local coordinator conversation responsible for a stream of work while temporary worker sessions handle individual assignments.

## Goals

1. Address a specific worker in both directions, including after it finishes a turn, without losing its useful context.
2. Let the coordinator create, steer, reuse, and terminate workers dynamically. Only the coordinator should be perpetual.
3. Make coordinator activation explicit and repeatable across environments.
4. Recover decisions and ongoing work after compaction or restart.

## Requirements

- Support current Claude Code and Codex CLI on the local machine without a desktop app or remote execution.
- Detect required capabilities and explain any custom launch flags.
- Define each role at creation from the actual task. Do not maintain a roster of predefined roles.
- Prefer an existing worker when highly relevant. Deliver messages to and from individual workers.
- Keep durable project knowledge separate from live worker state. Keep routine worker activity out of the coordinator context.

## Log

- 2026-12-13: Requested a reusable local coordinator with explicit activation, dynamic worker lifecycles, and two-way messaging.
