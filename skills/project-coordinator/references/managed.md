# Managed Local Turns

Read when the active session lacks complete native controls and the probe reports managed support. This mode needs a shell that can leave a foreground command running while the coordinator continues. Each invocation owns one local server process for one turn. No listening network port or permanent service is required.

Use the same root, slug, and owner on every command. Reserve the worker with backend `managed` and an explicit absolute working directory. Run the helper commands below with the prefix from the skill.

| Operation | Arguments |
| --- | --- |
| Create or continue | `run <worker> "<brief>"` in a nonblocking shell task. Retain its handle. Supply the complete brief on creation. Subsequent turns resume the recorded thread. |
| Inspect | `status <worker>` shows the thread address, current run, latest report, and recent control receipts. |
| Redirect | `steer <worker> "<instruction>"` during a live turn. If idle, use a new run on the same worker. |
| Stop | `stop <worker>` during a live turn. Await the original command and verify release. For an idle worker the process already exited. |
| Retire | Once the command has exited, record Retired with the final evidence. Preserve the transcript. |

- Default to read-only. Add `--write` to each authorized editing turn only when the parent permits workspace writes. Use a separate writable worktree per concurrent editor. Keep the same working directory on reuse.
- Workers report through assistant messages. Require a final reply beginning with `BLOCKED` when a decision is needed, then resume the same thread with the answer. Inspect active reports at natural checkpoints and await outstanding command handles before declaring completion. No idle parent wake-up is assumed.
- Queued means stored. Accepted means the server acknowledged the request. Check the resulting work. A rejected or unconfirmed redirect needs reconciliation. No message carries into another turn automatically.
- A turn times out after 1,800 seconds. Use `--timeout <seconds>` for a different bound. An approval request, disconnect, timeout, or missing final report fails closed. Inspect partial changes and the original thread before retrying. Never bypass a permission decision.
