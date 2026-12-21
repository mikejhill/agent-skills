"""Codex adapter: `codex exec --json` with a temp CODEX_HOME.

Isolation: a fresh CODEX_HOME holds a copy of the user's auth.json, their model, reasoning
effort, and [windows] settings (nothing else from config.toml), with an elevated Windows
sandbox switched to unelevated (so no run asks for UAC), plus
`[[skills.config]] enabled = false` entries for every skill in the user's skill folders,
so they do not load. The with-arm places the skill under test in the run's repository at
.agents/skills/<name>/, which Codex discovers as a repo-scoped skill. Codex preloads only
names and descriptions; a skill counts as used when the agent's reads of its SKILL.md show
at least a quarter of its sections. Codex often reads only the first lines
(`Get-Content SKILL.md -TotalCount 15`) to decide whether a skill applies, and that is not
a use.

Codex resolves the user's home through the OS (not $HOME) on Windows, which is why user
skills are disabled through config rather than hidden with environment variables.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from pathlib import Path

from . import frontmatter, workspace
from .graders import Run

NAME = "codex"
API_ERROR = re.compile(r"(rate.?limit|usage limit|429|401|unauthorized|quota|stream disconnected)", re.I)


def exit_error(parsed: str | None, code: int, stderr: str) -> str:
    """Error for a nonzero exit. A parsed terminal error (turn.failed carries the API's own
    message, such as a 401) stays first, so the runner can still classify it."""
    note = f"codex exited {code}: {stderr.strip()[-300:]}"
    return f"{parsed} ({note[:200]})" if parsed else note


def release_auth(home: Path) -> None:
    workspace.release_credential(home / "auth.json", real_codex_home() / "auth.json")


def real_codex_home() -> Path:
    return Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")


def user_skill_files() -> list:
    """SKILL.md files Codex would load from the user's skill folders."""
    roots = [Path.home() / ".agents" / "skills", real_codex_home() / "skills"]
    out = []
    for root in roots:
        if not root.is_dir():
            continue
        seen = set()
        # Codex discovers nested and symlinked skills (for example a pack/<group>/<skill>/SKILL.md).
        for cur, dirs, files in os.walk(root, followlinks=True):
            real = os.path.realpath(cur)
            depth = len(Path(cur).relative_to(root).parts)
            if real in seen or depth > 6:
                dirs[:] = []
                continue
            seen.add(real)
            dirs.sort()
            if "SKILL.md" in files:
                out.append(Path(cur) / "SKILL.md")
    return sorted(out)


def minimal_config(path: Path) -> str:
    """Keep only the user's model, reasoning effort, and [windows] table.

    Everything else (MCP servers, plugins, hooks, notify, features) would change the agent
    under test or start side processes, so it is left out.
    """
    if not path.is_file():
        return ""
    keep, section = [], ""
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        stripped = line.strip()
        if stripped.startswith("["):
            section = stripped
            if section == "[windows]":
                keep.append("\n[windows]")
            continue
        if not stripped or stripped.startswith("#"):
            continue
        if section == "" and re.match(r"(model|model_reasoning_effort)\s*=", stripped):
            keep.insert(0, stripped)
        elif section == "[windows]":
            keep.append(stripped)
    return "\n".join(keep) + "\n" if keep else ""


_SANDBOX_KEY = re.compile(r"""^\s*(?:sandbox|"sandbox"|'sandbox')\s*=\s*(.*)$""")


def windows_sandbox_setup(config: str) -> str:
    """Never let a temp CODEX_HOME start the elevated Windows sandbox setup (a UAC prompt).

    The elevated sandbox keys its setup to files in the user's own Codex home (a setup marker
    and the sandbox users' credentials). A fresh home lacks them, so Codex reruns
    codex-windows-sandbox-setup.exe elevated. Copying them would copy credentials, so eval
    homes always use the unelevated sandbox: any `sandbox` assignment in the kept [windows]
    table is replaced, whatever its quoting, including a multi-line string.
    """
    out, closing = [], None
    for line in config.split("\n"):
        if closing:
            if closing in line:
                closing = None
            continue
        match = _SANDBOX_KEY.match(line)
        if match:
            value = match.group(1).strip()
            quote = value[:3] if value[:3] in ('"""', "'''") else None
            if quote and quote not in value[3:]:
                closing = quote
            out.append('sandbox = "unelevated"')
            continue
        out.append(line)
    return "\n".join(out)


def _toml_str(s: str) -> str:
    return '"' + s.replace("\\", "/").replace('"', '\\"') + '"'


# Latest Sol model (December 2026). Update when Codex ships a newer Sol; baselines are kept per model.
DEFAULT_MODEL = "gpt-6.2-sol"


class CodexHarness:
    name = NAME

    def __init__(self, model: str | None = None, judge_model: str | None = None, cli: str | None = None,
                 allow_unsandboxed: bool = False):
        self.cli = workspace.resolve_cli("codex", cli)
        # Codex does not report its model, so baselines need a pinned id to stay comparable.
        self.model = model or os.environ.get("EVALS_CODEX_MODEL") or DEFAULT_MODEL
        self.judge_model = judge_model or self.model
        self.allow_unsandboxed = allow_unsandboxed

    def version(self) -> str:
        out = subprocess.run([self.cli, "--version"], capture_output=True, text=True, timeout=60)
        return out.stdout.strip().split()[-1] if out.returncode == 0 and out.stdout.strip() else "unknown"

    def _home(self, run_dir: Path) -> Path:
        home = run_dir / "codex-home"
        home.mkdir(parents=True, exist_ok=True)
        real = real_codex_home()
        if (real / "auth.json").is_file():
            workspace.lend_credential(real / "auth.json", home / "auth.json")
        config = windows_sandbox_setup(minimal_config(real / "config.toml"))
        blocks = [f"\n[[skills.config]]\npath = {_toml_str(str(p))}\nenabled = false\n" for p in user_skill_files()]
        (home / "config.toml").write_text(config + "".join(blocks), encoding="utf-8")
        return home

    def _cmd(self, model: str, sandbox: str, network: bool, extra: list) -> list:
        cmd = [self.cli, "exec", "--json", "--skip-git-repo-check", "-s", sandbox]
        if model:
            cmd += ["-m", model]
        if network and sandbox == "workspace-write":  # full access already has network
            cmd += ["-c", "sandbox_workspace_write.network_access=true"]
        return cmd + extra + ["-"]

    def run(self, case, workdir: Path, run_dir: Path, skill_dir: Path | None) -> Run:
        if case.git_write and not self.allow_unsandboxed:
            return Run(final_message="", trace=[], tool_calls=[], created_files=[], workdir=workdir, usage={},
                       error="git_write case needs --allow-unsandboxed for Codex (runs with danger-full-access)")
        home = run_dir / "codex-home"
        try:
            return self._run(case, workdir, run_dir, skill_dir, home)
        finally:
            release_auth(home)

    def _run(self, case, workdir: Path, run_dir: Path, skill_dir: Path | None, home: Path) -> Run:
        self._home(run_dir)
        body = None
        if skill_dir is not None:
            installed = workdir / ".agents" / "skills" / skill_dir.name
            shutil.copytree(skill_dir, installed)
            # Grade reads against the copy the agent sees, captured before it can change.
            body = body_lines(installed / "SKILL.md")
            # Keep the skill copy out of the case's git history and status.
            exclude = workdir / ".git" / "info" / "exclude"
            exclude.parent.mkdir(parents=True, exist_ok=True)
            with open(exclude, "a", encoding="utf-8") as fh:
                fh.write("\n/.agents/\n")
        # The run folder is disposable, so the agent may always write there. Codex keeps .git
        # read-only under workspace-write; cases that commit or rewrite history need full access,
        # which the operator grants with --allow-unsandboxed.
        sandbox = "danger-full-access" if case.git_write else "workspace-write"
        env = dict(workspace.git_env(gitconfig=run_dir / "empty.gitconfig"), CODEX_HOME=str(home),
                   **workspace.run_temp_env(run_dir))
        before = workspace.snapshot(workdir)
        out_path, err_path = run_dir / "trace.jsonl", run_dir / "stderr.txt"
        code, secs, timed_out = workspace.run_process(
            self._cmd(self.model, sandbox, case.network, ["-C", str(workdir)]), cwd=workdir, env=env,
            stdin_text=case.prompt, timeout=case.timeout_seconds, stdout_path=out_path, stderr_path=err_path,
        )
        stderr = err_path.read_text(encoding="utf-8", errors="replace")
        run = parse_jsonl(out_path.read_text(encoding="utf-8", errors="replace").splitlines(), workdir, case.skill,
                          body)
        run.created_files = sorted(workspace.snapshot(workdir) - before)
        run.duration_s = round(secs, 1)
        if timed_out:
            # Outcome runs that time out are errors; trigger runs are still graded on what happened.
            run.note = f"timed out after {case.timeout_seconds}s"
            if case.kind == "outcome":
                run.error = run.note
            elif not run.acted:
                # Nothing to grade: a no-trigger case would pass only because the agent never started.
                run.error = f"{run.note} before the agent acted"
            if not run.usage or not run.usage.get("total"):
                run.usage = {}
        elif code not in (0, None) and not run.trace_has_result:
            run.error = exit_error(run.error, code, stderr)
        if not run.error and not run.trace_has_result and API_ERROR.search(stderr):
            run.error = "api error: " + API_ERROR.search(stderr).group(0)
        if skill_dir is None and any(c["tool"] == "Skill" for c in run.tool_calls):
            run.isolation = f"isolation: skill {case.skill} was read in the without-arm"
        elif run.user_skill_reads:
            run.isolation = f"isolation: the agent read {run.user_skill_reads} file(s) from your own skill folders"
        run.error = run.error or run.isolation
        return run

    def judge(self, prompt: str, run_dir: Path) -> str:
        jdir = workspace.new_run_dir("codex-judge")
        try:
            home = self._home(jdir)
            schema = jdir / "schema.json"
            schema.write_text(json.dumps({
                "type": "object", "additionalProperties": False, "required": ["pass", "reason"],
                "properties": {"pass": {"type": "boolean"}, "reason": {"type": "string"}},
            }), encoding="utf-8")
            work = jdir / "work"
            work.mkdir()
            cmd = self._cmd(self.judge_model, "read-only", False, ["-C", str(work), "--output-schema", str(schema)])
            workspace.run_process(cmd, cwd=work, env=dict(os.environ, CODEX_HOME=str(home)), stdin_text=prompt,
                                  timeout=300, stdout_path=jdir / "out.jsonl", stderr_path=jdir / "err.txt")
            run = parse_jsonl((jdir / "out.jsonl").read_text(encoding="utf-8", errors="replace").splitlines(),
                              work, "")
            return run.final_message
        finally:
            release_auth(jdir / "codex-home")
            workspace.remove_tree(jdir)


# Commands that read file contents; a path probe such as Test-Path or ls is not a read.
READ_RX = re.compile(
    r"(?<![\w-])(cat|type|Get-Content|gc|sed|head|tail|less|more|bat|nl|awk|grep|rg|Select-String|"
    r"python3?|py|open|ReadAllText)(?![\w-])(?!.*\s--files\b)", re.I)


SEGMENT_SPLIT = re.compile(r"&&|\|\||[;|\n]")
CD_RX = re.compile(r"(?<![\w-])(cd|Set-Location|pushd|sl)(?![\w-])", re.I)
BARE_SKILL_MD = re.compile(r"(?<![\\/\w])SKILL\.md", re.I)
# A SKILL.md path with no root: `SKILL.md`, `./SKILL.md`, `demo/SKILL.md`, not `/x/SKILL.md`.
RELATIVE_SKILL_MD = re.compile(r"(?:^|[\s'\"=])(?![\\/~$%]|[A-Za-z]:)[^\s'\"]*SKILL\.md", re.I)
ABSOLUTE_CD = re.compile(r"(?<![\w-])(?:cd|Set-Location|pushd|sl)\s+(?:-\S+\s+)?['\"]?(?:[\\/~$%]|[A-Za-z]:)", re.I)
# The start of any SKILL.md in a read's output, with or without line numbers.
SKILL_HEADER = re.compile(r"^\s*(?:\d+[:\s]\s*)?name:[^\n]*\n\s*(?:\d+[:\s]\s*)?description:", re.M)


def _skill_rx(skill: str):
    """The skill's SKILL.md by path (either slash style)."""
    return re.compile(r"[\\/]" + re.escape(skill) + r"[\\/]+SKILL\.md", re.I) if skill else None


def _user_depth(path: str, depth: int = 0) -> int:
    """Folder depth under the user's skills root after following `path`; -1 once it left."""
    for part in re.split(r"[\\/]+", path.strip("'\" ")):
        if depth >= 0 and part not in ("", "."):
            depth += -1 if part == ".." else 1
    return depth


def skill_reads(command: str, path_rx, folder_rx, user_rx) -> list:
    """The reads in a command, in order: "repo" for the run's own copy of the skill's SKILL.md,
    "user" for a file in the user's skill folders.

    A relative path counts for the folder an earlier segment changed into, so
    `cd ~/.agents/skills/x && cat SKILL.md` is a user read, not a use of the skill.
    """
    reads = []
    user_depth = -1  # 0 or more while the shell is inside a user skills folder
    in_repo = False  # after a cd into the run's copy of the skill
    for seg in SEGMENT_SPLIT.split(command):
        cd = CD_RX.search(seg)
        if cd:
            user_path = user_rx.search(seg)
            if user_path:
                user_depth, in_repo = _user_depth(user_path.group("rest")), False
            elif user_depth >= 0 and not ABSOLUTE_CD.search(seg):
                user_depth = _user_depth(seg[cd.end():], user_depth)
            else:
                user_depth = -1
                in_repo = bool(folder_rx is not None and folder_rx.search(seg)) or (
                    in_repo and not ABSOLUTE_CD.search(seg) and ".." not in seg)
            continue
        if not READ_RX.search(seg):
            continue
        found = [(m.start(), "user") for m in user_rx.finditer(seg)]
        # Look for other paths in what is left once user-folder paths are blanked out.
        rest = user_rx.sub(lambda m: " " * len(m.group()), seg)
        relative = RELATIVE_SKILL_MD.search(rest)
        if user_depth >= 0 and relative:
            found.append((relative.start(), "user"))
        else:
            repo = (path_rx is not None and path_rx.search(rest)) or (in_repo and BARE_SKILL_MD.search(rest))
            if repo:
                found.append((repo.start(), "repo"))
        reads += [kind for _, kind in sorted(found)]
    return reads


# Body lines shorter than this (fences, "- Yes.") could appear in output for other reasons.
MIN_BODY_LINE = 20
# Share of the skill's section lines a run must see before the skill counts as used.
MIN_COVERAGE = 0.25


def _norm(s: str) -> str:
    return " ".join(s.split())


def body_lines(skill_md: Path) -> list | None:
    """Distinctive lines of the SKILL.md sections, the instructions an agent reads to use the
    skill: from the first `## ` heading on (the whole body if it has none), not blank, not
    headings, not short, and not repeating frontmatter or intro text. The intro before the
    first section is left out: like the description, it says when the skill applies."""
    try:
        fm, body = frontmatter.split(skill_md.read_text(encoding="utf-8", errors="replace"))
    except (OSError, frontmatter.FrontmatterError):
        return None
    lines = body.splitlines()
    start = next((i for i, ln in enumerate(lines) if ln.startswith("## ")), 0)
    head = _norm(fm + " " + " ".join(lines[:start]))
    out = []
    for ln in lines[start:]:
        ln = _norm(ln)
        if len(ln) >= MIN_BODY_LINE and not ln.startswith("#") and ln not in head and ln not in out:
            out.append(ln)
    return out or None


def shown_lines(item: dict, body: list) -> set | None:
    """Body lines a SKILL.md read's output shows, or None when the item has no output."""
    output = item.get("aggregated_output")
    if not isinstance(output, str):
        return None
    text = _norm(output)
    return {ln for ln in body if ln in text}


def _user_skill_rx():
    """Paths into the user's own skill folders (either slash style)."""
    roots = [Path.home() / ".agents" / "skills", real_codex_home() / "skills"]
    alts = []
    for r in roots:
        parts = [re.escape(p) for p in r.as_posix().strip("/").split("/") if p]
        alts.append(r"[\\/]+".join(parts))
    # Commands are logged before the shell expands them.
    home_forms = r"(?:~|\$HOME|\$\{HOME\}|\$env:USERPROFILE|%USERPROFILE%)"
    alts.append(home_forms + r"[\\/]+\.agents[\\/]+skills")
    alts.append(home_forms + r"[\\/]+\.codex[\\/]+skills")
    return re.compile("(?:" + "|".join(alts) + r")(?![\w-])(?P<rest>[^\s'\";|&]*)", re.I)


def parse_jsonl(lines: list, workdir: Path, skill: str, body: list | None = None) -> Run:
    """Turn `codex exec --json` lines into a Run. Tool items map to Claude tool names.

    `body` holds the skill's section lines (see body_lines). With it, reads of SKILL.md fire
    once their outputs together show MIN_COVERAGE of them, so a peek at the frontmatter and
    intro to decide whether the skill applies is not a use. Without it, or for a read with
    no output, any successful read fires. A read chained with a command that failed counts
    only on the evidence of its output."""
    trace, calls, messages = [], [], []
    usage = {"input": 0, "cached_input": 0, "uncached_input": 0, "output": 0, "total": 0}
    turns, error, has_result = 0, None, False
    rx = _skill_rx(skill)
    folder_rx = re.compile(r"[\\/]" + re.escape(skill) + r"(?![\w-])", re.I) if skill else None
    user_rx = _user_skill_rx()
    user_reads = 0
    seen, fired = set(), False
    acted = False
    pending_error = None
    last_terminal = None
    for line in lines:
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            ev = json.loads(line)
        except ValueError:
            continue
        trace.append(line)
        etype = ev.get("type", "")
        if etype in ("turn.completed", "turn.failed"):
            last_terminal = etype
        if etype == "turn.completed":
            has_result = True
            error = None
            turns += 1
            u = ev.get("usage") or {}
            inp = int(u.get("input_tokens") or 0)
            cached = int(u.get("cached_input_tokens") or 0)
            out = int(u.get("output_tokens") or 0)
            usage["input"] += inp
            usage["cached_input"] += cached
            usage["uncached_input"] += max(inp - cached, 0)
            usage["output"] += out
            usage["total"] += inp + out
        elif etype == "error":
            # Intermediate diagnostics (a dropped stream that reconnects); the terminal event decides.
            msg = json.dumps(ev.get("message") or ev.get("error") or ev)[:300]
            pending_error = f"api error: {msg}" if API_ERROR.search(msg) else f"codex error: {msg}"
        elif etype == "turn.failed":
            msg = json.dumps(ev.get("error") or ev)[:300]
            error = f"api error: {msg}" if API_ERROR.search(msg) else f"codex turn failed: {msg}"
        elif etype == "item.completed":
            acted = True
            item = ev.get("item") or {}
            itype = item.get("type") or item.get("item_type")
            if itype in ("agent_message", "assistant_message"):
                messages.append(str(item.get("text") or ""))
            elif itype == "command_execution":
                command = item.get("command") or ""
                calls.append({"tool": "Bash", "input": {"command": command, "exit_code": item.get("exit_code")}})
                reads = skill_reads(str(command), rx, folder_rx, user_rx)
                repo, user = reads.count("repo"), reads.count("user")
                shown = shown_lines(item, body) if body else None
                if item.get("exit_code") != 0:
                    # The exit code is the chain's, not the read's, so go by the output. The run's
                    # own copy always exists and the user's may not, so output that a leading read
                    # of the run's copy explains is credited to it. When a user read comes first,
                    # a later one may have been skipped: assume the output is the user's.
                    headers = len(SKILL_HEADER.findall(str(item.get("aggregated_output") or "")))
                    if reads[:1] == ["repo"]:
                        user = user if headers > repo else 0
                    elif not headers and not shown:
                        user = 0
                    if not shown:
                        repo = 0
                if user:
                    user_reads += 1
                elif repo and not fired:
                    # A read with no output counts in full, as before.
                    seen |= shown or set()
                    if shown is None or len(seen) >= MIN_COVERAGE * len(body):
                        fired = bool(body)
                        calls.append({"tool": "Skill", "input": {"skill": skill}})
            elif itype == "file_change":
                if item.get("status") == "failed":
                    continue
                for ch in item.get("changes") or []:
                    tool = "Write" if ch.get("kind") == "add" else "Edit"
                    calls.append({"tool": tool, "input": {"file_path": ch.get("path"), "kind": ch.get("kind")}})
            elif itype == "mcp_tool_call":
                calls.append({"tool": f"mcp__{item.get('server')}__{item.get('tool')}",
                              "input": item.get("arguments") or {}})
            elif itype == "web_search":
                calls.append({"tool": "WebSearch", "input": {"query": item.get("query")}})
    if last_terminal is None and error is None and pending_error and not has_result:
        error = pending_error
    final = messages[-1] if messages else ""
    return Run(final_message=final, trace=trace, tool_calls=calls, created_files=[], workdir=workdir,
               usage=usage, turns=turns or None, error=error, trace_has_result=has_result,
               user_skill_reads=user_reads, acted=acted)
