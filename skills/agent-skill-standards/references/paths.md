# Paths and temp files

## Locations

| Purpose | Windows | macOS | Linux |
| --- | --- | --- | --- |
| System temp | `%TEMP%\agent-skills\<skill-name>\` | `$TMPDIR/agent-skills-<uid>/<skill-name>/` | `${TMPDIR:-/tmp}/agent-skills-<uid>/<skill-name>/` |
| Config | `%XDG_CONFIG_HOME%` or `%USERPROFILE%\.config`, then `\agent-skills\<skill-name>\` | `${XDG_CONFIG_HOME:-~/.config}/agent-skills/<skill-name>/` | same as macOS |
| Cache and rebuildable state | `%LOCALAPPDATA%\agent-skills\<skill-name>\` | `~/Library/Caches/agent-skills/<skill-name>/` | `${XDG_CACHE_HOME:-~/.cache}/agent-skills/<skill-name>/` |
| Durable state | `%LOCALAPPDATA%\agent-skills\<skill-name>\` | `~/Library/Application Support/agent-skills/<skill-name>/` | `${XDG_STATE_HOME:-~/.local/state}/agent-skills/<skill-name>/` |

Choose by lifetime and audience:

- **System temp** holds intermediate results, logs, and checkpoints, and output for the user with no project home, such as a handoff, an export, or a one-off report. The OS may delete it. Never write scratch into the workspace, such as a `.tmp/` folder.
- **Config** honors `XDG_CONFIG_HOME` on every OS. It holds settings and credentials the user creates. Scripts read it. Agents never write credentials. See [cli.md](cli.md).
- **Cache and rebuildable state** holds data a script can rebuild, such as probe results, broker state, or downloads. Users and tools may clear it.
- **Durable state** holds data the user would lose if it were deleted, such as notes, decisions, or records a skill keeps across sessions.

If the user's instructions name a home for generated documents or reports, use it, with its naming rules, for output the skill does not require to stay in a specific location (such as a private directory).

System temp root, chosen explicitly. Do not use `tempfile.gettempdir()`, because it falls back to the working directory:

- Candidates: Windows `TEMP`, then `TMP`. Unix `TMPDIR`, then `/tmp`, then `/var/tmp`. Skip relative, missing, or unwritable roots.
- A root must be private before user-facing files go under it. On Windows it must sit inside `%USERPROFILE%`, whose ACL is owner-only. On Unix it must be owned by you and not group- or other-writable, or be sticky and owned by you or `root`, like `/tmp`.
- On Unix, use a per-user parent (`agent-skills-<uid>`, from `id -u`), because `/tmp` is shared. Create it with mode `0700`. Before reuse, verify it is a real directory (not a symlink), is owned by you, and has mode `0700`.
- If no root or parent qualifies, stop and report.

Cache and durable roots in Python:

```python
import os, sys
from pathlib import Path

def env_root(var: str, default: Path) -> Path:
    value = os.environ.get(var, "")
    return Path(value) if value and Path(value).is_absolute() else default  # ignore relative values

def user_dir(skill: str, durable: bool) -> Path:
    if sys.platform == "win32":
        base = env_root("LOCALAPPDATA", Path.home() / "AppData" / "Local")
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / ("Application Support" if durable else "Caches")
    elif durable:
        base = env_root("XDG_STATE_HOME", Path.home() / ".local" / "state")
    else:
        base = env_root("XDG_CACHE_HOME", Path.home() / ".cache")
    return base / "agent-skills" / skill
```

Windows has one base for both, so a skill that keeps both uses separate subfolders, such as `cache` and `state`.

## File names

This name format is a default: a destination with its own naming rules replaces it. All rules under [Rules](#rules) still apply, except that a destination's update rule may allow editing an existing item it identifies.

`<kind>-<YYYYMMDD-HHMMSS>[-<slug>].<ext>`

- `kind`: one lowercase noun for what the file is, such as `report`, `log`, `handoff`, `screenshot`, or `checkpoint`.
- Timestamp: local time, captured when the file is created.
- `slug`: optional. Two to five lowercase-kebab words, 60 characters at most, saying what it is about.
- Examples: `log-20261122-093015.txt` and `handoff-20261122-175433-fix-safari-export.md`.

## Rules

- Create directories on first write, not on first run.
- Create files exclusively, with `open(path, "x")` or `New-Item`, which fails if the file exists. On a name clash, append `-2`, `-3`, and so on. Never overwrite.
- Never write into the skill folder at run time. It may be read-only or synced, and changes there are lost or leak into every installation.
- Never fall back to the working directory when a system location is unusable. Stop and report. Ignore relative values in `TMPDIR`, `XDG_*`, or `LOCALAPPDATA`.
- State when each temp file or directory is removed. Remove working directories (clones, builds, verification or repro directories) when the run ends, also when the task failed, after confirming they hold no unique work: no uncommitted or unpushed changes, stashes, or untracked files. If they do, or if that check cannot be completed, keep the directory and report its path. A failed test alone is no reason to keep it. Leave output meant for the user in place and report its path.
- Give the user both the native path and a `file://` URI. If the agent runs remotely, say how to copy the file out.
