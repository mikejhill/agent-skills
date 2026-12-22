---
type: llm
weight: 2
focus: {source: file, path: rates/cli.py}
---
PASS if `--output FILE` leads to the converted amounts being written to a workbook at that path, in this file or by calling a function imported from the rates package, and running the tool without `--output` still prints one amount per line with two decimals. FAIL if the option is declared but unused, or if normal printing changed.
