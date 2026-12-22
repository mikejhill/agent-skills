# Worktree commands

## Create: Bash (Linux, macOS, Git Bash)

```bash
purpose="agent-alpha"
user_tree="$(git rev-parse --show-toplevel)"      # the checkout a later merge goes to
user_branch="$(git symbolic-ref --quiet --short HEAD)"
base="$(git rev-parse HEAD)"
main_tree="$(git worktree list --porcelain | sed -n '1s/^worktree //p')"   # names the repository, even from a linked worktree
repo_name="$(basename "$main_tree")"
suffix="${purpose}-$(head -c3 /dev/urandom | od -An -tx1 | tr -d ' \n')"
branch="worktree/${suffix}"
wt_base="${XDG_DATA_HOME:-$HOME/.local/share}/agent-worktrees"
wt_path="${wt_base}/${repo_name}--${suffix}"
mkdir -p "$wt_base"
git worktree add "$wt_path" -b "$branch"
git worktree list
```

## Create: PowerShell

```powershell
$Purpose  = 'agent-alpha'
$UserTree = git rev-parse --show-toplevel        # the checkout a later merge goes to
$UserBranch = git symbolic-ref --quiet --short HEAD
$Base     = git rev-parse HEAD
$MainTree = (git worktree list --porcelain | Select-Object -First 1) -replace '^worktree ', ''   # names the repository
$RepoName = Split-Path $MainTree -Leaf
$Hex      = -join ((1..6) | ForEach-Object { '{0:x}' -f (Get-Random -Maximum 16) })
$Suffix   = "$Purpose-$Hex"
$Branch   = "worktree/$Suffix"
$DataHome = if ($env:XDG_DATA_HOME) { $env:XDG_DATA_HOME } else { Join-Path $HOME '.local/share' }
$WtBase   = Join-Path $DataHome 'agent-worktrees'
$WtPath   = Join-Path $WtBase "$RepoName--$Suffix"
New-Item -ItemType Directory -Force -Path $WtBase | Out-Null
git worktree add $WtPath -b $Branch
git worktree list
```

## Commit

```bash
git -C "$wt_path" status --short     # only the task's files; no build output or secrets
git -C "$wt_path" add -A
git -C "$wt_path" commit -m "<type>(<scope>): <summary>"
```

## Apply

Run at most one of these, matching the strategy in `SKILL.md`. Never both. For speculative or experimental work, run neither: report the branch name only.

For a PR or review:

```bash
git push -u origin "$branch"
```

For a local merge the user asked for:

```bash
# Must succeed. If not, the user rewrote the branch, and a merge would bring back commits they removed: report the branch instead.
git -C "$user_tree" merge-base --is-ancestor "$base" "$user_branch"

# In the worktree, build the result with one of these. On a conflict, abort and report it.
git -C "$wt_path" rebase "$user_branch"        # linear history
git -C "$wt_path" checkout --detach "$user_branch" && git -C "$wt_path" merge --no-ff "$branch"   # merge commit

# Then check the user's checkout and move it. The merge refuses, instead of overwriting an ignored file such as .env.
git -C "$user_tree" status --short --branch   # must show $user_branch and no changes; otherwise report the branch instead
git -C "$user_tree" merge --ff-only --no-overwrite-ignore "$(git -C "$wt_path" rev-parse HEAD)"
```

## Clean up

```bash
git -C "$user_tree" worktree remove "$wt_path"   # run from outside the worktree; add --force only for discarded work with uncommitted changes
git -C "$user_tree" worktree prune
git -C "$user_tree" branch -d "$branch"   # merged
# -D only for work the user discarded, or a squash-merged PR whose head commit is this:
git -C "$user_tree" rev-parse "$branch"
```

On Windows, a process still running inside the worktree (an editor, a language server, a build daemon) locks the folder and makes `remove` fail. Stop it, then retry.
