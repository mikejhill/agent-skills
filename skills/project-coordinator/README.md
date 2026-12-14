# Project Coordinator

Keep one conversation in charge of local workers across a stream of related assignments.
Supports Claude Code and Codex CLI on Windows, macOS, and Linux.

## Use

Invoke explicitly in an interactive session in the project root. Give each independent effort a short slug.

- Claude Code — `/project-coordinator Use project exports. Investigate the two failures independently.`
- Codex CLI — `$project-coordinator Use project exports. Investigate the two failures independently.`

Then send ordinary follow-ups such as “Have the worker that isolated the date bug test leap years.” Say “Retire the workers” to release them, or “End coordination” to close the project session. To recover in a fresh chat, invoke again in the same directory and ask to resume the same slug.

## Requirements

- Python 3.10+ with SQLite, and a signed-in local CLI with permission to run the helper and write user state.
- Claude Code needs background sessions in a trusted directory and local peer messaging. Keep all sessions on the same side of the Windows and WSL boundary.
- For native Codex delegation, launch `codex --enable multi_agent_v2` if needed. Where native controls are incomplete, the bundled adapter requires local App Server support and concurrent shell commands. A flag alone cannot guarantee tool availability.

## Results and Side Effects

The coordinator keeps a SQLite board and a Markdown decision index in the user cache under `agent-skills/project-coordinator/`, scoped by project slug and absolute root. The helper reports the exact directory. Keep important deliverables elsewhere. Clearing that cache loses recovery data.

Workers consume account usage, use the CLI's configured model services, and can modify authorized workspaces. Local execution still sends prompts to the configured provider. Reports and session IDs persist locally in plaintext. Permission prompts may require your action. No service restarts the coordinator after exit.
