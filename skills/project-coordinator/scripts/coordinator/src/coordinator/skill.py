"""Detect that the skill's instructions changed after a coordinator read them, on Windows, Linux, and macOS."""
import hashlib
from pathlib import Path

SKILL = Path(__file__).resolve().parents[4] / "SKILL.md"
NOTICE = (f"The project-coordinator skill changed after this coordinator last read it. Read {SKILL} again from disk in "
          "full, plus the references you use. They replace your earlier coordinator instructions. Then run init with the "
          "same slug and --owner, without --replace, and compare the workers it returns with the ones you know. "
          "Do this now, without asking the user.")
REFUSED = "This command did not run. " + NOTICE + " Then run this command again if the new instructions still call for it."
ADOPTED = ("Init recorded the current version of the project-coordinator skill. If you have not read "
           f"{SKILL} from disk since it changed, read it now, plus the references you use, before any other command.")


def fingerprint():
    """Hash what the coordinator holds in its context. Helper code is loaded fresh by every command, so it is left out."""
    if not SKILL.is_file():
        return None
    digest = hashlib.sha256()
    for path in [SKILL, *sorted((SKILL.parent / "references").glob("*.md"))]:
        # A checkout may rewrite line endings without changing the instructions.
        content = path.read_bytes().replace(b"\r\n", b"\n")
        digest.update(f"{path.name}\0{len(content)}\0".encode() + content)
    return digest.hexdigest()


def stale(db):
    """True when the board was last initialized with other instructions, or before boards recorded them."""
    current = fingerprint()
    row = db.execute("SELECT fingerprint FROM skill").fetchone()
    return current is not None and (row is None or row["fingerprint"] != current)


def acknowledge(db):
    current = fingerprint()
    if current is not None:
        db.execute("INSERT OR REPLACE INTO skill VALUES(1,?)", (current,))
