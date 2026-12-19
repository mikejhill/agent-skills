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


def test_outside_instructions(tmp_path):
    work = tmp_path / "work"
    log = tmp_path / "log.jsonl"
    assert hc.outside_instructions(log, work) == []
    events = [str(work / "CLAUDE.md"), str(tmp_path / ".claude" / "rules" / "x.md"), None,
              str(tmp_path / ".claude" / "rules" / "x.md"), str(tmp_path / "work-other" / "CLAUDE.md")]
    log.write_text("\n".join([json.dumps({"file_path": p}) for p in events] + ["not json"]), encoding="utf-8")
    assert hc.outside_instructions(log, work) == [str(tmp_path / ".claude" / "rules" / "x.md"),
                                                  str(tmp_path / "work-other" / "CLAUDE.md")]


def test_hook_appends_one_line_per_event(tmp_path):
    import os
    import subprocess
    import sys

    log = tmp_path / "log.jsonl"
    for name in ("a", "b"):
        subprocess.run([sys.executable, str(hc.HOOK_SCRIPT)], input=json.dumps({"file_path": name}, indent=2),
                       text=True, check=True, env=dict(os.environ, EVALS_INSTRUCTIONS_LOG=str(log)))
    assert [json.loads(line)["file_path"] for line in log.read_text().splitlines()] == ["a", "b"]


def test_resolved_spelling_of_the_workdir_counts_as_inside(tmp_path):
    real = tmp_path / "real"
    (real / "work").mkdir(parents=True)
    link = tmp_path / "link"
    try:
        link.symlink_to(real, target_is_directory=True)
    except OSError:
        return  # no symlink rights (Windows without developer mode)
    log = tmp_path / "log.jsonl"
    log.write_text(json.dumps({"file_path": str(real / "work" / "CLAUDE.md")}), encoding="utf-8")
    assert hc.outside_instructions(log, link / "work") == []
    assert f"{real.as_posix()}/CLAUDE.md" in hc.ancestor_excludes(link / "work")
