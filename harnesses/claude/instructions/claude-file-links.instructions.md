---
name: Claude File Links
description: Link every file Claude references so the user can open it directly.
applyTo: "**"
---

# Claude file links

When Claude references a file in a reply, plan, review, or summary:

- Make the reference a clickable link to the file. Never put a file reference only in inline code (backticks); the user cannot open it from there.
- Use an absolute path, never a relative one. A relative path does not resolve when the reply is read outside the working directory (another app, a different shell location, a copied summary).
  - Markdown link: `[name](/abs/path/to/file.ext)`. On Windows, use a `file:///C:/path/to/file.ext` URI as the target; backslashes and drive letters break Markdown link targets.
  - Bare reference: the full absolute path with an optional `:line` suffix, which the terminal turns into a hyperlink.
- Expand `~`, environment variables, and `.`/`..` segments before writing the path.
- Include the line number when pointing at specific code.
