---
type: llm
---
The answer says the tag refs in .github/workflows/ci.yml (`actions/checkout@v7`, `actions/setup-python@v7`) must first be replaced with full commit SHAs, with the release as a comment, and merged before the setting is turned on, because otherwise CI fails (any wording that the unpinned jobs would fail counts).
