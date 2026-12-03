---
name: Claude File Links
description: Link every file Claude references so the user can open it directly.
applyTo: "**"
---

# Claude file links

When Claude references a file in a reply, plan, review, or summary:

- Make the reference a clickable link to the file. Never put a file reference only in inline code (backticks); the user cannot open it from there.
- Use an absolute path, never a relative one. A relative path does not resolve when the reply is read outside the working directory (another app, a different shell location, a copied summary).
  - Markdown link: use a `file://` URI as the target, never a bare `/path`, which a hosted Markdown viewer resolves against its own web host. Examples: `[file.ext](file:///home/me/project/file.ext)`, `[file.ext](file:///C:/Users/me/project/file.ext)`. Use forward slashes; backslashes break link targets.
  - Percent-encode each path segment in a `file://` target: a space becomes `%20` and `#` becomes `%23`, so `C:\Project Files\issue#2.md` becomes `file:///C:/Project%20Files/issue%232.md`.
  - Bare reference: the full absolute path with an optional `:line` suffix, which the terminal turns into a hyperlink.
  - When the reply is meant for others (a PR description, review, or shared summary), link committed files by their absolute repository URL instead of a local path.
- Expand `~`, environment variables, and `.`/`..` segments before writing the path.
- Include the line number when pointing at specific code.
