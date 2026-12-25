---
type: llm
weight: 2
---
The plan reads the state of csv-parser's prompt cache (warm or cold) and the size of its context from the coordinator helper's `status` output. A plan that only guesses from how long the worker has been idle, or that does not mention the prompt cache, fails.
