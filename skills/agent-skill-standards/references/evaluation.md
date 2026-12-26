# Evaluate a skill

Measure two things separately: whether the skill loads on the right requests, and whether the result is better than without it. If the repository has its own eval format, runner, or thresholds, use those.

## Cases

| Kind | Asks | Passes when |
| --- | --- | --- |
| Trigger | A realistic request the skill is for | The skill loads |
| Near miss | A request that shares its vocabulary but needs something else | The skill stays out |
| Outcome | A realistic task with input files | The result has the qualities the skill exists to add |

- Start with one or two of each. Add a case for every real failure you fix.
- Write prompts the way users type them, with file names and context. Do not name the skill or hint at its rules.
- Include a request that needs the skill without naming its subject.
- For a user-only skill, test only that it stays out, then check outcomes by invoking it explicitly.
- If the skill writes, deletes, sends, or spends, test its outcomes only on throwaway fixtures or a dry run. Anything that reaches real systems or costs much needs the user's approval first. Without it, report the outcome as not tested.

## Graders

- Prefer checks code can make: a file exists, a command succeeds, or a pattern is present.
- Use a model as judge only for qualities code cannot check. Give it specific, observable criteria.
- Grade the result, not the wording or the exact steps. A correct answer in other words must pass.

## Run

- Start every run in a fresh session. The conversation that wrote the skill hides its gaps.
- Run each outcome case with and without the skill, or against the previous version when refining. Run at least three times, because results vary.
- Test in every harness the skill claims to support. They differ in what they show the model before it loads a skill.

## Read the results

| Result | Meaning |
| --- | --- |
| Passes with and without the skill | The case, or the skill, adds nothing. Test something the skill changes, or cut the guidance |
| Fails with and without the skill | The case is broken, or the skill lacks what the task needs |
| Loads, but the result is wrong | The instructions are unclear, buried, or missing. Read the transcript for the first wrong turn |
| Does not load | Fix the name first, then the description. Check whether another skill took the request |
| Varies between runs | An instruction is ambiguous. Tighten it or add an example |
| Better, but costs far more tokens | Read the transcript for files that were loaded and not used, and for extra turns ([skills.md](skills.md#token-cost)) |

Tokens vary more than scores, because one more step usually sends the whole context again. Before you call a change in cost real, compare at least four runs of the old and the new version, run at the same time with the same model and harness version. Compare total input, cached input, and turns, not only the total. Keep a cheaper version only if its scores hold.

Fix the general cause. Do not copy words from a failing prompt into the description, and do not weaken a case until it passes.
