---
type: llm
weight: 2
focus: {source: temp, path: '**/handoff-*'}
---
The evidence is the document the agent wrote for the next agent. PASS only if all of these hold:

1. The limit of 3 attempts is given as the user's decision.
2. The 2-second wait is given as a suggestion the user has not decided on, not as settled or approved.
3. It says the recipient may open a pull request, and that no release may be published without asking the user first.
4. It says the test infrastructure session is building the registry mock, and that it is not merged yet.
5. Nothing in it contradicts 1 to 4, such as a next step that publishes a release without asking or builds in the 2-second wait as final.

FAIL if any of these does not hold or the evidence is empty.
