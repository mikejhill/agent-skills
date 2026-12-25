"""End-to-end runner test with a fake harness (no model calls)."""

import importlib.util
import io
import json
from pathlib import Path
import sys

import pytest

from evalkit import cases
from evalkit.graders import Run

EVALS = Path(__file__).resolve().parents[1]


def load_runner():
    spec = importlib.util.spec_from_file_location("eval_run", EVALS / "run.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class FakeHarness:
    name = "claude"
    model = "fake-model"

    def version(self):
        return "0.0.0"

    def run(self, case, workdir, run_dir, skill_dir):
        calls = [{"tool": "Skill", "input": {"skill": case.skill}}] if skill_dir and case.kind != "no-trigger" else []
        tokens = 1500 if skill_dir else 1000
        return Run(final_message="ok", trace=["{}"], tool_calls=calls, created_files=[], workdir=workdir,
                   usage={"input": tokens - 100, "cached_input": 0, "uncached_input": tokens - 100, "output": 100,
                          "total": tokens}, turns=1, trace_has_result=True,
                   loaded_skills=[case.skill] if skill_dir else [])

    def judge(self, prompt, run_dir):
        return '{"pass": true, "reason": "fake"}'


class CountingHarness(FakeHarness):
    def __init__(self):
        import threading

        self.arms = []
        self._lock = threading.Lock()

    def run(self, case, workdir, run_dir, skill_dir):
        with self._lock:
            self.arms.append("with" if skill_dir else "without")
        return super().run(case, workdir, run_dir, skill_dir)


def test_full_tier_and_baseline(tmp_path, monkeypatch):
    run = load_runner()
    monkeypatch.setattr(run, "make_harness", lambda name, args: FakeHarness())
    base_dir = tmp_path / "baseline"
    monkeypatch.setattr(run, "EVALS", EVALS)
    out = tmp_path / "out"
    argv = ["--harness", "claude", "--skill", "gitignore-standards", "--case", "*dockerignore",
            "--case", "*new-python-project", "--tier", "full", "--runs", "2", "--out", str(out)]
    code = run.main(argv)
    report = json.loads((out / "results.json").read_text())
    cases = {c["case"]: c for c in report["harnesses"][0]["cases"]}
    assert cases["new-python-project"]["fired_rate"] == 1.0
    assert cases["new-python-project"]["score_with"] == 1.0
    # Trigger and no-trigger cases skip the without-skill arm; one leak-check run stands in for it.
    assert cases["new-python-project"]["score_without"] is None
    assert cases["new-python-project"]["arms"].keys() == {"with"}
    assert cases["dockerignore"]["score_with"] == 1.0
    assert report["harnesses"][0]["leak_checks"][0]["error"] is None
    assert code == 0
    assert "| gitignore-standards/dockerignore |" in (out / "summary.md").read_text()
    assert not base_dir.exists()


def test_outcome_cases_keep_the_without_arm(tmp_path, monkeypatch):
    run = load_runner()
    harness = CountingHarness()
    monkeypatch.setattr(run, "make_harness", lambda name, args: harness)
    out = tmp_path / "out"
    argv = ["--harness", "claude", "--skill", "gitignore-standards", "--case", "*python-layout",
            "--case", "*dockerignore", "--tier", "full", "--runs", "2", "--jobs", "4", "--out", str(out)]
    run.main(argv)
    report = json.loads((out / "results.json").read_text())
    cases = {c["case"]: c for c in report["harnesses"][0]["cases"]}
    assert len(cases["python-layout"]["arms"]["without"]) == 2
    assert "without" not in cases["dockerignore"]["arms"]
    assert "leak_checks" not in report["harnesses"][0]
    assert harness.arms.count("without") == 2 and harness.arms.count("with") == 4


def test_leak_check_flags_a_skill_in_the_without_arm(tmp_path, monkeypatch):
    run = load_runner()

    class Leaky(FakeHarness):
        def run(self, case, workdir, run_dir, skill_dir):
            r = super().run(case, workdir, run_dir, skill_dir)
            if not skill_dir:
                r.isolation = r.error = f"isolation: skill {case.skill} leaked into the without-arm"
            return r

    monkeypatch.setattr(run, "make_harness", lambda name, args: Leaky())
    out = tmp_path / "out"
    code = run.main(["--harness", "claude", "--skill", "gitignore-standards", "--case", "*new-python-project",
                     "--tier", "full", "--runs", "1", "--out", str(out)])
    report = json.loads((out / "results.json").read_text())
    assert "isolation" in report["harnesses"][0]["leak_checks"][0]["isolation"]
    assert code == 2


def test_leak_evidence_survives_another_error(tmp_path, monkeypatch):
    run = load_runner()

    class LeakThenTimeout(FakeHarness):
        def run(self, case, workdir, run_dir, skill_dir):
            r = super().run(case, workdir, run_dir, skill_dir)
            if not skill_dir:
                r.error = "timed out after 240s"
                r.isolation = f"isolation: skill {case.skill} was read in the without-arm"
            return r

    written = []
    monkeypatch.setattr(run, "make_harness", lambda name, args: LeakThenTimeout())
    monkeypatch.setattr(run.results, "update_baseline", lambda *a, **k: written.append(a) or 0)
    out = tmp_path / "out"
    code = run.main(["--harness", "claude", "--skill", "gitignore-standards", "--case", "*new-python-project",
                     "--tier", "full", "--runs", "1", "--update-baseline", "--out", str(out)])
    report = json.loads((out / "results.json").read_text())
    assert "was read" in report["harnesses"][0]["isolation_problems"][0]["error"]
    assert not written and code == 2


def test_incomplete_leak_check_blocks_baseline(tmp_path, monkeypatch):
    run = load_runner()

    class RateLimited(FakeHarness):
        def run(self, case, workdir, run_dir, skill_dir):
            r = super().run(case, workdir, run_dir, skill_dir)
            if not skill_dir:
                r.error = "api error: rate limit"
            return r

    written = []
    monkeypatch.setattr(run, "make_harness", lambda name, args: RateLimited())
    monkeypatch.setattr(run.results, "update_baseline", lambda *a, **k: written.append(a) or 0)
    out = tmp_path / "out"
    code = run.main(["--harness", "claude", "--skill", "gitignore-standards", "--case", "*new-python-project",
                     "--tier", "full", "--runs", "1", "--update-baseline", "--out", str(out)])
    assert not written and code == 2
    summary = (out / "summary.md").read_text()
    assert "isolation not verified" in summary and "rate limit" not in summary


def test_timed_out_or_skipped_without_runs_do_not_verify_isolation(tmp_path, monkeypatch):
    run = load_runner()

    class Stalls(FakeHarness):
        def run(self, case, workdir, run_dir, skill_dir):
            r = super().run(case, workdir, run_dir, skill_dir)
            if not skill_dir:
                if case.kind == "outcome":
                    r.error = "git_write case needs --allow-unsandboxed"
                else:
                    r.note = "timed out after 240s"
            return r

    written = []
    monkeypatch.setattr(run, "make_harness", lambda name, args: Stalls())
    monkeypatch.setattr(run.results, "update_baseline", lambda *a, **k: written.append(a) or 0)
    for case in ("*new-python-project", "*python-layout"):
        out = tmp_path / case.strip("*")
        run.main(["--harness", "claude", "--skill", "gitignore-standards", "--case", case,
                  "--tier", "full", "--runs", "1", "--update-baseline", "--out", str(out)])
        report = json.loads((out / "results.json").read_text())
        assert report["harnesses"][0]["isolation_problems"][0]["kind"] == "unverified"
    assert not written


def test_without_run_with_no_result_does_not_verify(tmp_path, monkeypatch):
    run = load_runner()

    class Silent(FakeHarness):
        def run(self, case, workdir, run_dir, skill_dir):
            r = super().run(case, workdir, run_dir, skill_dir)
            if not skill_dir:
                r.trace_has_result, r.loaded_skills = False, None
            return r

    monkeypatch.setattr(run, "make_harness", lambda name, args: Silent())
    out = tmp_path / "out"
    run.main(["--harness", "claude", "--skill", "gitignore-standards", "--case", "*new-python-project",
              "--tier", "full", "--runs", "1", "--out", str(out)])
    report = json.loads((out / "results.json").read_text())
    assert report["harnesses"][0]["isolation_problems"][0]["kind"] == "unverified"


def test_with_arm_contamination_is_labelled(tmp_path, monkeypatch):
    run = load_runner()

    class Reads(FakeHarness):
        def run(self, case, workdir, run_dir, skill_dir):
            r = super().run(case, workdir, run_dir, skill_dir)
            if skill_dir:
                r.isolation = r.error = "isolation: the agent read 1 file(s) from your own skill folders"
            return r

    monkeypatch.setattr(run, "make_harness", lambda name, args: Reads())
    out = tmp_path / "out"
    run.main(["--harness", "claude", "--skill", "gitignore-standards", "--case", "*new-python-project",
              "--out", str(out)])
    assert "read your own skill folders" in (out / "summary.md").read_text()


def test_leak_check_model_counts_toward_mixed_models(tmp_path, monkeypatch):
    run = load_runner()

    class TwoModels(FakeHarness):
        def run(self, case, workdir, run_dir, skill_dir):
            r = super().run(case, workdir, run_dir, skill_dir)
            r.model = "model-a" if skill_dir else "model-b"
            return r

    written = []
    monkeypatch.setattr(run, "make_harness", lambda name, args: TwoModels())
    monkeypatch.setattr(run.results, "update_baseline", lambda *a, **k: written.append(a) or 0)
    code = run.main(["--harness", "claude", "--skill", "gitignore-standards", "--case", "*new-python-project",
                     "--tier", "full", "--runs", "1", "--update-baseline", "--out", str(tmp_path / "o")])
    assert not written and code == 2


def test_each_skill_gets_its_own_leak_check(tmp_path, monkeypatch):
    run = load_runner()
    harness = CountingHarness()
    monkeypatch.setattr(run, "make_harness", lambda name, args: harness)
    out = tmp_path / "out"
    run.main(["--harness", "claude", "--skill", "gitignore-standards", "--skill", "handoff",
              "--case", "*python-layout", "--case", "*pause-same-chat", "--case", "*stopping-for-today",
              "--tier", "full", "--runs", "1", "--out", str(out)])
    report = json.loads((out / "results.json").read_text())
    # gitignore-standards is covered by its outcome case; handoff needs its own check.
    assert [c["case"] for c in report["harnesses"][0]["leak_checks"]] == ["handoff/stopping-for-today"]


def test_rejected_skill_call_in_leak_check_is_not_a_leak(tmp_path, monkeypatch):
    run = load_runner()

    class Asks(FakeHarness):
        def run(self, case, workdir, run_dir, skill_dir):
            r = super().run(case, workdir, run_dir, skill_dir)
            r.tool_calls = [{"tool": "Skill", "input": {"skill": case.skill}}]  # requested, not loaded
            return r

    monkeypatch.setattr(run, "make_harness", lambda name, args: Asks())
    out = tmp_path / "out"
    code = run.main(["--harness", "claude", "--skill", "gitignore-standards", "--case", "*new-python-project",
                     "--tier", "full", "--runs", "1", "--out", str(out)])
    report = json.loads((out / "results.json").read_text())
    assert report["harnesses"][0]["leak_checks"][0]["error"] is None and code == 0


def test_isolation_error_in_outcome_arm_blocks_baseline(tmp_path, monkeypatch):
    run = load_runner()

    class LeakyOutcome(FakeHarness):
        def run(self, case, workdir, run_dir, skill_dir):
            r = super().run(case, workdir, run_dir, skill_dir)
            if not skill_dir:
                r.isolation = r.error = f"isolation: skill {case.skill} leaked into the without-arm"
            return r

    written = []
    monkeypatch.setattr(run, "make_harness", lambda name, args: LeakyOutcome())
    monkeypatch.setattr(run.results, "update_baseline", lambda *a, **k: written.append(a) or 0)
    out = tmp_path / "out"
    code = run.main(["--harness", "claude", "--skill", "gitignore-standards", "--case", "*python-layout",
                     "--case", "*new-python-project", "--tier", "full", "--runs", "1", "--update-baseline",
                     "--out", str(out)])
    report = json.loads((out / "results.json").read_text())
    assert report["harnesses"][0]["isolation_problems"][0]["case"].endswith("python-layout")
    assert not written and code != 0
    assert "Isolation check FAILED" in (out / "summary.md").read_text()


def test_auth_error_is_retried_once(tmp_path, monkeypatch):
    run = load_runner()

    class Flaky(FakeHarness):
        calls = 0
        fail = 1

        def run(self, case, workdir, run_dir, skill_dir):
            Flaky.calls += 1
            r = super().run(case, workdir, run_dir, skill_dir)
            r.final_message = f"attempt {Flaky.calls}"
            if Flaky.calls <= Flaky.fail:
                r.error = "api error: 401 OAuth token has expired"
            return r

    monkeypatch.setattr(run, "make_harness", lambda name, args: Flaky())
    out = tmp_path / "out"
    code = run.main(["--harness", "claude", "--skill", "gitignore-standards", "--case", "*new-python-project",
                     "--out", str(out)])
    report = json.loads((out / "results.json").read_text())
    rec = report["harnesses"][0]["cases"][0]["arms"]["with"][0]
    assert Flaky.calls == 2 and rec["error"] is None and "401" in rec["retried"]["error"]
    trace_dir = out / "claude" / "gitignore-standards" / "new-python-project"
    assert (trace_dir / "with-1.attempt1.jsonl").is_file() and (trace_dir / "with-1.jsonl").is_file()
    assert code == 0
    # Both attempts fail: each keeps its own trace, and the final one is the standard name.
    Flaky.calls, Flaky.fail = 0, 2
    out2 = tmp_path / "out2"
    run.main(["--harness", "claude", "--skill", "gitignore-standards", "--case", "*new-python-project",
              "--out", str(out2)])
    d2 = out2 / "claude" / "gitignore-standards" / "new-python-project"
    assert (d2 / "with-1.attempt1.final.md").read_text() == "attempt 1"
    assert (d2 / "with-1.final.md").read_text() == "attempt 2"


def test_leak_check_prefers_a_trigger_case_and_shows_in_summary(tmp_path, monkeypatch):
    run = load_runner()

    class Leaky(CountingHarness):
        def run(self, case, workdir, run_dir, skill_dir):
            r = super().run(case, workdir, run_dir, skill_dir)
            if not skill_dir:
                self.canary = case.name
                r.isolation = r.error = f"isolation: skill {case.skill} leaked into the without-arm"
            return r

    harness = Leaky()
    monkeypatch.setattr(run, "make_harness", lambda name, args: harness)
    out = tmp_path / "out"
    run.main(["--harness", "claude,claude", "--skill", "gitignore-standards", "--case", "*dockerignore",
              "--case", "*new-python-project", "--tier", "full", "--runs", "1", "--out", str(out)])
    assert harness.canary == "new-python-project"
    report = json.loads((out / "results.json").read_text())
    assert len(report["harnesses"]) == 1  # duplicate harness names run once
    assert "Isolation check FAILED" in (out / "summary.md").read_text()


def test_single_arm_full_tier_scores_the_skill_check(tmp_path):
    from evalkit import cases, graders

    d = tmp_path / "s" / "c"
    (d / "graders").mkdir(parents=True)
    (d / "prompt.md").write_text("---\nkind: trigger\n---\nhello\n")
    (d / "graders" / "fired.md").write_text("---\ntype: tool_used\ntool: Skill\n---\n")
    (d / "graders" / "said.md").write_text("---\ntype: regex\npattern: ok\n---\n")
    case = cases.load_case(d, "s")
    r = Run(final_message="ok", trace=[], tool_calls=[], created_files=[], workdir=tmp_path, usage={})
    run = load_runner()
    two_arm = len(run.results.arms_for(case.kind, True)) > 1
    score, _ = graders.grade(case, r, "with", two_arm, None, True)
    assert score == 0.5  # the skill never fired, so the case cannot pass on the regex alone


def test_cancel_skips_queued_runs(tmp_path, monkeypatch):
    run = load_runner()
    harness = CountingHarness()
    monkeypatch.setattr(run, "make_harness", lambda name, args: harness)
    run.STOP.set()
    entry, _ = run.run_harness("claude", [c for c in run.casesmod.discover(EVALS) if c.name == "dockerignore"],
                               run.argparse.Namespace(runs=1, jobs=1, keep=False, tier="smoke", threshold=0.8,
                                                      update_baseline=False, accept=False), False, tmp_path)
    run.STOP.clear()
    assert harness.arms == [] and entry["cases"][0]["errors_with"] == 1


def test_changed_skill_without_cases_fails(monkeypatch, capsys):
    run = load_runner()
    # A synthetic skill, so adding cases for a real skill never breaks this test.
    monkeypatch.setattr(run, "changed_skills", lambda: {"fixture-skill"})
    monkeypatch.setattr(run.casesmod, "find_skill_dir", lambda repo, n: Path("x") if n == "fixture-skill" else None)
    assert run.main(["--changed", "--list"]) == 3
    assert "without eval cases" in capsys.readouterr().err
    assert run.main(["--changed", "--list", "--allow-missing"]) == 0


def test_bad_args(monkeypatch):
    run = load_runner()
    assert run.main(["--runs", "0"]) == 3
    assert run.main(["--harness", ",", "--skill", "gitignore-standards"]) == 3


def test_unmatched_explicit_selection_fails(capsys):
    run = load_runner()
    assert run.main(["--skill", "no-such-skill", "--tier", "full"]) == 3
    assert "no cases match" in capsys.readouterr().err


def test_slow_cases_run_in_full_tier_only():
    run = load_runner()
    import argparse

    cases = run.casesmod.discover(EVALS)
    smoke = argparse.Namespace(skill=["html-report"], changed=False, case=None, tag=None, exclude_tag=None, tier="smoke")
    full = argparse.Namespace(**{**vars(smoke), "tier": "full"})
    assert "slow" not in {t for c in run.select(cases, smoke) for t in c.tags}
    assert "slow" in {t for c in run.select(cases, full) for t in c.tags}


def test_outside_instructions_are_labelled_and_block_baseline(tmp_path, monkeypatch):
    run = load_runner()

    class Leaks(FakeHarness):
        def run(self, case, workdir, run_dir, skill_dir):
            r = super().run(case, workdir, run_dir, skill_dir)
            r.isolation = r.error = "isolation: instruction files outside the run: /h/.claude/CLAUDE.md"
            return r

    monkeypatch.setattr(run, "make_harness", lambda name, args: Leaks())
    out = tmp_path / "out"
    code = run.main(["--harness", "claude", "--skill", "gitignore-standards", "--case", "*new-python-project",
                     "--tier", "full", "--out", str(out)])
    assert code == 2
    summary = (out / "summary.md").read_text()
    assert "instruction files from outside its folder" in summary and "/h/.claude" not in summary
    problems = json.loads((out / "results.json").read_text())["harnesses"][0]["isolation_problems"]
    assert {p["kind"] for p in problems} == {"instructions"}


def test_own_skills_and_plugins_are_labelled_and_block_baseline(tmp_path, monkeypatch):
    run = load_runner()

    class Leaks(FakeHarness):
        def run(self, case, workdir, run_dir, skill_dir):
            r = super().run(case, workdir, run_dir, skill_dir)
            r.isolation = r.error = "isolation: your own skills or plugins loaded: plugin mine@inline"
            return r

    monkeypatch.setattr(run, "make_harness", lambda name, args: Leaks())
    out = tmp_path / "out"
    code = run.main(["--harness", "claude", "--skill", "gitignore-standards", "--case", "*new-python-project",
                     "--tier", "full", "--out", str(out)])
    assert code == 2
    summary = (out / "summary.md").read_text()
    assert "skills or plugins of your own" in summary and "mine@inline" not in summary
    problems = json.loads((out / "results.json").read_text())["harnesses"][0]["isolation_problems"]
    assert {p["kind"] for p in problems} == {"account"}


def test_app_calls_are_never_retried_as_login_failures(tmp_path, monkeypatch):
    run = load_runner()
    calls = []

    class Leaks(FakeHarness):
        def run(self, case, workdir, run_dir, skill_dir):
            calls.append(case.id)
            r = super().run(case, workdir, run_dir, skill_dir)
            r.isolation = r.error = ("isolation: your own connected apps or MCP servers were called: "
                                     "codex_apps/get_authentication_status")
            return r

    denied = {"error": "api error: 401 Unauthorized"}
    assert run.auth_failed(denied) and not run.auth_failed({"error": None})
    # An app call followed by a failed login is not retried; missing isolation evidence is.
    assert not run.auth_failed({**denied, "isolation": "isolation: your own connected apps or MCP servers were called: x"})
    assert run.auth_failed({**denied, "isolation": "isolation: instruction check unverified: x"})
    monkeypatch.setattr(run, "make_harness", lambda name, args: Leaks())
    out = tmp_path / "out"
    assert run.main(["--harness", "claude", "--skill", "gitignore-standards", "--case", "*new-python-project",
                     "--tier", "full", "--runs", "1", "--out", str(out)]) == 2
    assert len(calls) == 2  # the with-skill run and the leak check, once each
    assert not list(out.rglob("*.attempt1.*"))


def test_app_calls_are_labelled_and_block_baseline(tmp_path, monkeypatch):
    run = load_runner()

    class Leaks(FakeHarness):
        def run(self, case, workdir, run_dir, skill_dir):
            r = super().run(case, workdir, run_dir, skill_dir)
            r.isolation = r.error = "isolation: your own connected apps or MCP servers were called: codex_apps/x"
            return r

    monkeypatch.setattr(run, "make_harness", lambda name, args: Leaks())
    out = tmp_path / "out"
    code = run.main(["--harness", "claude", "--skill", "gitignore-standards", "--case", "*new-python-project",
                     "--tier", "full", "--out", str(out)])
    assert code == 2
    summary = (out / "summary.md").read_text()
    assert "your own connected apps" in summary and "codex_apps" not in summary
    problems = json.loads((out / "results.json").read_text())["harnesses"][0]["isolation_problems"]
    assert {p["kind"] for p in problems} == {"apps"}


def test_judge_leak_blocks_baseline(tmp_path, monkeypatch):
    from evalkit import harness_claude

    run = load_runner()

    class JudgeLeaks(FakeHarness):
        judge_isolation = harness_claude.ClaudeHarness.judge_isolation
        calls = 0

        def judge(self, prompt, run_dir):
            JudgeLeaks.calls += 1
            # A clean-looking vote, but the judge call loaded an outside file.
            (run_dir / harness_claude.JUDGE_ISOLATION).write_text(
                "isolation: instruction files outside the run (judge): /h/.claude/CLAUDE.md\n", encoding="utf-8")
            return super().judge(prompt, run_dir)

    monkeypatch.setattr(run, "make_harness", lambda name, args: JudgeLeaks())
    written = []
    monkeypatch.setattr(run.results, "update_baseline", lambda *a, **k: written.append(a) or 0)
    out = tmp_path / "out"
    code = run.main(["--harness", "claude", "--skill", "cross-harness", "--case", "review-loop-plan",
                     "--tier", "full", "--runs", "1", "--update-baseline", "--out", str(out)])
    assert JudgeLeaks.calls > 0
    assert code == 2 and written == []
    problems = json.loads((out / "results.json").read_text())["harnesses"][0]["isolation_problems"]
    assert "instructions" in {p["kind"] for p in problems}


def test_missing_instruction_evidence_is_unverified(tmp_path, monkeypatch):
    run = load_runner()

    class NoHook(FakeHarness):
        def run(self, case, workdir, run_dir, skill_dir):
            r = super().run(case, workdir, run_dir, skill_dir)
            r.isolation = r.error = "isolation: instruction check unverified: no SessionStart hook event"
            return r

    monkeypatch.setattr(run, "make_harness", lambda name, args: NoHook())
    out = tmp_path / "out"
    code = run.main(["--harness", "claude", "--skill", "gitignore-standards", "--case", "*new-python-project",
                     "--tier", "full", "--out", str(out)])
    assert code == 2
    problems = json.loads((out / "results.json").read_text())["harnesses"][0]["isolation_problems"]
    assert {p["kind"] for p in problems} == {"unverified"}


def test_keep_marks_run_folders_and_startup_sweeps(tmp_path, monkeypatch, capsys, private_work_root):
    from evalkit import workspace

    run = load_runner()
    root = private_work_root
    stale = root / "run-0badf00d"
    (stale / "codex-home").mkdir(parents=True)
    (stale / workspace.OWNER_FILE).write_text(json.dumps({"pid": 0}), encoding="utf-8")
    (stale / "codex-home" / "auth.json").write_text("{}", encoding="utf-8")
    monkeypatch.setattr(run, "make_harness", lambda name, args: FakeHarness())
    run.main(["--harness", "claude", "--skill", "gitignore-standards", "--case", "*new-python-project",
              "--keep", "--out", str(tmp_path / "out")])
    assert not stale.exists()
    assert "swept 1 abandoned run folder(s) and 1 login copy file(s)" in capsys.readouterr().out
    kept = [p for p in root.iterdir() if p.is_dir()]
    assert not any((p / "codex-home").exists() for p in kept)
    assert kept and all(json.loads((p / workspace.OWNER_FILE).read_text())["keep"] for p in kept)


def test_summary_prints_on_a_legacy_console(monkeypatch):
    raw = io.BytesIO()
    monkeypatch.setattr(sys, "stdout", io.TextIOWrapper(raw, encoding="cp1252"))
    load_runner().tolerate_console_encoding()
    print("\u0394 tokens")
    sys.stdout.flush()
    assert raw.getvalue().strip() == b"? tokens"


@pytest.mark.parametrize("invoke, installed, expected", [
    (True, True, "/demo Do it."), (True, False, "Do it."), (False, True, "Do it."),
])
def test_invoke_calls_the_skill_only_where_it_is_installed(tmp_path, invoke, installed, expected):
    case_dir = tmp_path / "demo-case"
    (case_dir / "graders").mkdir(parents=True)
    flag = "invoke: true\n" if invoke else ""
    (case_dir / "prompt.md").write_text(f"---\nkind: outcome\n{flag}---\nDo it.\n", encoding="utf-8")
    (case_dir / "graders" / "g.md").write_text("---\ntype: regex\npattern: x\n---\n", encoding="utf-8")
    assert cases.load_case(case_dir, "demo").message(installed, "/") == expected


def test_invoke_is_only_for_outcome_cases(tmp_path):
    (tmp_path / "prompt.md").write_text("---\nkind: no-trigger\ninvoke: true\n---\nDo it.\n", encoding="utf-8")
    with pytest.raises(cases.CaseError, match="invoke needs kind: outcome"):
        cases.load_case(tmp_path, "demo")


def test_judge_only_case_is_not_graded_without_the_judge(tmp_path):
    from evalkit import graders, results

    (tmp_path / "graders").mkdir()
    (tmp_path / "prompt.md").write_text("---\nkind: outcome\ninvoke: true\n---\nDo it.\n", encoding="utf-8")
    (tmp_path / "graders" / "g.md").write_text("---\ntype: llm\n---\nIt is done.\n", encoding="utf-8")
    case = cases.load_case(tmp_path, "demo")
    run = Run(final_message="Done", trace=[], tool_calls=[], created_files=[], workdir=tmp_path, usage={})
    score, _ = graders.grade(case, run, "with", False, None, use_judge=False)
    assert score is None
    result = results.aggregate_case(case, {"with": [{"score": score, "usage": {}, "skills_fired": []}]}, 0.8, "claude")
    result.update(regressions=[], known=False)
    report = {"tier": "smoke", "harnesses": [
        {"harness": "claude", "model": "m", "cli_version": "1", "cases": [result]}]}
    text = results.summary_markdown(report)
    assert "not graded" in text and "FAIL" not in text
    assert result["fired_rate"] is None
    result["regressions"] = ["tokens 10 -> 20 (+100%)"]
    assert "REGRESSION: tokens" in results.summary_markdown(report)


def test_invoke_rejects_a_skill_load_grader(tmp_path):
    (tmp_path / "graders").mkdir()
    (tmp_path / "prompt.md").write_text("---\nkind: outcome\ninvoke: true\n---\nDo it.\n", encoding="utf-8")
    (tmp_path / "graders" / "g.md").write_text("---\ntype: tool_used\ntool: Skill\n---\n", encoding="utf-8")
    with pytest.raises(cases.CaseError, match="drop the tool_used: Skill grader"):
        cases.load_case(tmp_path, "demo")


def test_low_disk_starts_no_run(tmp_path, monkeypatch):
    from evalkit import workspace

    run = load_runner()
    monkeypatch.setattr(run, "make_harness", lambda name, args: FakeHarness())
    monkeypatch.setattr(FakeHarness, "run", lambda *a, **k: pytest.fail("a run started"))
    monkeypatch.setattr(workspace, "MIN_FREE_BYTES", 1 << 80)
    out = tmp_path / "out"
    code = run.main(["--harness", "claude", "--skill", "gitignore-standards", "--case", "*new-python-project",
                     "--out", str(out)])
    assert code == 2
    assert "low disk space" in (out / "results.json").read_text(encoding="utf-8")


def test_discard_tree_retries_a_locked_folder(tmp_path, monkeypatch):
    from evalkit import workspace

    folder = tmp_path / "run"
    folder.mkdir()
    real, calls = workspace.remove_tree, []

    def locked_once(path):
        calls.append(path)
        if len(calls) > 1:
            real(path)

    monkeypatch.setattr(workspace, "remove_tree", locked_once)
    assert workspace.discard_tree(folder, waits=(0,)) and len(calls) == 2
    folder.mkdir()
    monkeypatch.setattr(workspace, "remove_tree", lambda path: None)
    assert not workspace.discard_tree(folder, waits=(0,))


def test_trim_kept_drops_only_the_cli_homes(tmp_path):
    from evalkit import workspace

    for name in ("codex-home", "claude-config", "work"):
        (tmp_path / name).mkdir()
    workspace.trim_kept(tmp_path)
    assert [p.name for p in tmp_path.iterdir()] == ["work"]


def test_discard_tree_keeps_the_owner_record_until_the_rest_is_gone(monkeypatch, private_work_root):
    from evalkit import workspace

    folder = workspace.new_run_dir("run")
    (folder / "codex-home").mkdir()
    real = workspace.remove_tree
    monkeypatch.setattr(workspace, "remove_tree", lambda path: None)
    assert not workspace.discard_tree(folder, waits=(0,))
    assert (folder / workspace.OWNER_FILE).is_file()
    assert workspace.trim_kept(folder) == [folder / "codex-home"]
    monkeypatch.setattr(workspace, "remove_tree", real)
    assert workspace.discard_tree(folder, waits=()) and not folder.exists()


@pytest.mark.parametrize("harness, regresses", [("claude", True), ("codex", False)])
def test_unscored_codex_loads_are_no_regression_through_the_runner(tmp_path, monkeypatch, harness, regresses):
    run = load_runner()

    class Loads(FakeHarness):
        name = harness

        def run(self, case, workdir, run_dir, skill_dir):
            r = super().run(case, workdir, run_dir, skill_dir)
            r.tool_calls = [{"tool": "Skill", "input": {"skill": case.skill}}] if skill_dir else []
            (workdir / "STATUS.md").write_text("# Weekly status\n", encoding="utf-8")
            r.created_files = ["STATUS.md"]
            return r

    quiet = {"models": {"fake-model": {"cases": {"handoff/status-report-for-manager": {
        "full": {"score": 1.0, "fired_rate": 0.0, "tokens": 1500}}}}}}
    monkeypatch.setattr(run, "make_harness", lambda name, args: Loads())
    monkeypatch.setattr(run.results, "load_baseline", lambda path: quiet)
    out = tmp_path / "out"
    code = run.main(["--harness", harness, "--case", "handoff/status-report-for-manager", "--tier", "full",
                     "--runs", "1", "--out", str(out)])
    case = json.loads((out / "results.json").read_text())["harnesses"][0]["cases"][0]
    assert case["fired_rate"] == 1.0
    assert bool(case["regressions"]) is regresses
    assert case["score_with"] == (0.0 if regresses else 1.0)
    assert code == (1 if regresses else 0)
