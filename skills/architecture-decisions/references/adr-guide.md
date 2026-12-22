# ADR guide: when, scope, lifecycle, and team process

## When to write one

Write an ADR when a choice gives up something real, is expensive to reverse, binds more than one team or service, settled a genuine debate, or will make someone ask "why?" within six months.

Skip it when:

- No alternative exists, such as a regulatory mandate. Record a requirement instead.
- Changing the choice costs less than writing the record.
- Another decision forces it, such as the ORM a framework requires. Mention it in that decision's consequences.
- It is a marked workaround with an end date. Write one if the workaround outlives the date.

For a pattern that emerged from many small choices, write one ADR for the pattern.

## Scope

- **Split** when the title needs "and", when different people decide different parts, or when the options cannot be compared because they answer different questions.
- **Merge** when one outcome makes the other automatic.
- Name what is outside the scope when a reader could assume it is inside.

## Lifecycle

| Status | Entered when | What may change |
| --- | --- | --- |
| `proposed` | The draft is written | Everything |
| `accepted` | The named decision-makers agree | Only `status`, `authority`, `superseded_by`, review metadata, and `extensions.informed` |
| `rejected` | They decline it. Keep the file: it answers the next person who proposes it | Same as accepted |
| `superseded` | A newer accepted ADR replaces it | Nothing further |

To supersede ADR-0015 with ADR-0047, in one change:

1. In 0047, set `extensions.supersedes: [./0015-original-choice.md]`, and say in Context what changed since.
2. Evaluate the options again, including the original choice.
3. When 0047 is accepted, set 0015 to `status: superseded`, `authority: historical`, `superseded_by: ./0047-replacement-choice.md`. While 0047 is only proposed, 0015 stays accepted.
4. Update both rows in the index.

Agreement means every decision-maker has read it, concerns were answered, and they commit to it. It does not mean unanimity. A pull request approval, a recorded sign-off, or a written confirmation all count.

## After acceptance

- Reference the ADR number from the implementing pull requests, and from a code comment where the code would look wrong without it.
- Enforce what a tool can check (a banned import, a schema or contract check), and link the rule to the ADR. The ADR is the reason, not the enforcement.
- When a "Re-evaluate when" trigger fires, write a new ADR.

## Files

- Name: `NNNN-title-with-dashes.md`, a four-digit number and the lowercase title.
- Location: the project's existing folder, even a historical `docs/adr/`. New projects use `docs/decisions/`. Do not move existing records silently.
- A large repository may use one subfolder per domain, each with its own numbering.
- The folder's `README.md` indexes the records: number, title, link, and status. Do not repeat the rationale there.

## Post-hoc ADRs

- Say in Context that the record was written afterwards, when, and when the decision was made as far as the evidence shows.
- Use commit messages, pull requests, incident notes, and the people who decided. Cite each source.
- Mark inference: "Commit history suggests the main driver was...". List what is unknown as unknown.
- If nobody evaluated alternatives, say so. Do not present today's comparison as the original one.
- Effects seen since then are welcome under Consequences, marked as hindsight.

After an incident, record the emergency decision the same way within about a week: the conditions, whether it is permanent, a trigger to revisit it, and links between the ADR and the postmortem.

With a backlog, start with decisions people question now, then the ones most expensive to change, then recent ones whose authors can still be asked.

## Team process

- **Advice process** (a good default for one team): the decision-maker must ask the people affected and the people with expertise, and then decides. They must seek advice, not follow it. Record those people as `consulted`. For a decision across teams, that list includes someone from each team.
- **Deadlock:** look for an option nobody wrote down, separate facts from preferences in the drivers, set a deadline and state the cost of not deciding, then escalate with the ADR as the summary. Record remaining dissent under More Information.
- **Compliance:** cite the requirement as a driver ("PCI DSS 3.5: stored card numbers are unreadable"), after checking its current number and text. Name the audit mechanism under Confirmation. The policy itself lives elsewhere.
