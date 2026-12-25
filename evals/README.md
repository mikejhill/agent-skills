# Evals

Behavioral evals for the library's skills. Each case runs a real agent CLI headless on a realistic prompt and grades the run. Outcome cases are also compared against the same run without the skill. The runner records tokens, turns, and time for every run.

Evals call models under your own Claude Code and Codex logins, so they run locally, not in GitHub CI. CI checks the case files only. Scaffold scripts, `command` graders, and the runner itself execute on your machine with your user rights, outside any agent sandbox: review a branch's `evals/` and skill changes before running it.

## Run

```bash
python evals/run.py --list                          # cases and kinds
python evals/run.py --changed                       # smoke: changed skills, 1 run, with-skill only
python evals/run.py --changed --tier full --allow-unsandboxed   # 3 runs per arm, judge on, slow cases included
python evals/run.py --skill gitignore-standards --harness claude --tier full --update-baseline
```

| Option | Effect |
| --- | --- |
| `--harness claude,codex` | Which CLIs to run (default both; a missing CLI is skipped with exit 2) |
| `--skill`, `--case`, `--changed`, `--tag` | Select cases. `--changed` = skills touched vs `origin/main` or in the worktree; a changed skill with no cases is an error unless `--allow-missing` |
| `--exclude-tag` | Skip tags (default `slow` in the smoke tier, nothing in the full tier). An explicit `--skill`, `--case`, or `--tag` that matches no case is a usage error |
| `--tier smoke` / `full` | Smoke: 1 run, with-arm, no LLM judge. Full: the case's `runs` (default 3) per arm, judge on; outcome cases also run the without-skill arm (see [Scores, tokens, and baselines](#scores-tokens-and-baselines)) |
| `--runs N` | Override runs per arm |
| `--threshold` | Minimum with-skill case score (default 0.8) |
| `--claude-model`, `--codex-model`, `--*-judge-model` | Pin models (defaults: Claude agent and judge `claude-sonnet-5-6`, the latest Sonnet; Codex `gpt-6.2-sol`, the latest Sol; the Codex judge defaults to the Codex agent model) |
| `--jobs N` | Parallel runs per harness (default 3). Claude and Codex also run at the same time, so the default runs up to 6 agents at once. Use `--jobs 1` if a plan's rate limit errors runs |
| `--update-baseline` | Write results to `evals/baseline/<harness>.json` for cases that completed in every arm, passed the threshold, and held or improved on their current baseline (score, fired rate, and tokens within +20%). A run whose results report more than one model writes nothing |
| `--accept` | With `--update-baseline`, also write results below the threshold or the current baseline (the owner accepts a known weakness) |
| `--allow-unsandboxed` | Let Codex run `git_write` cases with `danger-full-access`; without it those runs error |
| `--keep` | Keep temp run directories for debugging, without the temporary CLI homes. Nothing deletes them later, so select a few cases and remove the folders when done. Traces and final messages are saved in `evals/results/` without it |

A run starts only while the scratch drive has at least 5 GB free. Below that, the remaining runs are recorded as errors, so their cases never reach the baseline.

Exit codes: `0` passed, `1` a case regressed or scored below the threshold (unless its accepted baseline was itself below the threshold: then it is reported as `below threshold (known)`), `2` some runs errored (rate limit, auth, isolation) and nothing failed, `3` bad case files or options.

Output goes to `evals/results/<timestamp>/` (ignored by git): `summary.md`, `results.json`, and each run's trace and final message.

### Models

Evals always run on the latest Sonnet (Claude) and the latest Sol (Codex), for the agent and the judge.

- The defaults are full model IDs: `DEFAULT_MODEL` in `evalkit/harness_claude.py` and `evalkit/harness_codex.py`. The CLI's `sonnet` alias can lag behind a release, so do not use it.
- Before a full run, check whether a newer Sonnet or Sol is out. If so, update the default in the same pull request.
- Baselines are kept per model, so a new model starts without one and cannot regress. Compare its scores with the previous model's by hand, re-record every skill, then delete the old model's entries.

### Auth and isolation

| Harness | Isolation | Auth |
| --- | --- | --- |
| Claude Code | Fresh `CLAUDE_CONFIG_DIR` per run: none of your skills, plugins, rules, hooks, settings, or MCP servers load. With-arm copies the skill into it. Claude Code also reads `CLAUDE.md`, `CLAUDE.local.md`, `AGENTS.md`, and `.claude/rules/` from every folder above the working folder, which on Windows includes your home folder (so `~/.claude/CLAUDE.md` and `~/.claude/rules/` would load); the temp config's `claudeMdExcludes` lists each of those files, and a hook saves `SessionStart` and every `InstructionsLoaded` event (one file each, with the target the path resolved to when it loaded). A file outside the run folder, in the run or in any of its judge calls, makes the run an isolation error; no `SessionStart` event or an unreadable event leaves isolation unverified. Either blocks the baseline update. The copied login would also make the CLI download the skills and plugins enabled on your claude.ai account, in the background and so only in some runs; the temp config turns that off (`syncClaudeAiSkills`, `syncClaudeAiPlugins`). Runs inherit no `CLAUDE*` or `ANTHROPIC*` variables except login, endpoint, Git Bash path, and client certificates (`KEEP_ENV` in `harness_claude.py`), because others change behavior: `CLAUDE_CODE_PLUGIN_DIRS`, for example, loads your own plugins. A skill synced from claude.ai or a plugin that is not built in makes the run an isolation error | `CLAUDE_CODE_OAUTH_TOKEN` (`claude setup-token`) or `ANTHROPIC_API_KEY` if set; otherwise your `.credentials.json` is copied in for the run and removed after. On macOS set the token |
| Codex | Fresh `CODEX_HOME` per run with your `auth.json` and only the `model` and `[windows]` settings from your `config.toml` (no MCP servers, plugins, hooks, or notify). The reasoning effort is always `low`, the default of the latest Sol (`REASONING_EFFORT` in `harness_codex.py`), so your personal setting does not change results. The copied login would also give runs the apps connected to your ChatGPT account (Slack, Gmail, Google Drive, GitHub), which Codex enables by default, and download the plugins installed there; the temp config turns both off (`apps = false` and `plugins = false` under `[features]`). A call to any app or MCP server, in the run or in any of its judge calls, makes the run an isolation error and blocks the baseline update. Codex 0.176+ lists skills by name only unless `omit_skill_descriptions = false`; runs keep that default even if you changed it, so Codex trigger cases test the skill's name. The skill goes in the run repo's `.agents/skills/`; your user skills are disabled with `[[skills.config]] enabled = false` entries, because Codex finds your home folder through the OS, not `HOME` | Your ChatGPT login (`auth.json`) |

Every run hides your global and system git config (`GIT_CONFIG_GLOBAL` points at an empty file), so your identity and aliases stay out of traces. Each run also gets its own empty git config file, shared by nothing else. Runs execute in a temp git repo in an opaquely named folder (no skill, case, or arm in the path) under a private `<OS temp>/agent-skills-evals-<uid>/`, or `~/.cache/agent-skills-evals/` on Windows, where Codex's sandbox rejects writable folders under `%TEMP%` (set `EVALS_WORK_ROOT` to change it; on POSIX the runner refuses a root that is a symlink, someone else's, or readable by others). Each run also points `TMPDIR`, `TEMP`, and `TMP` at a `tmp` folder inside its run directory, so files an agent writes to the OS temp directory are discarded with the run (`XDG_DATA_HOME` points at its `data` folder for the same reason). When `actionlint` is not on your PATH, the runner fetches CI's pinned `actionlint-py` with `uv` into `tools/` in the scratch root and puts it on every run's PATH: otherwise agents compile it from Go source in each run, and `uvx` cannot build it inside Codex's Windows sandbox. On Windows, keep `EVALS_WORK_ROOT` inside your user profile, because skills that require a private temp root reject one outside it. Copied credentials are deleted when the run ends, even if it fails. A hard kill (closed terminal, sleep, reboot) skips that, so each run folder records its runner's process id and `--keep` when it is created, and every runner start sweeps run folders whose runner is gone. It removes their login copies (from `claude-config/` and `codex-home/` only, never following links), first saving an unsynced token refresh to your real login when that file has not changed, then removes the folder unless it was kept. Run folders from runners without that record lose only their login copies, once they are a day old. Nothing else in the scratch root is touched, and a file it cannot delete (in use) is reported and retried at the next start; if the CLI refreshed its token in the copy, the new login is saved back to your real file first (only when that file has not changed meanwhile). Parallel runs share one login: while runs are going, the runner checks every 2 seconds whether a run's CLI refreshed its copy and saves the refresh to your real file. It never replaces a copy a running CLI owns, so a run whose own refresh then fails with an auth error is retried once with a fresh copy; the failed attempt's trace stays as `<arm>-<n>.attempt1.*`. With `CLAUDE_CODE_OAUTH_TOKEN` set, Claude runs never refresh at all. Traces and final messages under `evals/results/` are written to a folder only you can read (POSIX). A trigger run that times out before the agent produced anything is an error, not a pass. Claude outcome cases that allow `Bash` run shell commands with your user rights there; Codex runs inside its own sandbox.

## Write a case

```text
evals/skills/<skill>/<case>/
  prompt.md            frontmatter + the user's message
  graders/<name>.md    one grader per file
  workspace/           optional files copied into the run's working directory
  scaffold.py          optional setup script (named by scaffold_script)
```

The layout and grader types follow Claude Code's `claude plugin eval` format. This repository adds `kind`, `network`, `git_write`, `invoke`, `scaffold_script`, `workspace/`, the grader key `harness`, and the `command` grader.

`prompt.md` frontmatter:

| Key | Default | Meaning |
| --- | --- | --- |
| `kind` | required | `trigger` (the skill should load), `no-trigger` (a near miss it should stay out of), or `outcome` (graded on the result) |
| `runs` | 3 | Runs per arm in the full tier |
| `max_turns` | 10 | Agent turn cap |
| `timeout_seconds` | 300 | Wall-clock cap per run. An outcome run that hits it is an error; a trigger or no-trigger run is still graded (the skill either loaded or not), with no token count. Codex has no turn cap, so this is its only limit. Processes left running from the run folder are killed |
| `allowed_tools` | `[]` | Claude tool names to pre-approve; others are denied. Codex always runs `workspace-write` in the disposable run folder |
| `network` | `false` | Allow web access (Claude `WebFetch`/`WebSearch`; Codex sandbox network) |
| `git_write` | `false` | The case commits or rewrites history. Codex keeps `.git` read-only under `workspace-write`, so these cases need `--allow-unsandboxed` and run Codex with `danger-full-access` (in the run folder, with your user rights) |
| `invoke` | `false` | Outcome cases only: start the with-skill message with an explicit call (`/name` in Claude Code, `$name` in Codex). The without-skill arm gets the plain message. Needed for a skill with `disable-model-invocation: true`. The Fired column shows `-`, because the call itself puts the skill in the message |
| `scaffold_script` | none | A `.py` in the case folder, run in the workdir before the agent |
| `tags` | `[]` | Selection tags; `slow` is skipped by default |

Grader types (frontmatter `type`; optional `weight`, and `arm: both` or `with-only`, and `harness: claude` or `codex` to use a grader under one harness only):

| Type | Options | Passes when |
| --- | --- | --- |
| `tool_used` | `tool`, `input_match`, `min`, `max` | The tool was called between `min` (default 1) and `max` times with input matching the regex. `tool: Skill` checks that a skill loaded (Codex: its `SKILL.md` reads showed at least a quarter of the lines under its level-2 (`##`) sections; a peek at the frontmatter and intro to decide whether the skill applies does not count) |
| `regex` | `pattern`, `flags`, `match`, `target` | Pattern found in `last_message` (default), `trace`, `files`, `{source: file, path: x}`, or `{source: temp, path: '**/x-*'}` (the one file matching a glob in the run's temp folder; none or several count as empty). `match: not_contains` or `count:N` |
| `file_exists` | `path`, `exists` | A file created during the run matches the glob |
| `command` | `run`, `timeout_seconds` | The shell command exits 0 in the workdir. Placeholders: `{python}`, `{case_dir}`, `{repo}`. The runner needs only the standard library; a grader script that imports more (the workflow graders need PyYAML: `python -m pip install pyyaml`) says so and exits 75 when it is missing. Exit 75 means the grader could not reach a verdict (a missing dependency, a failed network lookup): the runner records a grader error and leaves it unscored. Graders must read the agent's output, never execute it |
| `llm` | `focus` | A judge votes PASS on the rubric (the file body) in 2 of 3 votes. Full tier only; no majority makes the run an error. For an `.html` file focus, scripts and styles are stripped first |

Rules the CI checks enforce:

- Every skill with cases has at least one `trigger` and one `no-trigger` case. A skill with `disable-model-invocation: true` has `no-trigger` cases and may have `outcome` cases with `invoke: true`.
- Regexes (`pattern`, `input_match`) must compile; a bad one fails case loading, before any model call.
- Prompts never contain the skill's name; write them the way a user would ask.
- Trigger cases carry a `tool_used: Skill` grader for their skill; no-trigger cases use `min: 0`, `max: 0`, `arm: both`.
- Every case has a grader that is scored under each harness.
- Frontmatter uses the YAML subset the runner parses (single-quote regexes).

A no-trigger case can fail on Codex because the skill's name alone looks relevant. Codex shows no descriptions, so reading `SKILL.md` is how it finds out that the skill does not apply. When traces show that it reads the skill, sets it aside, and does the task normally, add `harness: claude` to the load check and grade the result under Codex with `harness: codex` graders (did it write a handoff file, or use the skill's layout?). The Fired column still shows the loads. If Codex follows the skill, or loads it for unrelated requests, fix the skill or its name instead.

Codex at low effort often answers a question from its general knowledge without opening any file. A trigger or outcome case should ask for something that needs the skill, such as exact commands or a written file. Don't tell the agent to open nothing: it may apply that to the skill file too.

Prefer deterministic graders. Add an `llm` grader only for quality that code cannot check.

## Scores, tokens, and baselines

- A case whose graders all need the judge is run but not graded in the smoke tier.
- A run's score is the weighted fraction of its scored graders that passed; a case's score is the mean over runs.
- In the full tier, only `outcome` cases run the without-skill arm. Without the skill installed, a trigger case always scores 0 and a no-trigger case always scores 1, so those runs would only cost time; their W/out, Δ, and Δ tokens columns show `-`. Each selected skill with no outcome case still gets one without-skill run per harness (on a trigger case where one is selected) to check isolation: the skill must not load. The check is unscored (no graders or judge); it relies on the adapter's isolation evidence, which is kept even when the run also fails for another reason. A leak in any without-skill run, a with-skill run that read your own skill folders, or a selected skill with no without-skill run that finished cleanly (each errored, was skipped, timed out, or left no completed trace), shows in the summary as a fixed message (details stay in `results.json`), makes the run exit 2, and makes `--update-baseline` skip that harness. These single-arm cases score every grader, including the `tool_used: Skill` check.
- For outcome cases, `tool_used: Skill` graders are reported but not scored, so the with and without arms stay comparable; Δ is the with-arm score minus the without-arm score.
- Tokens are the median of input (including cached) plus output per run. Δ tokens shows what the skill costs or saves.
- `evals/baseline/<harness>.json` keeps the last accepted results per model, case, and tier. A run regresses when a case's score drops by more than 0.34, its fired rate moves the wrong way by more than 0.34, or its median tokens grow by more than 50%. A different model than the baseline's never counts as a regression. Neither does a Codex baseline recorded at another reasoning effort, or before efforts were recorded: each Codex entry stores its `effort`.

## Workflow

1. Change a skill and add or update its cases in the same pull request.
2. Before merging, run `python evals/run.py --changed --tier full --allow-unsandboxed` locally for both harnesses (the flag is for Codex `git_write` cases).
3. Put the summary table in the pull request, and commit the baseline with `--update-baseline` when results hold or improve.
4. A regression blocks the merge until it is fixed or the owner accepts it (`--update-baseline --accept`).
5. After a model (see [Models](#models)) or CLI upgrade, run the whole suite at the smoke tier, then the full tier on anything that moved.
