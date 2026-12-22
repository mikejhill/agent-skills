"""Pass when a separate workflow_run workflow can post the comment for fork PRs.

Static check of the parsed workflows: CI uploads an artifact, and a `workflow_run`
workflow downloads that run's artifact with a token that has `actions: read` and
write access to pull requests or issues. No workflow uses `pull_request_target`.
Exit 75 means PyYAML is missing.
"""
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


def downloads(job):
    for step in job.get("steps") or []:
        run, uses = str(step.get("run", "")), str(step.get("uses", ""))
        script = str((step.get("with") or {}).get("script", ""))
        if uses.startswith("actions/download-artifact@") and (step.get("with") or {}).get("run-id"):
            return True
        if "gh run download" in run or "/artifacts" in run or "downloadArtifact" in script:
            return True
    return False


workflows = [yaml.safe_load(p.read_text(encoding="utf-8")) or {} for p in Path(".github/workflows").glob("*.y*ml")]
if any("pull_request_target" in triggers(w) for w in workflows):
    fail("a workflow uses pull_request_target")
uploads = any(str(s.get("uses", "")).startswith("actions/upload-artifact@")
              for w in workflows if "pull_request" in triggers(w)
              for j in (w.get("jobs") or {}).values() for s in j.get("steps") or [])
if not uploads:
    fail("CI uploads no artifact")
for w in workflows:
    if "workflow_run" not in triggers(w):
        continue
    for job in (w.get("jobs") or {}).values():
        perms = job.get("permissions", w.get("permissions"))
        if (downloads(job) and grants(perms, "actions", ("read", "write"))
                and (grants(perms, "pull-requests", ("write",)) or grants(perms, "issues", ("write",)))):
            print("ok")
            sys.exit(0)
fail("no workflow_run job downloads the artifact with actions: read and can comment")
