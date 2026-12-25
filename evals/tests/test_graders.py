import sys
from pathlib import Path

import pytest
from evalkit import cases, graders


def make_case(tmp_path, graders_md: dict, kind="outcome"):
    d = tmp_path / "skills" / "demo-skill" / "c1"
    (d / "graders").mkdir(parents=True)
    (d / "prompt.md").write_text(f"---\nkind: {kind}\n---\nDo the thing.\n")
    for name, text in graders_md.items():
        (d / "graders" / f"{name}.md").write_text(text)
    return cases.load_case(d, "demo-skill")


def make_run(tmp_path, **kw):
    work = tmp_path / "work"
    work.mkdir(exist_ok=True)
    base = dict(final_message="done", trace=['{"type":"x"}'], tool_calls=[], created_files=[], workdir=work,
                usage={"total": 10})
    base.update(kw)
    return graders.Run(**base)


FIRED = "---\ntype: tool_used\ntool: Skill\ninput_match: '\"skill\"\\s*:\\s*\"demo-skill\"'\n---\n"


def test_skill_check_excluded_in_two_arm(tmp_path):
    case = make_case(tmp_path, {"fired": FIRED, "msg": "---\ntype: regex\npattern: done\n---\n"})
    run = make_run(tmp_path, tool_calls=[{"tool": "Skill", "input": {"skill": "demo-skill"}}])
    score, res = graders.grade(case, run, "with", True, None, False)
    assert score == 1.0
    assert {r.name: r.scored for r in res} == {"fired": False, "msg": True}
    score, res = graders.grade(case, make_run(tmp_path), "without", True, None, False)
    assert score == 1.0 and [r.name for r in res] == ["msg"]


def test_all_excluded_scored_normally(tmp_path):
    case = make_case(tmp_path, {"fired": FIRED}, kind="trigger")
    score, _ = graders.grade(case, make_run(tmp_path), "without", True, None, False)
    assert score == 0.0


def test_regex_file_and_count(tmp_path):
    case = make_case(tmp_path, {
        "r": "---\ntype: regex\ntarget: {source: file, path: out.txt}\npattern: '^a'\nflags: m\nmatch: 'count:2'\n---\n",
        "f": "---\ntype: file_exists\npath: '*.txt'\n---\n",
    })
    run = make_run(tmp_path, created_files=["out.txt"])
    (run.workdir / "out.txt").write_text("a\nb\na\n")
    score, res = graders.grade(case, run, "with", False, None, False)
    assert score == 1.0, [r.detail for r in res]


def test_temp_target_reads_one_file_from_the_run_temp_folder(tmp_path):
    case = make_case(tmp_path, {
        "t": "---\ntype: regex\ntarget: {source: temp, path: '**/note-*'}\npattern: kept\n---\n"})
    run = make_run(tmp_path)
    assert graders.grade(case, run, "with", False, None, False)[0] == 0.0
    notes = tmp_path / "tmp" / "notes"
    notes.mkdir(parents=True)
    (notes / "note-1.md").write_text("kept")
    assert graders.grade(case, run, "with", False, None, False)[0] == 1.0
    (notes / "note-2.md").write_text("kept")
    assert graders.grade(case, run, "with", False, None, False)[0] == 0.0


@pytest.mark.parametrize("path", ["", ", path: /etc/*", ", path: 'C:/x-*'", ", path: '../x-*'"])
@pytest.mark.parametrize("head", ["type: regex\npattern: a\ntarget", "type: llm\nfocus"])
def test_temp_source_needs_a_relative_glob(tmp_path, head, path):
    with pytest.raises(cases.CaseError, match="relative glob"):
        make_case(tmp_path, {"t": f"---\n{head}: {{source: temp{path}}}\n---\nRubric.\n"})


def test_temp_target_ignores_links_out_of_the_run(tmp_path):
    case = make_case(tmp_path, {
        "t": "---\ntype: regex\ntarget: {source: temp, path: 'note-*'}\npattern: private\n---\n"})
    run = make_run(tmp_path)
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "note-1.md").write_text("private")
    try:
        (tmp_path / "tmp").symlink_to(outside, target_is_directory=True)
    except OSError:
        pytest.skip("symlinks need extra rights here")
    assert graders.grade(case, run, "with", False, None, False)[0] == 0.0
    (tmp_path / "tmp").unlink()
    (tmp_path / "tmp").mkdir()
    (tmp_path / "tmp" / "note-1.md").symlink_to(outside / "note-1.md")
    assert graders.grade(case, run, "with", False, None, False)[0] == 0.0


def test_command_grader(tmp_path):
    case = make_case(tmp_path, {"c": "---\ntype: command\nrun: '{python} -c \"import sys; sys.exit(3)\"'\n---\n"})
    score, res = graders.grade(case, make_run(tmp_path), "with", False, None, False)
    assert score == 0.0 and "exit 3" in res[0].detail
    assert sys.executable


def test_command_grader_not_graded_is_unscored(tmp_path):
    case = make_case(tmp_path, {"c": "---\ntype: command\nrun: '{python} -c \"import sys; sys.exit(75)\"'\n---\n"})
    score, res = graders.grade(case, make_run(tmp_path), "with", False, None, False)
    assert res[0].passed is None and not res[0].scored
    assert res[0].detail.startswith("grader error:")


def test_llm_majority_and_skip(tmp_path):
    case = make_case(tmp_path, {"j": "---\ntype: llm\n---\nIt says done.\n"})
    replies = iter(['{"pass": true, "reason": "ok"}', 'garbage', '{"pass": true, "reason": "ok"}'])
    score, res = graders.grade(case, make_run(tmp_path), "with", False, lambda p: next(replies), True)
    assert score == 1.0 and res[0].passed
    score, res = graders.grade(case, make_run(tmp_path), "with", False, None, False)
    assert res[0].passed is None and score is None


def test_parse_verdict():
    assert graders.parse_verdict('Sure.\n{"pass": false, "reason": "missing"}') == (False, "missing")
    assert graders.parse_verdict("nope")[0] is None
    # Reasons that quote code: braces inside the string, and an escape JSON does not allow.
    braces = '{"pass": true, "reason": "tests ^[1-9][0-9]{0,8}$ first"}'
    assert graders.parse_verdict(braces) == (True, "tests ^[1-9][0-9]{0,8}$ first")
    escape = r'{"pass": false, "reason": "uses \d+ and C:\\x"}'
    assert graders.parse_verdict(escape) == (False, r"uses \d+ and C:\x")
    # An echoed schema or a cut-off reply is not a vote.
    assert graders.parse_verdict('{"pass": true or false, "reason": "<one sentence>"}')[0] is None
    assert graders.parse_verdict('{"pass": true, "reason": "the script')[0] is None


def test_case_validation(tmp_path):
    import pytest

    d = tmp_path / "skills" / "s" / "c"
    (d / "graders").mkdir(parents=True)
    (d / "prompt.md").write_text("---\nkind: sometimes\n---\nx\n")
    (d / "graders" / "g.md").write_text("---\ntype: regex\npattern: x\n---\n")
    with pytest.raises(cases.CaseError):
        cases.load_case(d, "s")
    (d / "prompt.md").write_text("---\nkind: outcome\nbogus: 1\n---\nx\n")
    with pytest.raises(cases.CaseError):
        cases.load_case(d, "s")
    assert Path(d).exists()


def test_bool_fields_are_validated(tmp_path):
    import pytest

    d = tmp_path / "skills" / "s" / "c"
    (d / "graders").mkdir(parents=True)
    (d / "graders" / "g.md").write_text("---\ntype: regex\npattern: x\n---\n")
    (d / "prompt.md").write_text("---\nkind: outcome\ngit_write: 'false'\n---\nx\n")
    with pytest.raises(cases.CaseError):
        cases.load_case(d, "s")


def test_credential_refresh_is_saved_back(tmp_path):
    from evalkit import workspace

    real, copy = tmp_path / "real.json", tmp_path / "run" / "auth.json"
    copy.parent.mkdir()
    real.write_text('{"t": "old"}')
    workspace.lend_credential(real, copy)
    copy.write_text('{"t": "refreshed"}')
    workspace.release_credential(copy, real)
    assert real.read_text() == '{"t": "refreshed"}' and not copy.exists()
    workspace.lend_credential(real, copy)
    real.write_text('{"t": "newer-login"}')
    copy.write_text('{"t": "stale-run"}')
    workspace.release_credential(copy, real)
    assert real.read_text() == '{"t": "newer-login"}'


def test_credential_refresh_is_saved_while_runs_go_on(tmp_path):
    from evalkit import workspace

    real = tmp_path / "real.json"
    a, b = (tmp_path / n / "auth.json" for n in "ab")
    for p in (a, b):
        p.parent.mkdir()
    real.write_text('{"t": "old"}')
    for p in (a, b):
        workspace.lend_credential(real, p)
    a.write_text('{"t": "refreshed"}')
    workspace.sync_credentials()
    assert real.read_text() == '{"t": "refreshed"}'
    assert b.read_text() == '{"t": "old"}'  # a running CLI's own file is never replaced
    b.write_text('{"t": "b-failed"}')
    for p in (a, b):
        workspace.release_credential(p, real)
    assert real.read_text() == '{"t": "refreshed"}' and not workspace._ACTIVE_LENDS


def test_failed_credential_write_leaves_no_temp_file(tmp_path, monkeypatch):
    import pytest

    from evalkit import workspace

    target = tmp_path / "real.json"
    target.write_text("{}")

    def boom(src, dst):
        raise OSError("locked")

    monkeypatch.setattr(workspace.os, "replace", boom)
    with pytest.raises(OSError):
        workspace._write_private(target, b'{"t": 1}', target)
    assert [p.name for p in tmp_path.iterdir()] == ["real.json"]


def test_half_written_credential_is_not_saved(tmp_path):
    from evalkit import workspace

    real, copy = tmp_path / "real.json", tmp_path / "run" / "auth.json"
    copy.parent.mkdir()
    real.write_text('{"t": "old"}')
    workspace.lend_credential(real, copy)
    copy.write_text('{"t": "new')
    workspace.release_credential(copy, real)
    assert real.read_text() == '{"t": "old"}'


def test_credential_write_back_keeps_mode(tmp_path):
    import os
    import stat

    import pytest

    from evalkit import workspace

    if workspace.IS_WIN:
        pytest.skip("POSIX modes")
    real, copy = tmp_path / "real.json", tmp_path / "run" / "c.json"
    copy.parent.mkdir()
    real.write_text('{"t": "old"}')
    os.chmod(real, 0o600)
    workspace.lend_credential(real, copy)
    copy.write_text('{"t": "new"}')
    workspace.release_credential(copy, real)
    assert real.read_text() == '{"t": "new"}' and stat.S_IMODE(real.stat().st_mode) == 0o600


def test_bad_grader_options_fail_at_load(tmp_path):
    import pytest

    with pytest.raises(cases.CaseError):
        make_case(tmp_path, {"g": "---\ntype: regex\npattern: '('\n---\n"})
    with pytest.raises(cases.CaseError):
        make_case(tmp_path / "b", {"g": "---\ntype: regex\npattern: x\nmatch: sometimes\n---\n"})


def test_grader_runtime_error_is_unscored(tmp_path):
    case = make_case(tmp_path, {"g": "---\ntype: regex\npattern: x\ntarget: {source: file, path: ../../etc}\n---\n",
                                "c": "---\ntype: command\nrun: 'exit 0'\n---\n"})
    next(g for g in case.graders if g.name == "g").options["target"] = "nonsense"
    score, res = graders.grade(case, make_run(tmp_path), "with", False, None, False)
    broken = [r for r in res if r.detail.startswith("grader error:")]
    assert broken and broken[0].passed is None and score == 1.0


def test_logged_out_copy_never_replaces_the_real_login(tmp_path):
    import json

    from evalkit import workspace

    real = tmp_path / "real.json"
    copy = tmp_path / "run" / ".credentials.json"
    copy.parent.mkdir()
    login = {"claudeAiOauth": {"accessToken": "a", "refreshToken": "r", "expiresAt": 5}}
    real.write_text(json.dumps(login))
    for logged_out in (
        {"claudeAiOauth": {"accessToken": "", "refreshToken": "", "expiresAt": 0}},
        {"claudeAiOauth": {"accessToken": "a2", "refreshToken": "r2", "expiresAt": 0}},
        {},
    ):
        workspace.lend_credential(real, copy)
        copy.write_text(json.dumps(logged_out))
        workspace.release_credential(copy, real)
        assert json.loads(real.read_text()) == login, logged_out
    workspace.lend_credential(real, copy)
    refreshed = {"claudeAiOauth": {"accessToken": "a2", "refreshToken": "r2", "expiresAt": 9}}
    copy.write_text(json.dumps(refreshed))
    workspace.release_credential(copy, real)
    assert json.loads(real.read_text()) == refreshed


def test_codex_logged_out_copy_is_not_saved(tmp_path):
    import json

    from evalkit import workspace

    real = tmp_path / "auth.json"
    copy = tmp_path / "run" / "auth.json"
    copy.parent.mkdir()
    login = {"OPENAI_API_KEY": None, "tokens": {"access_token": "a", "refresh_token": "r", "id_token": "i"}}
    real.write_text(json.dumps(login))
    workspace.lend_credential(real, copy)
    copy.write_text(json.dumps({"OPENAI_API_KEY": None, "tokens": None}))
    workspace.release_credential(copy, real)
    assert json.loads(real.read_text()) == login


def test_codex_refresh_with_unset_api_key_is_saved(tmp_path):
    import json

    from evalkit import workspace

    real = tmp_path / "auth.json"
    copy = tmp_path / "run" / "auth.json"
    copy.parent.mkdir()
    real.write_text(json.dumps({"OPENAI_API_KEY": None, "tokens": {"access_token": "a", "refresh_token": "r"}}))
    workspace.lend_credential(real, copy)
    refreshed = {"OPENAI_API_KEY": None, "tokens": {"access_token": "a2", "refresh_token": "r2"}}
    copy.write_text(json.dumps(refreshed))
    workspace.release_credential(copy, real)
    assert json.loads(real.read_text()) == refreshed


def test_unrelated_zero_expiry_does_not_block_a_refresh(tmp_path):
    import json

    from evalkit import workspace

    real = tmp_path / "real.json"
    copy = tmp_path / "run" / ".credentials.json"
    copy.parent.mkdir()
    mcp = {"server": {"accessToken": "", "expiresAt": 0}}
    real.write_text(json.dumps({"claudeAiOauth": {"accessToken": "a", "refreshToken": "r", "expiresAt": 5},
                                "mcpOAuth": mcp}))
    workspace.lend_credential(real, copy)
    refreshed = {"claudeAiOauth": {"accessToken": "a2", "refreshToken": "r2", "expiresAt": 9}, "mcpOAuth": mcp}
    copy.write_text(json.dumps(refreshed))
    workspace.release_credential(copy, real)
    assert json.loads(real.read_text()) == refreshed


def test_harness_graders_count_only_under_their_harness(tmp_path):
    case = make_case(tmp_path, {
        "fired": FIRED.replace("---\ntype", "---\nharness: claude\nmin: 0\nmax: 0\narm: both\ntype", 1),
        "msg": "---\ntype: regex\nharness: codex\npattern: done\n---\n"}, kind="no-trigger")
    loaded = make_run(tmp_path, tool_calls=[{"tool": "Skill", "input": {"skill": "demo-skill"}}])
    score, res = graders.grade(case, loaded, "with", False, None, False, "claude")
    assert score == 0.0 and [r.name for r in res] == ["fired"]
    score, res = graders.grade(case, loaded, "with", False, None, False, "codex")
    assert score == 1.0 and {r.name: r.scored for r in res} == {"fired": False, "msg": True}


def test_harness_graders_must_leave_each_harness_a_score(tmp_path):
    with pytest.raises(cases.CaseError, match="no grader is scored under codex"):
        make_case(tmp_path, {"fired": FIRED.replace("---\ntype", "---\nharness: claude\ntype", 1)})
    with pytest.raises(cases.CaseError, match="harness must be one of"):
        make_case(tmp_path / "b", {"fired": FIRED.replace("---\ntype", "---\nharness: other\ntype", 1)})


def test_another_harness_grader_does_not_unscore_the_skill_check(tmp_path):
    case = make_case(tmp_path, {
        "fired": FIRED.replace("---\ntype", "---\nharness: claude\ntype", 1),
        "msg": "---\ntype: regex\nharness: codex\npattern: done\n---\n"})
    loaded = make_run(tmp_path, tool_calls=[{"tool": "Skill", "input": {"skill": "demo-skill"}}])
    assert graders.grade(case, loaded, "with", True, None, False, "claude")[0] == 1.0
    assert graders.grade(case, make_run(tmp_path), "without", True, None, False, "claude")[0] == 0.0
    score, res = graders.grade(case, loaded, "with", True, None, False, "codex")
    assert score == 1.0 and {r.name: r.scored for r in res} == {"fired": False, "msg": True}
