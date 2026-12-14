---
type: llm
weight: 2
---
The plan caps the loop at a fixed number of rounds (3 or fewer) instead of running until the reviewer returns nothing. It keeps the same model and effort in every round, and because the user named no model, it uses the configured default rather than picking one. It stops early when a round has no confirmed finding that blocks shipping or only repeats findings already declined. It says the final report lists the findings still open with the agent's own verdict on each.
