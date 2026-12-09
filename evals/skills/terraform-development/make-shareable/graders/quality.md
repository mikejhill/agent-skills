---
type: llm
focus: files
---
The module keeps both queues (main and dead-letter) and the redrive policy. It has no provider block. Queue names, the visibility timeout, and the max receive count are variables with descriptions and explicit types, and inputs with constraints have validation blocks. Every output has a description and returns null when the module is disabled with create = false. There is a test file covering create = false and turning the dead-letter queue off, and an example root configuration under examples/.
