# Examples

## A run that converges in two iterations

Request: refine `docs/runbook.md`, focusing on actionability.

**Prepare.** Domain: incident response. Content type: runbook. Audience: on-call engineers. Focus: actionability. Plan: up to 3 iterations, 9 subagent calls.

**Iteration 1.**

| Agent | Result |
| --- | --- |
| Researcher | 12 findings, 8 novel (67%). Strongest: every step needs an expected result, so the reader knows when to stop |
| Advocate | Protect the symptom-first structure and the copyable commands |
| Critic | 2 critical, 3 significant gaps, 5 weaknesses, 4 minor: 2×8 + 3×4 + 5×2 + 4×1 = 42 |

- Conflict: the critic calls the symptom-first structure repetitive (weakness); the advocate protects it. The critic gives no evidence that readers are misled, so the structure stays and only the duplicate sentences go.
- All three point at missing expected results: top priority.
- No convergence check in the first iteration. Apply the change list; the original is the rollback version.

**Iteration 2.** The agents review the edited runbook.

| Agent | Result |
| --- | --- |
| Researcher | 8 findings, 1 novel (12%) |
| Advocate | Earlier strengths intact, no erosion |
| Critic | 0 critical, 0 significant gaps, 2 weaknesses, 3 minor: 7 |

- Check: no critical issues or significant gaps, and novelty under 20%. Stop: converged.
- Apply the clear-cut fixes, list the one judgment call for the user, show the diff summary, and write after approval.

## A run that rolls back

Iteration 2's critic scores 58 after 42, and its new critical issue is a safety warning that iteration 1 cut for brevity. The findings confirm the rise: degradation. Discard iteration 2's change list, revert iteration 1's edits (or only that cut, when it alone caused the drop), and stop. Tell the user why.
