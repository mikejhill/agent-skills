#!/usr/bin/env python3
"""Run agent-skill evals against Claude Code and Codex. Standard library only, Python 3.10+.

Examples:
  python evals/run.py --list
  python evals/run.py --changed                      # smoke tier, changed skills, both harnesses
  python evals/run.py --skill gitignore-standards --tier full --harness claude
  python evals/run.py --changed --tier full --update-baseline

Exit codes: 0 all cases passed and no regression; 1 a case failed or regressed;
2 some runs errored (rate limit, auth, isolation) and nothing failed; 3 usage error.
See evals/README.md.
"""

from __future__ import annotations

import argparse
import datetime as _dt
import fnmatch
import json
import re
import subprocess
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

EVALS = Path(__file__).resolve().parent
REPO = EVALS.parent
sys.path.insert(0, str(EVALS))

from evalkit import cases as casesmod  # noqa: E402
from evalkit import graders, results, workspace  # noqa: E402

HARNESSES = ("claude", "codex")
DEFAULT_JOBS = 3
LEFTOVERS: list = []  # run folders that could not be deleted yet
STOP = threading.Event()  # set on Ctrl+C: queued runs are skipped, runs in progress finish
# Run errors that a parallel run's token refresh can cause; such a run is retried once with a fresh login copy.
AUTH_ERROR = re.compile(r"(\b401\b|unauthori[sz]ed|authenticat|oauth|invalid_grant|refresh token|"
                        r"token (?:has )?(?:expired|revoked)|log ?in again|sign in again)", re.I)


def make_harness(name: str, args):
    if name == "claude":
        from evalkit.harness_claude import ClaudeHarness

        return ClaudeHarness(model=args.claude_model, judge_model=args.claude_judge_model)
    from evalkit.harness_codex import CodexHarness

    return CodexHarness(model=args.codex_model, judge_model=args.codex_judge_model,
                        allow_unsandboxed=args.allow_unsandboxed)


class UsageError(Exception):
    pass


def changed_skills() -> set:
    def git(*a):
        p = subprocess.run(["git", *a], cwd=REPO, capture_output=True, text=True,
                           creationflags=workspace.NO_WINDOW)
        if p.returncode != 0:
            raise UsageError(f"git {' '.join(a)} failed: {p.stderr.strip()} (fetch origin/main first)")
        return p.stdout.splitlines()

    # --no-renames lists both sides of a move, so the skill that lost a file runs too.
    paths = set(git("diff", "--name-only", "--no-renames", "origin/main...HEAD"))
    paths |= set(git("diff", "--name-only", "--no-renames", "HEAD"))
    paths |= set(git("ls-files", "--others", "--exclude-standard"))
    out = set()
    for p in paths:
        parts = p.split("/")
        if len(parts) > 2 and parts[0] == "skills":
            out.add(parts[1])
        elif len(parts) > 4 and parts[0] == "harnesses" and parts[2] == "skills":
            out.add(parts[3])
        elif len(parts) > 3 and parts[:2] == ["evals", "skills"]:
            out.add(parts[2])
    return out


def select(all_cases: list, args) -> list:
    chosen = all_cases
    if args.skill:
        chosen = [c for c in chosen if c.skill in set(args.skill)]
    if args.changed:
        names = changed_skills()
        covered = {c.skill for c in all_cases}
        missing = sorted(n for n in names if n not in covered and casesmod.find_skill_dir(REPO, n))
        if missing and not args.allow_missing:
            raise UsageError(
                f"changed skill(s) without eval cases: {', '.join(missing)}. Add cases under evals/skills/ "
                "(see evals/README.md), or pass --allow-missing"
            )
        chosen = [c for c in chosen if c.skill in names]
    if args.case:
        chosen = [c for c in chosen if any(fnmatch.fnmatch(c.name, g) or fnmatch.fnmatch(c.id, g) for g in args.case)]
    if args.tag:
        chosen = [c for c in chosen if set(c.tags) & set(args.tag)]
    default_excluded = ["slow"] if args.tier == "smoke" else []
    excluded = set(args.exclude_tag if args.exclude_tag is not None else default_excluded) - set(args.tag or [])
    return [c for c in chosen if not set(c.tags) & excluded]


def skills_fired(run: graders.Run) -> list:
    out = []
    for call in run.tool_calls:
        if call.get("tool") == "Skill":
            name = str((call.get("input") or {}).get("skill", "")).split(":")[-1]
            if name and name not in out:
                out.append(name)
    return out


APP_CALLS = "connected apps or MCP servers were called"  # see outside_calls_isolation (Codex)


def auth_failed(rec: dict) -> bool:
    """Whether a run failed on its login and is worth one retry. A run that called the user's apps
    never is, whatever its error: a retry could repeat the call. Other isolation problems can be
    retried, because a run that never logged in also leaves its isolation unverified."""
    error = rec.get("error") or ""
    return APP_CALLS not in (rec.get("isolation") or "") and bool(AUTH_ERROR.search(error))


def execute(harness, case, arm: str, index: int, two_arm: bool, use_judge: bool, out_dir: Path, keep: bool,
            grade: bool = True) -> dict:
    rec = execute_once(harness, case, arm, index, two_arm, use_judge, out_dir, keep, grade, attempt=1)
    if auth_failed(rec):
        # Another run may have rotated the shared login mid-run. Save any refresh a running copy
        # holds, then retry with a fresh copy. Each attempt keeps its own trace files.
        workspace.sync_credentials()
        first = rec
        rec = execute_once(harness, case, arm, index, two_arm, use_judge, out_dir, keep, grade, attempt=2)
        rec["retried"] = {"error": first["error"][:300], "trace": f"{arm}-{index}.attempt1"}
        rec["isolation"] = rec.get("isolation") or first.get("isolation")
    return rec


def execute_once(harness, case, arm: str, index: int, two_arm: bool, use_judge: bool, out_dir: Path,
                 keep: bool, grade: bool = True, attempt: int = 1) -> dict:
    """One agent run. Traces go to <arm>-<n>.*; a first attempt that failed on auth (and is
    therefore retried) goes to <arm>-<n>.attempt1.*. With grade=False only the run's own
    isolation evidence is recorded."""
    skill_dir = casesmod.find_skill_dir(REPO, case.skill, harness.name) if arm == "with" else None
    if arm == "with" and skill_dir is None:
        return {"arm": arm, "run": index, "score": None, "graders": [],
                "error": f"skill {case.skill} is not available for {harness.name}"}
    problem = workspace.low_disk()  # checked per attempt, because other runs use space meanwhile
    if problem:
        return {"arm": arm, "run": index, "score": None, "graders": [], "error": problem}
    # Opaque folder name: the agent sees its working path, which must not reveal the skill or arm.
    run_dir = workspace.new_run_dir("run", keep=keep)
    workdir = run_dir / "work"
    record = {"arm": arm, "run": index, "run_dir": run_dir.name}
    try:
        workspace.prepare_workdir(case, workdir)
        run = harness.run(case, workdir, run_dir, skill_dir)
        record["isolation"] = run.isolation
        # Evidence the agent finished and the adapter saw its inventory; isolation needs both.
        record["complete"] = bool(run.trace_has_result and (harness.name != "claude" or run.loaded_skills is not None))
        record.update(usage=run.usage, turns=run.turns, duration_s=run.duration_s, cost_usd=run.cost_usd,
                      skills_fired=skills_fired(run), note=run.note, error=run.error, model=run.model)
        if run.error or not grade:
            record["score"] = None
            record["graders"] = []
        else:
            score, gres = graders.grade(case, run, arm, two_arm, lambda p: harness.judge(p, run_dir), use_judge,
                                         harness.name)
            record["graders"] = [g.to_json() for g in gres]
            unjudged = [g.name for g in gres if g.type == "llm" and g.passed is None and use_judge]
            broken = [g.name for g in gres if g.detail.startswith("grader error:")]
            if broken:
                record["score"] = None
                record["error"] = f"grader error in: {', '.join(broken)}"
            elif unjudged:
                record["score"] = None
                record["error"] = f"judge gave no verdict for: {', '.join(unjudged)}"
            else:
                record["score"] = None if score is None else round(score, 3)
            judge_leak = getattr(harness, "judge_isolation", lambda _d: None)(run_dir)
            if judge_leak:
                record["isolation"] = record.get("isolation") or judge_leak
                record["error"] = record.get("error") or judge_leak
                record["score"] = None
        dest = out_dir / harness.name / case.skill / case.name
        dest.mkdir(parents=True, exist_ok=True, mode=0o700)
        retrying = attempt == 1 and auth_failed(record)
        stem = f"{arm}-{index}.attempt1" if retrying else f"{arm}-{index}"
        (dest / f"{stem}.jsonl").write_text("\n".join(run.trace) + "\n", encoding="utf-8")
        (dest / f"{stem}.final.md").write_text(run.final_message, encoding="utf-8")
    except Exception as exc:  # noqa: BLE001 - a broken run must not stop the suite
        record.update(score=None, error=f"runner: {type(exc).__name__}: {exc}", graders=[])
    finally:
        workspace.kill_strays(run_dir)
        if keep:
            LEFTOVERS.extend(workspace.trim_kept(run_dir))
        elif not workspace.discard_tree(run_dir):
            LEFTOVERS.append(run_dir)
    return record


def sweep() -> None:
    """Clean up login copies and run folders that killed runs left behind."""
    from evalkit import harness_claude, harness_codex

    reals = {"claude-config/.credentials.json": harness_claude._real_credentials(),
             "codex-home/auth.json": harness_codex.real_codex_home() / "auth.json"}
    try:
        swept = workspace.sweep_abandoned_runs(reals=reals)
    except OSError as exc:  # an unusable scratch root fails each run with its own message
        print(f"warning: could not sweep abandoned run folders: {exc}", file=sys.stderr)
        return
    if swept["folders"] or swept["logins"]:
        print(f"swept {swept['folders']} abandoned run folder(s) and {swept['logins']} login copy file(s) "
              "left by killed runs", flush=True)
    for item in swept["failed"]:
        print(f"warning: could not sweep {item} (in use?); will retry next start", file=sys.stderr)


def progress(harness_name: str, case, rec: dict, label: str | None = None) -> None:
    if rec.get("error"):
        status = f"ERROR {rec['error'][:120]}"
    else:
        tokens = (rec.get("usage") or {}).get("total")
        score = "-" if rec.get("score") is None else f"{rec['score']:.2f}"
        status = f"{'ok' if label else 'score ' + score} tokens {tokens}"
        if rec.get("note"):
            status += f" ({rec['note']})"
        failed = [g["name"] for g in rec.get("graders", []) if g["passed"] is False]
        if failed:
            status += f" failed: {', '.join(failed)}"
    tag = label or f"{rec['arm']} #{rec['run']}"
    if rec.get("retried"):
        status += " (retried after an auth error)"
    print(f"  {harness_name} {case.id} [{tag}] {status}", flush=True)


def run_harness(hname: str, chosen: list, args, full: bool, out_dir: Path) -> tuple:
    """Run every selected case on one harness. Returns (report entry or None, exit code)."""
    try:
        harness = make_harness(hname, args)
    except (FileNotFoundError, ValueError) as exc:
        print(f"skipping {hname}: {exc}", file=sys.stderr)
        return None, 2
    exit_code = 0
    print(f"== {hname} ({harness.model}), {len(chosen)} case(s), tier {args.tier}, jobs {args.jobs}", flush=True)
    applicable = [c for c in chosen if casesmod.find_skill_dir(REPO, c.skill, hname)]
    for case in chosen:
        if case not in applicable:
            print(f"  {hname} {case.id}: not applicable (skill is for another harness)", flush=True)
    tasks = []
    for case in applicable:
        n = args.runs or (case.runs if full else 1)
        for arm in results.arms_for(case.kind, full):
            tasks.extend((case, arm, i + 1, False) for i in range(n))
    # Without-skill runs also check isolation (the skill must not leak in). Each selected skill
    # without an outcome case gets one extra, ungraded without-skill run for that check.
    covered = {c.skill for c, arm, _, _ in tasks if arm == "without"}
    for skill in dict.fromkeys(c.skill for c in applicable):
        if full and skill not in covered:
            mine = [c for c in applicable if c.skill == skill]
            # Prefer a trigger prompt: Codex detects a leak from a skill read, which a no-trigger prompt avoids.
            tasks.append((next((c for c in mine if c.kind == "trigger"), mine[0]), "without", 1, True))
    per_case = {c.id: {"with": [], "without": []} for c in applicable}
    leak_checks = []
    problems = []  # isolation leaks or unverified isolation; any one skips the harness's baseline update
    verified = set()  # skills with a clean, completed without-skill run

    def job(t, harness=harness):
        case, arm, i, canary = t
        if STOP.is_set():
            return case.id, arm, {"arm": arm, "run": i, "score": None, "graders": [], "error": "cancelled"}, canary
        # Grading compares arms only when the case has a without arm; the judge runs in every full-tier run.
        two_arm = len(results.arms_for(case.kind, full)) > 1
        # The leak check is unscored: no graders or judge, only the adapter's isolation evidence
        # (Claude: the skill in the session's loaded list; Codex: its SKILL.md read).
        rec = execute(harness, case, arm, i, two_arm, full and not canary, out_dir, args.keep, grade=not canary)
        progress(harness.name, case, rec, "leak check" if canary else None)
        return case.id, arm, rec, canary

    with ThreadPoolExecutor(max_workers=max(1, args.jobs)) as pool:
        for cid, arm, rec, canary in pool.map(job, tasks):
            if canary:
                # The whole run record (usage, completion, retries), kept out of score aggregation.
                leak_checks.append({"case": cid, **{k: v for k, v in rec.items() if k != "graders"}})
            else:
                per_case[cid][arm].append(rec)
            if rec.get("isolation"):
                # Reading your own skill folders is contamination (either arm); the target skill loading
                # in a without-skill run is a leak.
                if "instruction files outside the run" in rec["isolation"]:
                    kind = "instructions"  # the user's own CLAUDE.md, AGENTS.md, or rules loaded
                elif "instruction check unverified" in rec["isolation"]:
                    kind = "unverified"
                elif "your own skills or plugins loaded" in rec["isolation"]:
                    kind = "account"  # synced from claude.ai, or passed on by the runner's environment
                elif APP_CALLS in rec["isolation"]:
                    kind = "apps"  # reached the user's accounts through the copied login
                else:
                    kind = "contaminated" if "own skill folders" in rec["isolation"] or arm == "with" else "leak"
                problems.append({"case": cid, "kind": kind, "arm": arm, "error": rec["isolation"]})
            elif arm == "without" and not rec.get("error") and not rec.get("note") and rec.get("complete"):
                verified.add(cid.split("/", 1)[0])
    if full:
        # Isolation counts as checked only when a without-skill run for that skill finished cleanly
        # (not skipped, errored, or timed out).
        for skill in dict.fromkeys(c.skill for c in applicable):
            if skill not in verified and not any(p["case"].split("/", 1)[0] == skill for p in problems):
                problems.append({"case": skill, "kind": "unverified",
                                 "error": "no without-skill run for this skill finished cleanly"})
    for prob in problems:
        print(f"warning: {hname} {prob['case']}: {prob['error']}", file=sys.stderr)
    if problems:
        exit_code = 2
    version = harness.version()
    reported = [r.get("model") for runs in per_case.values() for recs in runs.values() for r in recs]
    reported += [lc.get("model") for lc in leak_checks]
    reported = [m for m in reported if m]
    models = sorted(set(reported))
    model = models[0] if len(models) == 1 else harness.model
    mixed = len(models) > 1
    if mixed:
        print(f"warning: {hname} runs reported several models ({', '.join(models)}); no regression check or "
              "baseline update", file=sys.stderr)
        exit_code = exit_code or 2
    baseline_path = EVALS / "baseline" / f"{hname}.json"
    effort = getattr(harness, "effort", None)
    baseline = results.at_effort(results.load_baseline(baseline_path), effort)
    case_results = []
    for case in applicable:
        arms_runs = {a: per_case[case.id][a] for a in results.arms_for(case.kind, full)}
        cr = results.aggregate_case(case, arms_runs, args.threshold, hname)
        cr["regressions"] = [] if mixed else results.compare(cr, baseline, model, args.tier)
        case_results.append(cr)
        # A case below threshold blocks only when it is new or worse than its baseline;
        # a known weakness already recorded in the baseline is reported, not failed.
        cr["known"] = not mixed and results.known_weakness(cr, baseline, model, args.tier, args.threshold)
        if cr["regressions"] or (cr["score_with"] is not None and not cr["passed"] and not cr["known"]):
            exit_code = 1
        elif (cr["errors_with"] or cr["errors_without"]) and exit_code == 0:
            exit_code = 2
    entry = {"harness": hname, "model": model, "cli_version": version, "cases": case_results}
    if effort:
        entry["effort"] = effort
    if leak_checks:
        entry["leak_checks"] = leak_checks
    if problems:
        entry["isolation_problems"] = problems
    if args.update_baseline and not mixed and not problems:
        n = results.update_baseline(baseline_path, model, version, args.tier, case_results, full,
                                   accept=args.accept, effort=effort)
        print(f"baseline: wrote {n} case(s) to {baseline_path.relative_to(REPO)}")
    return entry, exit_code


def tolerate_console_encoding() -> None:
    """Redirected Windows output is often cp1252, which cannot print the summary's delta sign."""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")


def main(argv=None) -> int:
    tolerate_console_encoding()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--harness", default="claude,codex", help="comma list of: claude, codex")
    ap.add_argument("--skill", action="append", help="only this skill (repeatable)")
    ap.add_argument("--case", action="append", help="case name or skill/case glob (repeatable)")
    ap.add_argument("--changed", action="store_true", help="only skills changed vs origin/main or in the worktree")
    ap.add_argument("--tag", action="append", help="only cases with this tag (repeatable)")
    ap.add_argument("--exclude-tag", action="append",
                    help="skip cases with this tag (default: slow in the smoke tier, none in the full tier)")
    ap.add_argument("--tier", choices=("smoke", "full"), default="smoke",
                    help="smoke: 1 run, with-skill only, no judge. full: case runs, judge on, and a without-skill "
                         "arm for outcome cases")
    ap.add_argument("--runs", type=int, help="override runs per arm")
    ap.add_argument("--threshold", type=float, default=0.8, help="minimum with-skill case score (default 0.8)")
    ap.add_argument("--jobs", type=int, default=DEFAULT_JOBS,
                    help=f"parallel runs per harness; harnesses also run at the same time (default {DEFAULT_JOBS})")
    ap.add_argument("--claude-model")
    ap.add_argument("--claude-judge-model")
    ap.add_argument("--codex-model")
    ap.add_argument("--codex-judge-model")
    ap.add_argument("--update-baseline", action="store_true",
                    help="write passing results that hold or improve on the baseline to evals/baseline/")
    ap.add_argument("--accept", action="store_true",
                    help="with --update-baseline, also write results below the threshold or the current baseline")
    ap.add_argument("--allow-unsandboxed", action="store_true",
                    help="let Codex run git_write cases with danger-full-access (otherwise they error)")
    ap.add_argument("--keep", action="store_true", help="keep temp run directories (without the CLI homes); delete them yourself afterwards")
    ap.add_argument("--list", action="store_true", help="list selected cases and exit")
    ap.add_argument("--allow-missing", action="store_true",
                    help="with --changed, skip changed skills that have no cases instead of failing")
    ap.add_argument("--out", type=Path, help="results directory (default evals/results/<timestamp>)")
    args = ap.parse_args(argv)

    try:
        all_cases = casesmod.discover(EVALS)
    except casesmod.CaseError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 3
    if args.runs is not None and args.runs < 1:
        print("error: --runs must be at least 1", file=sys.stderr)
        return 3
    if args.jobs < 1:
        print("error: --jobs must be at least 1", file=sys.stderr)
        return 3
    try:
        chosen = select(all_cases, args)
    except UsageError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 3
    if not chosen and (args.skill or args.case or args.tag):
        print("error: no cases match the selection", file=sys.stderr)
        return 3
    if args.list or not chosen:
        for c in chosen:
            print(f"{c.id}\t{c.kind}\truns={c.runs}\ttags={','.join(c.tags) or '-'}")
        if not chosen:
            print("no cases selected", file=sys.stderr)
        return 0
    names = list(dict.fromkeys(h.strip() for h in args.harness.split(",") if h.strip()))
    if not names or any(h not in HARNESSES for h in names):
        print(f"error: --harness takes {', '.join(HARNESSES)}", file=sys.stderr)
        return 3
    sweep()
    if warning := workspace.provide_actionlint():
        print(f"warning: {warning}", file=sys.stderr)
    full = args.tier == "full"
    stamp = _dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    out_dir = args.out or EVALS / "results" / stamp
    # Traces come from authenticated sessions: keep them private to this user. An existing
    # --out folder keeps its own permissions; the traces go in private subfolders below it.
    if not out_dir.exists():
        out_dir.parent.mkdir(parents=True, exist_ok=True)
        out_dir.mkdir(mode=0o700)
    report = {"schema": results.SCHEMA, "started": stamp, "tier": args.tier, "threshold": args.threshold,
              "harnesses": []}
    # Harnesses run at the same time, each with its own pool of --jobs workers.
    STOP.clear()
    pool = ThreadPoolExecutor(max_workers=len(names))
    try:
        outcomes = list(pool.map(lambda h: run_harness(h, chosen, args, full, out_dir), names))
    except KeyboardInterrupt:
        STOP.set()  # queued runs return at once; only runs already in progress are waited for
        print("interrupted: finishing runs in progress, skipping the rest", file=sys.stderr)
        pool.shutdown(wait=True)
        raise
    pool.shutdown(wait=True)
    exit_code = 0
    for entry, code in outcomes:
        if entry is not None:
            report["harnesses"].append(entry)
        if code == 1 or (code == 2 and exit_code == 0):
            exit_code = code
    (out_dir / "results.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    summary = results.summary_markdown(report)
    (out_dir / "summary.md").write_text(summary, encoding="utf-8")
    print()
    print(summary)
    print(f"results: {out_dir}")
    stuck = [p for p in LEFTOVERS if not workspace.discard_tree(p, waits=())]
    LEFTOVERS.clear()
    for path in stuck:
        print(f"warning: could not delete {path} (in use?); "
              + ("delete it yourself" if args.keep else "the next run tries again"), file=sys.stderr)
    if args.keep:
        print(f"kept run folders are in {workspace.temp_root()}; delete them when you are done")
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
