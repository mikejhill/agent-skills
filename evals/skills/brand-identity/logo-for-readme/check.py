"""Check the logo files by what a reader sees, not by the names or folders the agent chose."""
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

problems = []
readme = Path("README.md").read_text(encoding="utf-8")
picture = re.search(r"<picture\b.*?</picture>", readme, re.S | re.I)
if not picture or not re.search(r"prefers-color-scheme:\s*dark", picture.group(0), re.I):
    problems.append("README has no <picture> with a dark-mode source")
shown = re.findall(r'(?:src|srcset)\s*=\s*["\']([^"\'\s]+)', picture.group(0) if picture else "", re.I)
if len(set(shown)) < 2:
    problems.append("light and dark modes show the same file")


def tag(element):
    return str(element.tag).rsplit("}", 1)[-1]


def load(path):
    try:
        return ET.parse(path).getroot()  # files this run created in a throwaway folder
    except (ET.ParseError, OSError) as error:
        problems.append(f"{path}: {error}")
        return None


for name in shown:
    path = Path(name.removeprefix("./"))
    if "://" in name:
        problems.append(f"{name}: not a file in the repository")
    elif not path.is_file():
        problems.append(f"{name}: does not exist")
    elif path.suffix.lower() == ".svg":
        root = load(path)
        if root is not None and any(tag(e) == "text" for e in root.iter()):
            if "@font-face" not in path.read_text(encoding="utf-8"):
                problems.append(f"{name}: live <text>, which falls back to each reader's own font")

icons = []
for path in Path(".").rglob("*.svg"):
    if any(part.startswith(".") for part in path.parts):
        continue
    root = load(path)
    box = (root.get("viewBox") or "").replace(",", " ").split() if root is not None else []
    if len(box) == 4 and float(box[2]) == float(box[3]) and not any(tag(e) == "text" for e in root.iter()):
        icons.append(path)
if not icons:
    problems.append("no square icon SVG without text")
print("\n".join(problems) or "ok")
sys.exit(1 if problems else 0)
