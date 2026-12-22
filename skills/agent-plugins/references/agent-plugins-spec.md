# Agent Plugins

The open, harness-neutral plugin format. Spec: <https://agent-plugins.org/specification> (1.0.0 published 2026-08-06, 1.1.0 on 2026-12-16; independently governed). Clients: <https://agent-plugins.org/compatible-clients>.

## Layout

```text
<plugin>/
├── plugin.json            # required
├── skills/<name>/SKILL.md # optional; immediate children only, no recursion
├── mcp.json               # optional
├── hooks.json             # optional, 1.1 only
├── assets/icon.png        # optional icon, 1.1; found by its lowercase name, no manifest field
└── <reverse.domain>/      # optional client-owned files, e.g. com.github.copilot/
```

Plugins are plain directories, not archives.

## Versions

| | 1.0.0 | 1.1.0 adds |
| --- | --- | --- |
| Components | `skills/`, `mcp.json` | `hooks.json` |
| Manifest | See [plugin.json](#pluginjson) | `displayName`, `privacyPolicyUrl`, `termsOfServiceUrl` (strings) |
| MCP servers | No extra fields | Optional `extensions` object per server |

- The version is the one in `$schema`. `plugin.json`, `mcp.json`, and `hooks.json` must all name the same one; a mismatched component is disabled.
- A client must reject a plugin whose version it does not support, so 1.0.0 reaches the most clients. At launch, 1.1.0 was announced for ChatGPT and Codex, GitHub Copilot, Google Antigravity, Grok Build (formerly Cursor), and Kiro. Check the client list, and install in each target, before moving a published plugin to 1.1.0.

## plugin.json

```json
{
  "$schema": "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json",
  "name": "release-tools",
  "version": "1.2.0",
  "description": "Release checklists and a changelog MCP server.",
  "author": { "name": "Example Maintainer", "url": "https://example.com" },
  "repository": "https://github.com/example/release-tools",
  "license": "MIT",
  "keywords": ["release", "changelog"],
  "extensions": { "com.github.copilot": {} }
}
```

| Field | Rule |
| --- | --- |
| `$schema` | Required, exact canonical URL. It selects the validation rules; clients never fetch it. A missing or unknown value rejects the plugin. |
| `name` | Required. 1-64 characters of `a-z`, `0-9`, `-`, `.`; alphanumeric first and last; no `--` or `..`. Avoid `.` if Claude Code is also a target. |
| `version` | String; SemVer recommended. Drives update checks and cache freshness. |
| `author` | Object with only `name`, `email`, `url`. Any other member rejects the plugin. |
| `license` | SPDX recommended. |
| `extensions` | Object keyed by reverse-domain namespace; each value an object. |

- Any other top-level field is reported and ignored. There are no component path fields: the locations are fixed.
- Type errors in the closed fields reject the whole plugin. Metadata is checked by JSON type only.

## mcp.json

```json
{
  "$schema": "https://agent-plugins.org/schemas/1.0.0/mcp.schema.json",
  "mcpServers": {
    "changelog": {
      "type": "stdio",
      "command": "node",
      "args": ["${PLUGIN_ROOT}/server/index.js"],
      "env": { "CACHE_DIR": "${PLUGIN_DATA}/cache" }
    },
    "docs": { "type": "streamable-http", "url": "https://docs.example.com/mcp" }
  }
}
```

- `$schema` must name the same spec version as `plugin.json`, or MCP is disabled for that plugin.
- No other top-level fields. MCP may not be declared anywhere else.
- `type` is `stdio`, `streamable-http`, or `sse` (deprecated; optional for clients, and Codex does not list it). Prefer `streamable-http` for remote servers.
- `stdio`: `command` (required, one token: a bare name or `./` path), `args`, `env`, `cwd`. `env` must not set `PLUGIN_ROOT` or `PLUGIN_DATA`.
- `streamable-http` and `sse`: `url` (absolute; HTTPS unless loopback; no userinfo or fragment), `headers`.
- No OAuth or credential fields. Never embed secrets; use a client extension's auth mechanism. A field outside the selected transport makes a client skip the server. In 1.0.0 that includes the server-level `extensions` object that Codex uses for auth; 1.1.0 allows it.

## hooks.json (1.1)

```json
{
  "$schema": "https://agent-plugins.org/schemas/1.1.0/hooks.schema.json",
  "hooks": {
    "PostToolUse": [
      { "command": "./hooks/check-edited-files", "args": ["${PLUGIN_ROOT}/rules.json"] }
    ]
  }
}
```

- Events: `SessionStart`, `UserPromptSubmit`, `PreToolUse`, `PostToolUse`, `Stop`. Each holds a non-empty array of handlers.
- A handler has only `command` (one token: a bare name or `./` path), optional `args`, and optional `extensions`. There is no matcher, `type`, or timeout: the handler reads the event as JSON on stdin and decides whether it applies.
- Tool names differ per client. Match on the event's optional `tool_profile` (`shell`, `file.read`, `file.modify`, `web.fetch`, `web.search`, `mcp`). It may be absent, so decide what an unclassified call gets: an advisory hook lets it through; an enforcement hook inspects the tool name and input itself, and denies what it cannot classify.
- A handler runs in the plugin root. Its JSON result on stdout counts only on exit 0; a non-zero exit is a failed handler, not a denial. To block a prompt or tool call, exit 0 with `{"decision": "deny", "reason": "..."}`.

## Variables

- `${PLUGIN_ROOT}`: absolute plugin root. `${PLUGIN_DATA}`: writable, per-install directory kept across updates.
- Expanded only in stdio `args` items, `env` values, and `cwd`, and in 1.1 hook `args`. Not in `command`, `url`, `headers`, or `env` keys. Single pass; unknown placeholders stay literal.
- `cwd` is `./...`, `${PLUGIN_ROOT}[/...]`, or `${PLUGIN_DATA}[/...]`. It defaults to the plugin root.

## Extensions

- Manifest data: `extensions.<namespace>`. Files: a top-level folder named exactly `<namespace>/`.
- Clients ignore namespaces they do not implement, without validating them. Content in one is not portable.
- Known namespaces (2026-12): `com.github.copilot` (agents, commands, rules, hooks, LSP, automations) and `com.openai` (Codex apps, hooks, interface, auth). Check each harness's reference for the contents.

## Not in the spec

Catalogs and marketplaces, install and update flows, signing, provenance, permissions, sandboxing, and dependencies are client-owned or out of scope. Agents, commands, and rules are extensions, not core components, and so are hook events beyond the five in 1.1.
