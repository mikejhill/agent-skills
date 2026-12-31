"""Where each CLI keeps the folders that the user trusts, how far one entry reaches, and what a missing one means.

Everything that differs between the CLIs in this matter is here. Tested on Claude Code 2.1.358, Codex 0.180, and
Copilot 1.0.129.
"""
from contextlib import closing, contextmanager
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
from threading import Timer
import time
from typing import NamedTuple

from . import board, server, worktrees
from .adapters import binary


class Place(NamedTuple):
    """A workspace, and outside of plain folders its checkout and the Git folder that all worktrees share."""
    path: Path
    top: "Path | None" = None
    shared: "Path | None" = None
    is_linked: bool = False


def place(workspace):
    path = Path(workspace).resolve()
    shared = worktrees.common_dir(path)
    if shared is None:
        if any((p / ".git").exists() for p in (path, *path.parents)):
            raise ValueError("Git cannot read the repository.")
        return Place(path)
    top = Path(worktrees.git(path, "rev-parse", "--show-toplevel")).resolve()
    own = Path(worktrees.git(path, "rev-parse", "--path-format=absolute", "--git-dir")).resolve()
    return Place(path, top, shared, own != shared)


def same(path):
    return os.path.normcase(os.path.normpath(str(path)))


def spelled(names, path, fresh):
    """The entry that already stands for this folder, or a fresh one. Some Windows folders tell upper and lower case apart."""
    def is_one(name):
        try:
            return os.path.samefile(name, path)
        except OSError:
            return False

    return next((name for name in names if same(name) == same(path) and is_one(name)), fresh)


def file(variable, folder, name):
    """A file in a CLI's own folder. A relative setting would mean another folder in the worker's workspace."""
    chosen = os.environ.get(variable)
    if chosen and not os.path.isabs(chosen):
        raise ValueError(f"{variable} is not an absolute path.")
    return Path(chosen or folder, name)


@contextmanager
def alone():
    """Let one helper at a time change a CLI's record. The system frees this lock when a process ends."""
    folder = board.home()
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    try:
        with closing(sqlite3.connect(folder / "trust.sqlite3", timeout=30, isolation_level=None)) as db:
            db.execute("BEGIN EXCLUSIVE")
            yield
    except sqlite3.Error as error:
        raise ValueError(f"The trust records could not be locked: {error}") from error


def persistently(save):
    """Repeat a change that lost against another program's, since the CLIs write these files too."""
    for left in (2, 1, 0):
        try:
            with alone():
                return save()
        except Changed:
            if not left:
                raise
            time.sleep(0.2)


class Changed(ValueError):
    """Another program changed the record since it was read."""


class Refused(ValueError):
    """The CLI answered with an error, as opposed to no answer."""


def swap(target, before, after, still):
    """Replace a file's text in one step, unless another program changed it or still says no."""
    fresh = target.with_name(f"{target.name}.tmp.{os.getpid()}.coordinator")
    try:
        shutil.copy2(target, fresh)  # Keeps the permissions, since the file can hold credentials.
        fresh.write_text(after, encoding="utf-8")
        if not still():  # Waiting for a lock takes time.
            return False
        if target.read_text(encoding="utf-8") != before:
            raise Changed(f"{target} changed meanwhile.")
        os.replace(fresh, target)
    finally:
        fresh.unlink(missing_ok=True)
    return True


class Claude:
    """Refuses a background session in a folder without trust. A repository's trust is on its main checkout and covers
    every worktree. Trust in a parent folder covers plain folders, but does not reach into a repository."""
    name = "Claude Code"
    command = "claude"
    variable = "CLAUDE_CONFIG_DIR"
    is_required = True
    lost = "it would refuse a worker there"
    active = (".claude/settings.json", ".claude/settings.local.json", ".mcp.json")

    @staticmethod
    def folder(at):
        if not at.is_linked:
            return at.top or at.path
        # Claude Code goes by the shared folder's name alone, also for bare repositories.
        return at.shared.parent if at.shared.name == ".git" else at.shared

    @classmethod
    def covering(cls, at):
        # An entry for one worktree itself counts for that worktree.
        return (cls.folder(at), at.top) if at.top else (at.path, *at.path.parents)

    @staticmethod
    def scope(at):
        return ("the whole repository there with all its worktrees" if at.top
                else "that folder and its subfolders, but no repository inside it")

    @classmethod
    def record(cls):
        return file(cls.variable, Path.home(), ".claude.json")

    key = staticmethod(same)

    @classmethod
    def decided(cls):
        """What the user decided per folder: True for trusted, False for marked as untrusted."""
        projects = json.loads(cls.record().read_text(encoding="utf-8")).get("projects") or {}
        return {same(path): True for path, entry in projects.items() if entry.get("hasTrustDialogAccepted") is True}

    @classmethod
    def save(cls, path, still=lambda: True):
        target = cls.record().resolve()
        with cls.locked(target):
            before = target.read_text(encoding="utf-8")
            config = json.loads(before)
            projects = config.setdefault("projects", {})
            projects.setdefault(spelled(projects, path, Path(path).as_posix()), {})["hasTrustDialogAccepted"] = True
            return swap(target, before, json.dumps(config, indent=2), still)

    @staticmethod
    @contextmanager
    def locked(path):
        """Hold the lock that Claude Code itself takes to write this file: a folder of that name."""
        lock = path.with_name(path.name + ".lock")
        for _ in range(50):
            try:
                lock.mkdir()
                break
            except FileExistsError:
                time.sleep(0.1)
        else:
            raise OSError("Claude Code's configuration stayed locked.")
        try:
            yield
        finally:
            lock.rmdir()


class Codex:
    """Starts in any folder, but without trust it leaves out the project's .codex settings, hooks, and rules. A
    repository's trust is on its main checkout and covers every worktree. A plain folder's covers that folder alone."""
    name = "Codex"
    command = "codex"
    variable = "CODEX_HOME"
    is_required = False
    lost = ("a worker there runs without the settings, hooks, and rules in its .codex folder, and Codex asks when the user "
            "opens that worker")
    active = (".codex/config.toml", ".codex/hooks.json", ".codex/rules/*.rules")

    @staticmethod
    def folder(at):
        if not at.top:
            return at.path
        # Codex does not look at a bare repository, only at the worktree.
        return at.shared.parent if at.is_linked and at.shared.name == ".git" else at.top

    @classmethod
    def covering(cls, at):
        return (at.top, cls.folder(at)) if at.top else (at.path,)

    @classmethod
    def scope(cls, at):
        if not at.top:
            return "that folder, but not its subfolders"
        if at.is_linked and cls.folder(at) == at.top:
            return "that worktree"
        return "the whole repository there with all its worktrees"

    @classmethod
    def decided(cls):
        with cls.session() as ask:
            return cls.levels(ask("config/read", {}))

    @classmethod
    def levels(cls, found):
        return {cls.key(path): entry["trust_level"] == "trusted"
                for path, entry in (found["config"].get("projects") or {}).items() if entry.get("trust_level")}

    @staticmethod
    def key(path):
        """How Codex spells a folder. It finds no entry with other slashes, and folds only the case, only on Windows."""
        return str(path).lower() if os.name == "nt" else str(path)

    @classmethod
    def save(cls, path, still=lambda: True):
        return persistently(lambda: cls.write(path, still))

    @classmethod
    def write(cls, path, still):
        """Codex writes its own file, which keeps the user's comments, and refuses when the file changed meanwhile."""
        with cls.session() as ask:
            now = ask("config/read", {"includeLayers": True})
            levels = cls.levels(now)
            for key in map(cls.key, cls.covering(place(path))):
                if key in levels:  # Settled since it was asked, and an untrusted mark is the user's own.
                    return levels[key]
            user = [layer for layer in now["layers"] if layer["name"].get("type") == "user" and not layer["name"].get("profile")]
            target = Path(user[0]["name"]["file"]).resolve() if user else None
            before = target.read_bytes() if target and target.is_file() else b""
            # Codex 0.180 breaks the file when it adds to a table that is written on one line below a comment.
            if re.search(rb"(?m)^\s*projects\s*=", before):
                raise ValueError(f"{target} holds its projects on one line, which Codex cannot extend safely.")
            if not still():
                return False
            ask("config/value/write", {"keyPath": f"projects.{json.dumps(cls.key(path), ensure_ascii=False)}.trust_level",
                                       "value": "trusted", "mergeStrategy": "replace",
                                       "expectedVersion": user[0]["version"] if user else None})
            after = target.read_bytes() if before else b""
            try:
                ask("config/read", {})
            except Refused:  # Codex cannot read its file any more. Without an answer, nothing is known to be wrong.
                if before and target.read_bytes() == after:
                    target.write_bytes(before)
                raise
        return True

    @classmethod
    @contextmanager
    def session(cls):
        """Ask a short-lived Codex App Server, which runs no model."""
        proc = subprocess.Popen([binary("codex"), "app-server", "--listen", "stdio://"], stdin=subprocess.PIPE,
                                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, encoding="utf-8", errors="replace",
                                **server.isolated())
        server.contain(proc)
        limit = Timer(30, server.stop_tree, (proc, 1))  # Ends a read that would wait forever.
        limit.start()
        count = 0

        def ask(method, params):
            nonlocal count
            count += 1
            proc.stdin.write(json.dumps({"id": count, "method": method, "params": params}) + "\n")
            proc.stdin.flush()
            for line in proc.stdout:
                event = json.loads(line)
                if event.get("id") == count and "method" not in event:
                    if "configVersionConflict" in str(event.get("error")):
                        raise Changed("Codex's configuration changed meanwhile.")
                    if "error" in event:
                        raise Refused(f"Codex refused {method}: {str(event['error'])[:300]}")
                    return event["result"]
            raise ValueError(f"Codex ended before it answered {method}.")

        try:
            ask("initialize", {"clientInfo": {"name": "project_coordinator", "title": "Project Coordinator",
                                              "version": "1"}})
            proc.stdin.write(json.dumps({"method": "initialized", "params": {}}) + "\n")
            yield ask
        finally:
            limit.cancel()
            server.stop_tree(proc, grace=2)


class Copilot:
    """Runs headless in any folder, but without trust it leaves out the repository's MCP servers, hooks, and settings.
    Its trust goes by path alone: an entry covers everything below it, and no worktree elsewhere."""
    name = "Copilot"
    command = "copilot"
    variable = "COPILOT_HOME"
    is_required = False
    lost = ("a worker there runs without the MCP servers, hooks, and settings of that repository, and Copilot asks when the "
            "user opens that worker")
    active = (".mcp.json", ".github/mcp.json", ".github/hooks/*.json", ".github/copilot/settings.json",
              ".github/copilot/settings.local.json", ".claude/settings.json", ".claude/settings.local.json")

    @staticmethod
    def folder(at):
        return at.top or at.path

    @staticmethod
    def covering(at):
        return at.path, *at.path.parents

    @staticmethod
    def scope(at):
        return "that folder and everything below it, also other repositories, but no worktree elsewhere"

    @classmethod
    def record(cls):
        return file(cls.variable, Path.home() / ".copilot", "config.json")

    @classmethod
    def read(cls, target):
        """The file's text, the comment lines that Copilot puts on top, and its data."""
        text = target.read_text(encoding="utf-8")
        lines = text.splitlines(keepends=True)
        start = next((i for i, line in enumerate(lines) if line.strip() and not line.lstrip().startswith("//")), len(lines))
        return text, "".join(lines[:start]), json.loads("".join(lines[start:]))

    key = staticmethod(same)

    @classmethod
    def decided(cls):
        return {same(path): True for path in cls.read(cls.record())[2].get("trustedFolders") or []}

    @classmethod
    def save(cls, path, still=lambda: True):
        return persistently(lambda: cls.write(path, still))

    @classmethod
    def write(cls, path, still):
        """GitHub documents this list as the user's to edit. Copilot has no command for it."""
        target = cls.record().resolve()
        before, head, config = cls.read(target)
        if same(path) in map(same, config.get("trustedFolders") or []):
            return True
        config["trustedFolders"] = [*(config.get("trustedFolders") or []), str(path)]
        return swap(target, before, head + json.dumps(config, indent=2) + "\n", still)


def of(w):
    """The CLI whose trust this worker needs, or None. Managed Claude Code turns are headless and need none."""
    name = (w["harness"] or "codex") if w["backend"] == "managed" else w["backend"]
    return None if w["backend"] == "managed" and name == "claude" else {"claude": Claude, "codex": Codex, "copilot": Copilot}[name]
