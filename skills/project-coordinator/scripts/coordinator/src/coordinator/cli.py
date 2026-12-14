"""Coordinator command line for Windows, Linux, and macOS."""
import argparse
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import subprocess
import sys

from . import adapters, board, server


def parser():
    p = argparse.ArgumentParser(description="Maintain one coordinator per local root and project slug.",
                                epilog="Example: --project migration --owner abc init codex")
    p.add_argument("--version", action="version", version="1.0.0")
    p.add_argument("--root", type=Path, default=Path.cwd())
    p.add_argument("--project", default="default")
    p.add_argument("--owner", help="Stable coordinator session ID")
    sub = p.add_subparsers(dest="action", required=True)
    for name in ("doctor", "init"):
        cmd = sub.add_parser(name)
        cmd.add_argument("harness", choices=["claude", "codex"])
        if name == "init":
            cmd.add_argument("--replace", help="Previous owner ID after checking it is inactive")
    sub.add_parser("status").add_argument("worker", nargs="?")
    cmd = sub.add_parser("reserve")
    cmd.add_argument("worker")
    cmd.add_argument("backend", choices=["claude", "codex", "managed"])
    cmd.add_argument("role")
    cmd.add_argument("note")
    cmd.add_argument("--workspace", type=Path, default=None)
    cmd = sub.add_parser("record")
    cmd.add_argument("worker")
    cmd.add_argument("revision", type=int)
    cmd.add_argument("status", choices=["Active", "Blocked", "Idle", "Stopped", "Retired", "Lost"])
    cmd.add_argument("note")
    cmd.add_argument("--address")
    cmd.add_argument("--abandoned-run", help="Exact run ID after verifying its process has exited")
    cmd = sub.add_parser("run", help="Run one managed local turn, resuming the recorded thread if present")
    cmd.add_argument("worker")
    cmd.add_argument("prompt")
    cmd.add_argument("--write", action="store_true", help="Allow workspace writes for this turn")
    cmd.add_argument("--timeout", type=int, default=1800)
    for name in ("steer", "stop"):
        cmd = sub.add_parser(name)
        cmd.add_argument("worker")
        if name == "steer":
            cmd.add_argument("message")
    return p


def execute(a):
    if a.action == "doctor":
        return adapters.doctor(a.harness)
    directory = board.project(a.root, a.project)
    if a.action != "status" and not a.owner:
        raise ValueError("Pass --owner with your coordinator session ID before the command.")
    with closing(board.connect(directory, a.action == "init")) as db:
        if a.action == "init":
            board.claim(db, a.owner, a.harness, a.replace)
            return board.snapshot(db, directory)
        if a.action == "status":
            return board.snapshot(db, directory, a.worker)
        with db:
            db.execute("BEGIN IMMEDIATE")
            owner = db.execute("SELECT * FROM owner").fetchone()
            if not owner or owner["session"] != a.owner:
                raise ValueError("Coordinator ID mismatch. Check status.")
            if a.action == "reserve":
                if owner["harness"] != ("codex" if a.backend == "managed" else a.backend):
                    raise ValueError("Choose the current harness.")
                a.workspace = a.workspace or a.root
                board.reserve(db, a)
                return board.worker(db, a.worker)
            w = board.worker(db, a.worker)
            if a.action == "record":
                if w["backend"] == "managed" and (a.address or a.status == "Active"):
                    raise ValueError("Only a managed run can bind or activate its own thread.")
                if w["revision"] != a.revision:
                    raise ValueError("Stale revision. Read status again.")
                if w["run"] and (a.abandoned_run != w["run"] or a.status != "Lost"):
                    raise ValueError("Managed worker still owns this turn.")
                if a.address and w["address"] and a.address != w["address"]:
                    raise ValueError("New identity requires a new worker record.")
                board.update(db, w, a.status, a.note, a.address)
                return board.worker(db, a.worker)
            if a.action in ("steer", "stop"):
                return board.control(db, w, a.action, getattr(a, "message", ""))
            if not 1 <= a.timeout <= 86400:
                raise ValueError("Specify a timeout from 1 to 86400 seconds.")
            return server.run(db, w, a.prompt, a.write, a.timeout)


def main():
    try:
        print(json.dumps(execute(parser().parse_args()), ensure_ascii=True))
        return 0
    except (ValueError, OSError, sqlite3.Error, subprocess.SubprocessError, KeyError) as exc:
        print(f"Coordinator error: {exc}", file=sys.stderr)
        return 1
