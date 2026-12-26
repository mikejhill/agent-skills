# Review and refine

Judge a feature by what an agent does with it, not by how it reads.

## Procedure

1. Read the whole feature: the main file, every reference, scripts, and the intent file. Its goals and requirements are what you judge it against.
2. Run the type's checker or checklist. For a skill, run `check_skill.py` (see [skills.md](skills.md#checklist)).
3. Test each claim an agent will act on. Open the links, and check versions, flags, and limits against the vendor's current documentation. Read a command or script before running it. Run it only if it changes nothing outside a throwaway fixture; otherwise use its dry run, or report it as not tested. A confident, outdated instruction does more harm than a missing one.
4. Walk through two or three realistic requests, including one the feature should decline. Note where an agent would pick the wrong file, stall, or have to guess.
5. Apply the deletion test to every line: if a capable agent would do the same without it, cut it.
6. Look for what is missing: the mistakes agents make on this task that nothing here prevents.

## What to look for

| Problem | Sign |
| --- | --- |
| Does not load when needed | The name or description lacks the words users type, or another feature claims the same request |
| Loads when not needed | The description covers a broad subject instead of a task |
| Wrong or outdated | A command fails, a flag or limit has changed, or a link is dead |
| Contradiction | Two files, or a rule and its example, disagree |
| Padding | Generic advice, restated tool behavior, or a rule nobody would break |
| Hidden detail | A rule every run needs sits in a reference, or a reference has no "read when" condition |
| Overload | The main file carries modes and edge cases most runs never reach |
| Token waste | A realistic run loads a file and uses little of it, or reads a file that it only copies ([skills.md](skills.md#token-cost)) |
| Coupling | It needs another feature, or sets rules for another subject |
| Unsafe side effect | It writes, sends, deletes, or spends without saying so or asking |

## Report

- Order findings by the harm they cause. For each, quote the text, say what an agent will do wrong because of it, and give the replacement text.
- Separate defects from preferences, and leave out preferences the standards do not cover.
- Say what you tested and what you only read.
- If the feature is sound, say so. Do not invent findings to fill a report.

## Refine

- Fix causes, not instances: change the rule that misled the agent instead of adding an exception beside it.
- Prefer deleting and rewording to adding. A refinement that only grows the feature needs a reason for each addition.
- Keep requirements the operator stated, even when they look redundant. Raise a conflict instead of dropping one.
- Compare behavior before and after the change ([evaluation.md](evaluation.md)), then, if the feature has an intent file, add one log entry that says what changed and why.
