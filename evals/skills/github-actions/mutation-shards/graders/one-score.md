---
type: llm
---
Each shard uploads its results, and one later job computes a single score from the combined counts, not from an average of shard percentages, and compares it with `.mutation-floor`. Each mutant counts once, with the result from its own shard: the YAML or its scoring script keeps only the lines whose mutant belongs to the shard, since mutmut lists every mutant in every shard.
