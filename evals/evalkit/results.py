"""Aggregate runs, compare with the committed baseline, and render the summary."""

from __future__ import annotations

import datetime as _dt
import json
import statistics
from pathlib import Path

SCORE_DROP = 0.34  # one of three runs flipping
FIRED_DROP = 0.34
TOKEN_GROWTH = 0.50  # median total tokens up by more than half
TOKEN_SLACK = 0.20  # token growth a baseline update absorbs without --accept
SCHEMA = 2
# Only outcome cases run a without-skill arm in the full tier. Without the skill installed, a trigger
# case always scores 0 and a no-trigger case always scores 1, so those runs would measure nothing.
WITHOUT_ARM_KINDS = ("outcome",)


def arms_for(kind: str, full: bool) -> tuple:
    return ("with", "without") if full and kind in WITHOUT_ARM_KINDS else ("with",)


def _median(values: list):
    vals = [v for v in values if v is not None]
    return int(statistics.median(vals)) if vals else None


def _mean(values: list):
    vals = [v for v in values if v is not None]
    return round(sum(vals) / len(vals), 3) if vals else None


def fired(run_record: dict, skill: str) -> bool:
    return skill in run_record.get("skills_fired", [])


def aggregate_case(case, runs: dict, threshold: float, harness: str | None = None) -> dict:
    """runs = {"with": [record...], "without": [record...]}; a record has score (or None), usage, error."""
    out = {"id": case.id, "skill": case.skill, "case": case.name, "kind": case.kind, "arms": runs}
    for arm in ("with", "without"):
        recs = runs.get(arm) or []
        ok = [r for r in recs if not r.get("error")]
        out[f"score_{arm}"] = _mean([r["score"] for r in ok])
        out[f"tokens_{arm}"] = _median([(r.get("usage") or {}).get("total") for r in ok])
        out[f"uncached_{arm}"] = _median([(r.get("usage") or {}).get("uncached_input") for r in ok])
        out[f"errors_{arm}"] = len(recs) - len(ok)
        if arm == "with":
            # An explicit call puts the skill in the message, so no load shows up to count.
            called = getattr(case, "invoke", False)
            out["fired_rate"] = (
                round(sum(fired(r, case.skill) for r in ok) / len(ok), 3) if ok and not called else None)
    # A no-trigger case can leave loads unscored under one harness; then they are no regression either.
    checks = [g for g in getattr(case, "graders", []) if g.is_skill_check]
    out["fired_counts"] = (case.kind != "no-trigger" or not checks
                           or any(g.scored_for(harness) for g in checks))
    sw, so = out["score_with"], out["score_without"]
    out["delta"] = round(sw - so, 3) if sw is not None and so is not None else None
    tw, to = out["tokens_with"], out["tokens_without"]
    out["token_delta_pct"] = round((tw - to) / to * 100, 1) if tw and to else None
    out["passed"] = sw is not None and sw >= threshold
    return out


def load_baseline(path: Path) -> dict:
    """Baseline file as {"schema": 2, "models": {model: {"cli_version", "updated", "cases"}}}."""
    if not path.is_file():
        return {"schema": SCHEMA, "models": {}}
    data = json.loads(path.read_text(encoding="utf-8"))
    if "models" not in data:  # schema 1: one model at the top level
        model = data.get("model")
        data = {"schema": SCHEMA, "models": {model: {
            "cli_version": data.get("cli_version"), "updated": data.get("updated"), "cases": data.get("cases", {}),
        }}} if model else {"schema": SCHEMA, "models": {}}
    return data


def at_effort(baseline: dict, effort: str | None) -> dict:
    """The baseline without entries recorded at another reasoning effort, or at an unrecorded one: like
    another model's, they are not comparable. With no effort (a harness that has none), unchanged."""
    if effort is None:
        return baseline
    models = {}
    for model, slot in (baseline.get("models") or {}).items():
        cases = {cid: {t: e for t, e in tiers.items() if e.get("effort") == effort}
                 for cid, tiers in (slot.get("cases") or {}).items()}
        models[model] = {**slot, "cases": cases}
    return {**baseline, "models": models}


def _entry(baseline: dict, model: str, case_id: str, tier: str):
    return (((baseline.get("models") or {}).get(model) or {}).get("cases") or {}).get(case_id, {}).get(tier)


def baseline_case_ids(baseline: dict) -> set:
    return {cid for m in (baseline.get("models") or {}).values() for cid in (m.get("cases") or {})}


def in_baseline(case_result: dict, baseline: dict, model: str, tier: str) -> bool:
    return bool(_entry(baseline, model, case_result["id"], tier))


def known_weakness(case_result: dict, baseline: dict, model: str, tier: str, threshold: float) -> bool:
    """The accepted baseline itself was below the threshold, so failing it again is not news."""
    prev = _entry(baseline, model, case_result["id"], tier)
    return bool(prev) and prev.get("score") is not None and prev["score"] < threshold


def compare(case_result: dict, baseline: dict, model: str, tier: str) -> list:
    """Regression messages for one case (empty when none, or when this model has no baseline)."""
    prev = _entry(baseline, model, case_result["id"], tier)
    if not prev:
        return []
    msgs = []
    sw, ps = case_result.get("score_with"), prev.get("score")
    if sw is not None and ps is not None and ps - sw > SCORE_DROP:
        msgs.append(f"score {ps:.2f} -> {sw:.2f}")
    fr, pf = case_result.get("fired_rate"), prev.get("fired_rate")
    if fr is not None and pf is not None and case_result.get("fired_counts", True):
        if case_result["kind"] == "no-trigger" and fr - pf > FIRED_DROP:
            msgs.append(f"fired on no-trigger case {pf:.2f} -> {fr:.2f}")
        elif case_result["kind"] != "no-trigger" and pf - fr > FIRED_DROP:
            msgs.append(f"fired rate {pf:.2f} -> {fr:.2f}")
    tw, pt = case_result.get("tokens_with"), prev.get("tokens")
    if tw and pt and (tw - pt) / pt > TOKEN_GROWTH:
        msgs.append(f"tokens {pt} -> {tw} (+{(tw - pt) / pt * 100:.0f}%)")
    return msgs


def eligible(c: dict, two_arm: bool, prev: dict | None = None, accept: bool = False) -> bool:
    """A case result may become the accepted baseline: complete in every arm and not a regression.

    Without `accept`, a result below the threshold or below its current baseline score is not
    written, so failures never become "known" and scores cannot ratchet down in small steps.
    """
    if c["score_with"] is None or c["errors_with"]:
        return False
    if two_arm and c.get("kind") in WITHOUT_ARM_KINDS and (c["errors_without"] or c["score_without"] is None):
        return False
    if accept:
        return True
    if c.get("regressions"):
        return False
    if not c.get("passed"):
        return False
    if not prev:
        return True
    # Hold or improve on every metric, so small steps cannot ratchet the reference down.
    if prev.get("score") is not None and c["score_with"] < prev["score"]:
        return False
    fr, pf = c.get("fired_rate"), prev.get("fired_rate")
    counts = c.get("fired_counts", True)
    if counts and fr is not None and pf is not None and (fr > pf if c.get("kind") == "no-trigger" else fr < pf):
        return False
    tw, pt = c.get("tokens_with"), prev.get("tokens")
    return not (tw and pt and tw > pt * (1 + TOKEN_SLACK))


def update_baseline(path: Path, model: str, cli_version: str, tier: str, cases: list, two_arm: bool,
                    accept: bool = False, effort: str | None = None) -> int:
    """Merge eligible case results into this model's baseline. Returns how many were written."""
    base = load_baseline(path)
    comparable = at_effort(base, effort)
    todo = [c for c in cases if eligible(c, two_arm, _entry(comparable, model, c["id"], tier), accept)]
    if not todo:
        return 0
    slot = base["models"].setdefault(model, {"cases": {}})
    slot["cli_version"] = cli_version
    slot["updated"] = _dt.date.today().isoformat()
    for c in todo:
        prev = _entry(comparable, model, c["id"], tier) or {}
        entry = {
            "score": c["score_with"],
            "fired_rate": c["fired_rate"],
            # Runs without usage (timeouts) keep the last measured counts.
            "tokens": c["tokens_with"] if c["tokens_with"] is not None else prev.get("tokens"),
            "uncached": c["uncached_with"] if c["uncached_with"] is not None else prev.get("uncached"),
            "runs": len(c["arms"].get("with") or []),
        }
        if effort is not None:
            entry["effort"] = effort
        if c.get("delta") is not None:
            entry["delta"] = c["delta"]
            entry["tokens_without"] = c["tokens_without"]
        slot["cases"].setdefault(c["id"], {})[tier] = entry
    slot["cases"] = dict(sorted(slot["cases"].items()))
    base["schema"] = SCHEMA
    base["models"] = dict(sorted(base["models"].items()))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(base, indent=2) + "\n", encoding="utf-8")
    return len(todo)


def _fmt(v, pct=False):
    if v is None:
        return "-"
    if pct:
        return f"{v:+.0f}%"
    if isinstance(v, float):
        return f"{v:.2f}"
    return f"{v:,}" if isinstance(v, int) else str(v)


def summary_markdown(report: dict) -> str:
    lines = []
    for h in report["harnesses"]:
        effort = f"{h['effort']} effort, " if h.get("effort") else ""
        lines.append(f"### {h['harness']} ({h['model']}, {effort}CLI {h['cli_version']}, tier {report['tier']})")
        lines.append("")
        lines.append("| Case | Kind | With | W/out | Δ | Fired | Tokens with | Tokens w/out | Δ tokens | Result |")
        lines.append("| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |")
        for c in h["cases"]:
            if c["errors_with"] and c["score_with"] is None:
                result = "error"
            elif c["regressions"]:
                result = "REGRESSION: " + "; ".join(c["regressions"])
            elif c["score_with"] is None:
                result = "not graded (needs the judge: full tier)"
            elif not c["passed"]:
                result = "below threshold (known)" if c.get("known") else "FAIL"
            else:
                result = "pass"
            if c["errors_with"] or c["errors_without"]:
                result += f" ({c['errors_with'] + c['errors_without']} run error(s))"
            lines.append(
                f"| {c['id']} | {c['kind']} | {_fmt(c['score_with'])} | {_fmt(c['score_without'])} | "
                f"{_fmt(c['delta'])} | {_fmt(c['fired_rate'])} | {_fmt(c['tokens_with'])} | "
                f"{_fmt(c['tokens_without'])} | {_fmt(c['token_delta_pct'], pct=True)} | {result} |"
            )
        for prob in h.get("isolation_problems") or []:
            # Fixed wording only: the raw diagnostic (paths, CLI stderr) stays in results.json.
            what = {"leak": "skill leaked into a without-skill run",
                    "contaminated": "a run read your own skill folders",
                    "account": "a run loaded skills or plugins of your own (synced from claude.ai, or from the "
                               "environment the runner was started in)",
                    "apps": "a run called your own connected apps or MCP servers (its trace may hold private content)",
                    "instructions": "a run loaded instruction files from outside its folder (your CLAUDE.md, "
                                    "AGENTS.md, or rules)"}.get(prob.get("kind"), "isolation not verified")
            lines.append("")
            lines.append(f"**Isolation check FAILED** ({prob['case']}): {what}. "
                         "Treat this harness's results as invalid; --update-baseline skips it.")
        lines.append("")
    lines.append(
        "Scores are the mean fraction of graders passed per run. Fired = share of with-skill runs that loaded "
        "the skill. Tokens = median input (incl. cached) + output per run. Only outcome cases run without the "
        "skill; trigger and no-trigger cases show - there."
    )
    return "\n".join(lines) + "\n"
