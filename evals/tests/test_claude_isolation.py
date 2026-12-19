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
    if not hc.workspace.IS_WIN:
        import shlex

        assert shlex.split(command)[1] == hc.HOOK_SCRIPT.as_posix()
    assert settings["hooks"]["SessionStart"] == settings["hooks"]["InstructionsLoaded"]


START = {"hook_event_name": "SessionStart"}


def _loaded(path, resolved=None):
    return {"hook_event_name": "InstructionsLoaded", "file_path": str(path), "resolved_path": str(resolved or path)}


def _log(folder, *events):
    folder.mkdir(exist_ok=True)
    for i, e in enumerate(events):
        text = e if isinstance(e, str) else json.dumps(e)
        (folder / f"{len(list(folder.iterdir())):04d}-{i}.json").write_text(text, encoding="utf-8")
    return folder


def test_check_instructions(tmp_path):
    work = tmp_path / "work"
    work.mkdir()
    rule = tmp_path / ".claude" / "rules" / "x.md"
    log = _log(tmp_path / "log", START, _loaded(work / "CLAUDE.md"), _loaded(rule), _loaded(rule),
               _loaded(tmp_path / "work-other" / "CLAUDE.md"))
    leaks, gaps = hc.check_instructions(log, work)
    assert leaks == [str(rule), str(tmp_path / "work-other" / "CLAUDE.md")] and gaps == []
    assert hc.instruction_isolation(log, work).startswith("isolation: instruction files outside the run: ")


def test_clean_log_passes(tmp_path):
    work = tmp_path / "work"
    work.mkdir()
    assert hc.instruction_isolation(_log(tmp_path / "log", START, _loaded(work / "CLAUDE.md")), work) is None


def test_missing_or_unreadable_evidence_is_unverified(tmp_path):
    work = tmp_path / "work"
    work.mkdir()
    assert hc.instruction_isolation(tmp_path / "none", work) == (
        "isolation: instruction check unverified: no SessionStart hook event (the hook did not run)")
    bad = [{"hook_event_name": "InstructionsLoaded"}, {"unreadable": True}, "not json", "[1]",
           {"hook_event_name": "InstructionsLoaded", "file_path": ["a"], "resolved_path": "a"},
           {"hook_event_name": "InstructionsLoaded", "file_path": 5}]
    for i, event in enumerate(bad):
        log = _log(tmp_path / f"log{i}", START, event)
        assert hc.check_instructions(log, work) == ([], ["unreadable hook event"]), event


def test_target_recorded_at_load_time_is_checked(tmp_path):
    work = tmp_path / "work"
    work.mkdir()
    outside = tmp_path / "home" / "CLAUDE.md"
    log = _log(tmp_path / "log", START, _loaded(work / "CLAUDE.md", resolved=outside))
    assert hc.check_instructions(log, work)[0] == [str(work / "CLAUDE.md")]
    # Recorded paths are not resolved again: a link created after the load changes nothing.
    outside.parent.mkdir()
    try:
        outside.symlink_to(work / "CLAUDE.md")
    except OSError:
        return
    assert hc.check_instructions(log, work)[0] == [str(work / "CLAUDE.md")]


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
    log = tmp_path / "log"
    _run_hooks(log, START, {"hook_event_name": "InstructionsLoaded", "file_path": str(work / "CLAUDE.md")})
    assert hc.check_instructions(log, work)[0] == [str(work / "CLAUDE.md")]


def _run_hooks(log, *payloads):
    """Start one hook per payload, feed and close every stdin, then wait: the writes overlap."""
    import os
    import subprocess
    import sys

    env = dict(os.environ, EVALS_INSTRUCTIONS_LOG=str(log), PYTHONIOENCODING="cp1252")
    procs = []
    for payload in payloads:
        if not isinstance(payload, bytes):
            payload = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
        proc = subprocess.Popen([sys.executable, str(hc.HOOK_SCRIPT)], stdin=subprocess.PIPE, env=env)
        procs.append((proc, payload))
    for proc, payload in procs:
        proc.stdin.write(payload)
    for proc, _ in procs:
        proc.stdin.close()
    for proc, _ in procs:
        assert proc.wait(timeout=60) == 0


def test_hook_logs_paths_exactly(tmp_path):
    work = tmp_path / "caf\u00e9  two" / "work"
    work.mkdir(parents=True)
    log = tmp_path / "log"
    _run_hooks(log, START, {"hook_event_name": "InstructionsLoaded", "file_path": str(work / "CLAUDE.md")})
    assert hc.check_instructions(log, work) == ([], [])
    events = [json.loads(f.read_text(encoding="utf-8")) for f in log.iterdir()]
    assert str(work / "CLAUDE.md") in [e.get("file_path") for e in events]


def test_hook_never_drops_empty_or_bad_input(tmp_path):
    work = tmp_path / "work"
    work.mkdir()
    log = tmp_path / "log"
    _run_hooks(log, START, b"", b"  ", b"{not json")
    assert len(list(log.iterdir())) == 4
    assert hc.check_instructions(log, work) == ([], ["unreadable hook event"])


def test_concurrent_hooks_keep_every_event(tmp_path):
    work = tmp_path / "work"
    work.mkdir()
    log = tmp_path / "log"
    events = [START] + [_loaded(work / f"r{i}.md") for i in range(15)] + [_loaded(tmp_path / "outside.md")]
    _run_hooks(log, *events)
    assert len(list(log.iterdir())) == len(events)
    assert hc.check_instructions(log, work) == ([str(tmp_path / "outside.md")], [])


def test_judge_leak_is_reported_for_the_run(tmp_path):
    harness = hc.ClaudeHarness.__new__(hc.ClaudeHarness)
    assert harness.judge_isolation(tmp_path) is None
    (tmp_path / hc.JUDGE_ISOLATION).write_text(
        "isolation: instruction check unverified (judge): x\nisolation: instruction files outside the run (judge): y\n",
        encoding="utf-8")
    assert harness.judge_isolation(tmp_path) == "isolation: instruction files outside the run (judge): y"


def test_resolved_spelling_of_the_workdir_counts_as_inside(tmp_path):
    real = tmp_path / "real"
    (real / "work").mkdir(parents=True)
    link = tmp_path / "link"
    try:
        link.symlink_to(real, target_is_directory=True)
    except OSError:
        return  # no symlink rights (Windows without developer mode)
    log = _log(tmp_path / "log", START, _loaded(real / "work" / "CLAUDE.md"), _loaded(link / "work" / "CLAUDE.md"))
    assert hc.check_instructions(log, link / "work") == ([], [])
    assert f"{real.as_posix()}/CLAUDE.md" in hc.ancestor_excludes(link / "work")
