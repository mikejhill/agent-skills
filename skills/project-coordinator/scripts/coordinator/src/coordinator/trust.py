"""Tell whether a worker's CLI lacks the user's trust in its workspace, and settle it for the coordinator's own workspaces.

Workspaces that the coordinator made for a worker are trusted without a question, unless the user turned that off. Every
other folder is the user's to trust: the coordinator asks, and saves a yes for the folder it named. What a CLI does
without trust, and how far a yes reaches, is in records.
"""
import hashlib
import os
from pathlib import Path
import subprocess

from . import adapters, records, worktrees
from .records import same

TROUBLE = (ValueError, OSError, TypeError, AttributeError, KeyError, subprocess.TimeoutExpired)


def look(w):
    """The folder whose trust this worker's CLI goes by, and what the user decided there: True for trusted, False for
    marked as untrusted, None for nothing yet. ValueError when it is unclear."""
    cli = records.of(w)
    try:
        at = records.place(w["workspace"])
        decided = cli.decided()
        return str(cli.folder(at)), next((decided[key] for key in map(cli.key, cli.covering(at)) if key in decided), None)
    except TROUBLE as error:
        raise ValueError(f"{cli.name}'s trusted folders cannot be read: {error}") from error


def missing(w):
    """The folder whose trust the worker's CLI still lacks, or None when that is settled, not needed, or cannot be told."""
    if not records.of(w):
        return None
    try:
        folder, answer = look(w)
    except ValueError:
        return None
    return folder if answer is None else None


def is_trusted(w):
    try:
        return look(w)[1] is True
    except ValueError:
        return False


def overtaken(w):
    """Refuse to start a worker after a no when its folder is trusted by now, since it would load that folder's settings."""
    try:
        folder, answer = look(w)
    except ValueError as error:
        raise ValueError(f"{error} The user did not want {w['name']} to run with its folder's own settings, hooks, and "
                         "commands, so it cannot start until that can be checked. Try again, or resolve it.") from error
    if not answer:
        return
    cli, workspace = records.of(w), Path(w["workspace"]).resolve()
    command, note = answer_command(w, folder, seen(cli, workspace, folder))
    raise ValueError(
        f"The user did not want {w['name']} to run with the settings, hooks, and commands of {folder}, but {cli.name} trusts "
        f"that folder by now, perhaps after a yes for another worker. Tell the user. If they agree to it for this worker "
        f"after all, run {command}{note}. Otherwise resolve {w['name']}.")


def owned(w, home):
    """The worker's workspace if it is still what start made for it below home, its project's folder for workspaces. Or None.

    That is a worktree of the recorded repository, or a folder that is still empty. The board says which, because a folder's
    place alone does not prove who made it.
    """
    path = Path(w["workspace"])
    if not home or not w["made"] or path.resolve() != path or path.parent.parent != Path(home).resolve():
        return None
    shared = worktrees.common_dir(path)
    if w["made"] == "folder":
        return path if not shared and path.is_dir() and not any(path.iterdir()) else None
    top, own = worktrees.git(path, "rev-parse", "--path-format=absolute", "--show-toplevel", "--git-dir").splitlines()
    is_same = shared == worktrees.common_dir(w["repository"]) != Path(own).resolve()
    return path if is_same and Path(top).resolve() == path else None


def grant(w, home, current=lambda: True):
    """Trust this one workspace if the coordinator made it. False leaves the question to the user.

    current is asked last, after any wait for the CLI's record, and tells whether the worker is still to be started.
    """
    path = owned(w, home)
    return bool(path) and records.of(w).save(path, lambda: owned(w, home) and current())


def by_hand(cli, workspace):
    """How the user accepts the prompt themselves, for when the helper cannot save their answer."""
    profile = os.environ.get(cli.variable)
    profile = f" with {cli.variable} set to {profile}, as in this session" if profile else ""
    vscode = f", or to open that folder in VS Code and start {cli.name} there" if cli.is_required else ""
    return f"Ask the user to run {cli.command} in {workspace} in their own terminal{vscode}{profile}, and to accept the prompt."


def active(cli, workspace, folder):
    """The settings files that a worker in this workspace would load, from there up to the top of its checkout."""
    places = [Path(folder)]
    for place in (Path(workspace), *Path(workspace).parents):
        if (place / ".git").exists() or same(place) == same(folder):
            places += [p for p in (Path(workspace), *Path(workspace).parents) if p == place or place in p.parents]
            break
    found = (path for place in places for name in cli.active for path in sorted(place.glob(name)) if path.is_file())
    return [str(path) for path in dict.fromkeys(found)]


def seen(cli, workspace, folder, files=None):
    """A short mark of what the user is asked about: this very folder, its repository, and the settings files in it.

    It changes when another folder takes the path, when the folder becomes a repository, or when such a file changes.
    files is the list that the question names, so a file that appears between the two still changes the mark.
    """
    files = active(cli, workspace, folder) if files is None else files
    try:
        shared = worktrees.common_dir(workspace)
        parts = [f"{found.st_dev}-{found.st_ino}" for found in map(os.stat, filter(None, (folder, shared)))]
        parts += [f"{name} {hashlib.sha256(Path(name).read_bytes()).hexdigest()}" for name in files]
    except OSError as error:
        raise ValueError(f"{folder} cannot be read, so it cannot be trusted now: {error}") from error
    return hashlib.sha256("\n".join(parts).encode()).hexdigest()[:16]


def accept(w, folder, mark, current):
    """Save the user's yes to one folder, named by its path and by the mark it had when they were asked."""
    cli, workspace = records.of(w), Path(w["workspace"]).resolve()
    # Only Claude Code needs the user's own prompt then. The others start without the trust.
    fallback = (f"{by_hand(cli, workspace)} Then start the worker's setup again with brief." if cli.is_required else
                "Run the same command with --declined to start the worker without the trust, and tell the user.")
    try:
        lacking, answer = look(w)
    except ValueError as error:
        raise ValueError(f"{error} {fallback}") from error
    if answer:  # Meanwhile, perhaps for another worker.
        return
    if answer is False:
        raise ValueError(f"The user marked {lacking} as untrusted in {cli.name}, and that stays. {fallback}")

    def unchanged():
        return same(folder) == same(lacking) == same(missing(w) or "") and seen(cli, workspace, lacking) == mark

    again = "Nothing was trusted. Ask the user again: " + first(w).get("trust_first", "") if not unchanged() else ""
    if again:
        if is_trusted(w):  # Another command can save the same yes at any moment.
            return
        raise ValueError(f"The user was asked about something else than what this worker needs now, {lacking}. {again}")
    if is_whole(lacking):
        raise ValueError(refusal(lacking))
    try:
        if cli.save(lacking, lambda: current() and unchanged()) and look(w)[1]:
            return
    except TROUBLE:
        pass
    if not current():
        raise ValueError("The worker or its coordinator changed. Read status again.")
    if is_trusted(w):
        return
    if missing(w) and not unchanged():
        raise ValueError("The folder changed meanwhile. Nothing was trusted. Ask the user again: "
                         + first(w).get("trust_first", ""))
    raise ValueError(f"The answer could not be saved. {fallback}")


def is_whole(folder):
    """Whether a folder holds everything the user has, which is too much to trust."""
    return worktrees.inside(Path.home().resolve(), Path(folder).resolve())


def refusal(folder):
    return (f"{folder} holds everything the user has, so no worker can start there and nobody should trust it. "
            "Resolve this worker and start one in a folder of its own.")


def answer_command(w, folder, mark):
    """The command that saves a yes, and what to add when the folder cannot be quoted for every shell."""
    command = f"trust {w['name']} {mark}"
    try:
        return f"{command} {adapters.quoted(folder)}", ""
    except ValueError:
        return command, ", with that path as one more argument, quoted for your shell"


def first(w, home=None, current=lambda: True):
    """What the coordinator must settle with the user before the worker starts, or nothing.

    home is the project's folder for worker workspaces, or None when the user turned automatic trust off.
    """
    folder = missing(w)
    if not folder:
        return {}
    cli, workspace = records.of(w), Path(w["workspace"]).resolve()
    try:
        if grant(w, home, current) and not missing(w):
            return {}
    except TROUBLE:
        pass  # The user can still be asked.
    if is_whole(folder):
        if cli.is_required:
            raise ValueError(refusal(folder))
        return {}
    if w["made"] and home and not cli.is_required:
        return {}  # The user settled these workspaces for good, and the worker can start without the trust.
    found = active(cli, workspace, folder)
    holds = f" Name these files too, which can do so: {', '.join(found)}." if found else ""
    command, note = answer_command(w, folder, seen(cli, workspace, folder, found))
    no = ("After a no, do not start the worker there, and do not use a managed worker to get around it." if cli.is_required
          else "After a no, run the same command with --declined at the end, which saves nothing and starts the worker's setup "
               "without the trust.")
    return {"trust_first": (
        f"{cli.name} has no saved trust for {folder}, so {cli.lost}. Ask the user here, in this conversation and with your "
        f"question tool if you have one, whether to trust it in {cli.name}. Say that a yes covers "
        f"{cli.scope(records.place(workspace))}, and that hooks and commands from there can then run without asking, now and "
        f"in later sessions.{holds} Only after their yes, run {command}{note}. It saves the answer and returns the next step "
        f"for the worker. {no} Go on with other work meanwhile, and name this worker when you report what waits on the user.")}
