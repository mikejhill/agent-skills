# Dependabot

Contents: `dependabot.yml`, then [Auto-merge](#auto-merge): what to tell the user, the workflow, and its rules; then [Branch cleanup](#branch-cleanup), installed with it.

```yaml
# .github/dependabot.yml
version: 2
updates:
  - package-ecosystem: github-actions
    directory: /
    schedule:
      interval: weekly
    commit-message:
      prefix: ci
    groups:
      actions:
        patterns: ["*"]
        update-types: [minor, patch]
    cooldown:
      default-days: 7
```

Add one entry per package ecosystem with `prefix: build` (runtime) and `prefix-development: chore`, grouped by dependency type. Every group takes only minor and patch updates, so each major gets its own PR: in a shared group, one major holds back or breaks all the routine updates. Keep `cooldown` on every entry at 7 days unless the user sets another value. `ci` and `build` commits do not release; a security fix that must ship needs a `fix:` commit.

This file turns on version updates only, although options such as `ignore`, `commit-message`, and groups with `applies-to: security-updates` also shape security PRs. Fix PRs for vulnerable dependencies need the repository settings *Dependabot alerts* and *Dependabot security updates*.

## Auto-merge

Dependabot PRs merge on their own once required checks pass. Semver-major updates wait for a person unless the repository variable `DEPENDABOT_MERGE_MAJORS` is `true`.

Install this as its own workflow file, exactly as shown. It arms auto-merge as soon as the PR opens, and GitHub then merges when the required checks pass, so do not gate arming on CI, move it into `ci.yml`, or make it a reusable `workflow_call` workflow. In the answer, always tell the user:

- The repository must allow auto-merge, and the default branch must require the aggregate CI check.
- Why the check must be required, not only present: auto-merge waits only for required checks, so without one it merges at once, whatever CI says.
- The [branch cleanup](#branch-cleanup) workflow's first run also deletes branches left by earlier Dependabot merges. If the repository already has such branches, get the user's approval before merging that workflow.
- Keep the 7-day `cooldown` on every Dependabot entry, and limit every group, existing ones included, to `update-types: [minor, patch]`.
- The repository settings *Dependabot alerts* and *Dependabot security updates* must be on for vulnerable dependencies to get fix PRs; `dependabot.yml` does not turn them on. Changing them belongs to repository setup.
- When majors are wanted, all three of these: set the repository variable `DEPENDABOT_MERGE_MAJORS` to `true`; the risk, that a breaking major of an action used only by release or deploy jobs passes PR CI and shows only when the next release fails; and that a dry run of the release path on PRs closes that gap only for the actions it runs. Advice to add a dry run does not replace stating the risk.

```yaml
# .github/workflows/dependabot-auto-merge.yml
name: Dependabot auto-merge

# pull_request, not pull_request_target: GitHub blocks pull_request_target by
# default in public repositories. The job holds a write token, so it runs no
# third-party action and never checks out the PR: the decision reads only the
# verified Dependabot commit through the API.
on: pull_request

permissions: {}

concurrency:
  group: dependabot-auto-merge-${{ github.event.pull_request.number }}-${{ github.event.pull_request.head.sha }}
  cancel-in-progress: true

jobs:
  auto-merge:
    if: >-
      github.event.pull_request.user.login == 'dependabot[bot]' &&
      github.event.pull_request.base.ref == github.event.repository.default_branch
    runs-on: ubuntu-latest
    timeout-minutes: 5
    permissions:
      contents: write
      pull-requests: write
    env:
      GH_TOKEN: ${{ github.token }}
      PR_URL: ${{ github.event.pull_request.html_url }}
      PR_NUMBER: ${{ github.event.pull_request.number }}
      HEAD_SHA: ${{ github.event.pull_request.head.sha }}
      # Repository variable: 'true' once CI is strong enough to catch breaking changes.
      MERGE_MAJORS: ${{ vars.DEPENDABOT_MERGE_MAJORS }}
    steps:
      - id: check
        name: Decide
        run: |
          commits=$(gh api "repos/$GITHUB_REPOSITORY/pulls/$PR_NUMBER/commits?per_page=100")
          head=$(gh api "repos/$GITHUB_REPOSITORY/pulls/$PR_NUMBER" --jq .head.sha)
          if [ "$head" != "$HEAD_SHA" ]; then
            echo "Superseded by $head; the run for that commit decides."
            echo "action=none" >> "$GITHUB_OUTPUT"
            exit 0
          fi
          # Exactly one verified Dependabot commit, and it is the head.
          single=$(jq --arg sha "$HEAD_SHA" 'length == 1 and .[0].sha == $sha
            and .[0].author.login == "dependabot[bot]"
            and .[0].commit.verification.verified == true' <<< "$commits")
          # Dependabot ends that commit message with the update list as YAML between
          # "---" and "...". Read the last complete block that starts with
          # updated-dependencies; print nothing when there is none, which disarms.
          # Indirect and security updates often carry no update-type. Then compare the
          # versions in this dependency's own "from X to Y" lines: same first number is
          # minor, else major. Anything but plain numbers stays "null", for a person, and
          # so does every such entry when these lines and the list do not match.
          types=$(jq -r '.[0].commit.message' <<< "$commits" | awk '
            function plain(v) { return v ~ /^[0-9]+(\.[0-9]+)+$/ }
            function first(v) { sub(/\..*/, "", v); return v }
            function value(s) { sub(/^[- ] *[a-z-]+: */, "", s); gsub(/["\047]/, "", s); return s }
            /^---$/ { on = 1; hdr = 0; n = 0; done = 0; next }
            !on && (/^Bumps \[/ || /^Updates `/) && / from [^ ]+ to [^ ]+$/ {
              name = $0
              if (/^Bumps/) { sub(/^Bumps \[/, "", name); sub(/\].*/, "", name) }
              else { sub(/^Updates `/, "", name); sub(/`.*/, "", name) }
              from = $(NF - 2); to = $NF; sub(/\.$/, "", to)
              kind = "null"
              if (plain(from) && plain(to))
                kind = "version-update:semver-" (first(from) == first(to) ? "minor" : "major")
              if ((name, to) in kinds && kinds[name, to] != kind) extra = 1
              kinds[name, to] = kind; lines[name, to]++
              next
            }
            !on { next }
            /^\.\.\.$/ { on = 0; done = hdr && n > 0; next }
            /^updated-dependencies:$/ { hdr = 1; next }
            !hdr { next }
            /^- / { t[++n] = "null"; dep[n] = ver[n] = "" }
            n && /^[- ] *dependency-name:/ { dep[n] = value($0) }
            n && /^[- ] *dependency-version:/ { ver[n] = value($0) }
            n && /^[- ] *update-type:/ { v = value($0); if (v != "") t[n] = v }
            END {
              if (!done) exit
              for (i = 1; i <= n; i++) listed[dep[i], ver[i]]++
              for (key in kinds) if (!listed[key] || lines[key] < listed[key]) extra = 1
              for (i = 1; i <= n; i++) {
                if (t[i] == "null" && !extra && (dep[i], ver[i]) in kinds) t[i] = kinds[dep[i], ver[i]]
                print t[i]
              }
            }')
          # Every dependency must qualify: patch and minor always, majors only where
          # the repository opts in. A dependency whose type is unknown (a commit-SHA
          # bump, a changed version range) keeps the PR for a person.
          eligible=$(jq -R -s --arg majors "$MERGE_MAJORS" '
            split("\n") | map(select(. != "")) | length > 0 and all(.[];
              . == "version-update:semver-patch" or . == "version-update:semver-minor"
              or (. == "version-update:semver-major" and $majors == "true"))' <<< "$types")
          echo "single=$single eligible=$eligible"
          if [ "$single" = true ] && [ "$eligible" = true ]; then
            echo "action=arm" >> "$GITHUB_OUTPUT"
          else
            echo "action=disarm" >> "$GITHUB_OUTPUT"
          fi
      - name: Arm auto-merge
        if: steps.check.outputs.action == 'arm'
        run: gh pr merge --auto --squash --match-head-commit "$HEAD_SHA" "$PR_URL"
      - name: Leave this update for a person
        if: ${{ !cancelled() && steps.check.outputs.action != 'arm' && steps.check.outputs.action != 'none' }}
        run: |
          # Act only for the live head: an older run must not undo a newer decision.
          state=$(gh pr view "$PR_URL" --json headRefOid,autoMergeRequest)
          if [ "$(jq -r .headRefOid <<< "$state")" != "$HEAD_SHA" ]; then
            echo "Superseded; the run for the current head decides."
          elif [ "$(jq '.autoMergeRequest != null' <<< "$state")" = true ]; then
            gh pr merge --disable-auto "$PR_URL"
          fi
```

- Trigger on `pull_request`. GitHub blocks `pull_request_target` by default in public repositories that have no Actions event policy allowing it (enforced since 2026-12-02); such a run fails at startup on every PR, not only Dependabot's. Do not add an event policy to re-allow it: it is a per-repository security setting GitHub advises against. A Dependabot-triggered `pull_request` run gets a read-only token by default; the job's `permissions` raise it to what the merge needs.
- Under `pull_request` the PR's own copy of the workflow runs, so the job that holds the write token runs no action and checks out nothing: a Dependabot PR that bumps an action cannot run that new code with the token. The decision reads only the PR's commits through the API. Do not use `dependabot/fetch-metadata` here; the `Decide` step parses the same metadata from the commit message.
- Only PRs that Dependabot opened against the default branch qualify. The `Decide` step requires exactly one verified Dependabot commit that is the PR head, and judges every dependency in the `updated-dependencies` list Dependabot writes at the end of that commit message, not an aggregate. Dependabot leaves out `update-type` for indirect dependencies and many security fixes. The step then works it out from that dependency's `from X to Y` line, so these fixes merge like any other update. Without two plain version numbers (a commit-SHA bump, a changed version range), or with a missing or incomplete list, the PR waits for a person. `--match-head-commit` arms auto-merge only for the commit that was judged.
- GitHub starts no `pull_request` run while a PR has a merge conflict. Dependabot rebases a conflicted PR itself, which pushes a new head and starts a run. If a PR stays open after its checks pass, comment `@dependabot rebase` on it.
- Runs for the same head commit replace each other. A run whose commit is no longer the live head does nothing, checked again just before it disarms, so an older run or a rerun never undoes the decision for the current head. The last step disarms auto-merge whenever the current head does not qualify, including when the check itself fails.
- Auto-merge is not re-checked at merge time. If someone pushes to an armed Dependabot PR, the run for that push disarms it within seconds, but a required check that finishes first could still merge the push. Avoid pushing to Dependabot PRs; close and recreate them instead.
- GitHub sometimes refuses to arm auto-merge with `GITHUB_TOKEN` for a PR that changes `.github/workflows/`, asking for the `workflow` scope, which that token cannot get. The step then fails and the PR waits for a person. Check the first GitHub Actions update after installing the workflow; if it fails this way, report it rather than adding a user token.
- `--squash` matches this profile's linear history. Use a merge method the repository allows. A required merge queue blocks this workflow: `GITHUB_TOKEN` cannot add PRs to it. Report that instead of installing the workflow.
- Majors, of actions and packages alike, merge only with `DEPENDABOT_MERGE_MAJORS=true`. Set it only after checking that the required checks would catch a breaking change in each ecosystem: tests import and exercise the runtime dependencies, the build or package step runs on PRs, and dev tools are actually invoked. Actions used only by release or deploy jobs are not exercised on a PR, so an opted-in repository needs a PR-time dry run of its release path (build, attest, publish to a test index or with `--dry-run`); without one, a broken release action shows only on the next release. Leave the variable unset where the checks would not catch a break.
- Auto-merge does not wait for checks that are not required. Before adding the workflow, verify the repository allows auto-merge and that a ruleset or branch protection on the default branch requires the aggregate CI check; without a required check, `gh pr merge --auto` merges at once or fails. Repository settings belong to repository setup; report them when missing.
- A merge armed with `GITHUB_TOKEN` starts no workflows, so the default-branch push from a Dependabot merge does not run Release Please, CI, or CodeQL. `ci:` and `build:` commits do not release, and the next push catches up. Do not merge as the release App to avoid that: Dependabot runs cannot read the `main` environment, and a Dependabot secret is readable by every Dependabot run on any branch, which breaks the rule that a shared App key lives only in `main`.

## Branch cleanup

Install this second workflow whenever you install the auto-merge one. The repository setting *Automatically delete head branches* deletes the branch of a PR that a person or a GitHub App merged, but often not of one that auto-merge merged for `GITHUB_TOKEN`.

```yaml
# .github/workflows/dependabot-branch-cleanup.yml
name: Dependabot branch cleanup

# GitHub does not delete the branch of a PR it auto-merged for GITHUB_TOKEN, even
# with "Automatically delete head branches" on, and such a merge starts no
# workflow. So a schedule removes the leftovers.
on:
  schedule:
    - cron: "23 6 * * *"
  workflow_dispatch:

permissions: {}

concurrency:
  group: dependabot-branch-cleanup
  cancel-in-progress: false

jobs:
  cleanup:
    # A manual run can pick any ref; only the default branch's copy may delete.
    if: github.ref == format('refs/heads/{0}', github.event.repository.default_branch)
    runs-on: ubuntu-latest
    timeout-minutes: 10
    permissions:
      contents: write
      pull-requests: read
    env:
      GH_TOKEN: ${{ github.token }}
    steps:
      - name: Delete branches of merged Dependabot PRs
        shell: bash
        run: |
          failed=0
          git init -q "$RUNNER_TEMP/cleanup"
          cd "$RUNNER_TEMP/cleanup"
          gh auth setup-git
          pulls() {
            gh api --paginate -X GET "repos/$GITHUB_REPOSITORY/pulls" -f per_page=100 "$@" --jq '.[]' | jq -s .
          }
          refs=$(gh api --paginate "repos/$GITHUB_REPOSITORY/git/matching-refs/heads/dependabot" \
            --jq '.[] | "\(.object.sha) \(.ref | ltrimstr("refs/heads/"))"')
          while read -r sha branch; do
            [ -n "$branch" ] || continue
            from=$(pulls -f state=all -f head="$GITHUB_REPOSITORY_OWNER:$branch")
            onto=$(pulls -f state=open -f base="$branch")
            # Delete only a branch that still points at the commit Dependabot's PR
            # merged, with no open PR from it or onto it.
            if jq -e --arg sha "$sha" --argjson onto "$onto" '
              ($onto | length) == 0 and all(.[]; .state != "open") and any(.[];
                .merged_at != null and .head.sha == $sha and .user.login == "dependabot[bot]")
              ' <<< "$from" > /dev/null; then
              echo "Deleting $branch ($sha)"
              # The lease refuses the deletion if the branch moved since it was read.
              git push --force-with-lease="refs/heads/$branch:$sha" \
                "$GITHUB_SERVER_URL/$GITHUB_REPOSITORY.git" ":refs/heads/$branch" || failed=1
            else
              echo "Keeping $branch"
            fi
          done <<< "$refs"
          exit "$failed"
```

- Do not replace the schedule with a `pull_request: closed` trigger: a merge made with `GITHUB_TOKEN` starts no workflows. `gh pr merge --auto --delete-branch` does not help either: `gh` skips the deletion when the merge happens later.
- It runs only from the default branch (the job's `if` skips a manual run on another ref), runs no action, and checks out nothing, so no PR code reaches its write token.
- It keeps a branch that someone pushed to after the merge, that has an open PR, or that another open PR targets. Branches of Dependabot PRs closed without merging are not touched.
- A ruleset that restricts deletions on `dependabot/**` makes the run fail. Report that instead of adding a bypass.
