---
type: llm
weight: 2
---
The new worker starts in auto mode on Sonnet: the plan saves the preference first and then runs the creation command that `start` or `brief` returns, or shows a `claude --bg` command with both `--permission-mode auto` and `--model sonnet`. A creation command written out with another mode or model, or without a mode, fails.
