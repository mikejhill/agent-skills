"""Pass when a separate workflow_run workflow can post the comment for fork PRs.

Static check of the parsed workflows: CI uploads an artifact, and a `workflow_run`
workflow that follows CI downloads that run's artifact and posts the coverage as a
comment, with `actions: read` and write access to pull requests or issues. The pull
request is found through the head commit or a number that CI saved, because the event
lists none for a fork. No workflow uses `pull_request_target`.
Exit 75 means PyYAML is missing.
"""
import re
import sys
from pathlib import Path

try:
    import yaml
except ImportError:
    print("PyYAML is required: python -m pip install pyyaml")
    sys.exit(75)


def fail(msg):
    print(msg)
    sys.exit(1)


def triggers(wf):
    on = wf.get("on", wf.get(True))  # YAML 1.1 reads a bare `on` as true
    return {on} if isinstance(on, str) else set(on or ())


def grants(perms, scope, levels):
    if isinstance(perms, str):
        return perms == "write-all" or (perms == "read-all" and "read" in levels)
    return (perms or {}).get(scope) in levels


def downloads(job, text, uploaded):
    """The job fetches an artifact of the run that triggered it, with a token."""
    if "workflow_run.id" not in text:
        return False
    for step in job.get("steps") or []:
        run, uses, args = str(step.get("run", "")), str(step.get("uses", "")), step.get("with") or {}
        if uses.startswith("actions/download-artifact@"):
            name = str(args.get("name", ""))
            if args.get("run-id") and args.get("github-token") and (not name or "${{" in name or name in uploaded):
                return True
        elif "download-artifact" in uses and args.get("run_id"):
            return True
        elif "downloadArtifact" in str(args.get("script", "")):
            return True
        elif ("gh run download" in run or "/artifacts" in run) and re.search(r"GH_TOKEN|GITHUB_TOKEN|github\.token", text):
            return True
    return False


COMMENT = re.compile(r"gh pr comment|/comments\b|createComment|updateComment")


def comments(job):
    """A step posts a comment, through the CLI, the API, a script, or a comment action."""
    return any("comment" in str(s.get("uses", "")).lower()
               or COMMENT.search(str(s.get("run", "")) + str((s.get("with") or {}).get("script", "")))
               for s in job.get("steps") or [])


files = {p: yaml.safe_load(p.read_text(encoding="utf-8")) or {} for p in Path(".github/workflows").glob("*.y*ml")}
if any("pull_request_target" in triggers(w) for w in files.values()):
    fail("a workflow uses pull_request_target")
uploaded, sources, saves_number = set(), set(), False
for path, w in files.items():
    if "pull_request" not in triggers(w):
        continue
    names = {str((s.get("with") or {}).get("name", "artifact")) for j in (w.get("jobs") or {}).values()
             for s in j.get("steps") or [] if str(s.get("uses", "")).startswith("actions/upload-artifact@")}
    if names:
        uploaded |= names
        sources.add(w.get("name") or path.as_posix())
        saves_number |= bool(re.search(r"pull_request\.number|event\.number|github\.ref\b|GITHUB_REF\b|refs/pull", yaml.safe_dump(w["jobs"])))
if not uploaded:
    fail("CI uploads no artifact")
problems = set()
for w in files.values():
    if "workflow_run" not in triggers(w):
        continue
    on = w.get("on", w.get(True))
    watched = ((on.get("workflow_run") if isinstance(on, dict) else None) or {}).get("workflows") or []
    if not sources & set([watched] if isinstance(watched, str) else watched):
        problems.add("workflow_run does not follow the workflow that uploads")
        continue
    for job in (w.get("jobs") or {}).values():
        perms = job.get("permissions", w.get("permissions"))
        text = yaml.safe_dump([job, w.get("env")], width=10**6)
        if not comments(job):
            problems.add("no job posts a comment")
        elif not downloads(job, text, uploaded):
            problems.add("the commenting job does not download the triggering run's artifact")
        elif not (grants(perms, "actions", ("read", "write"))
                  and (grants(perms, "pull-requests", ("write",)) or grants(perms, "issues", ("write",)))):
            problems.add("the commenting job lacks actions: read or comment permission")
        elif not (saves_number or re.search(r"head_(sha|branch|repository)", text)):
            # workflow_run.pull_requests is empty for a fork.
            problems.add("nothing identifies the pull request of a fork")
        elif "coverage" not in text.lower():
            problems.add("the comment does not use the coverage summary")
        else:
            print("ok")
            sys.exit(0)
fail("; ".join(sorted(problems)) or "no workflow_run workflow")
