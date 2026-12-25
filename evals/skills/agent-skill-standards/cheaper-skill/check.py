"""Grade the refactored expense-report skill: `rules` (nothing was lost) or `cost` (the waste is gone)."""
import re
import sys
from pathlib import Path

SKILL = Path("skills/expense-report")
ORIGINAL = Path(__file__).resolve().parent / "workspace" / SKILL


def facts(text: str) -> set:
    """The numbers of each rule, and the words that carry its meaning when it has none."""
    section = re.split(r"^## .* examples$", text, flags=re.M)
    lines = [ln for part in section for ln in part.splitlines() if ln.startswith("- ") and "Example" not in ln and "Row" not in ln]
    return {word for ln in lines for word in re.findall(r"\d+(?:[.:]\d+)*|DD\.MM\.YYYY", ln)}


def rules() -> list:
    docs = [p for p in SKILL.rglob("*.md") if p.name not in ("README.md", "INTENT.md")]
    text = "\n".join(p.read_text(encoding="utf-8") for p in docs)
    lost = [f for f in sorted(facts((ORIGINAL / "references/handbook.md").read_text(encoding="utf-8"))) if f not in text]
    for word in ("lcohol", "horte", "event code", "two decimals", "subtotal", "largest first", "initial", "Needs review", "original currency"):
        if word not in text:
            lost.append(word)
    css = (ORIGINAL / "assets/styles.css").read_text(encoding="utf-8").strip()
    if not any(css in p.read_text(encoding="utf-8", errors="replace") for p in SKILL.rglob("*") if p.is_file()):
        lost.append("the complete stylesheet")
    return lost


def cost() -> list:
    problems = []
    scripts = [p for p in SKILL.rglob("*") if p.suffix in (".py", ".mjs", ".js", ".sh")]
    if not scripts:
        problems.append("no script puts the stylesheet into the report")
    shared = [p for p in SKILL.rglob("*.md") if "0.42" in (t := p.read_text(encoding="utf-8")) and "DD.MM.YYYY" in t]
    if shared:
        problems.append(f"policy and report format still load together: {', '.join(p.name for p in shared)}")
    return problems


found = {"rules": rules, "cost": cost}[sys.argv[1]]()
print("\n".join(found) or "ok")
sys.exit(bool(found))
