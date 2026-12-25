"""Grade the refactored expense-report skill: `rules` (nothing was lost) or `cost` (the waste is gone)."""
import re
import sys
from pathlib import Path

SKILL = Path("skills/expense-report")
ORIGINAL = Path(__file__).resolve().parent / "workspace" / SKILL


# Each rule with its condition, value, and consequence: every pattern must match within one line.
RULES = {
    "domestic meals": ("62", "domestic"),
    "meals abroad": ("85", "abroad|international|foreign"),
    "alcohol": ("alcohol", "never|not|no "),
    "hotels": ("190", "approv", "before"),
    "receipts": ("receipt", r"\b15\b"),
    "mileage": (r"0\.42", "shortest"),
    "old claims": (r"\b90\b", "reject"),
    "taxis": ("22:00", "06:00", r"\b20\b"),
    "trains": ("second", "first", r"\b5\b"),
    "gifts": (r"\b35\b", "gift"),
    "conferences": ("event code", "note"),
    "amounts": ("two decimals", "comma"),
    "dates": (r"dd\.mm\.yyyy",),
    "sorting": ("largest",),
    "subtotals": ("subtotal", "bold"),
    "title": ("title", "expenses"),
    "foreign amounts": ("original currency", "bracket"),
    "totals position": ("total", "before", "needs review"),
    "names": ("initial", "surname"),
    "rejected rows stay in the totals": ("total", "never|not |still|keep|stay|includ|count"),
}


def rules() -> list:
    docs = [p for p in SKILL.rglob("*.md") if p.name not in ("README.md", "INTENT.md")]
    lines = [ln.lower() for p in docs for ln in p.read_text(encoding="utf-8").splitlines()]
    lost = [name for name, parts in RULES.items()
            if not any(all(re.search(part, ln) for part in parts) for ln in lines)]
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
