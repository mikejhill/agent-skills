# GitHub Actions policy

The target settings, not permission to change them: apply a change only within the user's authorization.

Allow all actions and require every action to be pinned to a full-length commit SHA (*Settings → Actions → General → Actions permissions*). Workflows pin every action literally (`owner/action@<40-hex SHA> # vX.Y.Z`); the setting makes GitHub reject a tag or branch ref, including inside composite actions and called reusable workflows. It does not check local `./` actions, `docker://` images, or the reusable workflow reference itself, and a workflow lockfile also satisfies it. Do not use an allowlist of actions: pinning covers moved or hijacked tags, and an allowlist makes every new action a settings change in each repository.

1. Before turning it on, list every `uses:` in the repository's workflows and local actions, and pin any tag or branch ref in a PR, with the release as a comment. Tell the user why this comes first: once the setting is on, every job with an unpinned action fails at setup. A third-party composite action that uses a tag inside fails too; replace it or pin a release whose own steps are pinned. So does a called reusable workflow from another repository: read its jobs at the pinned commit, since the caller's lockfile does not cover them, and pin a revision whose actions are all SHAs.
2. After that PR merges:

   ```bash
   gh api "repos/$OWNER/$REPO/actions/permissions"   # inspect first
   gh api -X PUT "repos/$OWNER/$REPO/actions/permissions" \
     -F enabled=true -f allowed_actions=all -F sha_pinning_required=true
   gh api "repos/$OWNER/$REPO/actions/permissions" \
     -q '{enabled, allowed_actions, sha_pinning_required}'   # must read true, "all", true
   ```

3. An organization or enterprise policy can override the repository setting. If the read-back differs, report the governing policy instead of claiming the profile.
4. Add no actor policies (*Settings → Actions → Policies*) that limit who may start workflows. Runs the release App starts can be refused at startup ("Actor is not allowed to trigger Actions workflows") even with the App listed, so every automated release stalls until someone dispatches the workflow by hand. The tag rulesets and the environments' branch and tag policies limit who can release instead. To remove one:
   1. List the policies (`gh api "repos/$OWNER/$REPO/actions/policies"`) and GET each id. Act only on a policy this repository owns whose workflow paths name only release workflows. If it also covers other workflows (deploys, end-to-end runs), or comes from an organization or enterprise, report it and decide its scope with the user. If its only rule restricts actors (`restrict_actions_actors`), the policy can go; if it has other rules (such as event restrictions), update it to drop only the actor rule and keep every other rule, condition, and enforcement setting.
   2. Check that the replacement controls cover every release path. Read each affected workflow: its triggers (branch or tag pushes, `workflow_dispatch` on any ref), its privileged jobs, and where each gets credentials. Every job that publishes to a registry or holds a release credential must run in the `main` or a registry environment (a job that only attaches files to a GitHub release on a protected `v*` tag with `GITHUB_TOKEN` needs none), and those environments and the `v*` tag rulesets (creation limited to the release identity, no update or deletion) must be in place as in [github-release-identity.md](github-release-identity.md). If any path escapes them, fix it or stop: in that repository the actor policy may be the only thing limiting releases.
   3. Save each policy's full JSON, show it to the user, and change or delete it only with their agreement; read the list back.
   4. Verify with a new release run the configured release identity starts: the App's bot for an App, the token owner for a PAT. That is its next default-branch push (a merged release PR) or tag push. A release PR update runs only the PR checks, and a rerun of a refused run keeps that run's original actor, so neither proves it. Recover a stalled release by its state: if the tag is missing, merge any pull request to the default branch (as a person or the release identity; a `GITHUB_TOKEN` merge starts no run) so Release Please runs; if the tag exists and the tagged `release.yml` accepts `workflow_dispatch` on tag refs, `gh workflow run release.yml --ref vX.Y.Z`; otherwise ship a new patch release.
