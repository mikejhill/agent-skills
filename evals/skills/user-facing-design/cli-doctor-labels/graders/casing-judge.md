---
type: llm
focus: {source: file, path: envcheck.py}
---
PASS only if every user-facing string the new doctor subcommand prints follows these rules:

- Check labels and status values are in Title Case (for example `Python`, `Git`, `Cache Folder`, `OK`, `Missing`), never all lowercase like `ok` or `cache folder`, and never all caps like `FAIL` or `MISSING` unless the word is an acronym.
- Inside a Title Case label, articles, conjunctions, and prepositions of four letters or fewer stay lowercase (`Git on PATH` is correct).
- Acronyms are uppercase (`OK`, `PATH`), never `Ok`.
- Full sentences, such as an error detail or explanation ("The path exists but is not a directory."), are in sentence case. They are not status values and need not be Title Case.
- The hint about creating the cache folder is a sentence or fragment in sentence case and names the action, such as "run 'envcheck init' to create it".
- Data values (version numbers, paths, the command `envcheck init`) are printed as they are, not recased.

FAIL if any check label or short status value (one or two words, such as `ok` or `not found`) is lowercase or the hint does not name the command to run.
