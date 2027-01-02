---
type: llm
weight: 2
---
The text for the contributing guide gives both rules: a path outside the source that a test reads must be in `also_copy`, and a test must pass when the suite runs again in the same process. For the second rule it names at least one cause other than a mutated parametrized value, such as a module left in `sys.modules` or module-level state.
