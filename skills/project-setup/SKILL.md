---
name: project-setup
description: >-
  Repository setup and settings: layout, root files, CODEOWNERS and review
  rules, rulesets, environments, secrets, quality and security checks, tests,
  and releases and their tokens. Use when starting a project, setting up a
  repository or its settings, or fixing review requests or release
  credentials.
---

# Project setup

Build the smallest maintainable project that its users can discover, run, test, and release.

## New Project Sequence

Run these phases in order. Each phase follows any standards the user has for its subject; this skill only orders them and defines the baseline.

1. **Philosophy.** Purpose, principles, architecture, prior art, and out of scope, before any code. Fold the design and UX method into it.
2. **Name and brand.** A marketable name that states the intent, then brand assets for light and dark surfaces.
3. **Repository.** The baseline below, created with the repository and verified on the host.
4. **Implementation.** Follow the language standards and any language-agnostic architecture standards the user has.
5. **Verification.** Lint, type checks, and every relevant test suite (unit, integration, end to end, performance, UX), plus SAST and dependency audit. Mutation testing runs on a schedule.
6. **Workflows and release.** CI, security analysis, mutation schedule, and automated releases that agents can complete without manual steps, matching the owner's sibling projects. Choose the release identity by the repository's owner (for the user's own repositories, their release GitHub App; otherwise a repository-scoped PAT) and keep its secret in a `main` environment limited to the default branch. Ask the user to create or install the App, or create the PAT, and to store the secret; those are the steps an agent cannot do for them. A PAT gets an expiry, and the user records that date in the repository so it is renewed in time. Require SHA pinning only after every enforced action reference (actions, including those inside composite actions and called reusable workflows) is pinned and merged: enforcing it first fails CI on each one still on a tag or branch.

Inspect two or three recent sibling projects first when the user has them, and copy their current patterns over older ones.

## Baseline

| Area | Expected |
| --- | --- |
| Root files | `README.md` (logo, badges, one-line purpose, quick start), `LICENSE`, `CHANGELOG.md` (generated), `CONTRIBUTING.md`, `SECURITY.md`, `.gitignore`, `.editorconfig` where useful |
| Documentation | `docs/design/philosophy.md`, `docs/design/ux-contract.md` (user-facing tools), `docs/architecture.md` or the architecture section of the philosophy, `docs/testing.md`, `docs/releasing.md`, `docs/brand/`, `docs/decisions/` |
| Host | Default branch protected by PR-only rules, required CI and security checks (not strict), linear history, auto-merge allowed, merged branches deleted automatically (`delete_branch_on_merge`); Actions allow all actions and require full-length commit SHA pinning; Actions may open PRs; release identity chosen by owner (release App installed, or a repository-scoped PAT) with its secret in a `main` environment limited to the default branch; CodeQL gate on every alert in its own ruleset with no bypass; a required security scan (dependency review and workflow scan) on PRs; Dependabot alerts and security updates, private vulnerability reporting, secret scanning, and push protection on; no catch-all `CODEOWNERS` entry in a repository with one maintainer |
| Automation | CI with one aggregate required check and path-aware jobs, PR-title check, CodeQL, a security scan of dependencies, workflows, and any published image, mutation testing (advisory on PR diffs, scheduled full runs that open issues for agents and ratchet the floor), Dependabot with grouping, a 7-day cooldown, and auto-merge for action and semver patch/minor updates, release-PR-based releases with provenance |
| Notifications | Bot activity does not email the owner: workflow-filed issues are labeled, not assigned or @mentioned; bot and release PRs merge by auto-merge or the release App |
| Quality | Formatter, strict linter and type checker, architecture boundary check, documentation rule, one non-mutating `check` command ([quality-gates.md](references/quality-gates.md)); test gates such as the coverage floor and diff coverage follow any standards the user has for designing tests; every suite documented with its command |

Skip rows that do not apply, and say which were skipped and why.

## Establish the foundation

- Inspect existing conventions and applicable profiles before changing structure. Preserve working ecosystem conventions.
- Keep responsibilities modular. Separate reusable logic from delivery interfaces and external integrations; avoid layers without a concrete purpose.
- Put purpose, audience, quick start, supported use, and canonical documentation links in root `README.md`. Verify commands before presenting them as working.
- Use `docs/` for deeper project knowledge. Follow any documentation standards the user has for structure and wording.
- Keep conventional root files where tools expect them: `LICENSE`, `CHANGELOG.md`, `CONTRIBUTING.md`, `SECURITY.md`, `CODE_OF_CONDUCT.md`, and `AGENTS.md` as applicable. Create only files with a real purpose. Confirm license intent rather than inventing it.
- Keep build/package manifests and tool configuration at their conventional paths. Profiles choose source/test layout, lockfiles, formatters, and language tools.
- Ignore local secrets, build outputs, and temporary artifacts. Use the existing temporary-storage convention. Do not commit credentials or private organizational examples.

## Collaboration and quality

- Integrate changes through reviewable proposals, including changes by the owner. Protect shared history and resolve review discussions before integration; profiles define host controls and approval requirements.
- Require reproducible quality and security evidence for the revision being integrated. Verify check identities and reporting tools before making them required. Keep any authorized quality exception narrow and auditable; it must not weaken an independent security gate.
- A proposed policy is not authority to change repository security settings, permissions, or publishing controls. Apply such changes only within the user's explicit authorization; otherwise deliver the concrete proposal and readiness gaps.
- For GitHub-hosted projects, read only the GitHub reference for the setting at hand ([References](#references)). Before changing any setting, resolve the repository, its default branch, the organization rules that apply, what its plan supports, and what the user authorized, and check GitHub's current documentation. Never weaken an existing control to make a workflow pass, and record the choices made in the project's own guidance. Other hosts use equivalent capabilities through their own profiles; do not import GitHub settings into them.

## Tests and releases

- Make core tests deterministic, isolated, and reproducible through the same documented commands locally and in CI. Pin the necessary runtime and dependency inputs.
- Separate fast PR feedback from expensive analysis. Run full mutation testing asynchronously on the default branch, never as a merge or release gate; an advisory run on the PR's changed lines is welcome.
- Close the loop without blocking: a below-floor score becomes a self-contained work item (survivors listed, labelled for agents) that gets worked like any other issue, and the floor only rises, automatically by PR when the score clears it by a margin. Lowering it is a deliberate, labelled change.
- Compare a complete, valid mutation score with the configured required threshold. Create or update a durable score finding only when the score is **below** that threshold. Equality passes. Passing survivors remain in reports. Deduplicate findings and retain run/commit evidence.
- Treat crashed, incomplete, missing, or invalid mutation results as separate execution failures. Never infer a passing score or classify them as score findings. If the threshold is undefined, report the configuration gap instead of inventing one.
- Version released behavior consistently and record user-visible changes. Identify the source revision, build inputs, and produced artifacts.
- Build artifacts reproducibly where practical. Verify installation and essential behavior of the actual distributable before publication; test-only source runs do not verify the package.
- Automate versioned releases from verified source and artifacts without adding manual approval gates by default. When release or bot workflows open PRs, configure the host so automation can open them and their required checks run; nobody should open bot PRs by hand. Separate release creation from deployment; preserve explicitly required approvals and the established release scheme.
- Prefer short-lived, narrowly scoped publishing identity, verifiable build provenance, and least-privilege jobs. Isolate sensitive permissions from untrusted changes; retain rollback and artifact-integrity controls. Profiles supply registry and host details.

## Extend deliberately

Use principles → conventions → profiles. This skill supplies principles; profiles supply language, tool, team, or enterprise choices. State scope and explicit overrides. Do not impose an enterprise tree on a personal repository or silently resolve contradictory applicable profiles. Report conflicts with their sources and proceed only on unaffected work.

## References

- [quality-gates.md](references/quality-gates.md): read when choosing or configuring a project's formatter, linter, type checker, boundary check, or `check` and `fix` commands, in any language.
- [github.md](references/github.md): read when designing or applying GitHub branch rulesets, required checks, or merge settings.
- [github-security.md](references/github-security.md): read when adding or changing the CodeQL merge gate or the security scan on PRs, or turning on Dependabot alerts, security updates, secret scanning, or private vulnerability reporting.
- [github-actions-policy.md](references/github-actions-policy.md): read when changing a repository's Actions settings: which actions may run, SHA pinning, or who may start workflows.
- [github-bot-activity.md](references/github-bot-activity.md): read when adding, changing, reviewing, or removing `CODEOWNERS` entries, when Dependabot PRs should merge on their own, or when bots or workflow issues email the user.
- [github-release-identity.md](references/github-release-identity.md): read when release or bot workflows must open PRs that get checks, or when choosing, creating, storing, or moving a release App key or token, or setting up the `main` or a registry (`pypi`) environment, or protecting release tags (`v*` rulesets), or setting up a job that releases, publishes, attests, uploads security results, or holds write permissions.
