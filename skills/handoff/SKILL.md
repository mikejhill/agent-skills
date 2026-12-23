---
name: handoff
description: >-
  Write a handoff so a new session, another agent, or a person can
  continue unfinished work without this conversation. Use, instead of memory
  or notes, when work will resume in a new session or change hands, or the
  user asks for one. Not for a pause in this chat or a report to someone not
  taking over.
argument-hint: "[optional recipient and focus]"
---

# Handoff

Write one compact Markdown document that lets a recipient without this conversation continue the work, without re-asking the user anything already settled. Save it to the user's temp directory and give the user a link.

## When to start it

- The user asks for a handoff, a write-up to resume from, or to continue in a new session. An explicit request always runs.
- Work remains and the user says it will resume without this conversation: in a fresh session, another chat, or another tool. "Write this down for tomorrow's session" counts; the word "handoff" is not needed.
- Another session, agent, or person that cannot read this conversation is taking over the unfinished work.

Without an explicit request, do not start it because the session is long, because a context limit is near, because the work is finished, or because the user is pausing and will continue in this same conversation. A delegated subtask whose result comes back here is not a handoff. Neither is a status report or update for someone who is not taking over.

## Recipient and focus

The request, or the text after the invocation, may name either: "for Dana, who takes over the Safari export bug".

- **Recipient.** Default: a fresh agent session. For a person or team, name the tools, accounts, and access the work needs, keep the commands they would run, and drop instructions meant only for an agent.
- **Focus.** Default: the whole session. When given, lead with it, order the next steps around it, and drop context that does not serve it. If it contradicts an earlier goal or decision, record both and flag the conflict under Open questions.

## Procedure

1. **Gather.** Review the whole conversation, not only recent turns: goals, decisions and their reasons, constraints the user stated, files read or changed, commands run, results, errors, and anything pending.
2. **Verify cheaply.** Confirm what the recipient depends on instead of recalling it: branch and uncommitted changes (`git status`, `git log -1`), whether referenced files exist, and PR or CI state. Do not run long builds or tests for this. Mark anything unverified as such.
3. **Reserve the file.** Run the bundled script with 2 to 5 words naming the goal or focus:

   ```bash
   python3 "<skill-dir>/scripts/new_handoff.py" fix safari export   # "python" or "py" where "python3" is absent
   ```

   `<skill-dir>` is the folder that holds this `SKILL.md`. The script creates a new, private, empty file and prints `{"path": "...", "uri": "file:///..."}`. Write only to that file. If it exits non-zero, report the error and stop; do not pick another location. Without Python, follow [without-python.md](references/without-python.md).
4. **Write** the document from the [template](#document-template) and the [writing rules](#writing-rules).
5. **Check** that "Start here" names the single next action, that "From" names a role a stranger would recognize, that every path is absolute (or relative to a root the document states) and every URL complete, that no two statements conflict, that the recipient and focus shape the document, and that it holds no secrets.
6. **Reply** with only the link (Markdown, text the absolute path, target the `file://` URI, or the absolute path in a harness that links files by path) and one line with the goal and next step, plus the retrieval step in a [remote session](#remote-sessions). Do not paste the document. If the handoff came with another request, answer that first.

Do not commit, upload, or send the document to anyone, including the recipient. Do not save it to long-term memory, and do not start the next session.

## Remote sessions

When this session runs somewhere other than the user's machine (cloud container, SSH, devcontainer), a `file://` link does not reach the file. Give a copy-out command that fits (`scp <host>:<path> .`, `docker cp <container>:<path> .`, or `cat <path>`) and offer to print the document. Use the harness's file-sharing feature only when the user asks for the file that way. Say that the file disappears with the environment.

## Document template

Omit a section that would be empty. Keep the headings.

````markdown
# Handoff: <goal in one line>

- Created: <ISO 8601 local timestamp with offset>
- From: <role of this session>, <project or repository> (<link or session ID, if known>)
- Working directory: <absolute path, or "n/a">
- Repository and branch: <remote URL or path> @ <branch> (<short SHA>, <clean | N uncommitted files>)
- Recipient: <who the user named, or "A fresh agent session">
- Focus: <user-supplied focus, or "Continue the session goals">

## Start here

<3 to 5 sentences: what the work is, where it stands now, and the single next action. A reader who stops here can still begin.>

## Goals

1. <Primary goal, with the definition of done>
2. <Secondary goals>

## Critical context

- <Decisions made, each with its reason and who made it: the user, or this session (not confirmed by the user)>
- <Permissions: what the user approved, and what still needs their approval>
- <User preferences and constraints that must keep holding>
- <Non-obvious facts learned the hard way: quirks, gotchas, environment details>
- <Approaches tried and rejected, and why, so they are not retried>

## Key locations

| What | Path or URL | Notes |
| ---- | ----------- | ----- |
| <repo, file, doc, dashboard, PR, issue> | <absolute path or full URL> | <why it matters> |

## Progress so far

1. <Step taken, with its outcome>
2. <...>

## Artifacts

| Artifact | Location | State |
| -------- | -------- | ----- |
| <file changed or created, branch, PR, report, log> | <path or URL> | <draft, committed, pushed, merged, failing, ...> |

## Blockers and risks

- <Blocker: what is stuck, why, and what would unblock it>
- <Risk or known failure: symptom and current hypothesis>

## Related work

- <Work under way elsewhere that this depends on or affects: who owns it, its link or location, its state, and what to do if it is not ready>

## Open questions

- <Question the recipient or the user must answer, and who can answer it>

## Next steps

1. <Concrete action, with the command, file, or URL it starts from>
2. <...>
````

## Writing rules

- Write for a reader with zero context. Expand acronyms and internal names on first use. Never write "as discussed", "the earlier approach", or "the file above".
- Identify the source in "From", so the recipient knows who wrote this and can trace it.
  - Role: 3 to 8 words for what this session is responsible for, judged from the whole conversation as it stands now: "release workflow maintenance session", not "coding session" or "fixing the failing test". If the user or a coordinating agent gave this session a role, use their wording.
  - Do not use the session's name or title as the role; it is often out of date. Without a link or ID, it may follow the role as `titled <name> when written`.
  - Link or ID: only one this session was given or can read from its environment. Never guess or construct one; omit it when there is none.
  - Name the session, not the user it worked for. When a person takes over and the conversation says who hands the work to them, name that person in "Start here".
- Keep authority clear. Do not present this session's recommendation as the user's decision. Approval given to this session does not automatically pass to the recipient: state what the user approved, and mark each next step that still needs approval, such as a merge, a release, or a change to a live system.
- Be specific. Use absolute paths, full URLs, exact branch names, exact error messages, exact commands. A vague pointer costs the recipient a search. For many files in one repository, state the root once (absolute path, or URL at a commit) and list paths relative to it. When the recipient works on another machine, prefer shareable locations (repository URL, branch, PR, issue) and label each local path with the machine or environment it is on (the user's machine, or the cloud container, devcontainer, or SSH host this session runs in, as in [Remote sessions](#remote-sessions)).
- Keep it short. Target under 150 lines. Prefer bullets and tables over prose. Summarize logs and long outputs; quote only the decisive lines.
- Separate fact from guess. Mark anything unverified or inferred with "(unverified)" or "(hypothesis)".
- Record why, not only what, for every decision and rejected approach.
- Make next steps executable: each starts with a verb and names its starting point. Order them by the focus when one was given, otherwise by dependency.
- Never include secrets: tokens, passwords, API keys, cookies, private keys, or connection strings with credentials. Name where the secret lives instead (for example "the API key in the `FOO_TOKEN` environment variable").

## References

- [without-python.md](references/without-python.md): read only when Python is not available to reserve the file.
