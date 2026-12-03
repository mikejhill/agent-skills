# Intent

Make every file Claude references something the user can open with one click.

## Goals

1. File references in Claude's output are navigable links, not inline code.
2. Claude's output uses links Claude Code renders as clickable (see
   [anthropics/claude-code#13008](https://github.com/anthropics/claude-code/issues/13008)):
   OSC 8 hyperlinks in supporting terminals, so a Cmd/Ctrl-click opens the file.

## Requirements

- Applies to Claude only. It lives under `harnesses/claude/`, which is routed to the
  Claude destination alone.
- Line numbers are included when pointing at specific code.
- File references are absolute. Relative paths are not allowed: they resolve only
  from the working directory and break elsewhere.

## Log

- 2026-11-24: [operator] "Please include a note in my Claude-specific shared
  instructions to include links when creating references to files. This only applies
  to Claude."
- 2026-11-24: [agent] No Claude-only instructions file existed. Added this one,
  modeled on the Codex-only attribution file, and excluded it from non-Claude routes in
  the local SkillSinc config (PR #29).
- 2026-11-24: [operator] Purpose: Claude often references files in `code` spans
  instead of links, which makes them hard to navigate to. Use the clickable file paths
  from anthropics/claude-code#13008 instead.
- 2026-11-24: [agent] Added this intent file. The rule now says explicitly not to
  put file references only in inline code.
- 2026-11-27: [agent] Moved to `harnesses/claude/instructions/` under the
  harness-folder convention, replacing the per-item route excludes.
- 2026-12-02: [operator] "We have Claude instructions asking the agent to render
  files as links in responses. However, these are often relative and are thus
  unresolvable in certain contexts. Please adjust this to use absolute references."
- 2026-12-02: [agent] Replaced the relative-path guidance with an absolute-path rule:
  absolute Markdown link targets, `file:///` URIs on Windows, absolute bare
  `path:line` references, and no unexpanded `~` or `..`.
- 2026-12-03: [agent] Codex (gpt-6.2-astra) review: bare `/path` targets resolve
  against a hosted viewer's web host, and unencoded spaces or `#` break targets.
  Switched Markdown targets to percent-encoded `file://` URIs on every OS and added
  repository URLs for replies meant for others.
- 2026-12-03: [agent] Codex round 2: the repository-URL rule drew new edge cases
  (unpushed or untracked files, leaking local paths), so it was dropped as out of
  scope; this rule covers local file links in Claude's own replies. Moved format
  choices (URI scheme, encoding) out of Requirements into this log. `file://` links
  still cannot open from an HTTPS-hosted viewer; accepted, since Claude's replies
  render in local clients.
- 2026-12-03: [operator] An agent under this rule left a report path as a bare
  Windows path and cited remote repository files in backticks. "Can you analyze,
  assess, and determine how to properly remediate?"
- 2026-12-03: [agent] Gaps found: (1) the harness default "reference code as
  `file_path:line_number`" competed with the rule and neither stated precedence;
  (2) the bare-path option was not linkified in a background job's `result:` line
  yet read as compliant; (3) remote-only files had no instruction, so they were
  treated as identifiers; (4) nothing prompted a check at write time, so the
  default habit won late in a long session; scope also left saved reports unclear.
  Fixes: removed the bare-path option, stated the override, added remote files
  (narrowed to files not on disk, which avoids the earlier unpushed-file and
  local-path-leak cases), widened scope to saved reports while excluding committed
  repository files, and added a pre-send check. Line numbers moved into link text,
  since editors ignore fragments on `file://` targets.
- 2026-12-03: [agent] Codex (gpt-6.2-astra) review: the repository exception keyed on
  the target's Git status, so it exempted reply citations of tracked files and missed
  uncommitted repository docs; now it keys on the document holding the link. A local
  existence check could link the wrong version, so the rule now links the copy that was
  read. Branch URLs are not pins; links use the commit SHA, or say they move. The new
  link-form, override, and scope choices are agent decisions, so they stay in this log
  rather than Requirements.
- 2026-12-03: [agent] Codex round 2: reviews posted to a pull request are not
  repository documents, so `file://` links there leak local paths and open nothing; text
  posted to shared places now uses commit-pinned host links. Files read from local Git
  history follow the revision rule. Dropped an agent-inferred goal (long sessions,
  competing defaults); that diagnosis stays in the entry above.
