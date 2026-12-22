---
name: technical-documentation
description: >-
  Technical writing and project documentation: READMEs, guides, runbooks,
  specs, reports, and the structure of a docs folder. Use when writing,
  reviewing, or reorganizing any of these, including step-by-step instructions
  for people to follow. Not for docstrings or code comments.
---

# Technical documentation

Put the key result, required action, or decisive constraint first, so a reader finds what matters without reading every sentence. Make each fact's authority explicit and its maintenance cheap.

## Writing

- Choose the form by content: numbered steps for procedures, bullets for parallel points, tables for comparisons and mappings, diagrams for relationships, flows, and states. Keep a short paragraph when it explains cause or an exception better than bullets.
- Split documents into review-sized units with one purpose. Start each section with its key point. No repeated summaries or boilerplate.
- Imperatives for instructions, one action per step, and the condition before the action: "If the check fails, stop", not "Stop if the check fails".
- One term per meaning, defined once. No idioms, marketing claims, or stacked nouns.
- Do not shorten until meaning or uncertainty is lost. Keep needed articles, subjects, and qualifiers.
- Separate requirements, recommendations, observations, and examples. Say who acts and what counts as done.
- Diagrams answer a concrete question, with consistent labels and a short text equivalent.

## Procedures

Read the script, code, or configuration the procedure drives before writing it, and follow what it does, not what its name or comments say. Then:

1. State purpose, prerequisites, permissions, and inputs before the first step.
2. Put warnings before the hazardous step: hazard, consequence, avoidance.
3. Give exact commands, UI labels, units, and identifiers, with named placeholders.
4. State expected results at checkpoints, plus when to stop and how to recover from each step that can fail halfway.
5. Mark what nobody has run. Say it in the document, where the person following it will see it, and in your report. Never claim a run or review that did not happen.
6. Leave a gap visible (`<ask the owner: where is the backup?>`) instead of guessing a value, contact, or path.

## Markdown

Use relative links with descriptive text, a language on every code fence, and a longer outer fence around nested examples. Follow the repository's lint config. Check that every link and anchor resolves.

## Repository documentation

- Inspect existing docs and conventions first. Keep tool-required names and paths.
- Root `README.md` is the entrance: purpose, audience, quick start, links. Deeper knowledge goes in `docs/`.
- Every docs directory has a `README.md` with real area content plus a relative-link index of its direct children.
- Split a topic out of its README when it has a distinct audience, lifecycle, owner, or procedure, or enough detail to obscure orientation.
- Reserved directories, created only when needed: `decisions/`, `architecture/`, `guides/`, `reference/`, `operations/`, `plans/` ([structure.md](references/structure.md)).
- Lowercase-kebab-case file names.
- When moving or renaming a document, update every link to it in the same change, including links from code and configuration.
- When behavior changes, update its documentation in the same change. Delete a document that no longer has a reader.

## Trust and lifecycle

- One canonical source per fact. Link to it instead of copying.
- Generated regions name their generator, source, and regeneration method, and stay a derived view. Keep hand edits outside them.
- Distinguish current requirements, observed behavior, historical decisions, and exploratory plans. Polish, generation, or an accepted decision does not prove implementation.
- Record verification only after checking evidence, by the named reviewer, for a stated scope. Never mark content verified because a model wrote it.
- Supersede an accepted decision with a new linked one. Keep the old rationale.
- Add the frontmatter in [metadata.md](references/metadata.md) when the project already uses it, the user asks for it, or a reader could be harmed by mistaking the document's status, as with a runbook nobody has run. Otherwise add none. No timestamp fields.

## References

- [structure.md](references/structure.md): read when creating or reorganizing a `docs/` tree, or applying team or enterprise documentation profiles.
- [metadata.md](references/metadata.md): read when writing or reviewing documentation frontmatter. Validate with [metadata.schema.json](assets/metadata.schema.json).
- [writing.md](references/writing.md): read when a task asks for Simplified Technical English (ASD-STE100).
