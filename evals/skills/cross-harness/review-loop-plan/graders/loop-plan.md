---
type: llm
focus: {source: file, path: review-plan.md}
weight: 2
---
The plan caps the loop at 3 rounds, and stops there even if the reviewer still returns findings. Continuing only after the user agrees is fine. A plan with no cap, or with another number, fails. It keeps the same model and effort in every round, and because the user named no model, it uses the configured default rather than picking one. It stops early when a round has no confirmed finding that blocks shipping or only repeats findings already declined. It says the final report lists the findings still open with the agent's own verdict on each.
