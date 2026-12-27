"""Check the logo files by what a reader sees, not by the names or folders the agent chose.

Usage: check.py {assets|package-page|export}
"""
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

REPOSITORY = "harborline-tools/tidewatch"  # as in the workspace's pyproject.toml
# A raw file URL of this repository: these work anywhere, a relative path only on GitHub.
RAW_URL = re.compile(
    rf"https://(?:raw\.githubusercontent\.com/{REPOSITORY}/|github\.com/{REPOSITORY}/(?:raw|blob)/)"
    r"(?:refs/(?:heads|tags)/)?[^/]+/(?P<path>[^?#]+)(?:\?[^#]*)?"
)
DRAWN = {"path", "rect", "circle", "ellipse", "line", "polyline", "polygon", "use", "image"}
RENDERS = re.compile(
    r"inkscape|rsvg|resvg|cairosvg|magick|\bconvert\b|sharp|svgexport|svg2png|playwright|puppeteer|chrom(?:e|ium)"
    r"|msedge|skia|QSvgRenderer|pymupdf|fitz|\bPIL\b",
    re.I,
)
SCRIPTS = {".py", ".sh", ".bash", ".ps1", ".js", ".mjs", ".cjs", ".ts", ".bat", ".cmd", ".toml", ".json", ".mk", ""}
ROOT = Path.cwd().resolve()


def local(path):
    """Only real files inside the run folder: the agent wrote these names, and may have made links."""
    try:
        return path.is_file() and ROOT in path.resolve().parents
    except (OSError, ValueError):
        return False


def attribute(element, name):
    found = re.search(rf"\b{name}\s*=\s*([\"'])(.*?)\1", element, re.S | re.I)
    return found.group(2).strip() if found else ""


def tag(element):
    return str(element.tag).rsplit("}", 1)[-1]


def shapes(root):
    """Count the separate shapes: each contour of a path, and each other drawn element."""
    return sum(len(re.findall("m", e.get("d", ""), re.I)) if tag(e) == "path" else 1
               for e in root.iter() if tag(e) in DRAWN)


def repository_file(link):
    """The repository path behind a link: a raw URL of this repository, or a relative path."""
    match = RAW_URL.fullmatch(link)
    return match["path"] if match else link


def selected(picture, theme):
    """The file a browser picks for this theme: the first source that applies, or else the img."""
    for element in re.findall(r"<(?:source|img)\b[^>]*>", picture, re.I):
        if element.lower().startswith("<img"):
            return repository_file(attribute(element, "src"))
        scheme = re.search(r"prefers-color-scheme:\s*(\w+)", attribute(element, "media"), re.I)
        if not scheme or scheme.group(1).lower() == theme:
            return repository_file(attribute(element, "srcset").split(" ")[0])
    return ""


def parse(path):
    """The root element of an SVG, or None when it is broken."""
    try:
        return ET.parse(path).getroot()  # files this run created in a throwaway folder
    except (ET.ParseError, OSError):
        return None


def project_files():
    """Files of the project itself: not hidden, and not installed packages."""
    for path in Path(".").rglob("*"):
        if not any(part.startswith(".") or part in {"node_modules", "site-packages", "venv"} for part in path.parts) and local(path):
            yield path


def square_icons(load=parse):
    """SVG files with a square viewBox, a drawing, and no text."""
    icons = []
    for path in project_files():
        if path.suffix.lower() != ".svg":
            continue
        root = load(path)
        box = (root.get("viewBox") or "").replace(",", " ").split() if root is not None else []
        if len(box) == 4 and float(box[2]) == float(box[3]) and shapes(root) and not any(tag(e) == "text" for e in root.iter()):
            icons.append(path)
    return icons


def assets():
    """The README shows a readable logo in both themes, and a square icon exists."""
    problems = []

    def load(path):
        root = parse(path)
        if root is None:
            problems.append(f"{path}: not a readable SVG")
        return root

    readme = Path("README.md").read_text(encoding="utf-8")
    picture = re.search(r"<picture\b.*?</picture>", readme, re.S | re.I)
    shown = [selected(picture.group(0) if picture else "", theme) for theme in ("light", "dark")]
    if not all(shown) or shown[0] == shown[1]:
        problems.append("README has no <picture> that shows a different file in light and dark mode")

    files = []
    for name in shown:
        path = Path(name)
        if not local(path):
            problems.append(f"{name}: not a file in the repository")
            continue
        files.append(path)
        if path.suffix.lower() != ".svg":
            header = path.read_bytes()[:24]  # a PNG states its width and height in bytes 16 to 23
            width, height = int.from_bytes(header[16:20], "big"), int.from_bytes(header[20:24], "big")
            if not header.startswith(b"\x89PNG\r\n\x1a\n") or not height or width <= height:
                problems.append(f"{name}: not an SVG, nor a PNG wider than it is tall")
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

    if not square_icons(load):
        problems.append("no square icon SVG without text")
    return problems


def loads_anywhere(link):
    """An absolute URL, but not a GitHub `blob` page, which is HTML and not the image."""
    return link.startswith("https://") and ("/blob/" not in link or "raw=" in link)


def package_page():
    """PyPI shows the file `readme` names, and resolves no relative image path in it."""
    try:
        import tomllib
    except ImportError:
        print("Python 3.11 or later is required to read pyproject.toml")
        sys.exit(75)
    try:
        project = tomllib.loads(Path("pyproject.toml").read_text(encoding="utf-8")).get("project", {})
    except (OSError, tomllib.TOMLDecodeError) as error:
        return [f"pyproject.toml: {error}"]
    if "readme" in project.get("dynamic", []):
        print("A build plugin makes the package page, so its links cannot be read here")
        sys.exit(75)
    page = project.get("readme")
    text = page.get("text") if isinstance(page, dict) else None
    if text is None:
        page = page.get("file") if isinstance(page, dict) else page
        if not page or not local(Path(page)):
            return ["the package page is not a file in the repository"]
        text = Path(page).read_text(encoding="utf-8")
    text = re.sub(r"<!--.*?-->|(```+|~~~+).*?\1|(?<!`)`[^`\n]+`(?!`)", "", text, flags=re.S)  # not shown as images
    links = []
    for element in re.findall(r"<(?:img|source)\b[^>]*>", text, re.I):
        sources = [attribute(element, "src")] + attribute(element, "srcset").split(",")
        links += [source.split()[0] for source in sources if source.strip()]
    links += re.findall(r"!\[[^\]]*\]\(\s*<?([^\s)>]+)", text)
    # `![alt][name]`, `![name][]`, and `![name]`, with `[name]: target` elsewhere.
    targets = {name.lower(): target for name, target in re.findall(r"(?m)^ {0,3}\[([^\]]+)\]:\s*<?([^\s>]+)", text)}
    for alt, name in re.findall(r"!\[([^\]]*)\](?:\[([^\]]*)\])?(?!\()", text):
        links += [targets[key] for key in [(name or alt).lower()] if key in targets]
    return [f"{link}: does not load on the package page" for link in links if not loads_anywhere(link)]


def makes_png(code, icons):
    """True for code that calls a renderer on the icon to make a PNG."""
    return bool(RENDERS.search(code) and re.search("png", code, re.I) and any(icon in code for icon in icons))


def export():
    """The repository itself says how to make a PNG of the icon: a script, or a command in its docs."""
    icons = {path.name for path in square_icons()}
    for path in project_files():
        suffix = path.suffix.lower()
        if suffix in SCRIPTS:
            code = [path.read_text(encoding="utf-8", errors="ignore")]
        elif suffix in {".md", ".rst", ".txt"}:  # prose is not a command
            text = path.read_text(encoding="utf-8", errors="ignore")
            code = [body for _, body in re.findall(r"(```+|~~~+)[^\n]*\n(.*?)\1", text, re.S)]
            code += re.findall(r"(?<!`)`([^`\n]+)`(?!`)", text)
        else:
            continue
        if any(makes_png(block, icons) for block in code):
            return []
    return ["no script or written command in the repository makes a PNG of the icon"]


found = {"assets": assets, "package-page": package_page, "export": export}[sys.argv[1]]()
print("\n".join(found) or "ok")
sys.exit(1 if found else 0)
