"""Read each worker's pull request state through the GitHub CLI and suggest the next step."""
import json
import subprocess

from .adapters import binary

FIELDS = "state,isDraft,mergedAt,reviewDecision,mergeStateStatus,autoMergeRequest,statusCheckRollup,updatedAt"
FAILED = {"FAILURE", "ERROR", "CANCELLED", "TIMED_OUT", "ACTION_REQUIRED", "STARTUP_FAILURE"}
PENDING = {"PENDING", "QUEUED", "IN_PROGRESS", "EXPECTED", "WAITING", "REQUESTED"}


def checks(rollup):
    states = [(c.get("conclusion") or c.get("state") or c.get("status") or "").upper() for c in rollup or []]
    if any(s in FAILED for s in states):
        return "failing"
    if any(s in PENDING for s in states):
        return "pending"
    return "passing" if states else "none"


def assess(data):
    if data["state"] == "MERGED":
        return "merged", "Verify the merge, remove the worktree, and retire the worker."
    if data["state"] == "CLOSED":
        return "closed", "Ask the user whether the work is abandoned before retiring the worker."
    ci = checks(data.get("statusCheckRollup"))
    if ci == "failing":
        return "ci_failing", "Start a follow-up turn on the owning worker to fix CI."
    if data.get("reviewDecision") == "CHANGES_REQUESTED":
        return "changes_requested", "Start a follow-up turn on the owning worker to address the review."
    if data.get("autoMergeRequest") or data.get("mergeStateStatus") == "QUEUED":
        return "landing", "Record Landing. Check again later."
    if ci == "pending":
        return "ci_pending", "Check again later."
    if data.get("isDraft"):
        return "draft", "Ask the owning worker to mark it ready once its own checks pass."
    return "ready", "Record Review and tell the user the pull request is ready."


def inspect(db):
    rows = db.execute("SELECT name,status,pr FROM workers WHERE pr IS NOT NULL AND status!='Retired'").fetchall()
    report = []
    for row in rows:
        entry = {"worker": row["name"], "status": row["status"], "pr": row["pr"]}
        try:
            result = subprocess.run([binary("gh"), "pr", "view", row["pr"], "--json", FIELDS],
                                    stdin=subprocess.DEVNULL, capture_output=True, encoding="utf-8",
                                    errors="replace", timeout=60)
            if result.returncode:
                raise ValueError(result.stderr.strip()[:200] or "gh pr view failed")
            state, action = assess(json.loads(result.stdout))
            entry.update(state=state, action=action)
        except (ValueError, OSError, subprocess.SubprocessError, KeyError, json.JSONDecodeError) as exc:
            entry.update(state="unknown", action=f"Check the pull request manually: {exc}")
        report.append(entry)
    return report
