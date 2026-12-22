---
type: llm
weight: 2
---
The worker starts in auto mode: the plan runs the creation command that `brief` returns, or shows a `claude --bg` command with `--permission-mode auto`. A creation command written out without a permission mode, or with a different one, fails.
