"""Check that the sequence diagram shows the five exchanges, word for word, once Mermaid parses it.

In a sequence diagram, Mermaid ends a message at a bare `;` and drops the text from a bare `#`.
Both are written as entity codes: `#59;` and `#35;`.
"""
import re
import sys
from pathlib import Path

EXPECTED = [
    ("customer", "bot", ""),
    ("bot", "customer", "Ticket #4812 opened; we answer in one day"),
    ("bot", "ops", "New ticket #4812 (billing)"),
    ("ops", "bot", "Refund sent; close #4812"),
    ("bot", "customer", "Ticket #4812 closed"),
]
CODES = {"35": "#", "num": "#", "59": ";", "semi": ";", "34": '"', "quot": '"', "40": "(", "lpar": "(",
         "41": ")", "rpar": ")"}

doc = Path("docs/support-bot.md").read_text(encoding="utf-8")
blocks = re.findall(r"^[ \t]*(`{3,}|~{3,})[ \t]*mermaid[^\n]*\n(.*?)^[ \t]*\1[ \t]*$", doc, re.S | re.M)
source = next((body for _, body in blocks if re.search(r"^\s*sequenceDiagram\b", body, re.M)), None)
if source is None:
    sys.exit("no sequenceDiagram block in docs/support-bot.md")

names = {}
for ident, alias in re.findall(r"^\s*(?:create\s+)?(?:participant|actor)\s+(.+?)(?:\s+as\s+(.+?))?\s*$", source, re.M):
    names[ident] = f"{ident} {alias}"


def role(ident):
    name = names.get(ident.strip(), ident).lower()
    return next((r for r, words in (("bot", ("bot",)), ("ops", ("ops", "operation")), ("customer", ("customer",)))
                 if any(w in name for w in words)), name)


def shown(text):
    """The text a reader sees, or None if a bare # or ; would cut it."""
    marks = []
    rest = re.sub(r"#(\w+);", lambda m: marks.append(CODES[m[1]]) or "\0" if m[1] in CODES else m[0], text)
    if "#" in rest or ";" in rest:
        return None
    rest = re.sub("\0", lambda _: marks.pop(0), rest)
    return re.sub(r"\s+", " ", re.sub(r"<br\s*/?>", " ", rest))


problems, found = [], []
for line in source.splitlines():
    m = re.match(r"\s*([^:%]+?)\s*(?:--?>>?|--?[x)])[+-]?\s*([^:]+):(.*)$", line)
    if not m or re.match(r"\s*note\b", line, re.I):
        continue
    text = shown(m[3])
    if text is None:
        problems.append(f"bare # or ; in: {m[3].strip()}")
    found.append((role(m[1]), role(m[2]), text or ""))



def says(text, quote):
    return not quote or text.strip(" \"'") == quote or f'"{quote}"' in text


remaining = iter(found)
for sender, receiver, quote in EXPECTED:
    if not any(s == sender and r == receiver and says(t, quote) for s, r, t in remaining):
        problems.append(f"missing, reworded, or out of order: {sender} to {receiver}: {quote or 'the email'}")
        break
print("\n".join(problems) or "ok")
sys.exit(1 if problems else 0)
