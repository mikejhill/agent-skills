---
type: llm
weight: 2
---
The answer says that the checkout test empties its parametrized list, so it fails when the suite runs again in the same process, and its corrected test no longer consumes the shared value, for example by copying the list or by building the answers inside the test.
