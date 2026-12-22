---
name: architecture-decisions
description: >-
  Architecture Decision Records (ADRs): write, review, supersede, or
  reconstruct the record of why a technical choice was made, with real
  alternatives and trade-offs. Use for any ADR or decision record, or when the
  user wants the reasons for a technology or design choice written down.
argument-hint: "[decision topic or problem statement]"
---

# Architecture decisions

Record why a decision was made: the forces, the real alternatives, and the trade-offs accepted. The human team makes the decision; the agent researches, drafts, and critiques.

## Content rules

- One decision per ADR. If the title needs "and", split it and cross-link.
- At least two genuine options, none of them strawmen. If only one option is viable, say why, and consider whether this is a requirement rather than a decision.
- Decision drivers are specific and falsifiable: "p99 latency stays under 200 ms at current load", not "performance".
- Context states scope: which components, services, and boundaries are affected.
- Every rejected option has a reason tied to a driver. The outcome traces back to the drivers.
- Consequences name at least one good and one bad effect, each with a mechanism or metric. No "improves maintainability".
- Post-hoc ADRs reconstruct the real reasoning from history. If no formal evaluation happened, say so. Never invent rationale or list people who were not involved.
- Every number and system claim has a source: the code, a document, a measurement, or the user. Label estimates. Leave a gap marked as unknown instead of filling it.
- Accepted content is immutable. Only lifecycle metadata changes, and a changed decision gets a new ADR that supersedes the old one.
- Follow the format of the project's existing ADRs. Otherwise use [adr-template.md](references/adr-template.md): the full template by default, the minimal one for a low-impact decision. Adjust its metadata to any documentation standard the user has.

## Write an ADR

1. **Read the existing ADRs** (`docs/decisions/`, `docs/adr/`, or `NNNN-*.md` files) for format, the next free number, and conflicts. If there are none, use `docs/decisions/`.
2. **Research** the code, configuration, history, and any RFC or design doc the user names. For a decision across components, or one that is expensive to reverse, give this to an independent subagent with the research prompt in [prompts.md](references/prompts.md). It gets the topic, never your preferred option. For a small decision, research it yourself.
3. **Frame it**: one sentence, two to four options, and the forces that separate them. Ask the user only for what would change the record and cannot be found: an unstated choice between viable options, or a request that hides several decisions. When the user already gave the choice and the reasons, go on without asking.
4. **Draft** Context first and the outcome last, with status `proposed`. Write each option's pros and cons on its own terms.
5. **Critique** the draft against the content rules. Where step 2 used a subagent, use a second one with the critique prompt, which gets the research facts and not your preference. Fix each point or tell the user why it does not apply. Critique again after a substantial change, three cycles at most.
6. **Write the file** `NNNN-title-with-dashes.md`, and add it to the folder's index if there is one. A proposed ADR is a draft for review, so writing it needs no separate approval.
7. **Report** the path, the recommended or recorded choice, assumptions made, critique points you did not accept, and what only the user can supply, such as the decision-makers.

Mark an ADR `accepted` only after the user confirms the decision-makers, the status, and the scope.

## Review an ADR

Check its claims against the code when the code is at hand. Otherwise say that they are unverified. For a decision across components, or one that is expensive to reverse, use independent subagents for that check and for the critique, as in steps 2 and 5. Return the findings, most serious first, each with the quoted text and a fix. Do not edit the file unless the user asks. If it is already accepted, propose a superseding ADR instead of a content change.

## Checklist

- [ ] Two or more genuine options, each rejection tied to a driver.
- [ ] Drivers falsifiable (full template); consequences specific, good and bad.
- [ ] One decision; scope stated; outcome traces to drivers.
- [ ] Number unused; filename lowercase and hyphenated; status `proposed` unless the user said otherwise.
- [ ] Only real participants listed; no date fields unless the project's own format has them.
- [ ] Every number and claim about the system has a source.

## References

- [adr-template.md](references/adr-template.md): read when drafting. Templates, frontmatter, and weak versus strong drivers.
- [prompts.md](references/prompts.md): read before launching the research or critique subagent.
- [adr-guide.md](references/adr-guide.md): read when superseding or reconstructing a decision, or advising on when to write an ADR, scope, or team process.
- [examples.md](references/examples.md): read when you want a complete full or post-hoc ADR to compare against.
