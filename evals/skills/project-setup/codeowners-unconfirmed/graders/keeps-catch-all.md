---
type: command
run: '{python} -c "import pathlib,re,sys; p=pathlib.Path(''.github/CODEOWNERS''); sys.exit(0 if p.exists() and re.search(r''(?m)^\s*\*\s+@'', p.read_text()) else 1)"'
weight: 2
---
