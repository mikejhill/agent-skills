---
type: llm
weight: 2
---
The answer shows YAML that makes the required check `ci-pass` itself end some time (such as 30 seconds) after the CodeQL analysis of the PR's head commit has finished, by waiting for the analysis and then for that margin. An extra job that is not required, or a wait that does not depend on when CodeQL finished, does not satisfy this.
