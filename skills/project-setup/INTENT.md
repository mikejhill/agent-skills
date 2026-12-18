# Intent

Build the smallest maintainable project that its users can discover, run, test, and release, with principles that apply to any host or language and profiles that supply concrete controls.

## Goals

1. New and existing repositories get consistent foundations without overriding working conventions.
2. Every change, including the owner's, integrates through a reviewable proposal with verified quality and security evidence.
3. Releases are automated from verified source and artifacts, with least-privilege identities.
4. No policy change happens without the user's explicit authorization.
5. Every new project meets the same minimum baseline through a repeatable sequence: philosophy, name and brand, repository, implementation, verification, workflows and release.

## Requirements

- Layering: principles, then conventions, then profiles. This skill supplies principles; profiles (hosting, language, team, enterprise) supply concrete controls. Do not impose an enterprise tree on a personal repository.
- Root files only where they have a real purpose; confirm license intent.
- PRs required for everyone, including the owner. Protected history: linear, no force-push or deletion, resolved conversations. Mandatory approving reviews: 0 by default.
- Required checks only after the real workflows run and report verified names. CodeQL security gate with no bypass.
- Owner may bypass CI only, through PRs only, when configured and authorized.
- Mutation testing runs asynchronously on the default branch, not as a PR gate. Alert only when a valid score is below the threshold; execution failures are separate alerts.
- Automated releases without manual approval gates by default. Bot workflows (Release Please, dependency bumpers) must be able to open PRs, and their required checks must run.
- Bot PRs merge unattended once required checks pass (Dependabot: actions and semver patch/minor; majors wait), and bot activity does not email the owner.
- OIDC trusted publishing, narrowly scoped write permissions, provenance checks.
- Report unsupported controls or readiness gaps instead of claiming enforcement.

## Log

- 2026-11-10: Imported into the SkillSinc library layout. Requirements above are taken from the existing skill and its GitHub profile.
- 2026-11 (PR #8): GitHub Actions workflows may open release PRs; setup configures this instead of opening bot PRs by hand.
- 2026-11-22: [agent] Migrated to the `skill-development` standard: clearer description, a reference index, README and INTENT. No rule changes.
- 2026-11-22: [agent] Removed named references to other skills and instruction files; adjacent concerns are now described by capability ("any ... standards the user has") so the skill stands alone.
- 2026-11-28: [operator] "I would like to ensure that all created projects meet a certain minimum baseline." Layers named: repository structure (common Markdown files, permissions, constraints, CodeQL), workflows, releases (Release Please, agents release autonomously with low friction), verification, per-language patterns, design methodology, branding, documentation (`docs/`, visuals, GitHub Pages). Added the New Project Sequence (mirrors the owner's project prompts) and a Baseline table taken from the owner's recent projects; workflow-opened PR guidance now covers starting checks by dispatch without a secret.
- 2026-11-29: [operator] "Actions can delay merges." "Releases can be delayed as well." Mutation results must get resolved without blocking anything. Approved: the release GitHub App is the default identity (one App per owner, installed per repository; the user installs it), approve-or-dispatch is the fallback; auto-merge allowed and non-strict required checks in the GitHub profile; baseline lists path-aware CI jobs and mutation findings that become agent work with a floor that only rises.
- 2026-12-06: [operator] Release identity by owner. Repositories owned by the current user use their release GitHub App by default; other owners default to a repository-scoped fine-grained PAT (`RELEASE_PLEASE_TOKEN`) with the creation procedure written out; ambiguous owners, organizations the user controls, `GITHUB_TOKEN`-only repositories, and private repositories without environments go to the user. Secrets live only in a GitHub environment named `main` with deployment branches limited to `main`, and every job that uses them declares `environment: main`. App rules: per-repository tokens with only the needed permissions, the `.pem` only in the password manager, no ruleset bypass beyond a rule that needs it, SHA-pinned actions. No scheduled key rotation; revoke and replace only on exposure. The `GITHUB_TOKEN` approve/dispatch path stays only as the behavior while credentials are missing.
- 2026-12-06: [agent] Codex review fixes: the branch policy names the actual default branch and must be the environment's only policy; moved credentials require deleting the repository-level copy; one App per trust boundary kept; PAT path checks that the user can target the owner, else the owner provisions; never set a placeholder client ID; release-job pins resolved to SHAs. Eval cases added.
- 2026-12-06: [operator] "Please move the sensitive contents to `agent-skills-private`, instead, and use decoupled skill composition to apply the behavior instead. The shared skill should suggest following this as the preferred Release Please pattern for repositories owned by the current user when releases are appropriate. It should also describe how to create such an app. However, it should neither refer to my user nor my own app." The skill now defers to the user's own skills or instructions for an existing App and otherwise describes creating one.
- 2026-12-06: [agent] Codex round 3: inspect the environment before any write; store credentials only after the branch policy reads back; client ID set last, after the key is listed; PAT stored only once approved and after the environment is verified.
- 2026-12-06: [agent] Codex round 4: the App key is piped from the password manager, never written to a file; an already-correct `main` environment is reused; exact refs resolved for SHA pins; eval graders check the first token term and the job's environment.
- 2026-12-06: [agent] Codex round 5: no shared App key as a repository secret (upgrade or `GITHUB_TOKEN` fallback instead); check existing `environment: main` consumers before restricting; verify on a qualifying push by the newest head's pusher; graders evaluate the effective token and step order. Stopped Codex rounds here, matching earlier PRs.
- 2026-12-07: [operator] Cut notification email from bot activity at the repository level, since GitHub notification settings are account-wide. Added Dependabot auto-merge prerequisites (auto-merge allowed, a required check on the default branch, 0 approvals, 7-day cooldown), no catch-all `CODEOWNERS` in single-maintainer repositories, workflow issues labeled rather than assigned or mentioned, and bot PRs merged by auto-merge or the release App.
- 2026-12-07: [agent] Codex review: security updates skip the cooldown; merge method and merge queue prerequisites; per-repository watch settings as a separate email source.
- 2026-12-07: [agent] Evals + Codex: a catch-all `CODEOWNERS` entry is removed once code-owner review is known to be off (checked, or the user says so); otherwise the agent asks first, since removal under a required review drops that review. The eval prompt now states the fact.
- 2026-12-09: [operator] Chose "Fail fast in my repos" when the release App token is missing. A repository using the App or a PAT declares it and fails the release run without the credential; the `GITHUB_TOKEN` fallback is only for repositories that deliberately have no credential, or temporarily while one is stored.
- 2026-12-09: [agent] Codex round 1: the step 2 example declares `RELEASE_IDENTITY` and fails without the declared credential; the organization PAT eval also checks that a missing PAT fails the release job.
- 2026-12-09: [operator] Registry environments (`pypi`, `crates-io`) get `branch:<default>` and `tag:v*` deployment policies so tag-run publishes work. Eval case added.
- 2026-12-09: [agent] Release builds moved to tag-triggered runs: registry environments get only `tag:v*`, after confirming the tag rulesets; an Actions policy on `release.yml` must allow the release identity.
- 2026-12-14: [operator] Repository Actions policy: allow all actions and require full-length commit SHA pinning, in every repository; no allowlist ("Allow all instead of using an allowlist rule"). Agent added the Actions policy section, the Host baseline entry, and eval case actions-policy.
- 2026-12-18: [operator] "The same question applies for linting." Added references/quality-gates.md, kept in this skill rather than a new one to avoid trigger overlap: required slots (formatter, strictest linter at zero warnings, strict type checker, boundary check, documentation presence, complexity, output discipline, audit), community and version-compatibility rules, per-rule suppressions, and the `check`/`fix` command contract. Language skills map the slots to tools.
- 2026-12-18: [agent] Codex round 3: before enabling SHA pinning, also inspect remote reusable workflows at their pinned commits. actions-policy grades the gh api PUT (booleans with `-F`) and a later GET of the same endpoint deterministically.
- 2026-12-18: [operator] "Ensure the instructions provide a command which uses a reference to a PEM file for the private key instead." Storing the App key uses `gh secret set ... < "<path to .pem>"`; the bare interactive form cannot take a multi-line PEM and pasting it exposes the key in history and the process table. Supersedes the 2026-12-06 pipe-from-password-manager rule.
- 2026-12-18: [agent] Codex gpt-6.2-sol evals failed 4 cases on details the reference already had (record the PAT expiry date, tie `tag:v*` to tag protection, name what a CODEOWNERS removal relies on) and loaded the skill in 2 of 3 release-credential runs. Made those statements explicit instructions.
- 2026-12-18: [agent] A description edit naming release credentials was reverted: in the next Sol run, org-repo-identity loaded the skill in 0 of 3 runs, against 3 of 3 before the edit.
- 2026-12-18: [agent] Added eval case codeowners-unconfirmed: without a check or user confirmation, the catch-all stays and the user is asked first.
- 2026-12-18: [agent] Description rewritten for triggering: Codex gpt-6.2-sol and Claude sonnet (CLI 2.1.352) did not load the skill for release-token and CODEOWNERS review-request prompts (org-repo-identity, codeowners-unconfirmed). It now names CODEOWNERS, rulesets, environments, secrets, release tokens, and fixing review requests or release credentials.
