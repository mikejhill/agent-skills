"""Codex adapter: `codex exec --json` with a temp CODEX_HOME.

Isolation: a fresh CODEX_HOME holds a copy of the user's auth.json, their model and
[windows] settings (nothing else from config.toml), and a pinned reasoning effort, with an elevated
Windows sandbox switched to unelevated (so no run asks for UAC), plus
`[[skills.config]] enabled = false` entries for every skill in the user's skill folders,
so they do not load. The copied login would also bring in the user's ChatGPT account: its
connected apps (Slack, Gmail, Drive, GitHub) as tools of a hosted MCP server, and its installed
plugins, which Codex downloads. ACCOUNT_OFF turns both features off, and a call to any MCP server,
in a run or a judge call, is an isolation error. The with-arm places the skill under test in the temp
home at skills/<name>/, where Codex finds it as a user's own skill. Codex 0.176+
lists only names and paths by default; the temp config shows descriptions too, as the owner's Codex
does, so a trigger case tests the name and description. A skill counts as used when the agent's reads of its SKILL.md show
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
# Features that load content from the user's ChatGPT account through the copied login.
ACCOUNT_OFF = "apps = false\nplugins = false\n"
# Codex 0.176+ lists skills by name only by default. The owner's Codex shows descriptions, so runs do too.
FEATURES = "\n[features]\n" + ACCOUNT_OFF + "omit_skill_descriptions = false\n"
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
    """Keep only the user's model and [windows] table. The runner pins the reasoning effort itself.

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
        if section == "" and re.match(r"model\s*=", stripped):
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


# Always the latest Sol (December 2026). Update when Codex ships a newer Sol; baselines are kept per model.
DEFAULT_MODEL = "gpt-6.2-sol"
# Pinned whatever the user's config says. Baselines record it, because results at different efforts are
# not comparable.
REASONING_EFFORT = "medium"
# Where the skill under test is installed. Codex opens a skill in the workspace more often than one in its
# home, so baselines record this too. Change the value whenever the install location changes.
SKILL_INSTALL = "home"


class CodexHarness:
    name = NAME
    effort = REASONING_EFFORT
    setup = {"effort": REASONING_EFFORT, "install": SKILL_INSTALL, "descriptions": True}  # kept with each baseline entry

    def __init__(self, model: str | None = None, judge_model: str | None = None, cli: str | None = None,
                 allow_unsandboxed: bool = False):
        self.cli = workspace.resolve_cli("codex", cli)
        # Codex does not report its model, so baselines need a pinned id to stay comparable.
        self.model = model or DEFAULT_MODEL
        self.judge_model = judge_model or self.model
        self.allow_unsandboxed = allow_unsandboxed

    def version(self) -> str:
        out = subprocess.run([self.cli, "--version"], capture_output=True, text=True, timeout=60,
                             creationflags=workspace.NO_WINDOW)
        return out.stdout.strip().split()[-1] if out.returncode == 0 and out.stdout.strip() else "unknown"

    def _home(self, run_dir: Path) -> Path:
        home = run_dir / "codex-home"
        home.mkdir(parents=True, exist_ok=True)
        real = real_codex_home()
        if (real / "auth.json").is_file():
            workspace.lend_credential(real / "auth.json", home / "auth.json")
        config = windows_sandbox_setup(minimal_config(real / "config.toml"))
        blocks = [f"\n[[skills.config]]\npath = {_toml_str(str(p))}\nenabled = false\n" for p in user_skill_files()]
        (home / "config.toml").write_text(
            f'model_reasoning_effort = "{self.effort}"\n' + config + FEATURES + "".join(blocks), encoding="utf-8")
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
            # In the temp home, as a user's own skill, never in the workspace: an agent that lists its
            # files there opens any skill it finds, even one Codex hides from the model.
            installed = home / "skills" / skill_dir.name
            shutil.copytree(skill_dir, installed)
            # Grade reads against the copy the agent sees, captured before it can change.
            body = body_lines(installed / "SKILL.md")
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
            stdin_text=case.message(skill_dir is not None, "$"), timeout=case.timeout_seconds, stdout_path=out_path, stderr_path=err_path,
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
        # A call that reached the user's accounts is reported ahead of any other leak.
        run.isolation = outside_calls_isolation(run.outside_items) or run.isolation
        run.error = run.error or run.isolation
        return run

    def judge_isolation(self, run_dir: Path) -> str | None:
        """An isolation error if any judge call for this run called an app or MCP server."""
        return workspace.judge_isolation(run_dir)

    def judge(self, prompt: str, run_dir: Path) -> str:
        if self.judge_isolation(run_dir):
            return ""  # an earlier judge call reached an app: the run is invalid, so don't risk another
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
            problem = outside_calls_isolation(run.outside_items, " (judge)")
            if problem:
                # No verdict, and the run that asked records the problem (see judge_isolation).
                workspace.record_judge_isolation(run_dir, problem)
                return ""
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
# As SEGMENT_SPLIT, but keeps an unspaced `|` with its segment: `rg 'a|b' file` is one read.
USER_SEGMENT_SPLIT = re.compile(r"&&|\|\||[;\n]|\s\|\s")
HOME = r"(?:~|\$HOME|\$\{HOME\}|\$env:USERPROFILE|%USERPROFILE%)"
HOME_CD = re.compile(r"(?<![\w-])(?:cd|Set-Location|pushd|sl)\s+['\"]?" + HOME + r"['\"]?[\\/]?\s*$", re.I)
ANY_SKILL_MD = re.compile(r"SKILL\.md", re.I)
# The start of any SKILL.md in a read's output, with or without line numbers.
SKILL_HEADER = re.compile(r"^\s*(?:\d+[:\s]\s*)?name:[^\n]*\n\s*(?:\d+[:\s]\s*)?description:", re.M)


def _skill_rx(skill: str):
    """The skill's SKILL.md by path (either slash style)."""
    return re.compile(r"[\\/]" + re.escape(skill) + r"[\\/]+SKILL\.md", re.I) if skill else None


def reads_file(command: str, path_rx, folder_rx=None) -> bool:
    """Whether one shell segment reads a file matching path_rx, or reads a bare SKILL.md
    after an earlier segment changed into a folder matching folder_rx."""
    in_folder = False
    for seg in SEGMENT_SPLIT.split(command):
        if folder_rx is not None and CD_RX.search(seg) and folder_rx.search(seg):
            in_folder = True
            continue
        if not READ_RX.search(seg):
            continue
        if path_rx.search(seg) or (in_folder and BARE_SKILL_MD.search(seg)):
            return True
    return False


def reads_user_skills(command: str, user_rx) -> str | None:
    """How a command may read from the user's own skill folders: "path" when a segment reads a
    path there, "cd" when a SKILL.md is named after a segment changed into one (or into the
    home folder), else None.

    This does not follow the shell (later cd, popd, ||, skipped segments). A command that goes
    into the user's folders and then reads a SKILL.md somewhere else counts too: a false
    isolation error is visible and rerun, while a missed leak would score the wrong skill.
    """
    entered = found = False
    for seg in USER_SEGMENT_SPLIT.split(command):
        if READ_RX.search(seg):
            if user_rx.search(seg):
                return "path"
            found = found or (entered and bool(ANY_SKILL_MD.search(seg)))
        entered = entered or bool(HOME_CD.search(seg) or (CD_RX.search(seg) and user_rx.search(seg)))
    return "cd" if found else None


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
    for folder in ("agents", "codex"):
        alts.append(HOME + r"['\"]?[\\/]+\." + folder + r"[\\/]+skills")
    return re.compile("(" + "|".join(alts) + ")", re.I)


# Codex's own discovery tools, which exist in every run and list what the available servers offer.
# Reading a resource is not among them: it reaches a server.
DISCOVERY_CALLS = {("codex", "list_mcp_resources"), ("codex", "list_mcp_resource_templates")}


def is_outside_call(item: dict) -> bool:
    """Whether an item is an MCP call that reached a server. Runs configure none, so any such server
    is the user's. A discovery call that found nothing, failed, or has no result yet did not."""
    if (item.get("type") or item.get("item_type")) != "mcp_tool_call":
        return False
    if (item.get("server"), item.get("tool")) not in DISCOVERY_CALLS:
        return True
    if not item.get("result"):
        return False
    try:
        found = json.loads(item["result"]["content"][0]["text"])
        return any(found.values())  # resources, templates, deferred servers: empty lists when isolated
    except (AttributeError, IndexError, KeyError, TypeError, ValueError):
        return True  # an unknown shape is not evidence of an empty listing


def outside_calls_isolation(calls: list, who: str = "") -> str | None:
    """The isolation error for calls to the user's apps or MCP servers, or None when there are none.
    Names only: arguments and results can hold private content."""
    names = list(dict.fromkeys(calls))
    if not names:
        return None
    more = f" and {len(names) - 5} more" if len(names) > 5 else ""
    return f"isolation: your own connected apps or MCP servers were called{who}: " + ", ".join(names[:5]) + more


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
    outside = []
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
        if etype in ("item.started", "item.completed"):
            # A started call counts: it may have reached the service even if the run timed out
            # before it completed.
            called = ev.get("item") or {}
            if is_outside_call(called):
                outside.append(f"{called.get('server')}/{called.get('tool')}")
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
                failed = item.get("exit_code") != 0
                shown = shown_lines(item, body) if body else None
                output = item.get("aggregated_output")
                user_read = reads_user_skills(str(command), user_rx)
                if user_read:
                    # The exit code is the chain's, not the read's, and a listing can name SKILL.md
                    # too, so without a plain successful read go by whether the output shows a
                    # skill. It cannot say whose, so it counts as the user's.
                    trusted = not failed and (user_read == "path" or not isinstance(output, str))
                    if trusted or shown or SKILL_HEADER.search(str(output or "")):
                        user_reads += 1
                elif rx and reads_file(str(command), rx, folder_rx) and (shown or not failed):
                    if not body:
                        calls.append({"tool": "Skill", "input": {"skill": skill}})
                    elif not fired:
                        # A read with no output counts in full, as before.
                        seen |= shown or set()
                        if shown is None or len(seen) >= MIN_COVERAGE * len(body):
                            fired = True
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
               user_skill_reads=user_reads, outside_items=outside, acted=acted)
