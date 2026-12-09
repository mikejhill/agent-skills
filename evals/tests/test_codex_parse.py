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
