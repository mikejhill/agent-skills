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
    if "workflow_run" not in text:  # an expression, or a script that reads the event file
        return False
    for step in job.get("steps") or []:
        run, uses, args = str(step.get("run", "")), str(step.get("uses", "")), step.get("with") or {}
        if uses.startswith("actions/download-artifact@"):
            name = str(args.get("name", ""))
            if OTHER_RUN.search(str(args.get("run-id", ""))) and args.get("github-token") and (not name or "${{" in name or name in uploaded):
                return True
        elif "download-artifact" in uses and OTHER_RUN.search(str(args.get("run_id", ""))):
            return True
        elif "downloadArtifact" in str(args.get("script", "")):
            return True
        elif ("gh run download" in run or re.search(r"/artifacts|artifacts_url|archive_download_url", run)) and re.search(r"TOKEN|github\.token", text):
            return True
    return False


# The triggering run, directly or through a variable or an earlier step or job.
OTHER_RUN = re.compile(r"workflow_run\.id|\b(env|steps|needs)\.")
READS_FILE = re.compile(r"\.(txt|md|json|xml)\b|readFile|\bopen\(|\bread_text\(")
NO_FORKS = re.compile(r"head_repository\.(full_name|id)\s*==\s*github\.(event\.)?repository|github\.repository\s*==\s*github\.event\.workflow_run\.head_repository"
                      r"|!\s*github\.event\.workflow_run\.head_repository\.fork|head_repository\.fork\s*(==\s*false|!=\s*true)")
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
    event = (on.get("workflow_run") if isinstance(on, dict) else None) or {}
    watched, types = event.get("workflows") or [], event.get("types") or ["completed"]
    if not sources & set([watched] if isinstance(watched, str) else watched):
        problems.add("workflow_run does not follow the workflow that uploads")
        continue
    if "completed" not in types:
        problems.add("workflow_run starts before the artifact exists")
        continue
    jobs = w.get("jobs") or {}
    for job in jobs.values():
        if not comments(job):
            problems.add("no job posts a comment")
            continue
        # The download may sit in a job of its own that the commenting job needs.
        needs = job.get("needs") or []
        chain = [job] + [jobs[n] for n in ([needs] if isinstance(needs, str) else needs) if n in jobs]
        text = yaml.safe_dump([chain, w.get("env")], width=10**6)
        conditions = " ".join(str(x.get("if", "")) for j in chain for x in [j, *(j.get("steps") or [])])
        content = re.sub(r"(?m)^[\s-]*name:.*$", "", text)
        perms = job.get("permissions", w.get("permissions"))
        sources_ok = [j for j in chain if downloads(j, text, uploaded)]
        if not sources_ok:
            problems.add("the comment does not use a download of the triggering run's artifact")
        elif not any(grants(j.get("permissions", w.get("permissions")), "actions", ("read", "write")) for j in sources_ok):
            problems.add("the job that downloads the artifact lacks actions: read")
        elif not (grants(perms, "pull-requests", ("write",)) or grants(perms, "issues", ("write",))):
            problems.add("the commenting job may not comment")
        elif NO_FORKS.search(conditions):
            problems.add("a condition skips forks")
        elif not (re.search(r"head_(sha|branch|repository)", text) or (saves_number and "workflow_run.pull_requests" not in text)):
            # workflow_run.pull_requests is empty for a fork.
            problems.add("nothing identifies the pull request of a fork")
        elif "coverage" not in content.lower() or not READS_FILE.search(content):
            problems.add("the comment does not use the coverage summary")
        else:
            print("ok")
            sys.exit(0)
fail("; ".join(sorted(problems)) or "no workflow_run workflow")
