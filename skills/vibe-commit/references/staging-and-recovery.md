# Staging, the Re-Verify Gate, and Recovery

Run `SKILL.md` steps 6-7 after the last staging or recovery edit and before
committing or amending, even for a trailer, and confirm with
`git status --short` that what stays unstaged is intentional.

When the final command uses pathspecs, `--only`, or another option that could
change what `git commit` records, dry-run that command shape after reading the
staged diff: `git commit --dry-run --short -- <path1> <path2>`. The dry run does
not replace the read.

An incidental test report creates no new prerequisite or claim of final-byte
coverage.

## Before staging or retrying

Check the worktree, owner, symbolic ref or detached state, HEAD or unborn
state and index. A matching commit ID alone cannot establish the destination.
If another writer took over, leave their checkout and index alone.

If the user's checkout started detached and remains under your control,
a direct request like "commit this" selects that HEAD unless a different
destination applies. Check for an operation in progress, such as a rebase
or bisect. A temporary HEAD it controls is no default commit target.
Record only the selected changes on a stable detached HEAD without creating
or switching branches. A matching tip or reflog does not select a branch.
Never infer a return destination for isolated work.

On resume inspect the handoff, actual refs, history and files. Verify an
already delivered result without repeating it. If a pending patch needs a
new base, return it for reconciliation, affected checks and review before
committing. When no safe destination is established, preserve the work and
report the tips, obstacle and remaining step. Never force a switch.

Keep unrelated staging intact. If you use a separate index, inspect the
actual candidate in that index through commit. After checking for drift,
reconcile only the committed hunks in the original index.
Verify the retained staged and unstaged patches against the new HEAD.
A path-limited commit can include unstaged bytes from each named file.

## Partial staging: only some hunks of a file

Stage only the in-scope hunks with `git add -p <file>` or
`git apply --cached <patch>`. A split can fail silently, so before committing
run `git diff --cached <file>` to confirm exactly the intended hunks landed and
`git diff <file>` to confirm the rest stayed out; a prose note or `git status`
proves neither.

When a selected change applies only on top of earlier uncommitted work outside
the authorized scope, do not commit that work to make it fit: leave the change
uncommitted and name the split it needs, such as the earlier work first and the
change after it.

## Recovery ladder — least destructive first

Choose just the recovery action needed. Before an amend, verify fold
eligibility again, including refs, sharing and other worktrees. A new local
commit alone proves none of those. To remove a mistakenly committed hunk
from an eligible single-parent HEAD while keeping it locally, restore just
that hunk in the index from the parent with
`git restore --source=HEAD^ --staged -p -- <path>`. Restoring from HEAD
would retain the mistake. Verify both sides and repeat steps 6–7 before
amending. Keep unrelated changes untouched.

HEAD-moving resets require explicit authorization. Check for untracked and
ignored path collisions before any recovery that writes the working tree.

```sh
git restore --staged <file>      # unstage; needs a HEAD
git rm --cached -r -- <path>     # unborn repo (no HEAD), or a path NOT yet in HEAD; on a tracked path this STAGES A DELETION
git reset --soft HEAD~1          # undo the last commit, changes stay staged
git reset --hard <known-base>    # destructive, last resort, UNPUSHED work only, to a SHA you captured and the user confirmed
```

Never force-push a shared branch (see the safety boundary in `SKILL.md`).
## Transient errors are not fatal

A transient `index.lock: Read-only file system`, a momentary permission error,
or a sandbox I/O hiccup is retryable. Retry the same command (escalating
environment permissions if the setup requires it) rather than deleting
`index.lock` by hand or hacking the index — those workarounds can corrupt state.
