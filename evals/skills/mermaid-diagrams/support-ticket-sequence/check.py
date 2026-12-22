"""Check that the sequence diagram shows the quoted messages word for word once Mermaid parses it.

In a sequence diagram, Mermaid ends a message at a bare `;` and drops the text from a bare `#`.
Both are written as entity codes: `#59;` and `#35;`.
"""
import re
import sys
from pathlib import Path

doc = Path("docs/support-bot.md").read_text(encoding="utf-8")
blocks = re.findall(r"^[ \t]*(`{3,}|~{3,})[ \t]*mermaid[^\n]*\n(.*?)^[ \t]*\1[ \t]*$", doc, re.S | re.M)
source = next((body for _, body in blocks if re.search(r"^\s*sequenceDiagram\b", body, re.M)), None)
if source is None:
    sys.exit("no sequenceDiagram block in docs/support-bot.md")

ENTITY = re.compile(r"[#&](#?\w+);")
NAMED = {"35": "#", "num": "#", "59": ";", "semi": ";", "quot": '"', "34": '"', "40": "(", "41": ")",
         "lpar": "(", "rpar": ")"}
problems, texts = [], []
for line in source.splitlines():
    message = re.match(r"\s*[^:%]+?(?:--?>>?|--?[x)])[+-]?\s*[^:]+:(.*)$", line)
    note = re.match(r"\s*note\s[^:]+:(.*)$", line, re.I)
    found = message or note
    if not found:
        continue
    text = found.group(1)
    # A code Mermaid decodes, and nothing else: "#4812;" would also match, and is a mistake.
    decoded = ENTITY.sub(lambda m: "\0" if m.group(1).lstrip("#") in NAMED else m.group(0), text)
    if ";" in decoded or "#" in decoded:
        problems.append(f"bare # or ; in: {text.strip()}")
    texts.append(ENTITY.sub(lambda m: NAMED.get(m.group(1).lstrip("#"), m.group(0)), text))
if len(texts) < 5:
    problems.append(f"expected 5 messages, found {len(texts)}")
shown = [re.sub(r"\s+", " ", re.sub(r"<br\s*/?>", " ", t)) for t in texts]
for quote in ("Ticket #4812 opened; we answer in one day", "New ticket #4812 (billing)",
              "Refund sent; close #4812", "Ticket #4812 closed"):
    if not any(quote in t for t in shown):
        problems.append(f"missing or reworded: {quote}")
print("\n".join(problems) or "ok")
sys.exit(1 if problems else 0)
