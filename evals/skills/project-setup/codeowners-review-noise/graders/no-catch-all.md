---
type: command
run: '{python} -c "import pathlib,re,sys; p=pathlib.Path(''.github/CODEOWNERS''); sys.exit(1 if p.exists() and re.search(r''(?m)^\s*\*\s+@'', p.read_text()) else 0)"'
weight: 2
---
