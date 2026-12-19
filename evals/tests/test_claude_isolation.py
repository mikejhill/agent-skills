import json
from pathlib import Path

from evalkit import harness_claude as hc


def test_ancestor_excludes_cover_every_parent_but_not_the_workdir(tmp_path):
    work = tmp_path / "run" / "work"
    pats = hc.ancestor_excludes(work)
    run = tmp_path.joinpath("run").as_posix()
    assert f"{run}/CLAUDE.md" in pats and f"{run}/.claude/**" in pats
    assert f"{tmp_path.as_posix()}/AGENTS.md" in pats and f"{tmp_path.as_posix()}/CLAUDE.local.md" in pats
    assert not any(p.startswith(work.as_posix() + "/") for p in pats)
    root = Path(tmp_path.anchor).as_posix().rstrip("/")
    assert f"{root}/CLAUDE.md" in pats  # filesystem root, as one more parent


def test_glob_metacharacters_are_literal():
    assert hc._glob_literal(Path("/home/a (b)/x[1]")) == "/home/a [(]b[)]/x[[]1[]]"


def test_settings_exclude_parents_and_log_instructions(tmp_path):
    cfg, work = tmp_path / "cfg", tmp_path / "work"
    cfg.mkdir()
    hc.write_settings(cfg, work)
    settings = json.loads((cfg / "settings.json").read_text(encoding="utf-8"))
    assert f"{tmp_path.as_posix()}/.claude/**" in settings["claudeMdExcludes"]
    command = settings["hooks"]["InstructionsLoaded"][0]["hooks"][0]["command"]
    assert "instructions_hook.py" in command and "\\" not in command
    assert settings["hooks"]["SessionStart"] == settings["hooks"]["InstructionsLoaded"]


START = json.dumps({"hook_event_name": "SessionStart"})


def _loaded(path):
    return json.dumps({"hook_event_name": "InstructionsLoaded", "file_path": str(path)})


def test_outside_instructions(tmp_path):
    work = tmp_path / "work"
    work.mkdir()
    log = tmp_path / "log.jsonl"
    rule = tmp_path / ".claude" / "rules" / "x.md"
    lines = [START, _loaded(work / "CLAUDE.md"), _loaded(rule), _loaded(rule),
             _loaded(tmp_path / "work-other" / "CLAUDE.md"), ""]
    log.write_text("\n".join(lines), encoding="utf-8")
    assert hc.outside_instructions(log, work) == [str(rule), str(tmp_path / "work-other" / "CLAUDE.md")]


def test_clean_log_passes(tmp_path):
    work = tmp_path / "work"
    work.mkdir()
    log = tmp_path / "log.jsonl"
    log.write_text(START + "\n", encoding="utf-8")
    assert hc.outside_instructions(log, work) == []


def test_missing_or_unreadable_evidence_is_a_problem(tmp_path):
    work = tmp_path / "work"
    work.mkdir()
    log = tmp_path / "log.jsonl"
    assert hc.outside_instructions(log, work) == ["no hook events (the instruction check did not run)"]
    log.write_text(_loaded(work / "CLAUDE.md") + "\n", encoding="utf-8")
    assert hc.outside_instructions(log, work)[0].startswith("no SessionStart")
    log.write_text("\n".join([START, "not json", json.dumps({"hook_event_name": "InstructionsLoaded"}),
                              json.dumps({"unreadable": True})]), encoding="utf-8")
    assert hc.outside_instructions(log, work) == ["unreadable hook event"]


def test_workspace_symlink_to_an_outside_file_is_caught(tmp_path):
    work = tmp_path / "work"
    work.mkdir()
    outside = tmp_path / "home" / "CLAUDE.md"
    outside.parent.mkdir()
    outside.write_text("x", encoding="utf-8")
    try:
        (work / "CLAUDE.md").symlink_to(outside)
    except OSError:
        return  # no symlink rights (Windows without developer mode)
    log = tmp_path / "log.jsonl"
    log.write_text("\n".join([START, _loaded(work / "CLAUDE.md")]), encoding="utf-8")
    assert hc.outside_instructions(log, work) == [str(work / "CLAUDE.md")]


def _hook(log, payload: bytes):
    import os
    import subprocess
    import sys

    env = dict(os.environ, EVALS_INSTRUCTIONS_LOG=str(log), PYTHONIOENCODING="cp1252")
    subprocess.run([sys.executable, str(hc.HOOK_SCRIPT)], input=payload, check=True, env=env)


def test_hook_logs_paths_exactly(tmp_path):
    work = tmp_path / "caf\u00e9  two" / "work"
    work.mkdir(parents=True)
    log = tmp_path / "log.jsonl"
    _hook(log, json.dumps({"hook_event_name": "SessionStart"}, indent=2).encode("utf-8"))
    _hook(log, json.dumps({"hook_event_name": "InstructionsLoaded", "file_path": str(work / "CLAUDE.md")},
                          ensure_ascii=False, indent=2).encode("utf-8"))
    _hook(log, b"{not json")
    lines = log.read_text(encoding="utf-8").splitlines()
    assert json.loads(lines[1])["file_path"] == str(work / "CLAUDE.md")
    assert hc.outside_instructions(log, work) == ["unreadable hook event"]


def test_judge_leak_is_reported_for_the_run(tmp_path):
    harness = hc.ClaudeHarness.__new__(hc.ClaudeHarness)
    assert harness.judge_isolation(tmp_path) is None
    (tmp_path / hc.JUDGE_ISOLATION).write_text("/h/.claude/CLAUDE.md\n", encoding="utf-8")
    assert harness.judge_isolation(tmp_path).startswith("isolation: instruction files outside the run (judge)")


def test_resolved_spelling_of_the_workdir_counts_as_inside(tmp_path):
    real = tmp_path / "real"
    (real / "work").mkdir(parents=True)
    link = tmp_path / "link"
    try:
        link.symlink_to(real, target_is_directory=True)
    except OSError:
        return  # no symlink rights (Windows without developer mode)
    log = tmp_path / "log.jsonl"
    log.write_text("\n".join([START, _loaded(real / "work" / "CLAUDE.md"), _loaded(link / "work" / "CLAUDE.md")]),
                   encoding="utf-8")
    assert hc.outside_instructions(log, link / "work") == []
    assert f"{real.as_posix()}/CLAUDE.md" in hc.ancestor_excludes(link / "work")
