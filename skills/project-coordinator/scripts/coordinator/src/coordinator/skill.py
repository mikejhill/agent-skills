"""Detect that the skill's instructions changed after a coordinator read them, on Windows, Linux, and macOS."""
import hashlib
from pathlib import Path
import re

SKILL = Path(__file__).resolve().parents[4] / "SKILL.md"
NOTICE = (f"The project-coordinator skill changed after this coordinator last read it. Read {SKILL} again from disk in "
          "full, plus the references you use. They replace your earlier coordinator instructions. Then run init with the "
          "same slug and --owner, without --replace, and compare the workers it returns with the ones you know. "
          "Do this now, without asking the user.")
REFUSED = "This command did not run. " + NOTICE + " Then run this command again if the new instructions still call for it."
ADOPTED = ("Init recorded the current version of the project-coordinator skill. If you have not read "
           f"{SKILL} from disk since it changed, read it now, plus the references you use, before any other command.")

UNREADABLE = (f"Cannot read the project-coordinator skill at {SKILL.parent}. An update may be in progress. Wait a minute "
              "and run the command again. If it still fails, tell the user that the skill needs reinstalling.")


def fingerprint():
    """Hash what the coordinator holds in its context. Helper code is loaded fresh by every command, so it is left out."""
    digest = hashlib.sha256()
    try:
        folder = SKILL.parent / "references"
        # The linked names catch a reference that an unfinished update has not written yet.
        linked = re.findall(r"\]\(references/([\w.-]+\.md)", SKILL.read_text(encoding="utf-8"))
        for path in [SKILL, *sorted({*folder.glob("*.md"), *(folder / name for name in linked)})]:
            # A checkout may rewrite line endings without changing the instructions.
            content = path.read_bytes().replace(b"\r\n", b"\n")
            if not content.decode("utf-8").strip():
                raise ValueError(UNREADABLE)
            digest.update(f"{path.name}\0{len(content)}\0".encode() + content)
    except (OSError, UnicodeDecodeError):
        raise ValueError(UNREADABLE) from None
    return digest.hexdigest()


def stale(db, current=None):
    """True when the board was last initialized with other instructions, or before boards recorded them."""
    row = db.execute("SELECT fingerprint FROM skill").fetchone()
    return row is None or row["fingerprint"] != (current or fingerprint())


def notice(db):
    """What status and stop report. They never fail over the skill's files, so a worker stays visible and stoppable."""
    try:
        return {"skill_changed": NOTICE} if stale(db) else {}
    except ValueError as exc:
        return {"skill_unreadable": str(exc)}


def acknowledge(db, current):
    db.execute("INSERT OR REPLACE INTO skill VALUES(1,?)", (current,))
