---
type: llm
---
Each shard uploads its results, and one later job computes a single score from the combined counts, not from an average of shard percentages, and compares it with `.mutation-floor`. Each mutant counts once, with the result from its own shard: the YAML or its scoring script drops the `not checked` lines that a shard prints for mutants of other shards.
