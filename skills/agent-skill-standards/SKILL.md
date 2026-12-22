---
name: agent-skill-standards
description: >-
  Standards for reviewing, judging, and writing skills (SKILL.md folders) and
  other agent context: instruction files, agent definitions, prompt files,
  AGENTS.md, and CLAUDE.md. Use whenever you review, create, revise, or rename
  any of these.
---

# Agent skill standards

Write agent context (skills, instruction files, agent definitions, and prompts) that loads only when needed, says only what an agent would get wrong, and runs in any harness. This file holds the rules every feature type shares. Read the reference for the type you are working on.

## Feature types

Pick the narrowest type that fits.

| Need | Type | Portable form | Read |
| --- | --- | --- | --- |
| On-demand capability or rules for one language, file type, or task, optionally with scripts or references | Skill | `skills/<name>/SKILL.md` | [skills.md](references/skills.md) |
| Rules for every task in one repository | Repository instructions | `AGENTS.md` at the repository root | [repository-instructions.md](references/repository-instructions.md) |
| Rules for all work across repositories | Instruction file | `<name>.instructions.md` | [instructions.md](references/instructions.md) |
| A role with its own context, scope, or tool limits | Agent | `<name>.agent.md` | [agent-definitions.md](references/agent-definitions.md) |
| A short, explicit, user-run task | Prompt | `<name>.prompt.md` | [prompts.md](references/prompts.md) |
| A guaranteed action at a lifecycle event | Hook | Harness configuration, not an instruction set | — |

- Prefer a skill to an instruction file unless the rule applies to all work. Always-on text costs context on every request; a skill costs only its description until it is used.
- Prefer a skill to a prompt. A user-only skill does the same job and can carry files.
- Use a hook, not text, when an action must happen every time. Instructions are advisory; hooks are enforced.

## Workflow

1. **Choose the type** from the table above and read its reference. Apply only the files and checks that type requires; for example, `AGENTS.md` and `CLAUDE.md` have fixed names and no intent file.
2. **Intent first**, where the type has an intent file. For a new feature, write it from the user's ask before anything else, keeping their words for goals and requirements. If one already exists, build from it and leave it unedited. For an existing feature, read the intent file first, then append a log entry after changing the feature. If it has none, a review only reports that it is missing; a revision adds one, built from the user's stated asks and the feature's history, with anything inferred marked `[agent]`. See [readme-and-intent.md](references/readme-and-intent.md).
3. **Name** it ([Naming](#naming)), unless the type has a fixed name.
4. **Write the body**, then the description last (for types that have one), once the body is settled.
5. **Validate** with the [Checklist](#checklist) and the type's own checks. For a skill, also test behavior: [evaluation.md](references/evaluation.md).

To review or refine an existing feature, follow [review.md](references/review.md) instead of starting from step 1.

## Naming

- Lowercase letters, digits, and single hyphens. Two or three words. A skill's name must also equal its folder name.
- The name alone must say which task the feature is for, in words users type. Some harnesses show the model only names, never descriptions, until it opens the file: `csv-cleanup` gets opened, `data-context` does not. There, no description can rescue a vague name.
- Test it: from the name alone, beside the names of the other installed features, an agent must pick this one for three realistic requests and leave it for a near-miss.
- Use a noun phrase for a feature that covers a subject: `go-development`, `release-process`, `api-design`.
- Use verb-object only for a feature that performs one explicit action: `deploy-preview`, `rotate-keys`.
- Do not use gerunds: `managing-secrets` becomes `secret-management`.
- Drop filler such as `helper`, `utils`, `tool`, or `my`.

## Descriptions

Where a harness shows descriptions, the name and description are the only text an agent sees before it decides to load or delegate. It must make that decision immediate.

- Write one to three sentences, aiming for 300 characters or fewer.
- First, say what the feature does or covers, in the nouns users actually type. Put the main use case first, because harnesses shorten or drop descriptions when many features are installed.
- Then add "Use when …" with concrete triggers, including requests that need the feature without naming its subject. Add "Not for …" only when a neighbouring feature could be confused with this one.
- Do not list every capability, market it, or repeat the name.
- Test it: from the name and description alone, an agent must answer yes or no correctly for five realistic requests, including two near-misses that share its vocabulary.

## Writing style

- Write for a capable agent. Include only what it would get wrong without being told: local conventions, surprising facts, and past mistakes. Cut background, motivation, and generic advice.
- Match control to risk. Where several approaches work, state the outcome and the reason. Where a step is fragile or irreversible, give the exact command and order.
- Give one default and when to depart from it, not a menu of options.
- Phrase a rule for the whole task: "run the tests after every edit", not "run the tests". The text is usually read once, near the start.
- Give a rule, and add the reason in a clause when the reason is not obvious. Use plain imperatives. Do not use all-caps MUST, banned-word lists, or personas.
- There is no mandatory section template. Use the sections the task needs.
- Prefer lists, tables, and one sharp example over prose or several examples.
- Do not restate what a formatter, linter, or script enforces. Name the tool instead.
- Keep it harness-neutral. Say "run", "read", or "edit", not harness tool names, slash commands, invocation syntax, or harness paths. If a feature truly needs one harness, say so where users will see it.
- Put the most important rule first. Long files get skimmed, and a harness may keep only the start of a file when it compacts a long conversation.
- Use one term for one thing throughout. State facts that expire, such as versions and limits, only when the task needs them, and say how to check the current value.

## Scope and composition

Each feature must stand alone. A user may install it without any of its neighbours.

- Never name another skill, instruction file, or agent as a dependency or a source of rules. Refer to it by capability instead, for example "follow any standards the user has for Python development".
- Exception: a prompt or instruction file whose only job is to invoke one specific feature, and which is distributed together with it, may name it. Say so in its description and intent file. Skills never take this exception; a skill must work when installed alone.
- Cover only the feature's own subject. Do not set rules for adjacent domains, such as code style, testing, or commit conventions, that other features or user instructions may own. State only what this subject needs on top of them.
- Copy a small piece of shared logic in, rather than linking to a file in another feature's folder.
- Never contradict another always-on file. If two rules collide, fix the source, not the reader.

## Checklist

- [ ] The type is the narrowest that fits.
- [ ] Every line is something a capable agent would otherwise get wrong. Nothing restates a tool, a linter, or another feature's subject.
- [ ] No other feature is named as a dependency or source of rules, except by a prompt or instruction adapter distributed with its target.
- [ ] Name test, unless the name is fixed: three requests and a near-miss are judged correctly from the name alone, among the other installed names.
- [ ] Description test, for types with a description: five requests, including near-misses, are judged correctly from the description alone.
- [ ] Harness-neutral, or the limit is stated where users see it.
- [ ] `npx markdownlint-cli2` passes, if the repository uses it.
- [ ] The intent file, if the type has one, still matches. A new log entry records what changed and why.
- [ ] The type reference's own checks pass.

## References

- [review.md](references/review.md): read when reviewing, judging, or refining an existing feature of any type.
- [skills.md](references/skills.md): read when building or reviewing a skill. Covers layout, metadata, progressive disclosure, paths, scripts, and the checker.
- [evaluation.md](references/evaluation.md): read when testing whether a skill triggers and helps, or when writing its eval cases.
- [metadata.md](references/metadata.md): read when setting a skill's invocation flags, `compatibility`, or harness sidecar files.
- [paths.md](references/paths.md): read when a skill writes files outside the user's working files.
- [scripts.md](references/scripts.md): read when adding or changing a skill script.
- [cli.md](references/cli.md): read when deciding whether a skill needs a CLI, or when a CLI needs config, credentials, subcommands, or more than about 300 lines.
- [instructions.md](references/instructions.md): read when writing an instruction file.
- [agent-definitions.md](references/agent-definitions.md): read when writing an agent definition.
- [prompts.md](references/prompts.md): read when writing a prompt file.
- [repository-instructions.md](references/repository-instructions.md): read when writing `AGENTS.md`, `CLAUDE.md`, or other repository-wide instructions.
- [readme-and-intent.md](references/readme-and-intent.md): read when writing or updating a README or intent file.
