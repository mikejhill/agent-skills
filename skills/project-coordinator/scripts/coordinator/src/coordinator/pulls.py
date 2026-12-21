"""Read each worker's pull request state through the GitHub CLI and suggest the next step."""
import json
import re
import subprocess

from .adapters import binary

FIELDS = ("state,isDraft,reviewDecision,mergeStateStatus,autoMergeRequest,statusCheckRollup,"
          "reviews,comments")
FAILED = {"FAILURE", "ERROR", "CANCELLED", "TIMED_OUT", "ACTION_REQUIRED", "STARTUP_FAILURE"}
PENDING = {"PENDING", "QUEUED", "IN_PROGRESS", "EXPECTED", "WAITING", "REQUESTED"}
URL = re.compile(r"https://[^/\s]+/([^/\s]+)/([^/\s]+)/pull/(\d+)")


def checks(rollup):
    states = [(c.get("conclusion") or c.get("state") or c.get("status") or "").upper() for c in rollup or []]
    if any(s in FAILED for s in states):
        return "failing"
    if any(s in PENDING for s in states):
        return "pending"
    return "passing" if states else "none"


def feedback(data, inline, seen):
    """Review bodies, conversation comments, and inline comments newer than the last routed one."""
    items = [(r.get("submittedAt"), r.get("author", {}).get("login"), r.get("body") or r.get("state"))
             for r in data.get("reviews") or [] if r.get("body") or r.get("state") == "CHANGES_REQUESTED"]
    items += [(c.get("createdAt"), c.get("author", {}).get("login"), c.get("body"))
              for c in data.get("comments") or []]
    items += [(c.get("created_at"), (c.get("user") or {}).get("login"), f"{c.get('path')}: {c.get('body')}")
              for c in inline or []]
    fresh = sorted((i for i in items if i[0] and i[2] and (not seen or i[0] > seen)), key=lambda i: i[0])
    return [{"at": at, "author": who, "text": text[:200]} for at, who, text in fresh]


def assess(data, fresh=()):
    if data["state"] == "MERGED":
        return "merged", "Verify the merge, remove the worktree, and retire the worker."
    if data["state"] == "CLOSED":
        return "closed", "Ask the user whether the work is abandoned before retiring the worker."
    if data.get("mergeStateStatus") == "DIRTY":
        return "conflict", "Start a follow-up turn on the owning worker to merge the base branch."
    ci = checks(data.get("statusCheckRollup"))
    if ci == "failing":
        return "ci_failing", "Start a follow-up turn on the owning worker to fix CI."
    if fresh:
        return "feedback", ("Route actionable feedback to the owning worker, then record --feedback with the "
                            "newest 'at' value.")
    if data.get("reviewDecision") == "CHANGES_REQUESTED":
        return "changes_requested", "Start a follow-up turn on the owning worker to address the review."
    if ci == "pending":
        return "ci_pending", "Check again later."
    if data.get("isDraft"):
        return "draft", "Ask the owning worker to mark it ready once its own checks pass."
    if data.get("reviewDecision") == "REVIEW_REQUIRED":
        return "awaiting_review", "Record Review and tell the user the pull request needs their review."
    if data.get("autoMergeRequest") or data.get("mergeStateStatus") == "QUEUED":
        return "landing", "Record Landing. Check again later."
    return "ready", "Record Review and tell the user the pull request is ready."


def gh(*args):
    result = subprocess.run([binary("gh"), *args], stdin=subprocess.DEVNULL, capture_output=True,
                            encoding="utf-8", errors="replace", timeout=60)
    if result.returncode:
        raise ValueError(result.stderr.strip()[:200] or f"gh {args[0]} failed")
    return json.loads(result.stdout)


def inspect(db):
    rows = db.execute("""SELECT name,status,pr,feedback FROM workers
                      WHERE pr IS NOT NULL AND status!='Retired'""").fetchall()
    report = []
    for row in rows:
        entry = {"worker": row["name"], "status": row["status"], "pr": row["pr"]}
        try:
            data = gh("pr", "view", row["pr"], "--json", FIELDS)
            match = URL.match(row["pr"])
            inline = gh("api", f"repos/{match.group(1)}/{match.group(2)}/pulls/{match.group(3)}/comments"
                        "?per_page=100") if match else []
            fresh = feedback(data, inline, row["feedback"])
            state, action = assess(data, fresh)
            entry.update(state=state, action=action)
            if fresh:
                entry["feedback"] = fresh
        except (ValueError, OSError, subprocess.SubprocessError, KeyError, json.JSONDecodeError) as exc:
            entry.update(state="unknown", action=f"Check the pull request manually: {exc}")
        report.append(entry)
    return report
