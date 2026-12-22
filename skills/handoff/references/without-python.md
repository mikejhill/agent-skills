# Without Python

Reserve the file by hand, with the same guarantees as `scripts/new_handoff.py`. If any check fails, stop and report it; do not pick another location.

1. Pick the root from this list, taking the first that qualifies: Windows `TEMP`, `TMP`, `TMPDIR`; Unix `TMPDIR`, `TEMP`, `TMP`, `/tmp`, `/var/tmp`. It must be an absolute, existing directory you can write to, never the working directory, and private (Windows: inside `%USERPROFILE%`; Unix: check with `ls -ld` that it is yours and not group- or other-writable, or that it has the sticky bit `t` and is owned by you or `root`).
2. Create the handoff directory inside that root, and only there, one level at a time. Create or verify the parent before creating the child:
   - Windows (PowerShell): `$parent = New-Item -ItemType Directory -Force "$root\agent-skills"`; confirm its `LinkType` is empty. Then `$dir = New-Item -ItemType Directory -Force "$parent\handoff"`; confirm its `LinkType` is empty.
   - Unix: `umask 077; parent="$root/agent-skills-$(id -u)"; mkdir -p "$parent"`; confirm with `ls -ld "$parent"` that it is a plain directory (not a symlink), owned by you, mode `drwx------`. Then `dir="$parent/handoff"; mkdir -p "$dir"` and check `ls -ld "$dir"` the same way.
3. Create the file exclusively. `<stamp>` is the local time as `YYYYMMDD-HHMMSS`; `<slug>` is up to five words on the goal, in lowercase `a-z0-9` joined by hyphens, at most 60 characters:
   - Windows: `New-Item -ItemType File -Path "$dir\handoff-<stamp>-<slug>.md"`. It fails on any existing entry. If the error says the name exists, try the next suffix, up to 99; on any other error, stop.
   - Unix: `mktemp "$dir/handoff-<stamp>-<slug>.XXXXXX"`. It creates a new `0600` file with a random suffix and fails on any existing entry. The name has no `.md` extension; that is acceptable.

Write the link by hand too: `file:///C:/Users/<user>/AppData/Local/Temp/...` on Windows, `file:///tmp/...` on Unix, percent-encoding reserved characters.
