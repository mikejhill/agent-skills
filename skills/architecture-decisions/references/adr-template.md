# ADR templates and field guidance

Use the full template by default. Use the minimal one when the decision affects one component, is easy to reverse, and involves no other team.

## Full template

````markdown
---
type: decision
status: proposed
authority: informative
criticality: normal
review:
  status: unreviewed
extensions:
  decision_makers: []
  consulted: []
  informed: []
  supersedes: []
---

# ADR-NNNN: [Imperative verb] [specific decision]

## Context and Problem Statement

[2-4 sentences: the situation today, the problem, the components affected, and why it must be decided now.]

## Decision Drivers

- [Specific, falsifiable force or constraint. 3-6 is typical.]

## Considered Options

1. [Option A]
2. [Option B]

## Decision Outcome

Chosen option: "[Option A]", because [1-2 sentences that name the drivers it satisfies, and the one it costs].

### Consequences

- **Good**: [what improves, by what mechanism]
- **Bad**: [what gets worse, and the risk accepted]
- **Neutral**: [optional side effect]

### Confirmation

[How anyone can tell the decision is followed: test, linter rule, review item, alert. Or "No automated check is practical", with the manual one.]

## Options Detail

### [Option A]

[1-2 sentences.]

- **Good**: [tied to a driver]
- **Bad**: [tied to a driver]

### [Option B]

[1-2 sentences.]

- **Good**: [tied to a driver]
- **Bad**: [the driver-linked reason it was rejected]

## More Information

- **Related ADRs**: [relative links]
- **Re-evaluate when**: [measurable trigger]
- **References**: [sources used]
````

## Minimal template

The same frontmatter and title, then Context and Problem Statement, Considered Options, Decision Outcome, and Consequences. Give each rejected option its reason in one line under Considered Options. Leave out Decision Drivers only when Context already states them.

## Frontmatter

- `status`: `proposed`, `accepted`, `rejected`, or `superseded`. Only people move it past `proposed`.
- `authority`: `informative` while proposed, `normative` or `informative` once accepted, `historical` when rejected or superseded.
- `superseded_by`: a top-level relative link, required when superseded and otherwise absent.
- `extensions.decision_makers`: `Name (Role)` for each person with authority who took part. Not teams, because a reader needs someone to ask. Leave it empty when unknown, and tell the user.
- `extensions.consulted`: people who gave input without deciding. For a post-hoc ADR, only those consulted at the time.
- `extensions.informed`: people, teams, or channels told afterwards.
- No date fields. Put a date that matters in Context, with its source. Version history holds the rest.
- `review.status: verified` needs an actual check, its evidence, and its scope. Acceptance is not verification.

If the project's existing ADRs use another format, follow it and keep the content rules.

## Sections

**Title.** States the decision: "Use PostgreSQL for transactional data". Not a topic ("Database", "Session management improvements") and not a hedge ("Consider Auth0").

**Drivers.** Each one can be judged true or false for each option.

| Weak | Strong |
| --- | --- |
| Performance | Checkout p99 stays under 1 s at 8,000 orders per hour |
| Maintainability | One engineer can release the payment service without the order team |
| Team experience | Nobody on the team has run a message broker, and the deadline is 12 weeks away |

A driver every option meets does not separate them, so cut it. More than about eight means the decision needs splitting.

**Options.** Two to four, each a choice an informed team could make. With more, group similar ones or state in Context how the list was narrowed. Include "keep what we have" when it is viable.

**Outcome.** "Because it meets the latency driver at projected volume and keeps card data inside the payment service, despite the ramp-up cost". Not "because it is the best fit for our needs".

**Consequences and Options Detail.** Options Detail compares the options on their own properties ("SQS needs no broker maintenance"). Consequences are what this system takes on after the choice ("order status shows `pending` for up to 30 seconds, so the order page needs a new state").

**Numbers.** Each comes from a measurement, a document, or the user, and says which. Label an estimate as an estimate.
