import sys
from pathlib import Path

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


def test_command_grader(tmp_path):
    case = make_case(tmp_path, {"c": "---\ntype: command\nrun: '{python} -c \"import sys; sys.exit(3)\"'\n---\n"})
    score, res = graders.grade(case, make_run(tmp_path), "with", False, None, False)
    assert score == 0.0 and "exit 3" in res[0].detail
    assert sys.executable


def test_llm_majority_and_skip(tmp_path):
    case = make_case(tmp_path, {"j": "---\ntype: llm\n---\nIt says done.\n"})
    replies = iter(['{"pass": true, "reason": "ok"}', 'garbage', '{"pass": true, "reason": "ok"}'])
    score, res = graders.grade(case, make_run(tmp_path), "with", False, lambda p: next(replies), True)
    assert score == 1.0 and res[0].passed
    score, res = graders.grade(case, make_run(tmp_path), "with", False, None, False)
    assert res[0].passed is None and score == 0.0


def test_parse_verdict():
    assert graders.parse_verdict('Sure.\n{"pass": false, "reason": "missing"}') == (False, "missing")
    assert graders.parse_verdict("nope")[0] is None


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
    real.write_text("old")
    workspace.lend_credential(real, copy)
    copy.write_text("refreshed")
    workspace.release_credential(copy, real)
    assert real.read_text() == "refreshed" and not copy.exists()
    workspace.lend_credential(real, copy)
    copy.write_text("stale-run")
    real.write_text("newer-login")
    workspace.release_credential(copy, real)
    assert real.read_text() == "newer-login"
