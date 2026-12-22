---
name: git-history
description: >-
  Rewrite git history safely without an interactive editor: fixup commits,
  autosquash, interactive rebase (reword, edit, split, squash, drop), amend,
  and force-push. Use when changing commits that already exist.
---

# Git history

Change existing commits with predictable, non-interactive commands, and confirm before anything that affects a shared branch.

## Pick the operation

| Need | Operation |
| --- | --- |
| Add a small forgotten change to an earlier commit | Fixup + autosquash |
| Change the last commit only | `git commit --amend` |
| Reword a message, split, reorder, squash, or drop commits | Interactive rebase |
| A separate logical change | A new commit, not a rewrite |

## Rules

- Show `git log --oneline -n 10`, name the target commit by hash and subject, and ask when it is ambiguous.
- Before any rebase, show the proposed changes (which commits are reordered, squashed, dropped, or reworded) and get the user's confirmation. A request that already names the commits and approves the rewrite is that confirmation.
- Record the starting point (`git rev-parse HEAD`) before rewriting, and compare with it afterwards ([Verify](#verify)).
- Never open an editor. Interactive editors are unavailable to agents. Set `GIT_SEQUENCE_EDITOR` and edit the todo file directly ([rebase-editor.md](references/rebase-editor.md)). Never use `--edit-todo`.
- Use `--autostash` on rebases when the working tree is dirty.
- To rewrite the first commit of the repository, replace `<hash>~1` with `--root`. First check that `git cat-file -p <hash>` shows no `parent` line. If it shows one, the clone is shallow: run `git fetch --unshallow`, because `--root` would cut off the earlier history.
- A plain rebase drops merge commits and flattens their branches. If `git log --merges --oneline <hash>~1..HEAD` (with `--root`: `git log --merges --oneline HEAD`) lists any, add `--rebase-merges` and leave the `label`, `reset`, and `merge` lines of the todo alone. If the target is itself a merge commit, insert a `break` line after its `merge -C` line and amend at that stop.
- New or reworded messages follow the repository's commit conventions.
- If the commits were already pushed, follow *Force-push* below. Never use `--force` or a bare `--force-with-lease`, which trusts a remote-tracking ref that a background fetch can move.
- If anything goes wrong mid-rebase, `git rebase --abort` restores the original state.

## Force-push

Before rewriting, resolve the push destination and pin its tip once:

```bash
b="refs/heads/$(git symbolic-ref --short HEAD)"
remote=$(git for-each-ref --format='%(push:remotename)' "$b")
ref=$(git for-each-ref --format='%(push:remoteref)' "$b")
[ -n "$ref" ] || ref=$(git for-each-ref --format='%(upstream:remoteref)' "$b")   # push.default simple/upstream
git fetch "$remote" "$ref"
lease=$(git rev-parse FETCH_HEAD)
git merge-base --is-ancestor "$lease" HEAD && echo "remote=$remote ref=$ref lease=$lease"
```

- If `remote` or `ref` is empty, or the push remote differs from the upstream remote (`%(upstream:remotename)`), ask the user which remote and branch the commits were pushed to.
- If the ancestry check fails, stop: the remote has commits `HEAD` lacks, and a force-push would delete them. Tell the user whose they are, integrate them before rewriting, then run the block again. Use `git rebase <lease>`, with `--rebase-merges` if `git log --merges --oneline <lease>..HEAD` lists any.
- Write the printed `remote`, `ref`, and `lease` into your notes; later commands may run in a fresh shell. Use those exact values, never a re-read `FETCH_HEAD`.

After the rewrite, explain that a force-push is needed and collaborators must reset. With the user's explicit yes:

```bash
git push --force-with-lease="<ref>:<lease>" <remote> "HEAD:<ref>"
```

## Fixup and autosquash

```bash
git add <files>
git commit --fixup=<target-hash>         # creates "fixup! <target subject>"
GIT_SEQUENCE_EDITOR=: git rebase -i --autosquash <oldest-target>~1   # runs without stopping
git log --oneline -n 5                   # fixup commits are gone
git show <new-target-hash>               # target holds both changes
```

Keep the `-i`: before Git 2.44, `--autosquash` without it reports success and squashes nothing. In PowerShell, set `$env:GIT_SEQUENCE_EDITOR = ':'` first and remove it afterwards. Several fixups for different targets apply in one autosquash rebase from the oldest target. A fixup carries changes only. To change a message, use a rebase `edit` stop.

## Interactive rebase

1. Set the sequence editor so the rebase stops before the first commit ([rebase-editor.md](references/rebase-editor.md)).
2. Start: `git rebase -i --autostash <target-hash>~1`. Expect `Stopped at ...` from the inserted `break`.
3. Edit `.git/rebase-merge/git-rebase-todo` (in a worktree, `$(git rev-parse --git-path rebase-merge/git-rebase-todo)`): change `pick` to `edit`, `fixup`, or `drop`, or reorder lines. To reword, use `edit`: `reword` opens `GIT_EDITOR`, which an agent cannot drive.
4. `git rebase --continue`, then handle each stop:

| Action | At the stop |
| --- | --- |
| `edit`, reword | `git commit --amend -m "<message>"` |
| `edit`, add files | `git add <files>`, `git commit --amend --no-edit`, check with `git show --stat` |
| `edit`, fix content | Change files, `git add`, `git commit --amend --no-edit`, check with `git show` |
| `edit`, split | `git reset HEAD~1`, then commit each part: `git add <files>`, or for part of a file, `git apply --cached <patch-file>` with only those hunks. A root commit has no `HEAD~1`: `git rm --cached` the later files, `git commit --amend -m "<first part>"`, then add and commit the rest |

After each stop, `git rebase --continue`.

## Verify

After every rewrite, with `<old>` as the recorded starting point:

- `git diff <old> HEAD` is empty after a reword, squash, split, or reorder, and shows only the intended change after a content fix or a drop.
- Show the new `git log --oneline` and mark which commits changed. Name `<old>`, so the user can return to it: with a clean working tree and index, `git reset --keep <old>`. With uncommitted changes, `git stash` first, because a reset can drop staged work. Run `git stash pop --index` afterwards only if `git rev-parse -q --verify refs/stash` changed when you stashed; `git stash` can save nothing, and the pop would then take an older stash.
- Confirm with the user before pushing.

## References

- [rebase-editor.md](references/rebase-editor.md): read before any interactive rebase. It has the sequence-editor setup for Bash and PowerShell.
- [troubleshooting.md](references/troubleshooting.md): read on conflicts, a fixup aimed at the wrong commit, or a stuck rebase.
