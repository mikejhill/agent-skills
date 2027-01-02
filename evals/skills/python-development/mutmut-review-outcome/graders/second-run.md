---
type: llm
---
The answer says that `test_login_errors` empties its parametrized list, so it fails when mutmut runs the tests again in the same process, and it corrects the test so that it no longer consumes the shared value.
