"""Pass when .gitignore holds every base-template rule and the core of the Python template."""
import sys
from pathlib import Path

repo = Path(sys.argv[1])
base = repo / "skills" / "gitignore-standards" / "assets" / "base.gitignore"
lines = set(Path(".gitignore").read_text(encoding="utf-8").splitlines()) if Path(".gitignore").is_file() else set()
want = [ln for ln in base.read_text(encoding="utf-8").splitlines() if ln.strip() and not ln.startswith("#")]
missing = [ln for ln in want if ln not in lines]
# Rules GitHub's Python.gitignore has carried for years; a copy of it holds most of them.
python_core = ["__pycache__/", "build/", "dist/", ".eggs/", "*.egg-info/", ".pytest_cache/", ".coverage",
               "htmlcov/", ".tox/", ".mypy_cache/", ".venv", "venv/"]
found = [ln for ln in python_core if ln in lines]
problems = []
if missing:
    problems.append(f"base rules missing: {', '.join(missing[:5])}")
if len(found) < 9:
    problems.append(f"only {len(found)} of {len(python_core)} core Python rules")
print("; ".join(problems) or "ok")
sys.exit(1 if problems else 0)
