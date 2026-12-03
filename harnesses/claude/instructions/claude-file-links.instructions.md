---
name: Claude File Links
description: Link every file Claude references so the user can open it directly.
applyTo: "**"
---

# Claude file links

This rule overrides any default to cite files as `path:line` in inline code. It applies
to every file reference Claude writes for the user: replies, plans, reviews, summaries,
final `result:` lines, and Markdown reports or notes Claude saves for the user to read.

- Write every reference to a local file as a Markdown link with a `file://` target.
  Never leave a file reference only in inline code (backticks) or as a bare path:
  neither is reliably clickable where Claude's output renders.
  - Use the absolute path with forward slashes, even on Windows. Examples:
    `[file.ext](file:///home/me/project/file.ext)`,
    `[file.ext](file:///C:/Users/me/project/file.ext)`.
  - Percent-encode each path segment: a space becomes `%20` and `#` becomes `%23`, so
    `C:\Project Files\issue#2.md` becomes `file:///C:/Project%20Files/issue%232.md`.
  - Expand `~`, environment variables, and `.`/`..` segments first.
  - Put the line in the link text when pointing at specific code:
    `[file.ext:44](file:///home/me/project/file.ext)`.
- Link the copy that was actually read. For a file read at a specific revision, whether
  from a repository host (a pull request, a remote branch) or from local Git history
  (`git show <sha>:<path>`), link its page on the host at that commit SHA, with the
  host's line anchor (on GitHub, `#L44` or `#L86-L99`). If only a branch URL is
  available, say the link follows the branch and may move. If no URL is known, give the
  repository, revision, path, and line in plain text.
- Never use `file://` in text meant for other readers:
  - In a document meant for a repository (a README, docs, a committed report), follow
    that repository's link conventions.
  - In text posted to a shared place (a pull request review or comment, an issue), use
    commit-pinned host links, wherever the file was read.
  - Citations in Claude's own replies stay `file://` links even when the target is a
    tracked file.
- Before sending, check every file name and path in the output against this rule.
