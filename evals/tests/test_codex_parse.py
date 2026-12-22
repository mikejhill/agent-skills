import json

from evalkit.harness_codex import parse_jsonl


def test_parse_jsonl(tmp_path):
    lines = [
        json.dumps({"type": "thread.started", "thread_id": "t1"}),
        json.dumps({"type": "turn.started"}),
        json.dumps({"type": "item.completed", "item": {"id": "i0", "type": "command_execution",
                    "command": "Get-Content .agents\\skills\\demo-skill\\SKILL.md", "exit_code": 0,
                    "status": "completed"}}),
        json.dumps({"type": "item.completed", "item": {"id": "i1", "type": "file_change",
                    "changes": [{"path": "out.txt", "kind": "add"}], "status": "completed"}}),
        json.dumps({"type": "item.completed", "item": {"id": "i2", "type": "agent_message", "text": "Done."}}),
        json.dumps({"type": "turn.completed", "usage": {"input_tokens": 1000, "cached_input_tokens": 800,
                    "output_tokens": 50, "reasoning_output_tokens": 10}}),
        "WARNING: not json",
    ]
    run = parse_jsonl(lines, tmp_path, "demo-skill")
    assert run.final_message == "Done."
    assert [c["tool"] for c in run.tool_calls] == ["Bash", "Skill", "Write"]
    assert run.usage == {"input": 1000, "cached_input": 800, "uncached_input": 200, "output": 50, "total": 1050}
    assert run.turns == 1 and run.trace_has_result and run.error is None


def test_other_skill_not_counted(tmp_path):
    lines = [json.dumps({"type": "item.completed", "item": {"type": "command_execution",
                         "command": "cat ~/.agents/skills/demo-skill-extra/SKILL.md"}})]
    assert [c["tool"] for c in parse_jsonl(lines, tmp_path, "demo-skill").tool_calls] == ["Bash"]


def test_rate_limit(tmp_path):
    lines = [json.dumps({"type": "turn.failed", "error": {"message": "429 rate limit reached"}})]
    assert parse_jsonl(lines, tmp_path, "x").error.startswith("api error")


def test_minimal_config(tmp_path):
    from evalkit.harness_codex import minimal_config

    cfg = tmp_path / "config.toml"
    cfg.write_text('model = "gpt-x"\nmodel_reasoning_effort = "high"\nnotify = ["x.exe"]\n\n[windows]\nsandbox = "unelevated"\n'
                   '\n[mcp_servers.foo]\ncommand = "foo"\n')
    out = minimal_config(cfg)
    assert 'model = "gpt-x"' in out and 'sandbox = "unelevated"' in out and "[windows]" in out
    assert "notify" not in out and "mcp_servers" not in out and "foo" not in out


def test_user_skill_reads_are_not_fires(tmp_path):
    from pathlib import Path

    home = Path.home().as_posix()
    lines = [json.dumps({"type": "item.completed", "item": {"type": "command_execution",
                         "command": f"cat {home}/.agents/skills/demo-skill/SKILL.md", "exit_code": 0}})]
    run = parse_jsonl(lines, tmp_path, "demo-skill")
    assert [c["tool"] for c in run.tool_calls] == ["Bash"] and run.user_skill_reads == 1


def _cmd(command, code=0):
    return json.dumps({"type": "item.completed", "item": {"type": "command_execution", "command": command,
                                                          "exit_code": code}})


def test_only_reads_fire(tmp_path):
    probe = parse_jsonl([_cmd("Test-Path .agents/skills/demo-skill/SKILL.md")], tmp_path, "demo-skill")
    assert not [c for c in probe.tool_calls if c["tool"] == "Skill"]
    cd_read = parse_jsonl([_cmd("bash -lc 'cd .agents/skills/demo-skill && cat SKILL.md'")], tmp_path, "demo-skill")
    assert [c for c in cd_read.tool_calls if c["tool"] == "Skill"]


def test_failed_user_skill_probe_is_not_a_read(tmp_path):
    from pathlib import Path

    home = Path.home().as_posix()
    run = parse_jsonl([_cmd(f"cat {home}/.agents/skills/x/SKILL.md", 1), _cmd(f"ls {home}/.agents/skills")],
                      tmp_path, "demo-skill")
    assert run.user_skill_reads == 0


def test_probe_then_other_read_is_not_a_fire(tmp_path):
    run = parse_jsonl([_cmd("Test-Path .agents/skills/demo-skill/SKILL.md; Get-Content README.md"),
                       _cmd("rg --files .agents/skills/demo-skill/SKILL.md")], tmp_path, "demo-skill")
    assert not [c for c in run.tool_calls if c["tool"] == "Skill"]


def test_no_activity_flag(tmp_path):
    assert not parse_jsonl([json.dumps({"type": "thread.started"})], tmp_path, "demo-skill").acted
    assert parse_jsonl([_cmd("ls")], tmp_path, "demo-skill").acted


def test_reconnect_then_success_is_not_an_error(tmp_path):
    lines = [json.dumps({"type": "error", "message": "stream disconnected, retrying"}),
             json.dumps({"type": "turn.completed", "usage": {"input_tokens": 5, "output_tokens": 1}})]
    assert parse_jsonl(lines, tmp_path, "demo-skill").error is None
    failed = [json.dumps({"type": "turn.failed", "error": {"message": "boom"}})]
    assert parse_jsonl(failed, tmp_path, "demo-skill").error.startswith("codex turn failed")


def test_home_relative_user_skill_read(tmp_path):
    run = parse_jsonl([_cmd("cat ~/.agents/skills/demo-skill/SKILL.md")], tmp_path, "demo-skill")
    assert run.user_skill_reads == 1 and not [c for c in run.tool_calls if c["tool"] == "Skill"]


def test_exit_error_keeps_the_parsed_auth_error():
    from evalkit import harness_codex

    lines = ['{"type": "turn.failed", "error": {"message": "unexpected status 401 Unauthorized"}}']
    from pathlib import Path

    run = harness_codex.parse_jsonl(lines, Path("."), "s")
    err = harness_codex.exit_error(run.error, 1, "")
    assert err.startswith("api error:") and "401" in err
    assert harness_codex.exit_error(None, 1, "boom") == "codex exited 1: boom"



SKILL_MD = """---
name: demo-skill
description: >-
  Review pending changes for bugs.
---

# Demo skill

Hand a review from the current agent to the other one, only on an explicit request.

## Usage

Review pending changes for bugs.
Run the helper script with the target and collect its result.
Pass the model and effort through to the other agent verbatim.
Write the job folder under the user's temp directory, never the repo.

## Reviews

Use the native review command of the other agent by default.
Stop after three rounds unless the user asks for more of them.
Report the rounds run, the model, and the findings still open.
Decline findings about conditions the change cannot control.
Pass declined findings to the next round through the focus option.
"""


def _read(command, output):
    return json.dumps({"type": "item.completed", "item": {"type": "command_execution", "command": command,
                                                          "aggregated_output": output, "exit_code": 0}})


def _fired(run):
    return [c for c in run.tool_calls if c["tool"] == "Skill"]


def _body(tmp_path):
    from evalkit.harness_codex import body_lines

    md = tmp_path / "SKILL.md"
    md.write_text(SKILL_MD, encoding="utf-8")
    return body_lines(md)


def _head(n):
    return "\r\n".join(SKILL_MD.splitlines()[:n])


def test_body_lines_skip_intro_and_frontmatter_text(tmp_path):
    body = _body(tmp_path)
    assert len(body) == 8
    assert "Review pending changes for bugs." not in body  # repeats the description
    assert not [ln for ln in body if ln.startswith("Hand a review")]  # intro


def test_peek_is_not_a_fire(tmp_path):
    body = _body(tmp_path)
    for n in (5, 9, 14):  # frontmatter; + intro; + one section line (1 of 8)
        peek = _read(f"Get-Content .agents\\skills\\demo-skill\\SKILL.md -TotalCount {n}", _head(n))
        assert not _fired(parse_jsonl([peek], tmp_path, "demo-skill", body)), n


def test_full_or_chunked_read_fires_once(tmp_path):
    body = _body(tmp_path)
    full = _read("cat .agents/skills/demo-skill/SKILL.md", SKILL_MD)
    assert len(_fired(parse_jsonl([full, full], tmp_path, "demo-skill", body))) == 1
    first = _read("sed -n '1,14p' .agents/skills/demo-skill/SKILL.md", _head(14))
    second = _read("nl -ba .agents/skills/demo-skill/SKILL.md | sed -n '15,15p'",
                   "    15\tPass the model and effort through\n       to the other agent verbatim.\n")
    assert not _fired(parse_jsonl([first], tmp_path, "demo-skill", body))
    assert _fired(parse_jsonl([first, second], tmp_path, "demo-skill", body))


def test_read_without_output_or_body_still_fires(tmp_path):
    no_output = _cmd("cat .agents/skills/demo-skill/SKILL.md")
    assert _fired(parse_jsonl([no_output], tmp_path, "demo-skill", _body(tmp_path)))
    head = _read("head -n 5 .agents/skills/demo-skill/SKILL.md", "---\nname: demo-skill\n")
    assert _fired(parse_jsonl([head], tmp_path, "demo-skill"))


def test_intro_repeats_do_not_count(tmp_path):
    from evalkit.harness_codex import body_lines

    text = SKILL_MD.replace("only on an explicit request.\n",
                            "only on an explicit request.\nStop after three rounds unless the user asks for more of them.\n")
    md = tmp_path / "SKILL.md"
    md.write_text(text, encoding="utf-8")
    assert "Stop after three rounds unless the user asks for more of them." not in body_lines(md)


def test_one_fire_when_some_reads_lack_output(tmp_path):
    body = _body(tmp_path)
    no_output = _cmd("cat .agents/skills/demo-skill/SKILL.md")
    full = _read("cat .agents/skills/demo-skill/SKILL.md", SKILL_MD)
    assert len(_fired(parse_jsonl([no_output, full], tmp_path, "demo-skill", body))) == 1



def test_elevated_sandbox_always_runs_unelevated():
    from evalkit.harness_codex import windows_sandbox_setup

    for key in ("sandbox", '"sandbox"', "'sandbox'"):
        for quote in ('"', "'"):
            out = windows_sandbox_setup(f"\n[windows]\n{key} = {quote}elevated{quote}\n")
            assert out == '\n[windows]\nsandbox = "unelevated"\n'
    for value in ('"""elevated"""', "'''elevated'''", '"""\nelevated\n"""', "'''\nelevated\n'''"):
        out = windows_sandbox_setup(f"\n[windows]\nsandbox = {value}\nother = 1\n")
        assert out == '\n[windows]\nsandbox = "unelevated"\nother = 1\n', value


def test_unelevated_sandbox_is_left_alone():
    from evalkit.harness_codex import windows_sandbox_setup

    config = '\n[windows]\nsandbox = "unelevated"\n'
    assert windows_sandbox_setup(config) == config
    assert windows_sandbox_setup('model = "x"\n') == 'model = "x"\n'


def test_home_needs_no_sandbox_files(tmp_path, monkeypatch):
    from evalkit import harness_codex

    real = tmp_path / "real"
    real.mkdir()
    (real / "config.toml").write_text('[windows]\nsandbox = "elevated"\n')
    monkeypatch.setattr(harness_codex, "real_codex_home", lambda: real)
    monkeypatch.setattr(harness_codex, "user_skill_files", lambda: [])
    monkeypatch.setattr(harness_codex.workspace, "resolve_cli", lambda name, cli: "codex")
    home = harness_codex.CodexHarness()._home(tmp_path / "run")
    assert 'sandbox = "unelevated"' in (home / "config.toml").read_text()
    assert not (home / ".sandbox").exists() and not (home / ".sandbox-secrets").exists()


def test_home_shows_skill_descriptions(tmp_path, monkeypatch):
    from evalkit import harness_codex

    real = tmp_path / "real"
    real.mkdir()
    (real / "config.toml").write_text(
        'model = "gpt-x"\n[features]\nomit_skill_descriptions = true\nother = true\n[windows]\nsandbox = "elevated"\n')
    monkeypatch.setattr(harness_codex, "real_codex_home", lambda: real)
    monkeypatch.setattr(harness_codex, "user_skill_files", lambda: [tmp_path / "s" / "SKILL.md"])
    monkeypatch.setattr(harness_codex.workspace, "resolve_cli", lambda name, cli: "codex")
    text = (harness_codex.CodexHarness()._home(tmp_path / "run") / "config.toml").read_text()
    lines = text.splitlines()
    assert lines[lines.index("[features]") + 1] == "omit_skill_descriptions = false"
    assert lines.count("[features]") == 1 and "other" not in text
    assert lines.index('model = "gpt-x"') < lines.index("[features]") < lines.index("[[skills.config]]")


def _chain(command, output, code=1):
    return json.dumps({"type": "item.completed", "item": {"type": "command_execution", "command": command,
                                                          "aggregated_output": output, "exit_code": code}})


OTHER_MD = "---\nname: other\ndescription: Something else.\n---\n\n# Other\n"
REPO_READ = "cat .agents/skills/demo-skill/SKILL.md"


def test_read_chained_with_a_failing_command_fires(tmp_path):
    body = _body(tmp_path)
    for command in (f"{REPO_READ}; git log -1", f"bash -lc '{REPO_READ} && rg nothing .'",
                    "cd .agents/skills/demo-skill && cat SKILL.md && false"):
        run = parse_jsonl([_chain(command, SKILL_MD + "fatal: no commits\n")], tmp_path, "demo-skill", body)
        assert len(_fired(run)) == 1 and run.user_skill_reads == 0, command


def test_failed_chain_needs_output_evidence(tmp_path):
    body = _body(tmp_path)
    for output in ("cat: SKILL.md: No such file or directory", "", _head(9)):
        assert not _fired(parse_jsonl([_chain(f"{REPO_READ}; false", output)], tmp_path, "demo-skill", body)), output
    assert not _fired(parse_jsonl([_cmd(REPO_READ, 1)], tmp_path, "demo-skill", body))
    assert not _fired(parse_jsonl([_chain(f"{REPO_READ}; false", SKILL_MD)], tmp_path, "demo-skill"))


def test_user_folder_reads_never_fire(tmp_path):
    body = _body(tmp_path)
    for command in ("cat ~/.agents/skills/demo-skill/SKILL.md", "cd ~/.agents/skills/demo-skill && cat SKILL.md",
                    "cd ~/.agents/skills && cat demo-skill/SKILL.md",
                    "cd ~/.agents/skills; cd ./demo-skill; cat ./SKILL.md",
                    'cat "$HOME"/.agents/skills/demo-skill/SKILL.md',
                    "cd ~ && cat .agents/skills/demo-skill/SKILL.md",
                    "cd ~/.agents/skills/other; cd ..; cat ./demo-skill/SKILL.md",
                    "cd ~/.agents/skills/demo-skill/references && cd .. && cat SKILL.md",
                    # The run's copy may have been skipped, so the user's copy explains the output.
                    f"cat ~/.agents/skills/demo-skill/SKILL.md && false && {REPO_READ}",
                    "Set-Location $HOME\\.codex\\skills\\demo-skill; Get-Content SKILL.md"):
        for code in (0, 1):
            run = parse_jsonl([_chain(command, SKILL_MD, code)], tmp_path, "demo-skill", body)
            assert not _fired(run) and run.user_skill_reads == 1, (command, code)


def test_mixed_reads_count_as_the_users(tmp_path):
    """Output cannot say whose copy it shows, so a mixed command is never a use of the skill."""
    body = _body(tmp_path)
    user_read = "cat ~/.agents/skills/demo-skill/SKILL.md"
    for command in (f"{REPO_READ}; {user_read}; false", f"{user_read} && false && {REPO_READ}",
                    f"head -n 1 .agents/skills/demo-skill/SKILL.md; {user_read}; false",
                    "head -n 5 .agents/skills/demo-skill/SKILL.md; "
                    "rg -C 30 'Usage|Reviews' ~/.agents/skills/demo-skill/SKILL.md; false",
                    "rg -n -e 'cd' -e 'name:' ~/.agents/skills/demo-skill/SKILL.md"):
        run = parse_jsonl([_chain(command, SKILL_MD)], tmp_path, "demo-skill", body)
        assert not _fired(run) and run.user_skill_reads == 1, command
    other = parse_jsonl([_chain("cat ~/.agents/skills/other/SKILL.md; false", OTHER_MD)], tmp_path, "demo-skill", body)
    assert other.user_skill_reads == 1


def test_listing_the_user_folder_is_not_a_read(tmp_path):
    body = _body(tmp_path)
    for command in (f"{REPO_READ}; ls ~/.agents/skills/none", f"ls ~/.agents/skills | head; {REPO_READ}"):
        for code in (0, 1):
            run = parse_jsonl([_chain(command, SKILL_MD, code)], tmp_path, "demo-skill", body)
            assert _fired(run) and run.user_skill_reads == 0, (command, code)
    for command in ("cd ~/.agents/skills && ls | head", "cd ~/.agents/skills && rg --files | grep 'SKILL.md$'"):
        run = parse_jsonl([_chain(command, "demo-skill/SKILL.md\n", 0)], tmp_path, "demo-skill", body)
        assert not _fired(run) and run.user_skill_reads == 0, command
