import json

from evalkit.harness_claude import parse_stream


def test_parse_stream(tmp_path):
    lines = [
        json.dumps({"type": "system", "subtype": "init", "skills": ["demo-skill", "plug:other"], "model": "m-1"}),
        json.dumps({"type": "stream_event", "event": {}}),
        json.dumps({"type": "assistant", "message": {"content": [
            {"type": "text", "text": "hi"},
            {"type": "tool_use", "name": "Skill", "input": {"skill": "demo-skill"}},
        ]}}),
        json.dumps({"type": "result", "subtype": "success", "is_error": False, "result": "All set.",
                    "num_turns": 2, "total_cost_usd": 0.01,
                    "usage": {"input_tokens": 5, "cache_creation_input_tokens": 100, "cache_read_input_tokens": 900,
                              "output_tokens": 40}}),
    ]
    run = parse_stream(lines, tmp_path)
    assert run.final_message == "All set."
    assert run.tool_calls == [{"tool": "Skill", "input": {"skill": "demo-skill"}}]
    assert run.loaded_skills == ["demo-skill", "other"]
    assert run.usage == {"input": 1005, "cached_input": 900, "uncached_input": 105, "output": 40, "total": 1045}
    assert run.model == "m-1" and run.turns == 2 and run.error is None and len(run.trace) == 3


def test_api_error(tmp_path):
    lines = [json.dumps({"type": "result", "subtype": "success", "is_error": True,
                         "result": "API Error: 429 rate limit", "usage": {}})]
    assert parse_stream(lines, tmp_path).error.startswith("api error")


def test_execution_error_is_a_run_error(tmp_path):
    lines = [json.dumps({"type": "result", "subtype": "error_during_execution", "is_error": True,
                         "result": "", "usage": {}})]
    assert parse_stream(lines, tmp_path).error.startswith("claude error_during_execution")


def test_turn_cap_is_graded(tmp_path):
    lines = [json.dumps({"type": "result", "subtype": "error_max_turns", "is_error": True,
                         "result": "", "usage": {}})]
    assert parse_stream(lines, tmp_path).error is None


def test_missing_skill_list_is_unknown_not_empty():
    import json as _json
    from pathlib import Path

    from evalkit.harness_claude import parse_stream

    init = _json.dumps({"type": "system", "subtype": "init", "model": "m"})
    assert parse_stream([init], Path(".")).loaded_skills is None
    init = _json.dumps({"type": "system", "subtype": "init", "skills": []})
    assert parse_stream([init], Path(".")).loaded_skills == []
