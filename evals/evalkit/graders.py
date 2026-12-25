"""Grade one run. Graders follow `claude plugin eval` semantics plus a `command` type."""

from __future__ import annotations

import fnmatch
import json
import os
import re
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

from . import workspace
from .cases import Case, Grader

JUDGE_VOTES = 3
JUDGE_TRACE_HEAD = 12
JUDGE_TRACE_TAIL = 12
MAX_JUDGE_CHARS = 60_000
# A command grader exits with this (EX_TEMPFAIL) when it cannot reach a verdict.
NOT_GRADED = 75

JUDGE_TEMPLATE = """You are grading an AI coding agent's run against a rubric.
Judge only what the evidence shows. Formatting differences do not matter unless the rubric says so.

<task>
{prompt}
</task>

<rubric>
{criteria}
</rubric>

<evidence kind="{focus}">
{evidence}
</evidence>

Answer with only a JSON object: {{"pass": true or false, "reason": "<one sentence>"}}"""


@dataclass
class Run:
    """What an adapter returns for one agent run."""

    final_message: str
    trace: list  # raw event lines (JSON strings)
    tool_calls: list  # [{"tool": name, "input": dict}], Codex mapped to Claude tool names
    created_files: list  # workdir-relative POSIX paths created during the run
    workdir: Path
    usage: dict  # input, cached_input, uncached_input, output, total
    turns: int | None = None
    duration_s: float | None = None
    cost_usd: float | None = None
    error: str | None = None
    note: str | None = None  # e.g. timed out; the run is still graded
    loaded_skills: list | None = None  # skills the harness reported as available, if it reports them
    outside_items: list = field(default_factory=list)  # the user's own skills and plugins that loaded, or apps called
    trace_has_result: bool = False
    model: str | None = None  # model id the harness reported, if any
    user_skill_reads: int = 0  # commands that touched the user's own skill folders (Codex)
    acted: bool = False  # the agent produced at least one message or tool call
    isolation: str | None = None  # leak evidence, kept even when another error is the run's error


@dataclass
class GraderResult:
    name: str
    type: str
    passed: bool | None  # None = not run (skipped)
    scored: bool
    weight: float
    detail: str = ""

    def to_json(self) -> dict:
        return dict(self.__dict__)


def _target_text(run: Run, target) -> str:
    if target in (None, "last_message"):
        return run.final_message
    if target == "trace":
        return "\n".join(run.trace)
    if target == "files":
        return "\n".join(run.created_files)
    if isinstance(target, dict) and target.get("source") == "file":
        path = (run.workdir / str(target.get("path", ""))).resolve()
        if run.workdir.resolve() not in path.parents or not path.is_file():
            return ""
        return path.read_text(encoding="utf-8", errors="replace")
    if isinstance(target, dict) and target.get("source") == "temp":
        # The run's private temp folder, for files a skill saves outside the working directory.
        temp = run.workdir.parent / "tmp"
        if not workspace._plain_dir(temp):  # the agent may have replaced it with a link out of the run
            return ""
        temp = temp.resolve()
        found = [p for p in temp.glob(str(target.get("path", ""))) if p.is_file() and temp in p.resolve().parents]
        return found[0].read_text(encoding="utf-8", errors="replace") if len(found) == 1 else ""
    raise ValueError(f"unknown target {target!r}")


def _regex(g: Grader, run: Run) -> tuple[bool, str]:
    flags = 0
    for ch in str(g.options.get("flags") or ""):
        flags |= {"i": re.I, "m": re.M, "s": re.S}.get(ch, 0)
    pattern = re.compile(str(g.options["pattern"]), flags)
    text = _target_text(run, g.options.get("target"))
    matches = pattern.findall(text)
    mode = str(g.options.get("match") or "contains")
    if mode == "contains":
        return bool(matches), f"{len(matches)} match(es)"
    if mode == "not_contains":
        return not matches, f"{len(matches)} match(es), expected none"
    if mode.startswith("count:"):
        want = int(mode.split(":", 1)[1])
        return len(matches) == want, f"{len(matches)} match(es), expected {want}"
    raise ValueError(f"unknown match mode {mode!r}")


def _tool_used(g: Grader, run: Run) -> tuple[bool, str]:
    tool = g.options["tool"]
    pattern = g.options.get("input_match")
    rx = re.compile(str(pattern)) if pattern else None
    count = 0
    for call in run.tool_calls:
        if call.get("tool") != tool:
            continue
        if rx and not rx.search(json.dumps(call.get("input", {}), ensure_ascii=False)):
            continue
        count += 1
    lo = int(g.options.get("min", 1))
    hi = g.options.get("max")
    ok = count >= lo and (hi is None or count <= int(hi))
    bound = f"[{lo}, {hi if hi is not None else 'inf'}]"
    what = f"{tool} calls matching {pattern!r}" if pattern else f"{tool} calls"
    return ok, f"{count} {what}, expected {bound}"


def _file_exists(g: Grader, run: Run) -> tuple[bool, str]:
    pattern = str(g.options["path"])
    found = [f for f in run.created_files if fnmatch.fnmatch(f, pattern)]
    want = g.options.get("exists", True) is not False
    return (bool(found) == want), (f"created: {', '.join(found)}" if found else f"no created file matches {pattern}")


def _command(g: Grader, run: Run, case: Case) -> tuple[bool | None, str]:
    repo = Path(__file__).resolve().parents[2]
    cmd = (
        str(g.options["run"])
        .replace("{python}", f'"{sys.executable}"')
        .replace("{case_dir}", str(case.path))
        .replace("{repo}", str(repo))
    )
    msg_file = run.workdir.parent / f".last-message-{os.getpid()}.txt"
    msg_file.write_text(run.final_message, encoding="utf-8")
    env = dict(workspace.git_env(gitconfig=run.workdir.parent / "grader.gitconfig"),
               EVAL_CASE_DIR=str(case.path), EVAL_LAST_MESSAGE_FILE=str(msg_file))
    try:
        proc = subprocess.run(
            cmd, shell=True, cwd=run.workdir, env=env, capture_output=True, text=True,
            timeout=int(g.options.get("timeout_seconds", 60)), creationflags=workspace.NO_WINDOW,
        )
    except subprocess.TimeoutExpired:
        return False, "command timed out"
    finally:
        msg_file.unlink(missing_ok=True)
    out = (proc.stdout + proc.stderr).strip().splitlines()
    tail = " | ".join(out[-3:])
    detail = f"exit {proc.returncode}" + (f": {tail}" if tail else "")
    if proc.returncode == NOT_GRADED:
        # The grader could not reach a verdict (a missing dependency, a failed lookup): unscored.
        return None, f"grader error: {detail}"
    return proc.returncode == 0, detail


def _judge_evidence(run: Run, focus) -> str:
    if focus == "trace":
        lines = run.trace
        if len(lines) > JUDGE_TRACE_HEAD + JUDGE_TRACE_TAIL:
            lines = lines[:JUDGE_TRACE_HEAD] + ["..."] + lines[-JUDGE_TRACE_TAIL:]
        text = "\n".join(lines)
    else:
        text = _target_text(run, focus)
        if isinstance(focus, dict) and str(focus.get("path", "")).lower().endswith((".html", ".htm")):
            # Judge the report's content, not inlined libraries and styles.
            text = re.sub(r"(?is)<(script|style)\b.*?</\1>", "", text)
            text = re.sub(r"[ \t]+", " ", text)
    return text[:MAX_JUDGE_CHARS]


def _escape_stray_backslashes(text: str) -> str:
    """Double each backslash that does not start a JSON escape, such as the one in a quoted `\\d`."""
    return re.sub(r'\\(["\\/bfnrt]|u[0-9a-fA-F]{4})?', lambda m: m.group(0) if m.group(1) else r"\\", text)


def parse_verdict(text: str) -> tuple[bool | None, str]:
    """Pull {"pass": bool, "reason": str} out of a judge reply."""
    decoder = json.JSONDecoder(strict=False)
    for candidate in (text or "", _escape_stray_backslashes(text or "")):
        # Decode from each brace, so a reason that quotes braces (`[0-9]{0,8}`) stays inside its string.
        for m in re.finditer(r"\{", candidate):
            try:
                obj, _ = decoder.raw_decode(candidate, m.start())
            except ValueError:
                continue
            if isinstance(obj, dict) and isinstance(obj.get("pass"), bool):
                return obj["pass"], str(obj.get("reason", ""))
    return None, f"unparseable verdict: {(text or '')[:120]!r}"


def _llm(g: Grader, run: Run, case: Case, judge) -> tuple[bool | None, str]:
    focus = g.options.get("focus") or "last_message"
    prompt = JUDGE_TEMPLATE.format(
        prompt=case.prompt,
        criteria=g.body or g.options.get("criteria"),
        focus=focus if isinstance(focus, str) else "file",
        evidence=_judge_evidence(run, focus),
    )
    votes, reasons = [], []
    for _ in range(JUDGE_VOTES):
        verdict, reason = parse_verdict(judge(prompt))
        if verdict is not None:
            votes.append(verdict)
        reasons.append(reason)
        if votes.count(True) * 2 > JUDGE_VOTES or votes.count(False) * 2 > JUDGE_VOTES:
            break
    if votes.count(True) * 2 > JUDGE_VOTES:
        return True, f"{votes.count(True)}/{len(votes)} PASS: {reasons[-1]}"
    if votes.count(False) * 2 > JUDGE_VOTES:
        return False, f"{votes.count(False)}/{len(votes)} FAIL: {reasons[-1]}"
    return None, "judge gave no majority: " + "; ".join(reasons)


def scored_in(g: Grader, arm: str, two_arm: bool, all_excluded: bool) -> bool:
    """Whether a grader counts toward the score, matching plugin eval's exclusion rule."""
    if not two_arm or all_excluded:
        return True
    if g.arm == "both":
        return True
    excluded = g.arm == "with-only" or g.is_skill_check
    return not excluded


def grade(case: Case, run: Run, arm: str, two_arm: bool, judge, use_judge: bool,
          harness: str | None = None) -> tuple[float | None, list]:
    """Return (score, grader results). Unscored or skipped graders do not affect the score, and a
    run with nothing left to score (all graders need the judge, which is off) has no score. A grader
    for another harness does not run, except a skill check, which is reported unscored."""
    mine = [g for g in case.graders if g.scored_for(harness)]
    all_excluded = all(g.arm == "with-only" or g.is_skill_check for g in mine) and not any(g.arm == "both" for g in mine)
    results = []
    for g in case.graders:
        scored = scored_in(g, arm, two_arm, all_excluded) and g.scored_for(harness)
        if not g.scored_for(harness) and not g.is_skill_check:
            continue
        if arm == "without" and not scored:
            continue
        if g.type == "llm" and not use_judge:
            results.append(GraderResult(g.name, g.type, None, False, g.weight, "skipped: judge off in this tier"))
            continue
        try:
            if g.type == "regex":
                ok, detail = _regex(g, run)
            elif g.type == "tool_used":
                ok, detail = _tool_used(g, run)
            elif g.type == "file_exists":
                ok, detail = _file_exists(g, run)
            elif g.type == "command":
                ok, detail = _command(g, run, case)
            else:
                ok, detail = _llm(g, run, case, judge)
        except (OSError, ValueError, re.error) as exc:
            # A broken grader says nothing about the skill: unscored, and the runner records a run error.
            ok, detail = None, f"grader error: {exc}"
        if ok is None:
            results.append(GraderResult(g.name, g.type, None, False, g.weight, detail))
        else:
            results.append(GraderResult(g.name, g.type, bool(ok), scored, g.weight, detail))
    counted = [r for r in results if r.scored and r.passed is not None]
    total = sum(r.weight for r in counted)
    score = sum(r.weight for r in counted if r.passed) / total if total else None
    return score, results
