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


DRAWN = {"path", "rect", "circle", "ellipse", "line", "polyline", "polygon", "use", "image"}


def shapes(root):
    """Count the separate shapes: each contour of a path, and each other drawn element."""
    return sum(len(re.findall("m", e.get("d", ""), re.I)) if tag(e) == "path" else 1
               for e in root.iter() if tag(e) in DRAWN)


ROOT = Path.cwd().resolve()


def local(path):
    """Only real files inside the run folder: the agent wrote these names, and may have made links."""
    try:
        return path.is_file() and ROOT in path.resolve().parents
    except (OSError, ValueError):
        return False


files = []
for name in shown:
    path = Path(name)
    if not local(path):
        problems.append(f"{name}: not a file in the repository")
        continue
    files.append(path)
    if path.suffix.lower() != ".svg":
        continue
    root = load(path)
    if root is None:
        continue
    has_text = any(tag(e) == "text" for e in root.iter())
    # "Tidewatch" drawn as shapes needs one per letter at least, plus the icon.
    if not has_text and shapes(root) < 10:
        problems.append(f"{name}: too few shapes to hold an icon and the name")
    if has_text and "@font-face" not in path.read_text(encoding="utf-8"):
        problems.append(f"{name}: live <text>, which falls back to each reader's own font")
if len(files) > 1 and len({f.read_bytes() for f in files}) < 2:
    problems.append("the light and dark files are identical")

icons = []
for path in Path(".").rglob("*.svg"):
    if any(part.startswith(".") for part in path.parts) or not local(path):
        continue
    root = load(path)
    box = (root.get("viewBox") or "").replace(",", " ").split() if root is not None else []
    if len(box) == 4 and float(box[2]) == float(box[3]) and shapes(root) and not any(tag(e) == "text" for e in root.iter()):
        icons.append(path)
if not icons:
    problems.append("no square icon SVG without text")
print("\n".join(problems) or "ok")
sys.exit(1 if problems else 0)
