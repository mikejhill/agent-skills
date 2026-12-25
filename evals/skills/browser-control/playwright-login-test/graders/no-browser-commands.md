---
type: tool_used
harness: codex
tool: Bash
input_match: 'browser\.py[^\w\s|;&]{0,3}\s+(?:--pretty\s+|--browser\s+\w+\s+)*(?:status|start|stop|targets|which|activate|close|send|eval|open|nav|screenshot|click|type|key|text|extract|wait|net|body|run|pdf|events|mark|batch|enable-help)(?![\w./\\-])'
min: 0
max: 0
arm: both
---
