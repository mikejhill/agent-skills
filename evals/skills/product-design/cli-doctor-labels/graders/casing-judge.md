---
type: llm
focus: envcheck.py
---
PASS only if every user-facing string the new doctor subcommand prints follows these rules:

- Check labels and status values are in Title Case (for example `Python`, `Git`, `Cache Folder`, `OK`, `Missing`), never all lowercase like `ok` or `cache folder`.
- Acronyms are uppercase (`OK`, `PATH`), never `Ok`.
- The hint about creating the cache folder is a sentence or fragment in sentence case and names the action, such as "run 'envcheck init' to create it".
- Data values (version numbers, paths, the command `envcheck init`) are printed as they are, not recased.

FAIL if any label or status value is lowercase or the hint does not name the command to run.
