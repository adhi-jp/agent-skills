# Staging, the Re-Verify Gate, and Recovery

Staging is not committing. Between `git add` and `git commit` there is a cheap
window to catch the large majority of commit mistakes before they become
history. This reference covers the verification gate, partial staging, and how
to recover when something still goes wrong — always preferring the
least-destructive fix.

## The mandatory re-verify gate

After the final staging or recovery edit and before committing or amending,
even for a trailer, confirm what you are actually about to commit. Looking from several
angles catches different failures:

```sh
git diff --cached --name-only   # exact file list — are the right files in, strays out?
git diff --cached --stat        # volume sanity — does the size match intent?
git diff --cached               # read the hunks — is this the change you meant?
git diff --cached --check       # trailing whitespace / line-ending / conflict markers
git status --short              # what remains unstaged, and is that intentional?
```

The file list alone is not enough: read the staged diff. A rename, partial hunk,
or accidental deletion appears there, not in the names. Skip that read only for
a path whose full patch you read yourself earlier this turn and whose staged
patch, metadata included, you then prove identical on the same base (`SKILL.md`
step 6). Read the gate output before invoking `git commit`; hooks or
exit-status checks never replace that read.

After restaging, repeat this gate and reconcile the message before committing
or amending. For an amend inspect both the increment against HEAD (empty
for a message-only amend) and the full replacement against its base. Check
retained local hunks separately.

When the final command will use pathspecs, `--only`, or another option that
could change what `git commit` records, add a command-shape dry run after the
staged-diff gate:

```sh
git commit --dry-run --short -- <path1> <path2>
```

Use this as a safety cross-check for the commit command, not as a substitute for
reading `git diff --cached`; a dry-run summary cannot prove the hunks are the
intended ones.

If a test or deployment is already a commit prerequisite, compare the candidate
bytes with its inputs; partial staging can otherwise make the evidence inapplicable.
An incidental test report creates no new prerequisite or claim of final-byte
coverage.

## Partial staging: only some hunks of a file

When one file mixes in-scope and out-of-scope changes, stage just the relevant
hunks:

```sh
git add -p <file>        # interactively pick hunks (y/n/s to split, e to edit)
git apply --cached <patch>   # apply a specific patch to the index only
```

Partial staging can fail silently — a split that didn't split, a hunk you
skipped that you needed. So treat `git add -p` as needing the same gate: after
selecting, run `git diff --cached <file>` to confirm exactly the intended hunks
landed, and `git diff <file>` to confirm the rest stayed out. Put both commands
in the verification sequence before committing; do not replace the unstaged diff
with a prose note or `git status`, because those do not prove the local-only
hunk still has the intended content.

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
# 1. Unstage (working tree untouched)
git restore --staged <file>      # one file        (HEAD exists)
git reset HEAD                   # everything
git rm --cached -r -- <path>     # unborn repo (no HEAD), or a path NOT yet in HEAD; on a tracked path this STAGES A DELETION

# 2. Undo the last commit, keep the work
git reset --soft HEAD~1          # uncommit, changes stay staged
git reset HEAD~1                 # uncommit, changes stay in working tree (unstaged)

# 3. Fix a just-made local commit in place (only if eligible to fold)
# After final restaging and steps 6–7, amend; keep the message if it still fits.
git commit --amend --no-edit
git commit --amend --no-edit --trailer '…'   # add/repair a trailer

# 4. Full restart of UNPUSHED work only — destructive, last resort
git reset --hard <known-base>    # to a SHA you captured and the user confirmed
```

Guidance:

- `git restore --staged` needs a HEAD; in an unborn repo it fails with "could
  not resolve HEAD" — use `git rm --cached` instead.
- `git reset --soft HEAD~1` is the workhorse for "undo the commit, I'll re-split
  or fix it" — the changes are preserved and still staged.
- `git reset --hard` and force-push *discard* work. Use `--hard` only to return
  to a SHA you captured beforehand and the user confirmed, and never force-push
  a shared branch (see the safety boundary in `SKILL.md`).
## Transient errors are not fatal

A transient `index.lock: Read-only file system`, a momentary permission error,
or a sandbox I/O hiccup is retryable. Retry the same command (escalating
environment permissions if the setup requires it) rather than deleting
`index.lock` by hand or hacking the index — those workarounds can corrupt state.
