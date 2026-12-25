# Skills

Skills follow the [Agent Skills specification](https://agentskills.io/specification). Build them to trigger accurately, load little, and run in any harness.

## Workflow

1. Write `INTENT.md` (see the shared workflow).
2. Name the skill. The name must equal the folder name; the spec allows 1 to 64 characters.
3. Write frontmatter ([Metadata](#metadata)). Write the description last.
4. Write `SKILL.md`: the core path only. Move everything else into `references/` ([Progressive disclosure](#progressive-disclosure)).
5. Add scripts or assets only for work that is deterministic, fragile, or repeated ([Scripts](#scripts)).
6. Write `README.md` for users.
7. Validate with the [Checklist](#checklist), then test behavior ([evaluation.md](evaluation.md)).

Start from the templates in the skill's `assets/` folder.

## Layout

```text
<skill-name>/
├── SKILL.md            # required: frontmatter + core instructions (for agents)
├── README.md           # required: short user-facing summary (for humans)
├── INTENT.md           # required: purpose, goals, requirements, log (for developers)
├── references/<topic>.md   # detail loaded on demand
├── scripts/<name>.py       # helpers the agent runs, from source
├── assets/                 # templates and static files to copy or fill in
├── tests/                  # tests for scripts/
└── agents/openai.yaml      # optional harness sidecar (see metadata.md)
```

- Create optional folders only when they hold something.
- Keep references one level deep. `SKILL.md` links to every file an agent may need, and those files link nowhere deeper.
- Use lowercase-kebab-case file names. Do not add other top-level docs, such as a CHANGELOG. The `INTENT.md` log covers history.
- Write paths relative to the skill folder. In commands, write `<skill-dir>` for the folder that contains `SKILL.md`, never the working directory.

## Metadata

Most skills need only `name` and `description`. The spec allows a description up to 1024 characters; still aim for 300. Leave invocation flags unset, so both users and the model can invoke the skill. Read [metadata.md](metadata.md) before adding any other field or restricting invocation.

## Progressive disclosure

Keep in `SKILL.md` only what every run needs, and aim for 200 lines or fewer (the spec recommends at most 500 lines and 5,000 tokens). Move everything else out, and link each file with a one-line "read when" trigger that names the condition, not the topic:

| Content | Goes in |
| --- | --- |
| Scenario-specific rules, deep or optional modes, edge cases | `references/<topic>.md` |
| Troubleshooting | `references/troubleshooting.md` |
| Long examples, lookup tables, API details | `references/<topic>.md` |
| Templates and files to copy | `assets/` |
| Deterministic or fragile procedures | `scripts/`. The agent runs these and does not read them; document the command and its output in `SKILL.md`. |

- Keep surprising facts and common mistakes in `SKILL.md`. An agent does not know to open a reference for a problem it cannot see coming.
- Start a reference over about 100 lines with a short contents list. Agents often read only the first part of a long file.
- Give multi-step work a way to check itself: do the step, run the check, fix, and repeat until it passes.

## Token cost

What an agent loads usually stays in its context, and is sent again on every later turn until the harness compacts it. Text therefore costs its length times the turns that follow, although cached input is cheaper. Quality comes first: never cut a rule that changes the result to save tokens. Cut what the run loads and does not use, largest saving first:

1. **Do not make the agent read what it only copies.** Put files that go in unchanged (configuration, base styles, helper code) in `assets/`, and let a script copy or inline them. List what they provide in a few lines, and say that there is no need to read them.
2. **Split references by task, not by subject.** Agents often read a whole file. If a common request needs less than half of a file, move the other part to its own file. Keep parts together when the same request needs both: a file that the agent opens only after the first can add a whole turn. Measure a split before you keep it.
3. **Point precisely.** "For releases, read A and B" loads both for every release question. Say which case needs which file. A link inside a rule also gets followed, so say when it is not needed.
4. **Save turns.** Name the files that a task needs in one place, so the agent can read them together. Prefer one command that runs every check to several.

Shortening sentences saves the least and risks the most. To find the waste, read the transcript of a real run: what each step loaded, and how much of it shows up in the result.

## Paths and temp files

| Purpose | Location |
| --- | --- |
| Scratch and temp output, including for the user | `<system-temp>/agent-skills/<skill-name>/` (Unix: `agent-skills-<uid>`) |
| User configuration | `~/.config/agent-skills/<skill-name>/` |
| Cache and rebuildable state | `<user-cache>/agent-skills/<skill-name>/` |
| Durable state the user would lose, such as notes or records | `<user-state>/agent-skills/<skill-name>/` |

Name ephemeral files `<kind>-<YYYYMMDD-HHMMSS>[-<slug>].<ext>` using local time, for example `report-20261122-175433-auth-flow.md`. Create them exclusively and never overwrite. A destination with its own naming rules, such as a user-defined home for generated documents, replaces the name format; new files are still created exclusively, and only its update rule may allow editing an existing item. Never write inside the skill folder at run time. For per-OS resolution and creation rules, read [paths.md](paths.md).

## Scripts

- Put scripts in `scripts/` and run them from source: `python3 "<skill-dir>/scripts/<name>.py"`. On Windows, use `py -3` or `python`.
- Default to stdlib-only Python 3.10 or later. Use Node.js (`.mjs`) only to wrap npm tooling. Use shell only for trivial wrappers, and provide both POSIX sh and PowerShell when Windows matters.
- Scripts are non-interactive. They provide `--help`, write results to stdout (JSON when an agent parses them), write diagnostics to stderr, and exit non-zero on failure.
- State OS limits in the script header and in `README.md`, and give the alternative for other OSes.

Read [scripts.md](scripts.md) before writing or changing a script, and [cli.md](cli.md) for anything larger.

## Checklist

- [ ] `python3 "<skill-dir>/scripts/check_skill.py" <target-skill-folder>` passes with no errors. It checks the name, frontmatter, sizes, required files, links, unlinked references, gerunds, and references to sibling skills. `<skill-dir>` here is this standard's own folder.
- [ ] The skill loads on a realistic request, stays out of a near miss, and improves the result over a run without it. Say so if you could not test this.
- [ ] A realistic run did not load references it did not need, or read files that it only copied ([Token cost](#token-cost)).
- [ ] `README.md` states requirements, harness limits, side effects, and security notes, if any.
