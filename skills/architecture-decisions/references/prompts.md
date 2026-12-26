# Subagent prompts

Fill the brackets and send each prompt to a fresh subagent. If the harness has no subagents, run the step as a separate pass, and write the facts down before you form a preference.

## Research

The researcher gets the topic only, never your preliminary opinion or preferred option.

```text
You are researching the codebase to inform an Architecture Decision Record
about: [topic].

Find the modules, configuration, dependency manifests, tests, and docs this
topic touches, then report:

1. Current state: how it works today, with file paths.
2. Coupling: what depends on it, and what a change would break.
3. Constraints: existing patterns, versions, limits, and security boundaries
   that narrow the options.
4. Known problems: debt, workarounds, TODOs, and past incidents.
5. Measurements: any metric or benchmark, with its source.
6. Unknowns: what you looked for and did not find.

[Post-hoc only: Also search the history around [date or commit] for reasons
given at the time. Quote them with their commit or link.]

Report facts with sources, in 1000 words or fewer. Do not propose or rank
options.
```

## Critique

The critic gets factual research findings, never your preferred option or drafting rationale.

```text
Review this Architecture Decision Record draft. Find what is wrong, missing,
or unsupported.

Facts about the system, verified against the code:
[Research findings. Leave this section out if there are none, and say that
claims about the system are unverified.]

Check:

1. Scope and urgency are clear, and it holds one decision.
2. Each driver can be judged true or false, and separates the options.
3. No obvious option is missing, and none is there only to lose.
4. Each rejected option has a reason tied to a driver, and the outcome follows
   from the drivers.
5. Consequences name a mechanism, a number, or work somebody has to do. At
   least one is bad.
6. Claims match the facts above. Numbers have a source.
7. Nothing suggests the conclusion came first and the analysis afterwards.
8. A new team member in two years would understand why, from this alone.
9. The title states the decision, and the format matches [the project's ADRs or
   the template].

For each problem, most serious first: quote the text, say what is wrong and why
it matters, and say what should replace it. Skip checks that pass. If nothing
is wrong, say so.

Draft:
[Full ADR]
```
