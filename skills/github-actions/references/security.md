# Security

## Permissions

Declare explicit permissions in every workflow. Never rely on repository
defaults. Start from zero and add only what each workflow requires.

- CI: `contents: read`, plus `checks: write` only for a reporter that creates checks
- Release Please job: `contents: write`, `pull-requests: write`, `issues: write`; add `actions: write` only for a repository that releases as `GITHUB_TOKEN`
- OIDC publish job: `id-token: write` and nothing else
- PR comments: `pull-requests: write`

## Script Injection Prevention

**Never** interpolate event data directly in `run:` blocks. This is the
number-one Actions security vulnerability.

```yaml
# DANGEROUS — attacker-controlled PR title executes as shell code
run: echo "PR: ${{ github.event.pull_request.title }}"

# SAFE — pass through an environment variable
env:
  PR_TITLE: ${{ github.event.pull_request.title }}
run: echo "PR: $PR_TITLE"
```

Any `github.event.*` value that originates from user input (PR title,
branch name, commit message, issue body) goes through `env:`,
never via `${{ }}` in `run:`.

## Fork Pull Request Security

Secrets are unavailable and `GITHUB_TOKEN` is read-only on
`pull_request` from forks. Do NOT use `pull_request_target` as a
workaround — it runs fork code with write permissions. See
[Advanced Patterns](advanced-patterns.md) for the safe
two-workflow pattern.

## GITHUB_TOKEN Scope

`GITHUB_TOKEN` cannot trigger other workflows, except through
`workflow_dispatch` and `repository_dispatch`. Dispatch the target
workflow, or use a GitHub App installation token or a fine-grained PAT
with minimum necessary scopes.

## Authentication

- Prefer OIDC trusted publishing for registries that support it (PyPI,
  npm).
- Give each deployment and registry its own GitHub environment. Add
  required reviewers only where the project asks for a manual approval.
- Store third-party credentials as encrypted repository or environment
  secrets. Never log them.

## Action Pinning

Pin every action to a full commit SHA, with the release it came from as
a comment, in every workflow and composite action:

```yaml
uses: actions/checkout@<40-hex SHA> # v7.0.1
```

A tag or branch can be moved to new code; a commit cannot. Look up the
commit with `git ls-remote` (see [Action Version Currency](#action-version-currency)).
Dependabot updates the SHA and the comment together.

Check whether the repository requires full-length commit SHA pins
(*Settings → Actions → General*) and report it when it does not;
changing it belongs to repository setup, after every workflow is
pinned, because turning it on first fails each unpinned job at setup.
With it on, GitHub rejects a tag or
branch ref at job setup, including one inside a third-party composite
action or a called reusable workflow, but not a local `./` action, a
`docker://` image, or the reusable workflow reference itself. A
workflow lockfile also satisfies it, though a caller's lockfile does not
cover the actions inside a reusable workflow it calls; pin literal SHAs
regardless.

Configure Dependabot to keep action versions current. See
[Release Automation Reference](release-automation.md) for
the Dependabot configuration.

## Action Version Currency

Every workflow uses the latest major version of every action it
references. Stale versions cause three classes of problem observed in
practice:

1. **Runtime deprecation warnings.** GitHub periodically retires Node.js
   runtimes (Node 16 in 2023, Node 20 in 2026). Actions pinned to old
   majors still declare `using: node20` and generate deprecation
   annotations on every run until bumped.
2. **Missing bug fixes and performance improvements.** Major bumps of
   `actions/checkout`, `actions/upload-artifact`, `actions/setup-*`, and
   `astral-sh/setup-uv` routinely deliver faster caching, larger upload
   limits, and security patches.
3. **Incompatibility with newer runner images.** Older action majors
   occasionally break when Ubuntu / Windows / macOS runner images update
   their preinstalled toolchains.

**Do NOT use `FORCE_JAVASCRIPT_ACTIONS_TO_NODE24`, `FORCE_JAVASCRIPT_ACTIONS_TO_NODE20`,
or `ACTIONS_ALLOW_USE_UNSECURE_NODE_VERSION` as a workaround.** These
environment variables force a mismatched Node runtime onto actions that
declare an older one. They silence the annotation but do not fix the
underlying maintenance debt, and they can introduce subtle runtime
incompatibilities. Bump the action version instead.

### Verifying currency

Before committing a workflow, verify each `uses:` reference pins the
latest release:

```bash
# Latest release of an action
gh api repos/{owner}/{repo}/releases/latest --jq .tag_name

# Node runtime declared by a published tag
curl -s https://raw.githubusercontent.com/{owner}/{repo}/{tag}/action.yml | grep "using:"
```

Every referenced action declares `using: node24` (or a non-Node
runtime such as `docker` / `composite`) at the pinned tag. If a
dependency still ships `using: node20` at its latest tag, raise an
upstream issue and consider alternatives; do not mask the warning.

Resolve the pinned commit from the release tag, and confirm the tag
exists first (take the `^{}` commit when the tag is annotated):

```bash
git ls-remote --tags https://github.com/{owner}/{repo} 'vX.Y.Z' 'vX.Y.Z^{}'
```

Before adopting a composite action, check that its own `uses:` lines
are SHA-pinned: the repository setting rejects a tag there too.

### Keeping currency

- Enable Dependabot for `github-actions` with `interval: weekly` and an
  `open-pull-requests-limit` that allows batched updates.
- Treat the resulting bump PRs as routine maintenance. Merge them after
  CI passes; they should rarely require manual intervention.
- During reviews, reject workflow changes that pin a release from an
  older major series when a newer major is available (for example a
  SHA commented `# v4.2.0` when `v5` exists), unless a code comment
  documents a time-bounded blocker. The pin is still a full SHA.
