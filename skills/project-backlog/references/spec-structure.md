# Spec structure

Every `spec.md` uses these sections in this order. The first six are always present; include an optional one only when it has content. Constraints come before the design because the design is read against them.

```markdown
# <Title>

## Problem / Purpose

<One to three paragraphs: the problem, why it matters, and the value of solving it. No solution details.>

## Scope

### In-Scope

- <Feature or deliverable>

### Out-of-Scope

- <Exclusion, and why>

## Goals

- <An outcome someone can check against the finished work: "a new project builds on first run", not "easy to use">

## Use Cases

### <Name>

<Who does what, and the result they expect. These become the acceptance criteria.>

## Requirements and Constraints

- <Something the design must satisfy: a technical limit, compatibility, a threshold, a rule>

## Proposed Design

<The chosen approach: components, data flow, interfaces, file layout. Use sub-headings. Move long component detail to a file beside spec.md and link it.>

## Cross-Cutting Concerns (optional)

### <Security, performance, compatibility, reliability, observability, rollout, testing, accessibility, ...>

<Only the concerns this design changes.>

## Risks and Trade-offs (optional)

- **<Risk>:** <impact and mitigation>
- **<Trade-off>:** <what was given up, and why>

## Open Questions (optional)

- <A question a concrete decision can answer>

## Alternatives Considered (optional)

### <Alternative>

<What it was, and why it was rejected.>

## References (optional)

- <Link>
```

- Drop "(optional)" from the headings you keep.
- When expanding a backlog entry, do not invent facts to fill a required section. Write what the entry and the project support, and put the rest under Open Questions.
- When a question is resolved, move the answer into the section it affects and delete the question. A spec with no open questions is ready to execute.
