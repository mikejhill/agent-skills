"""Coordinator command line for Windows, Linux, and macOS."""
import argparse
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import subprocess
import sys

from . import adapters, board, briefs, button, caches, checkup, handoff, pulls, server, sessions, skill, trust, view, worktrees


class Parser(argparse.ArgumentParser):
    def error(self, message):
        super().error(f"{message}\nIf the skill told you to run this, it may have changed: read {skill.SKILL} again.")


def parser():
    p = Parser(description="Maintain one coordinator per project slug.",
                                epilog="Example: --project migration --owner abc init codex")
    p.add_argument("--version", action="version", version="2.0.0")
    p.add_argument("--root", type=Path, default=Path.cwd())
    p.add_argument("--project", help="Project slug (default: default)")
    p.add_argument("--owner", help="Stable coordinator session ID")
    p.add_argument("--legacy-board", help="Operate status, record, or stop on a legacy board before adopting it")
    sub = p.add_subparsers(dest="action", required=True)
    for name in ("doctor", "init"):
        cmd = sub.add_parser(name)
        cmd.add_argument("harness", choices=board.HARNESSES)
        if name == "init":
            cmd.add_argument("--replace", help="Previous owner ID after checking it is inactive")
            cmd.add_argument("--legacy", help="Legacy board directory to adopt when several share the slug")
    cmd = sub.add_parser("status")
    cmd.add_argument("worker", nargs="?")
    view = cmd.add_mutually_exclusive_group()
    view.add_argument("--digest", action="store_true", help="Group workers by what needs the user")
    view.add_argument("--resolved", nargs="?", const="", metavar="TEXT",
                      help="List resolved workers, newest first, or only those that mention TEXT")
    cmd = sub.add_parser("workers", help="Show the workers of the project a session coordinates, without changing its board")
    cmd.add_argument("session", help="Coordinator session ID")
    cmd.add_argument("--resolved", action="store_true", help="Also list the latest resolved workers")
    cmd = sub.add_parser("locate", help="Find the name that reaches a project's Claude Code coordinator now")
    cmd.add_argument("session", help="Its session ID, current or earlier, for when the board cannot be read")
    cmd = sub.add_parser("release", help="End the background process of an idle Claude Code session, so that VS Code can "
                                         "open the conversation")
    cmd.add_argument("session", help="Full session ID")
    cmd = sub.add_parser("button", help="Resolve or reopen a worker when the user presses that button in a display. A "
                                        "coordinator runs resolve or reopen instead")
    cmd.add_argument("press", choices=("resolve", "reopen"))
    cmd.add_argument("session", help="Coordinator session ID")
    cmd.add_argument("worker")
    cmd.add_argument("revision", type=int, help="The worker's revision that the user saw")
    cmd = sub.add_parser("check", help="Tell a display what each open worker needs next, from its session, its pull "
                                       "request, and the board. Changes nothing")
    cmd.add_argument("session", help="Coordinator session ID")
    cmd = sub.add_parser("config", help="Show or change project settings; an empty value clears one")
    cmd.add_argument("--max-workers")
    cmd.add_argument("--user", action="store_true", help="Save for every project instead of this one")
    cmd.add_argument("--worker-model", metavar="[CLI=]MODEL", action="append", default=[],
                     help="Default for one CLI's workers (the coordinator's if unnamed); default means the CLI's own. "
                          "Repeat it for several CLIs")
    cmd.add_argument("--worker-effort", metavar="[CLI=]LEVEL", action="append", default=[],
                     help="Default effort, scoped and repeated like --worker-model")
    cmd.add_argument("--worktree-root")
    cmd.add_argument("--trust-workspaces", metavar="on|off",
                     help="Mark each workspace the coordinator makes for a worker as trusted in that worker's CLI, so "
                          "that nobody is asked (default: on)")
    cmd.add_argument("--show-in-vscode", metavar="on|off",
                     help="Let the VS Code extension open managed Claude Code workers that start from now on. While "
                          "it is on, turns of all of them, older ones too, name another client to Anthropic; the "
                          "effect on plan usage is unknown")
    for name, purpose in (("start", "Set up a new worker in one step: worktree, reservation, and a native worker's brief"),
                          ("reserve", "Only reserve a worker, without a worktree or brief")):
        cmd = sub.add_parser(name, help=purpose)
        cmd.add_argument("worker")
        cmd.add_argument("backend", choices=[*board.HARNESSES, "managed"])
        cmd.add_argument("role")
        cmd.add_argument("note", help="Goal, dependencies, and next step, for the board")
        place = cmd
        if name == "start":
            cmd.add_argument("assignment", nargs="?", help="A native worker's assignment, or - to read it from stdin. "
                                                           "A managed worker gets it from run instead")
            place = cmd.add_mutually_exclusive_group()
            place.add_argument("--repository", type=Path, help="Create a worktree of this repository to work in. "
                                                               "Without it or --workspace, the worker gets an empty folder of its own")
            cmd.add_argument("--branch", help="Name of the worktree's new branch")
            cmd.add_argument("--base", help="Where that branch starts, such as origin/main")
            cmd.add_argument("--cached-base", action="store_true", help="Use the local base when fetching it fails")
            cmd.add_argument("--reply", help="As for brief")
            cmd.add_argument("--memory", nargs="*", default=[], help="Memory subject files to include, by stem")
        place.add_argument("--workspace", type=Path, default=None, help="Existing folder to work in, which other sessions may use too")
        cmd.add_argument("--harness", choices=board.HARNESSES, help="CLI for a managed worker (default: coordinator's)")
        cmd.add_argument("--model")
        cmd.add_argument("--effort")
    cmd = sub.add_parser("worktree", help="Create a worker worktree outside every project root")
    cmd.add_argument("worker")
    cmd.add_argument("repository", type=Path)
    cmd.add_argument("--branch")
    cmd.add_argument("--base")
    cmd.add_argument("--cached-base", action="store_true", help="Use the local base when fetching it fails")
    cmd = sub.add_parser("brief", help="Write a native worker's full brief to a file")
    cmd.add_argument("worker")
    cmd.add_argument("assignment", help="Text, or - to read it from stdin")
    cmd.add_argument("--reply", help="Coordinator reply address. Claude Code workers ignore it and "
                     "look this session up by its ID instead")
    cmd.add_argument("--memory", nargs="*", default=[], help="Memory subject files to include, by stem")
    cmd = sub.add_parser("trust", help="Only after the user answered trust_first: save a yes for the worker's folder in the "
                                       "worker's CLI, and return the next step for the worker")
    cmd.add_argument("worker")
    cmd.add_argument("mark", help="As trust_first gives it, so the yes cannot reach anything the user was not asked about")
    cmd.add_argument("folder", help="The folder that the user agreed to trust, as trust_first names it")
    cmd.add_argument("--declined", action="store_true", help="The user said no: save nothing and start the worker without the "
                     "trust, where its CLI allows that")
    cmd = sub.add_parser("record")
    cmd.add_argument("worker")
    cmd.add_argument("revision", type=int)
    cmd.add_argument("status", choices=board.STATUSES)
    cmd.add_argument("note")
    cmd.add_argument("--address")
    cmd.add_argument("--pr", help="Pull request URL the worker owns, or none to detach a finished one")
    cmd.add_argument("--feedback", help="Comma-separated feedback IDs from prs that were routed")
    cmd.add_argument("--abandoned-run", help="Exact run ID after verifying its process has exited")
    cmd = sub.add_parser("resolve", help="Hide a finished, stopped worker once the user agrees; reopen undoes it")
    cmd.add_argument("worker")
    cmd.add_argument("note", help="Final result and evidence")
    cmd = sub.add_parser("reopen", help="Bring a resolved worker back in its original session")
    cmd.add_argument("worker")
    cmd.add_argument("note", nargs="?", help="Why it is needed again")
    how = cmd.add_mutually_exclusive_group()
    how.add_argument("--base", help="Start new work on a new branch from this one, recreating a removed worktree")
    how.add_argument("--branch", help="If its worktree was removed: recreate it on this existing branch")
    cmd.add_argument("--repository", type=Path, help="Needed only when the board does not know the repository")
    cmd.add_argument("--cached-base", action="store_true", help="Use the local base when fetching it fails")
    sub.add_parser("prs", help="Check every worker pull request and suggest the next step")
    for name, purpose in (("run", "Run one managed local turn, resuming the recorded session if present"),
                          ("deliver", "Run the turn that delivers a managed worker's undelivered messages")):
        cmd = sub.add_parser(name, help=purpose)
        cmd.add_argument("worker")
        if name == "run":
            cmd.add_argument("prompt", help="Assignment on the first turn, follow-up later; - reads it from stdin")
        cmd.add_argument("--memory", nargs="*", default=[], help="Memory subject files for the first turn, by stem")
        access = cmd.add_mutually_exclusive_group()
        access.add_argument("--write", action="store_true", help="Allow workspace, Git, and network access")
        access.add_argument("--full-access", action="store_true",
                            help="Disable the sandbox for this turn; only with the user's approval")
        cmd.add_argument("--timeout", type=int, default=1800)
    cmd = sub.add_parser("send", aliases=["steer"], help="Leave a message for a managed worker in any state")
    cmd.add_argument("worker")
    cmd.add_argument("message", nargs="?", help="Text, or - to read it from stdin")
    cmd.add_argument("--from", dest="source", metavar="WORKER", help="Also take over that worker's undelivered messages")
    cmd = sub.add_parser("stop", help="Stop a managed worker's running turn")
    cmd.add_argument("worker")
    return p


def text(value):
    """Take long text from stdin on request: shells expand backticks and $ inside quoted arguments."""
    if value == "-":
        value = sys.stdin.buffer.read().decode("utf-8-sig", "replace")
    if not value.strip():
        raise ValueError("The message is empty.")
    return value


def add_worktree(db, a):
    root = Path(board.settings(db).get("worktree_root") or board.worktree_home())
    known = board.off_limits(db)
    if not a.repository:
        return worktrees.folder(root, a.worker, a.project, known)
    return worktrees.create(root, a.repository, a.worker, a.project, a.branch, a.base, a.cached_base, known)


def worker_harness(a, owner):
    if a.backend == "managed":
        return a.harness or owner["harness"]
    if a.harness or a.backend != owner["harness"]:
        raise ValueError("Native workers use the coordinator's harness. Use managed for another CLI.")
    return a.backend


def write_brief(db, directory, a):
    """Save a native worker's brief and say how to create the worker, or what the user must decide on trust first."""
    w = board.worker(db, a.worker)
    if w["status"] == "Resolved":
        raise ValueError(f"{w['name']} is resolved. Run reopen {w['name']} first.")
    saved = briefs.save(directory, w, briefs.compose(directory, w, a.project, a.assignment,
                                                     adapters.route(w, a.project, a.reply), a.memory))
    if ask := trust_first(db, w, a):
        return {**ask, "revision": board.worker(db, a.worker)["revision"], **saved}
    return {"revision": board.worker(db, a.worker)["revision"], **saved, **adapters.create(w, a.project, saved["message"])}


def trust_first(db, w, a):
    """The question that the user must answer before this worker starts, or nothing."""
    if w["address"] or not trust.records.of(w):
        return {}
    if w["trust"] == "declined":  # The no stands, so the user is not asked again.
        trust.overtaken(w)
        return {}
    # A record that cannot be read is no answer, so look refuses then. Claude Code asks by itself.
    is_open = w["trust"] == "asked" and not trust.records.of(w).is_required
    if is_open:
        trust.look(w)

    def is_on():
        return board.settings(db).get("trust_workspaces") != "off"

    current = unchanged(db, w, a)
    home = Path(board.settings(db).get("worktree_root") or board.worktree_home()) / a.project
    ask = trust.first(w, home if is_on() else None, lambda: current() and is_on())
    if is_open and not ask:
        trust.look(w)
    # The check can take a while, and the user can resolve a worker from a panel meanwhile.
    if not current():
        raise ValueError("The worker or its coordinator changed. Read status again.")
    board.note_trust(db, w, "asked" if ask else None)
    return ask


def unchanged(db, w, a):
    """A check that this session still owns the board and the worker is still as it was read."""
    def current():
        now = db.execute("SELECT session FROM owner").fetchone()
        return now and now["session"] == a.owner and board.worker(db, a.worker)["revision"] == w["revision"]

    return current


def accept_trust(db, directory, a):
    w = board.worker(db, a.worker)
    cli = trust.records.of(w)
    if not cli:
        raise ValueError("This worker needs no trust.")
    if w["status"] != "Reserved" or w["address"]:
        raise ValueError("This worker does not wait to be started. Read its status.")
    managed = w["backend"] == "managed"
    message = None if managed else briefs.saved(directory, w)
    if a.declined and cli.is_required:
        raise ValueError(f"{cli.name} starts no worker in a folder without trust. Do not start this one there.")
    if a.declined:
        board.note_trust(db, w, "declined")
        trust.overtaken(w)
    else:
        current = unchanged(db, w, a)
        trust.accept(w, a.folder, a.mark, current)
        if not current():
            raise ValueError("The worker or its coordinator changed. Read status again.")
        board.note_trust(db, w, None)
    ready = managed_next(w) if managed else {"message": message, **adapters.create(w, a.project, message)}
    return {"worker": w["name"], "revision": board.worker(db, a.worker)["revision"],
            "trusted": None if a.declined else a.folder, **ready}


def managed_next(w):
    return {"next": f"run {w['name']} with the assignment, and --write if it may edit"}


def start(db, directory, a, owner):
    """Take a new worker from nothing to ready to create, so delegating costs the coordinator one command."""
    managed = a.backend == "managed"
    if managed and (a.assignment or a.memory or a.reply):
        raise ValueError("A managed worker gets its assignment and --memory from run. Start it without them.")
    if not managed and not a.assignment:
        raise ValueError("Pass the assignment, or - to read it from stdin.")
    if not a.repository and (a.branch or a.base or a.cached_base):
        raise ValueError("--branch, --base, and --cached-base need --repository.")
    # Refuse what would fail later before anything is created.
    harness = worker_harness(a, owner)
    board.vacant(db, a.worker)
    board.capacity(db)
    briefs.standing(directory)
    briefs.index(directory)
    briefs.subjects(directory, a.memory)
    made = {} if a.workspace else add_worktree(db, a)
    a.workspace = a.workspace or Path(made["workspace"])
    try:
        with db:
            db.execute("BEGIN IMMEDIATE")  # Creating the worktree can take a while, so the owner may have changed.
            now = db.execute("SELECT session FROM owner").fetchone()
            if not now or now["session"] != a.owner:
                raise ValueError("Coordinator ID mismatch. Check status.")
            board.reserve(db, a, harness, made)
    except (ValueError, sqlite3.Error) as error:
        if made and not a.repository:
            if not db.execute("SELECT 1 FROM workers WHERE workspace=?", (str(a.workspace),)).fetchone():
                a.workspace.rmdir()
        elif made:
            raise ValueError(f"{error} The worker is not reserved, but its worktree exists. Remove it before you "
                             f"start the worker again: {made['remove']}, then delete the branch {made['branch']}.") from None
        raise
    w = board.worker(db, a.worker)
    ready = {"worker": w["name"], "revision": w["revision"], "workspace": w["workspace"],
             **{key: made[key] for key in ("branch", "base") if key in made}}
    if managed:
        ask = trust_first(db, w, a)
        ready["revision"] = board.worker(db, a.worker)["revision"]
        return {**ask, **ready} if ask else {**ready, **managed_next(w)}
    try:
        return {**ready, **write_brief(db, directory, a)}
    except (ValueError, OSError) as error:
        raise ValueError(f"{error} {w['name']} is already reserved in {w['workspace']}. Fix this, then run brief for "
                         "it instead of start.") from None


def execute(a):
    if a.action == "doctor":
        return adapters.doctor(a.harness, a.project)
    if a.action == "workers":
        return view.workers(a.session, a.resolved)
    if a.action == "release":
        return handoff.release(a.session)
    if a.action == "locate":
        try:
            owner = None if a.project is None else board.coordinator(a.project)
        except LookupError as error:
            return sessions.unreachable(str(error))
        return sessions.locate(owner or a.session)
    if a.project is None:
        a.project = "default"
    if a.action == "button":
        press = button.resolve if a.press == "resolve" else button.reopen
        return press(a.project, a.session, a.worker, a.revision)
    if a.action == "check":
        return checkup.check(a.project, a.session)
    for field in ("assignment", "prompt", "message"):
        if getattr(a, field, None) is not None:
            setattr(a, field, text(getattr(a, field)))
    directory = board.project(a.project)
    if a.legacy_board:
        if a.action not in ("status", "record", "stop") or str(Path(a.legacy_board)) not in board.legacy(a.project):
            raise ValueError("Use --legacy-board only with status, record, or stop, on one of this slug's legacy boards.")
        directory = Path(a.legacy_board)
    if a.action != "status" and not a.owner:
        raise ValueError("Pass --owner with your coordinator session ID before the command.")
    if a.action == "init":
        board.adopt(directory, a.legacy, a.owner, a.harness, a.replace)
    with closing(board.connect(directory, a.action == "init")) as db:
        if a.action == "init":
            changed = board.claim(db, a.owner, a.harness, a.replace, a.root)
            return {**({"skill_changed": skill.ADOPTED} if changed else {}), **board.snapshot(db, directory)}
        owner = db.execute("SELECT * FROM owner").fetchone()
        mine = owner and owner["session"] == a.owner
        # A legacy board is only reconciled here, and init records the skill once it is adopted.
        check = mine and not a.legacy_board
        if a.action == "status":
            found = board.snapshot(db, directory, a.worker, a.digest, a.resolved)
            if a.resolved is None and "workers" in found:
                caches.annotate(found["workers"])
            return {**(skill.notice(db) if check else {}), **found}
        if not mine:
            board.displaced(directory, a.owner)
            if owner and sessions.moved(owner["session"], a.owner):
                raise ValueError("Claude Code gave this session a new ID when it moved to the background. Run init with "
                                 "the new ID as --owner and without --replace, then repeat the command.")
            raise ValueError("Coordinator ID mismatch. Check status.")
        if check and a.action != "stop" and skill.stale(db):  # Ending a turn must never wait for an upgrade.
            raise ValueError(skill.REFUSED)
        if a.action == "prs":
            return {"pulls": pulls.inspect(db)}
        if a.action == "worktree":
            return add_worktree(db, a)
        if a.action == "start":
            return start(db, directory, a, owner)
        if a.action == "brief":
            return write_brief(db, directory, a)
        if a.action == "trust":
            return accept_trust(db, directory, a)
        if a.action in ("run", "deliver"):
            w = board.worker(db, a.worker)
            checked = w["trust"]
            # A question can still be open, and another worker's yes can have come after this one's no.
            if checked and w["status"] == "Reserved" and not w["run"]:
                if ask := trust_first(db, w, a):
                    raise ValueError(f"The user has not answered yet, so {w['name']} did not start. {ask['trust_first']}")
                checked = board.worker(db, a.worker)["trust"]
        restored = None
        home = Path(board.settings(db).get("worktree_root") or board.worktree_home()) / a.project if a.action in (
            "resolve", "reopen") else None
        if a.action == "reopen":  # Fetching can take a while, so it stays outside the transaction.
            w = board.worker(db, a.worker)
            board.reopenable(db, w)
            known = board.off_limits(db)

            def check():
                now = db.execute("SELECT session FROM owner").fetchone()
                if board.worker(db, a.worker)["revision"] != w["revision"] or now["session"] != a.owner:
                    raise ValueError("Worker changed. Read status again.")
                if board.shared(db, w):
                    raise ValueError("Another open worker uses this workspace. Reserve a successor in its own worktree "
                                     "instead.")

            restored = worktrees.restore(w, a.project, home, a.repository, a.branch, a.base, a.cached_base, known,
                                         check)
        with db:
            db.execute("BEGIN IMMEDIATE")
            owner = db.execute("SELECT * FROM owner").fetchone()
            if not owner or owner["session"] != a.owner:
                raise ValueError("Coordinator ID mismatch. Check status.")
            if a.action == "config":
                changes = {"max_workers": a.max_workers, "worktree_root": a.worktree_root,
                           "show_in_vscode": a.show_in_vscode, "trust_workspaces": a.trust_workspaces}
                changes.update(board.cli_setting(kind, value, owner["harness"])
                               for kind in ("worker_model", "worker_effort") for value in getattr(a, kind))
                return board.configure(db, changes, a.user)
            if a.action == "reserve":
                a.workspace = a.workspace or a.root
                board.reserve(db, a, worker_harness(a, owner))
                return board.worker(db, a.worker)
            w = board.worker(db, a.worker)
            if a.action == "record":
                if w["backend"] == "managed" and (a.address or a.status == "Active"):
                    raise ValueError("Only a managed run can bind or activate its own session.")
                if w["revision"] != a.revision:
                    raise ValueError("Stale revision. Read status again.")
                if w["backend"] == "claude" and w["address"] and a.status == "Active":
                    handoff.check(w["address"])
                if w["run"] and (a.abandoned_run != w["run"] or a.status != "Lost"):
                    raise ValueError("Managed worker still owns this turn.")
                if a.address and w["address"] and a.address != w["address"]:
                    raise ValueError("New identity requires a new worker record.")
                board.update(db, w, a.status, a.note, a.address, pr="" if a.pr == "none" else a.pr, feedback=a.feedback)
                if w["run"]:
                    board.settle(db, w["run"])
                return board.worker(db, a.worker)
            if a.action == "resolve":
                return board.resolve(db, w, a.note, worktrees.locate(w["workspace"], home)
                                     or worktrees.left(w))
            if a.action == "reopen":
                if w["made"]:
                    check()  # Again, because another command can have taken the folder since.
                result = board.reopen(db, w, a.note, restored)
                if w["address"]:
                    # Its brief may name a coordinator that a takeover has replaced since, and older approval rules.
                    parts = (result.get("tell_worker"), adapters.route(w, a.project), briefs.renewed())
                    result["tell_worker"] = "\n\n".join(filter(None, parts))
                return result
            if a.action == "stop":
                return {**(skill.notice(db) if check else {}), **board.stop(db, w)}
            if a.action in ("send", "steer"):
                if not a.message and not a.source:
                    raise ValueError("Pass a message, or --from a worker with undelivered messages.")
                return board.send(db, w, a.message, a.source)
            if w["trust"] != checked:
                raise ValueError("The worker changed. Read status again.")
            if not 1 <= a.timeout <= 86400:
                raise ValueError("Specify a timeout from 1 to 86400 seconds.")
            access = "full" if a.full_access else "write" if a.write else "read"
            state, space = directory.resolve(), Path(w["workspace"]).resolve()
            if access != "read" and (worktrees.inside(state, space) or worktrees.inside(space, state)
                                     and not worktrees.inside(space, state / "files")):
                raise ValueError("The worker's workspace overlaps project state. Only its files/ may be written.")
            if w["address"] and a.memory:
                raise ValueError("--memory applies to the first turn. Put later context in the follow-up.")
            roots = [directory / "files"] if access != "read" else []
            git_dir = worktrees.common_dir(w["workspace"]) if access != "read" else None
            roots += [git_dir] if git_dir else []
            return server.run(db, w, getattr(a, "prompt", ""), access, a.timeout, roots,
                              lambda prompt: briefs.compose(directory, w, a.project, prompt, memory=a.memory))


def main():
    try:
        print(json.dumps(execute(parser().parse_args()), ensure_ascii=True))
        return 0
    except (ValueError, OSError, sqlite3.Error, subprocess.SubprocessError, KeyError) as exc:
        print(f"Coordinator error: {exc}", file=sys.stderr)
        return 1
