"""Claude Code adapter: `claude -p --output-format stream-json` in an isolated config dir.

Isolation: each run gets a fresh CLAUDE_CONFIG_DIR, so the user's skills, plugins, rules,
hooks, settings, and MCP servers do not load. The with-arm copies the skill under test
into that dir's skills/ folder; the without-arm leaves it empty.

Claude Code also loads CLAUDE.md, CLAUDE.local.md, AGENTS.md, and .claude/rules/ from every
folder above the working folder. The run folder sits under the user's home on Windows, so
~/.claude/CLAUDE.md and ~/.claude/rules/ would load as if they belonged to a parent project.
The temp config's settings.json lists every such file above the working folder in
claudeMdExcludes, and a hook logs SessionStart (proof that it ran) and every InstructionsLoaded
event. A file whose resolved path is outside the working folder, an unreadable event, or a
missing SessionStart is an isolation error, for agent runs and judge calls alike.

Auth: CLAUDE_CODE_OAUTH_TOKEN (from `claude setup-token`) or ANTHROPIC_API_KEY if set;
otherwise the runner copies .credentials.json from the real config dir into the temp dir
for the run and deletes it after (Linux and Windows; macOS keeps it in the keychain, so
set CLAUDE_CODE_OAUTH_TOKEN there).
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

from . import workspace
from .graders import Run

NAME = "claude"
DEFAULT_MODEL = "sonnet"
DEFAULT_JUDGE_MODEL = "sonnet"
NETWORK_TOOLS = ("WebFetch", "WebSearch")
HOOK_SCRIPT = Path(__file__).with_name("instructions_hook.py")
INSTRUCTIONS_LOG = "instructions.jsonl"
JUDGE_ISOLATION = "judge-isolation.txt"
# Instruction files Claude Code reads from each folder above the working folder.
ANCESTOR_FILES = ("CLAUDE.md", "CLAUDE.local.md", "AGENTS.md", ".claude/**")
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
    # Forward slashes and double quotes work in the POSIX shell and on Windows alike.
    return f'"{Path(sys.executable).as_posix()}" "{HOOK_SCRIPT.as_posix()}"'


def write_settings(cfg: Path, workdir: Path) -> None:
    """User settings for the temp config: ancestor exclusions and the instructions log hook."""
    hook = [{"hooks": [{"type": "command", "command": _hook_command()}]}]
    settings = {
        "claudeMdExcludes": ancestor_excludes(workdir),
        # SessionStart proves the hook runs, so an empty log can't pass for a clean one.
        "hooks": {"SessionStart": hook, "InstructionsLoaded": hook},
    }
    (cfg / "settings.json").write_text(json.dumps(settings, indent=2), encoding="utf-8")


def _inside(path: str, workdir: Path) -> bool:
    """Whether `path`, symlinks resolved, is inside the resolved `workdir`."""
    root, target = Path(os.path.realpath(workdir)), Path(os.path.realpath(path))
    return target == root or root in target.parents


def outside_instructions(log: Path, workdir: Path) -> list:
    """Isolation problems in the hook's log: instruction files loaded from outside `workdir`,
    unreadable events, or no sign that the hook ran at all (then nothing was checked)."""
    if not log.is_file():
        return ["no hook events (the instruction check did not run)"]
    found, started = [], False
    for line in log.read_text(encoding="utf-8", errors="replace").splitlines():
        if not line.strip():
            continue
        try:
            event = json.loads(line)
            name = event.get("hook_event_name")
        except (ValueError, AttributeError):
            event, name = {}, None
        if name == "SessionStart":
            started = True
            continue
        path = event.get("file_path") if name == "InstructionsLoaded" else None
        if not path:
            problem = "unreadable hook event"
        elif _inside(path, workdir):
            continue
        else:
            problem = str(Path(os.path.abspath(path)))
        if problem not in found:
            found.append(problem)
    if not started:
        found.insert(0, "no SessionStart hook event (the instruction check did not run)")
    return found


class ClaudeHarness:
    name = NAME

    def __init__(self, model: str | None = None, judge_model: str | None = None, cli: str | None = None):
        self.cli = workspace.resolve_cli("claude", cli)
        self.model = model or DEFAULT_MODEL
        self.judge_model = judge_model or DEFAULT_JUDGE_MODEL

    def version(self) -> str:
        out = subprocess.run([self.cli, "--version"], capture_output=True, text=True, timeout=60)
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
        env = dict(workspace.git_env(gitconfig=cfg.parent / "empty.gitconfig"), CLAUDE_CONFIG_DIR=str(cfg),
                   EVALS_INSTRUCTIONS_LOG=str(cfg.parent / INSTRUCTIONS_LOG), **workspace.run_temp_env(cfg.parent))
        env.pop("CLAUDECODE", None)
        return env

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
            cmd, cwd=workdir, env=self._env(cfg), stdin_text=case.prompt,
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
        leaked = outside_instructions(run_dir / INSTRUCTIONS_LOG, workdir)
        if leaked:
            run.isolation = "isolation: instruction files outside the run: " + "; ".join(leaked[:5])
            run.error = run.error or run.isolation
        loaded = run.loaded_skills
        if loaded is not None and skill_dir is not None and skill_dir.name not in loaded:
            run.error = run.error or f"isolation: skill {skill_dir.name} was not loaded in the with-arm"
        if loaded is not None and skill_dir is None and case.skill in loaded:
            run.isolation = run.isolation or f"isolation: skill {case.skill} leaked into the without-arm"
            run.error = run.error or run.isolation
        return run

    # -- judge -------------------------------------------------------------------------
    def judge_isolation(self, run_dir: Path) -> str | None:
        """An isolation error if any judge call for this run loaded outside instructions."""
        marker = run_dir / JUDGE_ISOLATION
        if not marker.is_file():
            return None
        first = marker.read_text(encoding="utf-8").splitlines()[0]
        return f"isolation: instruction files outside the run (judge): {first}"

    def judge(self, prompt: str, run_dir: Path) -> str:
        jdir = workspace.new_run_dir("judge")
        try:
            cfg = self._config_dir(jdir, None, jdir)
            cmd = [
                self.cli, "-p", "--output-format", "json", "--model", self.judge_model,
                "--max-turns", "1", "--tools", "", "--disable-slash-commands",
                "--strict-mcp-config", "--no-session-persistence",
            ]
            code, _, _ = workspace.run_process(
                cmd, cwd=jdir, env=self._env(cfg), stdin_text=prompt, timeout=180,
                stdout_path=jdir / "out.json", stderr_path=jdir / "err.txt",
            )
            leaked = outside_instructions(jdir / INSTRUCTIONS_LOG, jdir)
            if leaked:
                # No verdict, and the run that asked records the leak (see judge_isolation).
                with open(run_dir / JUDGE_ISOLATION, "a", encoding="utf-8") as fh:
                    fh.write("; ".join(leaked[:5]) + "\n")
                return ""
            try:
                return str(json.loads((jdir / "out.json").read_text(encoding="utf-8")).get("result", ""))
            except ValueError:
                return ""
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
               trace_has_result=has_result, model=model, acted=acted)
