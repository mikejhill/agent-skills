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


def test_settings_turn_off_claude_ai_sync(tmp_path):
    hc.write_settings(tmp_path, tmp_path / "work")
    settings = json.loads((tmp_path / "settings.json").read_text(encoding="utf-8"))
    assert settings["syncClaudeAiSkills"] is False and settings["syncClaudeAiPlugins"] is False


def test_env_keeps_login_and_drops_other_claude_variables(tmp_path, monkeypatch):
    kept = {"CLAUDE_CODE_OAUTH_TOKEN": "t", "ANTHROPIC_BASE_URL": "http://x", "CLAUDE_CODE_GIT_BASH_PATH": "b"}
    dropped = ("CLAUDECODE", "CLAUDE_CODE_PLUGIN_DIRS", "CLAUDE_CODE_SYNC_SKILLS", "CLAUDE_CODE_EFFORT_LEVEL",
               "ANTHROPIC_MODEL")
    for name, value in [*kept.items(), *((n, "1") for n in dropped), ("UNRELATED", "u")]:
        monkeypatch.setenv(name, value)
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", "/real")
    env = hc.ClaudeHarness.__new__(hc.ClaudeHarness)._env(tmp_path / "claude-config")
    assert {k: env[k] for k in kept} == kept and env["UNRELATED"] == "u"
    assert not set(dropped) & set(env)
    assert env["CLAUDE_CONFIG_DIR"] == str(tmp_path / "claude-config")


def test_init_event_reveals_account_skills_and_own_plugins(tmp_path):
    init = {"type": "system", "subtype": "init", "skills": ["demo", "plug:other", "anthropic-skills:pdf"],
            "plugins": [{"name": "a", "source": "a@builtin"}, {"name": "b", "source": "b@skills-dir"},
                        {"name": "mine", "source": "mine@inline"}, {"name": "acct", "source": "acct@synced"},
                        {"name": "old-cli"}, "odd"]}
    run = hc.parse_stream([json.dumps(init), json.dumps(init)], tmp_path)
    assert run.outside_items == ["anthropic-skills:pdf", "plugin mine@inline", "plugin acct@synced"]
    assert hc.outside_items({"skills": None, "plugins": None}) == []


def test_skills_synced_after_init_are_found_on_disk(tmp_path):
    assert hc.synced_items(tmp_path) == []
    (tmp_path / "skills" / "synced" / "pdf").mkdir(parents=True)
    assert hc.synced_items(tmp_path) == []  # an empty folder is no skill
    (tmp_path / "skills" / "synced" / "pdf" / "SKILL.md").write_text("x", encoding="utf-8")
    manifest = tmp_path / "plugins" / "synced" / "acct" / ".claude-plugin"
    manifest.mkdir(parents=True)
    (manifest / "plugin.json").write_text("{}", encoding="utf-8")
    assert hc.synced_items(tmp_path) == ["anthropic-skills:pdf", "plugin acct@synced"]


def test_account_isolation_message():
    assert hc.account_isolation([]) is None
    items = [f"anthropic-skills:s{i}" for i in range(7)]
    text = hc.account_isolation(items + items[:1], " (judge)")
    assert text.startswith("isolation: your own skills or plugins loaded (judge): anthropic-skills:s0, ")
    assert text.endswith("s4 and 2 more")


def _fake_run(tmp_path, monkeypatch, init, synced=False):
    """ClaudeHarness.run with the CLI replaced by a canned trace and a clean instructions log."""
    from types import SimpleNamespace

    case = SimpleNamespace(allowed_tools=[], network=False, max_turns=1, timeout_seconds=5, kind="trigger",
                           skill="demo", message=lambda _with, _prefix: "hi")
    work = tmp_path / "work"
    work.mkdir()

    def fake_process(_cmd, env, stdout_path, **_kw):
        stdout_path.write_text(json.dumps(init) + "\n" + json.dumps({"type": "result", "result": "ok"}), encoding="utf-8")
        _log(Path(env["EVALS_INSTRUCTIONS_LOG"]), START)
        if synced:
            folder = Path(env["CLAUDE_CONFIG_DIR"]) / "skills" / "synced" / "pdf"
            folder.mkdir(parents=True)
            (folder / "SKILL.md").write_text("x", encoding="utf-8")
        return 0, 1.0, False

    monkeypatch.setenv("ANTHROPIC_API_KEY", "fake")
    monkeypatch.setattr(hc.workspace, "run_process", fake_process)
    harness = hc.ClaudeHarness.__new__(hc.ClaudeHarness)
    harness.cli, harness.model = "claude", "m"
    return harness.run(case, work, tmp_path, None)


def test_run_with_own_plugin_or_late_sync_is_an_isolation_error(tmp_path, monkeypatch):
    clean = {"type": "system", "subtype": "init", "skills": [], "plugins": [{"name": "a", "source": "a@builtin"}]}
    own = dict(clean, plugins=[{"name": "mine", "source": "mine@inline"}])
    results = {}
    for name, init, synced in (("clean", clean, False), ("own", own, False), ("late", clean, True)):
        folder = tmp_path / name
        folder.mkdir()
        results[name] = _fake_run(folder, monkeypatch, init, synced)
    assert results["clean"].isolation is None and results["clean"].error is None
    assert results["own"].isolation == results["own"].error == (
        "isolation: your own skills or plugins loaded: plugin mine@inline")
    assert results["late"].isolation == "isolation: your own skills or plugins loaded: anthropic-skills:pdf"


def test_judge_with_an_own_plugin_gives_no_verdict(tmp_path, monkeypatch):
    plugins = [{"name": "a", "source": "a@builtin"}]

    def fake_process(cmd, env, stdout_path, **_kw):
        assert "stream-json" in cmd
        init = {"type": "system", "subtype": "init", "skills": [], "plugins": plugins}
        stdout_path.write_text(json.dumps(init) + "\n" + json.dumps({"type": "result", "result": "PASS"}), encoding="utf-8")
        _log(Path(env["EVALS_INSTRUCTIONS_LOG"]), START)
        return 0, 1.0, False

    monkeypatch.setenv("ANTHROPIC_API_KEY", "fake")
    monkeypatch.setattr(hc.workspace, "run_process", fake_process)
    harness = hc.ClaudeHarness.__new__(hc.ClaudeHarness)
    harness.cli, harness.judge_model = "claude", "m"
    assert harness.judge("rubric", tmp_path) == "PASS" and harness.judge_isolation(tmp_path) is None
    plugins.append({"name": "mine", "source": "mine@inline"})
    assert harness.judge("rubric", tmp_path) == ""
    assert harness.judge_isolation(tmp_path) == (
        "isolation: your own skills or plugins loaded (judge): plugin mine@inline")
