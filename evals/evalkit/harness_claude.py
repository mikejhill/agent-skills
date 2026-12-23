"""Claude Code adapter: `claude -p --output-format stream-json` in an isolated config dir.

Isolation: each run gets a fresh CLAUDE_CONFIG_DIR, so the user's skills, plugins, rules,
hooks, settings, and MCP servers do not load. The with-arm copies the skill under test
into that dir's skills/ folder; the without-arm leaves it empty.

Claude Code also loads CLAUDE.md, CLAUDE.local.md, AGENTS.md, and .claude/rules/ from every
folder above the working folder. The run folder sits under the user's home on Windows, so
~/.claude/CLAUDE.md and ~/.claude/rules/ would load as if they belonged to a parent project.
The temp config's settings.json lists every such file above the working folder in
claudeMdExcludes, and a hook saves SessionStart (proof that it ran) and every InstructionsLoaded
event, one file each. A file outside the working folder (by its path or its target when it
loaded) is an isolation error; an unreadable event or a missing SessionStart leaves isolation
unverified, which also blocks the baseline. Agent runs and judge calls alike.

Two more sources bypass a fresh config dir. The copied login makes the CLI download the skills and
plugins enabled on the user's claude.ai account, in the background, so only some runs get them: the
temp settings turn both syncs off. And a runner started from a Claude Code session or a shell with
Claude variables passes them on (CLAUDE_CODE_PLUGIN_DIRS loads the user's own plugins), so runs keep
only the variables in KEEP_ENV. A synced skill or a plugin that is not built in is an isolation error.

Auth: CLAUDE_CODE_OAUTH_TOKEN (from `claude setup-token`) or ANTHROPIC_API_KEY if set;
otherwise the runner copies .credentials.json from the real config dir into the temp dir
for the run and deletes it after (Linux and Windows; macOS keeps it in the keychain, so
set CLAUDE_CODE_OAUTH_TOKEN there).
"""

from __future__ import annotations

import json
import os
import re
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

from . import workspace
from .graders import Run

NAME = "claude"
# Always the latest Sonnet (December 2026). Update when a newer Sonnet ships. The full ID, not the
# `sonnet` alias, because what the alias means depends on the installed CLI version.
DEFAULT_MODEL = "claude-sonnet-5-6"
DEFAULT_JUDGE_MODEL = DEFAULT_MODEL
NETWORK_TOOLS = ("WebFetch", "WebSearch")
HOOK_SCRIPT = Path(__file__).with_name("instructions_hook.py")
INSTRUCTIONS_LOG = "instructions"  # folder: one file per hook event
JUDGE_ISOLATION = "judge-isolation.txt"
# Instruction files Claude Code reads from each folder above the working folder.
ANCESTOR_FILES = ("CLAUDE.md", "CLAUDE.local.md", "AGENTS.md", ".claude/**")
# The only CLAUDE* and ANTHROPIC* variables a run inherits: login, endpoint, and machine setup. Any other
# can change behavior (plugins, sync, model, effort) depending on where the runner was started.
KEEP_ENV = {
    "CLAUDE_CODE_OAUTH_TOKEN", "ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_BASE_URL",
    "CLAUDE_CODE_GIT_BASH_PATH", "CLAUDE_CODE_CERT_STORE", "CLAUDE_CODE_CLIENT_CERT",
    "CLAUDE_CODE_CLIENT_KEY", "CLAUDE_CODE_CLIENT_KEY_PASSPHRASE",
}
SYNCED_SKILL_PREFIX = "anthropic-skills:"  # reserved by Claude Code for skills synced from claude.ai
RUN_PLUGIN_ORIGINS = ("builtin", "skills-dir")  # shipped with the CLI, or a folder inside the run
API_ERROR = re.compile(r"(API Error|rate.?limit|usage limit|overloaded|authentication|401|429|5\d\d )", re.I)


def _real_credentials() -> Path:
    return Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / ".credentials.json"


def _glob_literal(path: Path) -> str:
    """A path as a glob that matches only itself (forward slashes, metacharacters bracketed)."""
    return "".join(f"[{c}]" if c in "*?[]{}()!+@" else c for c in path.as_posix())


def ancestor_excludes(workdir: Path) -> list:
    """claudeMdExcludes patterns for every instruction file above `workdir` (not inside it)."""
    out = []
    # Both spellings of each parent: the CLI may report a resolved path (macOS /var -> /private/var).
    for path in (os.path.abspath(workdir), os.path.realpath(workdir)):
        for parent in Path(path).parents:
            base = _glob_literal(parent).rstrip("/")
            out.extend(p for p in (f"{base}/{name}" for name in ANCESTOR_FILES) if p not in out)
    return out


def _hook_command() -> str:
    parts = [Path(sys.executable).as_posix(), HOOK_SCRIPT.as_posix()]
    if workspace.IS_WIN:
        # Forward slashes in double quotes. A path the shell would still expand fails the
        # SessionStart check, so the run is an isolation error rather than unchecked.
        return " ".join(f'"{x}"' for x in parts)
    return " ".join(shlex.quote(x) for x in parts)


def write_settings(cfg: Path, workdir: Path) -> None:
    """User settings for the temp config: ancestor exclusions, no claude.ai sync, and the
    instructions log hook."""
    hook = [{"hooks": [{"type": "command", "command": _hook_command()}]}]
    settings = {
        "claudeMdExcludes": ancestor_excludes(workdir),
        "syncClaudeAiSkills": False,
        "syncClaudeAiPlugins": False,
        # SessionStart proves the hook runs, so an empty log can't pass for a clean one.
        "hooks": {"SessionStart": hook, "InstructionsLoaded": hook},
    }
    (cfg / "settings.json").write_text(json.dumps(settings, indent=2), encoding="utf-8")


def _inside(path: str, workdir: Path) -> bool:
    """Whether `path` is inside `workdir`, compared as written (no symlinks resolved now: the
    hook already recorded the target at load time, and the run may have changed links since)."""
    target = Path(os.path.abspath(path))
    roots = {Path(os.path.abspath(workdir)), Path(os.path.realpath(workdir))}
    return any(target == r or r in target.parents for r in roots)


def check_instructions(log_dir: Path, workdir: Path) -> tuple:
    """Read the hook's events. Returns (leaks, gaps): instruction files loaded from outside
    `workdir` (by the path and by its target when loaded), and reasons the evidence is
    incomplete (the hook never ran, or an event could not be read)."""
    leaks, gaps, started = [], [], False
    files = sorted(log_dir.glob("*.json")) if log_dir.is_dir() else []
    for f in files:
        try:
            event = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            event = None
        name = event.get("hook_event_name") if isinstance(event, dict) else None
        if name == "SessionStart":
            started = True
            continue
        paths = [event.get(k) for k in ("file_path", "resolved_path")] if name == "InstructionsLoaded" else []
        if not paths or not all(isinstance(x, str) and x for x in paths):
            if "unreadable hook event" not in gaps:
                gaps.append("unreadable hook event")
            continue
        if not all(_inside(x, workdir) for x in paths):
            shown = str(Path(os.path.abspath(paths[0])))
            if shown not in leaks:
                leaks.append(shown)
    if not started:
        gaps.insert(0, "no SessionStart hook event (the hook did not run)")
    return leaks, gaps


def instruction_isolation(log_dir: Path, workdir: Path, who: str = "") -> str | None:
    """The isolation error for a run's hook events, or None when they show a clean run."""
    leaks, gaps = check_instructions(log_dir, workdir)
    if leaks:
        return f"isolation: instruction files outside the run{who}: " + "; ".join(leaks[:5])
    if gaps:
        return f"isolation: instruction check unverified{who}: " + "; ".join(gaps)
    return None


def outside_items(event: dict) -> list:
    """Skills and plugins in an init event that came from the user's account or machine."""
    skills = event.get("skills")
    plugins = event.get("plugins")
    out = [s for s in (skills if isinstance(skills, list) else [])
           if isinstance(s, str) and s.startswith(SYNCED_SKILL_PREFIX)]
    for plugin in plugins if isinstance(plugins, list) else []:
        source = plugin.get("source") if isinstance(plugin, dict) else None
        if isinstance(source, str) and source.rpartition("@")[2] not in RUN_PLUGIN_ORIGINS:
            out.append(f"plugin {source}")
    return out


def synced_items(cfg: Path) -> list:
    """Skills and plugins the CLI downloaded from claude.ai into the temp config. The download runs in
    the background, so it can land after the init event listed what was loaded."""
    out = [SYNCED_SKILL_PREFIX + f.parent.name for f in sorted((cfg / "skills" / "synced").rglob("SKILL.md"))]
    out += [f"plugin {f.parent.parent.name}@synced"
            for f in sorted((cfg / "plugins" / "synced").rglob("plugin.json")) if f.parent.name == ".claude-plugin"]
    return out


def account_isolation(items: list, who: str = "") -> str | None:
    """The isolation error for skills or plugins of the user's own, or None when there are none."""
    names = list(dict.fromkeys(items))
    if not names:
        return None
    more = f" and {len(names) - 5} more" if len(names) > 5 else ""
    return f"isolation: your own skills or plugins loaded{who}: " + ", ".join(names[:5]) + more


class ClaudeHarness:
    name = NAME

    def __init__(self, model: str | None = None, judge_model: str | None = None, cli: str | None = None):
        self.cli = workspace.resolve_cli("claude", cli)
        self.model = model or DEFAULT_MODEL
        self.judge_model = judge_model or DEFAULT_JUDGE_MODEL

    def version(self) -> str:
        out = subprocess.run([self.cli, "--version"], capture_output=True, text=True, timeout=60,
                             creationflags=workspace.NO_WINDOW)
        return out.stdout.strip().split(" ")[0] if out.returncode == 0 else "unknown"

    # -- config dir --------------------------------------------------------------------
    def _config_dir(self, run_dir: Path, skill_dir: Path | None, workdir: Path) -> Path:
        cfg = run_dir / "claude-config"
        (cfg / "skills").mkdir(parents=True, exist_ok=True)
        write_settings(cfg, workdir)
        if skill_dir is not None:
            shutil.copytree(skill_dir, cfg / "skills" / skill_dir.name)
        if not (os.environ.get("CLAUDE_CODE_OAUTH_TOKEN") or os.environ.get("ANTHROPIC_API_KEY")):
            cred = _real_credentials()
            if cred.is_file():
                workspace.lend_credential(cred, cfg / ".credentials.json")
        return cfg

    def _env(self, cfg: Path) -> dict:
        base = {k: v for k, v in os.environ.items()
                if k in KEEP_ENV or not k.upper().startswith(("CLAUDE", "ANTHROPIC"))}
        return dict(workspace.git_env(base, gitconfig=cfg.parent / "empty.gitconfig"), CLAUDE_CONFIG_DIR=str(cfg),
                    EVALS_INSTRUCTIONS_LOG=str(cfg.parent / INSTRUCTIONS_LOG), **workspace.run_temp_env(cfg.parent))

    # -- one agent run -----------------------------------------------------------------
    def run(self, case, workdir: Path, run_dir: Path, skill_dir: Path | None) -> Run:
        try:
            return self._run(case, workdir, run_dir, skill_dir)
        finally:
            workspace.release_credential(run_dir / "claude-config" / ".credentials.json", _real_credentials())

    def _run(self, case, workdir: Path, run_dir: Path, skill_dir: Path | None) -> Run:
        cfg = self._config_dir(run_dir, skill_dir, workdir)
        tools = list(case.allowed_tools)
        if case.network:
            tools += [t for t in NETWORK_TOOLS if t not in tools]
        cmd = [
            self.cli, "-p", "--output-format", "stream-json", "--verbose",
            "--model", self.model, "--max-turns", str(case.max_turns),
            "--strict-mcp-config", "--no-session-persistence",
        ]
        # --tools sets what exists; --allowedTools pre-approves it. Skill is always available so the
        # skill under test can load.
        if "Skill" not in tools:
            tools.append("Skill")
        cmd += ["--tools", ",".join(tools), "--allowedTools", ",".join(tools)]
        before = workspace.snapshot(workdir)
        out_path, err_path = run_dir / "trace.jsonl", run_dir / "stderr.txt"
        code, secs, timed_out = workspace.run_process(
            cmd, cwd=workdir, env=self._env(cfg), stdin_text=case.message(skill_dir is not None, "/"),
            timeout=case.timeout_seconds, stdout_path=out_path, stderr_path=err_path,
        )
        run = parse_stream(out_path.read_text(encoding="utf-8", errors="replace").splitlines(), workdir)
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
            stderr = err_path.read_text(encoding="utf-8", errors="replace").strip()
            run.error = f"claude exited {code}: {stderr[-300:]}"
        instructions = instruction_isolation(run_dir / INSTRUCTIONS_LOG, workdir)
        loaded = run.loaded_skills
        if loaded is not None and skill_dir is not None and skill_dir.name not in loaded:
            run.error = run.error or f"isolation: skill {skill_dir.name} was not loaded in the with-arm"
        if loaded is not None and skill_dir is None and case.skill in loaded:
            run.isolation = f"isolation: skill {case.skill} leaked into the without-arm"
            run.error = run.error or run.isolation
        own = account_isolation(run.outside_items + synced_items(cfg))
        if own:
            run.isolation = run.isolation or own
            run.error = run.error or own
        # A confirmed leak (skill or instruction file) outranks missing instruction evidence.
        if instructions and (not run.isolation or "outside the run" in instructions):
            run.isolation = instructions
            run.error = run.error or instructions
        return run

    # -- judge -------------------------------------------------------------------------
    def judge_isolation(self, run_dir: Path) -> str | None:
        """An isolation error if any judge call for this run loaded outside instructions, skills, or plugins."""
        marker = run_dir / JUDGE_ISOLATION
        if not marker.is_file():
            return None
        lines = marker.read_text(encoding="utf-8").splitlines()
        # A confirmed leak outranks missing evidence.
        return next((x for x in lines if "unverified" not in x), lines[0] if lines else "isolation: judge")

    def judge(self, prompt: str, run_dir: Path) -> str:
        jdir = workspace.new_run_dir("judge")
        try:
            cfg = self._config_dir(jdir, None, jdir)
            cmd = [
                self.cli, "-p", "--output-format", "stream-json", "--verbose", "--model", self.judge_model,
                "--max-turns", "1", "--tools", "", "--disable-slash-commands",
                "--strict-mcp-config", "--no-session-persistence",
            ]
            code, _, _ = workspace.run_process(
                cmd, cwd=jdir, env=self._env(cfg), stdin_text=prompt, timeout=180,
                stdout_path=jdir / "out.jsonl", stderr_path=jdir / "err.txt",
            )
            out = (jdir / "out.jsonl").read_text(encoding="utf-8", errors="replace")
            verdict = parse_stream(out.splitlines(), jdir)
            problem = (account_isolation(verdict.outside_items + synced_items(cfg), " (judge)")
                       or instruction_isolation(jdir / INSTRUCTIONS_LOG, jdir, " (judge)"))
            if problem:
                # No verdict, and the run that asked records the problem (see judge_isolation).
                with open(run_dir / JUDGE_ISOLATION, "a", encoding="utf-8") as fh:
                    fh.write(problem + "\n")
                return ""
            return verdict.final_message
        finally:
            workspace.release_credential(jdir / "claude-config" / ".credentials.json", _real_credentials())
            workspace.remove_tree(jdir)


def _usage(u: dict) -> dict:
    fresh = int(u.get("input_tokens") or 0)
    created = int(u.get("cache_creation_input_tokens") or 0)
    read = int(u.get("cache_read_input_tokens") or 0)
    out = int(u.get("output_tokens") or 0)
    return {
        "input": fresh + created + read,
        "cached_input": read,
        "uncached_input": fresh + created,
        "output": out,
        "total": fresh + created + read + out,
    }


def parse_stream(lines: list, workdir: Path) -> Run:
    """Turn stream-json lines into a Run."""
    trace, calls = [], []
    final, usage, turns, cost, error = "", {}, None, None, None
    loaded = None
    outside = []
    model = None
    has_result = False
    acted = False
    for line in lines:
        line = line.strip()
        if not line:
            continue
        try:
            ev = json.loads(line)
        except ValueError:
            continue
        etype = ev.get("type")
        if etype == "stream_event":
            continue
        trace.append(line)
        if etype == "system" and ev.get("subtype") == "init":
            # A missing or malformed list is not evidence of an empty one: keep None.
            skills = ev.get("skills")
            loaded = [str(s).split(":")[-1] for s in skills] if isinstance(skills, list) else None
            outside.extend(x for x in outside_items(ev) if x not in outside)
            model = ev.get("model")
        elif etype == "assistant":
            acted = True
            for block in (ev.get("message") or {}).get("content") or []:
                if block.get("type") == "tool_use":
                    calls.append({"tool": block.get("name"), "input": block.get("input") or {}})
        elif etype == "result":
            has_result = True
            final = str(ev.get("result") or "")
            usage = _usage(ev.get("usage") or {})
            turns = ev.get("num_turns")
            cost = ev.get("total_cost_usd")
            subtype = str(ev.get("subtype", ""))
            if ev.get("is_error") or subtype.startswith("error"):
                if API_ERROR.search(final + " " + subtype):
                    error = f"api error: {final[:200]}"
                elif subtype != "error_max_turns":
                    # The turn cap is a case setting; trigger cases are graded on what happened by then.
                    error = f"claude {subtype or 'error'}: {final[:200]}"
    return Run(final_message=final, trace=trace, tool_calls=calls, created_files=[], workdir=workdir,
               usage=usage, turns=turns, cost_usd=cost, error=error, loaded_skills=loaded,
               outside_items=outside,
               trace_has_result=has_result, model=model, acted=acted)
