"""Read each worker's pull request state through the GitHub CLI and suggest the next step."""
import json
import re
import subprocess

from .adapters import HIDDEN, binary

FIELDS = ("state,isDraft,reviewDecision,mergeStateStatus,autoMergeRequest,statusCheckRollup,"
          "reviews,comments")
FAILED = {"FAILURE", "ERROR", "CANCELLED", "TIMED_OUT", "ACTION_REQUIRED", "STARTUP_FAILURE"}
RUN = re.compile(r"/actions/runs/(\d+)/")
PENDING = {"PENDING", "QUEUED", "IN_PROGRESS", "EXPECTED", "WAITING", "REQUESTED", "STALE"}
URL = re.compile(r"https://([^/\s]+)/([^/\s]+)/([^/\s]+)/pull/(\d+)")


def checks(rollup):
    states = [(c.get("conclusion") or c.get("state") or c.get("status") or "").upper() for c in rollup or []]
    if any(s in FAILED for s in states):
        return "failing"
    if any(s in PENDING for s in states):
        return "pending"
    return "passing" if states else "none"


def feedback(data, inline, seen):
    """Review bodies, conversation comments, and inline comments not yet routed, by ID."""
    done = set(json.loads(seen or "[]"))
    items = [(f"review-{r.get('id')}", r.get("submittedAt"), r.get("author", {}).get("login"),
              r.get("body") or r.get("state"))
             for r in data.get("reviews") or [] if r.get("body") or r.get("state") == "CHANGES_REQUESTED"]
    items += [(f"comment-{c.get('id')}", c.get("createdAt"), c.get("author", {}).get("login"), c.get("body"))
              for c in data.get("comments") or []]
    items += [(f"inline-{c.get('id')}", c.get("created_at"), (c.get("user") or {}).get("login"),
               f"{c.get('path')}: {c.get('body')}") for c in inline or []]
    fresh = sorted((i for i in items if i[0] not in done and i[3]), key=lambda i: i[1] or "")
    return [{"id": key, "at": at, "author": who, "text": text[:200]} for key, at, who, text in fresh]


def routed_changes(data, seen):
    """True when the newest request for changes was already routed and only awaits re-review."""
    done = set(json.loads(seen or "[]"))
    asks = sorted((r for r in data.get("reviews") or [] if r.get("state") == "CHANGES_REQUESTED"),
                  key=lambda r: r.get("submittedAt") or "")
    return bool(asks) and f"review-{asks[-1].get('id')}" in done


def assess(data, fresh=(), seen=None):
    if data["state"] == "MERGED":
        return "merged", ("Verify the merge and record Idle. Suggest resolving the worker once, then wait for the "
                          "user's OK.")
    if data["state"] == "CLOSED":
        return "closed", "Ask the user whether the work is abandoned and the worker can be resolved."
    if data.get("mergeStateStatus") == "DIRTY":
        return "conflict", "Start a follow-up turn on the owning worker to merge the base branch."
    ci = checks(data.get("statusCheckRollup"))
    if ci == "failing":
        return "ci_failing", "Start a follow-up turn on the owning worker to fix CI."
    if fresh:
        return "feedback", ("Route actionable items to the owning worker. Then record --feedback with every "
                            "listed ID, comma-separated, including those that need no action.")
    if data.get("reviewDecision") == "CHANGES_REQUESTED":
        if routed_changes(data, seen):
            return "awaiting_rereview", "Changes were routed. Tell the user the reviewer needs to re-review."
        return "changes_requested", "Start a follow-up turn on the owning worker to address the review."
    if data.get("inMergeQueue"):
        return "landing", "Record Landing. Check again later."
    if ci == "pending":
        return "ci_pending", "Check again later."
    if data.get("isDraft"):
        return "draft", "Ask the owning worker to mark it ready once its own checks pass."
    if data.get("reviewDecision") == "REVIEW_REQUIRED":
        return "awaiting_review", "Record Review and tell the user the pull request needs their review."
    if data.get("mergeStateStatus") == "UNKNOWN":
        return "mergeability_unknown", "GitHub is still computing mergeability. Check again later."
    if data.get("mergeStateStatus") == "BEHIND":
        return "behind", "Start a follow-up turn on the owning worker to update the branch from its base."
    if data.get("mergeStateStatus") == "BLOCKED":
        return "merge_blocked", ("Find the unmet requirement, such as an unresolved conversation or a required "
                                 "check, then route it to the owning worker or tell the user.")
    if data.get("autoMergeRequest"):
        return "landing", "Record Landing. Check again later."
    return "ready", "Record Review and tell the user the pull request is ready."


def gh(*args):
    result = subprocess.run([binary("gh"), *args], stdin=subprocess.DEVNULL, capture_output=True,
                            encoding="utf-8", errors="replace", timeout=60, **HIDDEN)
    if result.returncode:
        raise ValueError(result.stderr.strip()[:200] or f"gh {args[0]} failed")
    return json.loads(result.stdout)


def pages(path, host="github.com", limit=50):
    items = []
    for page in range(1, limit + 1):
        batch = gh("api", "--hostname", host, f"{path}?per_page=100&page={page}")
        items += batch
        if len(batch) < 100:
            return items
    raise ValueError(f"More than {limit * 100} inline comments; check the pull request manually.")


def in_merge_queue(host, owner, repo, number):
    """gh pr view does not expose merge queue membership. Servers without merge queues reject the field."""
    query = ("query($owner:String!,$repo:String!,$number:Int!){repository(owner:$owner,name:$repo)"
             "{pullRequest(number:$number){isInMergeQueue}}}")
    try:
        data = gh("api", "graphql", "--hostname", host, "-f", f"query={query}", "-f", f"owner={owner}",
                  "-f", f"repo={repo}", "-F", f"number={number}")
        return bool(data["data"]["repository"]["pullRequest"]["isInMergeQueue"])
    except (ValueError, KeyError, TypeError):
        return False


def current(rollup, host, owner, repo):
    """The checks without those that a later run replaced, such as the one from before a title was edited.

    A push and a pull request can each start the same workflow, and then both results count. Only the event that started
    a run and its workflow file tell these cases apart, so GitHub is asked for them, and only where an older result is not a success.
    """
    entries = [(c.get("workflowName"), c.get("name"), RUN.search(c.get("detailsUrl") or ""), c) for c in rollup or []]
    entries = [((workflow, name), int(run.group(1)) if run else None, c) for workflow, name, run, c in entries]
    events = {}

    def event(run):
        if run not in events:
            try:
                found = gh("api", "--hostname", host, f"repos/{owner}/{repo}/actions/runs/{run}")
                events[run] = found["event"], found["workflow_id"]  # Two workflow files can share a name.
            except (ValueError, OSError, subprocess.SubprocessError, KeyError, TypeError):
                events[run] = None
        return events[run]

    def replaced(key, run, c):
        if not run or c.get("conclusion") == "SUCCESS":
            return False
        later = {other for same, other, _ in entries if same == key and other and other > run}
        return bool(later) and event(run) is not None and any(event(other) == event(run) for other in later)

    return [c for key, run, c in entries if not replaced(key, run, c)]


def look(row):
    """The state of one worker's pull request, and the next step."""
    entry = {"worker": row["name"], "status": row["status"], "pr": row["pr"]}
    try:
        data = gh("pr", "view", row["pr"], "--json", FIELDS)
        match = URL.match(row["pr"])
        inline = pages(f"repos/{match.group(2)}/{match.group(3)}/pulls/{match.group(4)}/comments",
                       match.group(1)) if match else []
        if match and data["state"] == "OPEN":
            data["inMergeQueue"] = in_merge_queue(*match.groups())
            data["statusCheckRollup"] = current(data.get("statusCheckRollup"), *match.groups()[:3])
        fresh = feedback(data, inline, row["feedback"])
        state, action = assess(data, fresh, row["feedback"])
        entry.update(state=state, action=action)
        if fresh:
            entry["feedback"] = fresh
    except (ValueError, OSError, subprocess.SubprocessError, KeyError, json.JSONDecodeError) as exc:
        entry.update(state="unknown", action=f"Check the pull request manually: {exc}")
    return entry


def inspect(db):
    return [look(row) for row in db.execute("""SELECT name,status,pr,feedback FROM workers
                                            WHERE pr IS NOT NULL AND status!='Resolved'""").fetchall()]
