"""Load eval cases from evals/skills/<skill>/<case>/.

A case directory holds:

- prompt.md: frontmatter (kind, runs, max_turns, timeout_seconds, allowed_tools, tags,
  network, scaffold_script, invoke) and a body that is the user's message;
- graders/<name>.md: frontmatter (type, weight, arm, harness, plus type options) and, for `llm`
  graders, a body that is the rubric;
- workspace/ (optional): files copied into the run's working directory.

The layout and grader names follow Claude Code's `claude plugin eval` case format so the
same cases can run there too; `kind`, `network`, `git_write`, `invoke`, `scaffold_script`, `workspace/`,
the grader key `harness`, and the `command` grader are this repository's additions.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from . import frontmatter

KINDS = ("trigger", "no-trigger", "outcome")
GRADER_TYPES = ("tool_used", "regex", "file_exists", "llm", "command")
ARMS = ("default", "both", "with-only")
HARNESSES = ("claude", "codex")
PROMPT_KEYS = {
    "kind", "runs", "max_turns", "timeout_seconds", "allowed_tools", "tags", "network",
    "scaffold_script", "description", "git_write", "invoke",
}
GRADER_KEYS = {
    "tool_used": {"tool", "input_match", "min", "max"},
    "regex": {"pattern", "flags", "match", "target"},
    "file_exists": {"path", "exists"},
    "llm": {"focus", "criteria"},
    "command": {"run", "timeout_seconds"},
}
COMMON_GRADER_KEYS = {"type", "weight", "arm", "harness", "description"}
DEFAULTS = {"runs": 3, "max_turns": 10, "timeout_seconds": 300}


class CaseError(ValueError):
    pass


@dataclass
class Grader:
    name: str
    type: str
    weight: float
    arm: str
    options: dict
    body: str
    harness: str | None = None  # scored only under this harness; None = under every one

    def scored_for(self, harness: str | None) -> bool:
        return self.harness is None or harness is None or self.harness == harness

    @property
    def is_skill_check(self) -> bool:
        return self.type == "tool_used" and self.options.get("tool") == "Skill"


@dataclass
class Case:
    skill: str
    name: str
    path: Path
    kind: str
    prompt: str
    runs: int
    max_turns: int
    timeout_seconds: int
    allowed_tools: list
    tags: list
    network: bool
    scaffold_script: Path | None
    git_write: bool = False
    invoke: bool = False
    graders: list = field(default_factory=list)

    @property
    def id(self) -> str:
        return f"{self.skill}/{self.name}"

    @property
    def workspace(self) -> Path | None:
        ws = self.path / "workspace"
        return ws if ws.is_dir() else None

    def message(self, installed: bool, sigil: str) -> str:
        """The user's message. An `invoke` case starts with the harness's explicit call
        (`/name` or `$name`), but only in the arm that has the skill installed."""
        return f"{sigil}{self.skill} {self.prompt}" if self.invoke and installed else self.prompt


def _read(path: Path) -> tuple[dict, str]:
    try:
        fm, body = frontmatter.split(path.read_text(encoding="utf-8"))
        return frontmatter.parse(fm), body.strip()
    except frontmatter.FrontmatterError as exc:
        raise CaseError(f"{path}: {exc}") from exc


def load_grader(path: Path) -> Grader:
    meta, body = _read(path)
    gtype = meta.get("type")
    if gtype not in GRADER_TYPES:
        raise CaseError(f"{path}: type must be one of {', '.join(GRADER_TYPES)}, got {gtype!r}")
    unknown = set(meta) - COMMON_GRADER_KEYS - GRADER_KEYS[gtype]
    if unknown:
        raise CaseError(f"{path}: unknown keys for {gtype}: {', '.join(sorted(unknown))}")
    arm = meta.get("arm", "default")
    if arm not in ARMS:
        raise CaseError(f"{path}: arm must be one of {', '.join(ARMS)}")
    harness = meta.get("harness")
    if harness is not None and harness not in HARNESSES:
        raise CaseError(f"{path}: harness must be one of {', '.join(HARNESSES)}")
    weight = meta.get("weight", 1)
    if not isinstance(weight, (int, float)) or weight <= 0:
        raise CaseError(f"{path}: weight must be a positive number")
    opts = {k: v for k, v in meta.items() if k not in COMMON_GRADER_KEYS}
    if gtype == "tool_used" and not opts.get("tool"):
        raise CaseError(f"{path}: tool_used needs tool")
    if gtype == "tool_used":
        lo, hi = opts.get("min", 1), opts.get("max")
        if not isinstance(lo, int) or (hi is not None and not isinstance(hi, int)):
            raise CaseError(f"{path}: min and max must be integers")
        if hi is not None and lo > hi:
            raise CaseError(f"{path}: min ({lo}) is above max ({hi}); a no-trigger check needs min: 0")
    if gtype == "regex" and not opts.get("pattern"):
        raise CaseError(f"{path}: regex needs pattern")
    mode = str(opts.get("match", "contains"))
    if gtype == "regex" and not (mode in ("contains", "not_contains") or re.fullmatch(r"count:\d+", mode)):
        raise CaseError(f"{path}: match must be contains, not_contains, or count:N")
    target = opts.get("target")
    if gtype == "regex" and not (target in (None, "last_message", "trace", "files")
                                 or (isinstance(target, dict) and target.get("source") in ("file", "temp"))):
        raise CaseError(f"{path}: target must be last_message, trace, files, or {{source: file | temp, path: ...}}")
    for source in (target, opts.get("focus")):
        if isinstance(source, dict) and source.get("source") == "temp":
            glob = str(source.get("path") or "")
            if not glob or glob.startswith(("/", "\\")) or ":" in glob or ".." in re.split(r"[/\\]", glob):
                raise CaseError(f"{path}: a temp source needs a relative glob in path, without '..'")
    for key in ("pattern", "input_match"):
        if opts.get(key):
            try:
                re.compile(str(opts[key]))
            except re.error as exc:
                raise CaseError(f"{path}: {key} is not a valid regex: {exc}") from exc
    if gtype == "file_exists" and not opts.get("path"):
        raise CaseError(f"{path}: file_exists needs path")
    if gtype == "command" and not opts.get("run"):
        raise CaseError(f"{path}: command needs run")
    if gtype == "llm" and not (body or opts.get("criteria")):
        raise CaseError(f"{path}: llm needs a rubric (file body or criteria)")
    return Grader(path.stem, gtype, float(weight), arm, opts, body, harness)


def load_case(path: Path, skill: str) -> Case:
    prompt_file = path / "prompt.md"
    meta, body = _read(prompt_file)
    unknown = set(meta) - PROMPT_KEYS
    if unknown:
        raise CaseError(f"{prompt_file}: unknown keys: {', '.join(sorted(unknown))}")
    kind = meta.get("kind")
    if kind not in KINDS:
        raise CaseError(f"{prompt_file}: kind must be one of {', '.join(KINDS)}, got {kind!r}")
    if not body:
        raise CaseError(f"{prompt_file}: empty prompt")
    for key in ("runs", "max_turns", "timeout_seconds"):
        val = meta.get(key, DEFAULTS[key])
        if not isinstance(val, int) or isinstance(val, bool) or val < 1:
            raise CaseError(f"{prompt_file}: {key} must be a positive integer")
    for key in ("network", "git_write", "invoke"):
        if key in meta and not isinstance(meta[key], bool):
            raise CaseError(f"{prompt_file}: {key} must be true or false")
    if meta.get("invoke") and kind != "outcome":
        raise CaseError(f"{prompt_file}: invoke needs kind: outcome; the other kinds test whether the skill loads itself")
    for key in ("allowed_tools", "tags"):
        if key in meta and not (isinstance(meta[key], list) and all(isinstance(x, str) for x in meta[key])):
            raise CaseError(f"{prompt_file}: {key} must be a list of names")
    scaffold = meta.get("scaffold_script")
    scaffold_path = None
    if scaffold:
        scaffold_path = (path / scaffold).resolve()
        if scaffold_path.suffix != ".py" or not scaffold_path.is_file() or path.resolve() not in scaffold_path.parents:
            raise CaseError(f"{prompt_file}: scaffold_script must be a .py file inside the case directory")
    graders_dir = path / "graders"
    graders = [load_grader(p) for p in sorted(graders_dir.glob("*.md"))] if graders_dir.is_dir() else []
    if not graders:
        raise CaseError(f"{path}: no graders/*.md")
    for harness in HARNESSES:
        if not any(g.scored_for(harness) for g in graders):
            raise CaseError(f"{path}: no grader is scored under {harness}")
    if meta.get("invoke") and any(g.is_skill_check for g in graders):
        raise CaseError(f"{path}: drop the tool_used: Skill grader; an explicit call loads the skill without a tool call")
    return Case(
        skill=skill,
        name=path.name,
        path=path,
        kind=kind,
        prompt=body,
        runs=meta.get("runs", DEFAULTS["runs"]),
        max_turns=meta.get("max_turns", DEFAULTS["max_turns"]),
        timeout_seconds=meta.get("timeout_seconds", DEFAULTS["timeout_seconds"]),
        allowed_tools=list(meta.get("allowed_tools") or []),
        tags=list(meta.get("tags") or []),
        network=meta.get("network", False),
        scaffold_script=scaffold_path,
        git_write=meta.get("git_write", False),
        invoke=meta.get("invoke", False),
        graders=graders,
    )


def discover(evals_root: Path) -> list:
    """Every case under evals_root/skills/<skill>/<case>/prompt.md, sorted."""
    out = []
    base = evals_root / "skills"
    if not base.is_dir():
        return out
    for skill_dir in sorted(p for p in base.iterdir() if p.is_dir()):
        for case_dir in sorted(p for p in skill_dir.iterdir() if p.is_dir()):
            if (case_dir / "prompt.md").is_file():
                out.append(load_case(case_dir, skill_dir.name))
    return out


def find_skill_dir(repo: Path, skill: str, harness: str | None = None) -> Path | None:
    """The skill's source folder: skills/<name>, or harnesses/<h>/skills/<name>.

    With `harness`, a harness-specific skill is found only for its own harness.
    """
    direct = repo / "skills" / skill
    if (direct / "SKILL.md").is_file():
        return direct
    for cand in sorted(repo.glob(f"harnesses/{harness or '*'}/skills/{skill}")):
        if (cand / "SKILL.md").is_file():
            return cand
    return None
