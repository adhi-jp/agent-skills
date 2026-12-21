# Message Transport, History Edits, and Trailers

This reference covers getting the message into git intact, choosing between a new
commit and an amend, and keeping authorship trailers correct. Message content
and transport are both part of the stored commit artifact: choose usable message
bytes, then verify what git stored.

## Message-to-diff reconciliation

Before composing or rewording, read the exact target patch and ensure the
subject, scope, and body cover every material concern. Before an amend, read
the target's full stored message (`git show -s --format=%B <target>`). An earlier
full message read for that exact commit identity still applies.

The scope is the owner of the combined contract, not automatically the last
package processed, the path with the most files, or any convenient constituent.
A constituent scope remains valid when other changed files are subordinate
tests, docs, metadata, or changelog support for that owner's one contract. If
two peer contracts have no honest shared owner or outcome, split or stop before
the commit command.

Bind the reconciliation to its source epoch. Any change to the base, parent,
index tree, exact patch, concern set, or intended contract invalidates the
decision and requires staged-diff and message reconciliation again. After the
last index edit in a recovery, repeat both gates (`SKILL.md` steps 6–7) before
running or showing the next commit or amend. Check the increment against HEAD
(empty for message-only changes). For an amend also read the replacement
against its base before settling the message. For a fixup check the combined
patch after autosquash. Check retained local hunks separately with `git diff -- <file>`. A new commit identity created by an
authorized commit is a separate output epoch, not source drift.

After the commit, compare `git show -s --format=%B HEAD` and the exact committed
patch, such as `git diff HEAD^ HEAD`, with the reconciliation; after a fold,
compare the folded target commit instead, whose patch now carries its original
change plus the fix. `git show --stat HEAD`
corroborates file scope but cannot prove semantic concern coverage. A mismatch
is not complete: repair it only while the commit is eligible to fold (below);
otherwise stop and report it.

## Fold a fix or add a commit

Fold a fix for an earlier commit's own defect into that commit when it is
eligible; that needs no user authorization. Otherwise, or when the fold fails,
add a new commit and say why. A commit is eligible only when all hold:

- The fix corrects, replaces, or undoes something that commit itself introduced
  (product code, a test, or a document). That includes the proper
  implementation of the same request when the commit rested on a reading of it
  that the user has since corrected. A change that serves another request, or
  adds behavior beyond what that commit set out to deliver, is a separate
  concern.
- `git for-each-ref --contains <sha> --format='%(refname)'` lists only the
  current branch: no remote-tracking ref, tag, or other branch.
- No other worktree HEAD contains it. Check `git worktree list --porcelain`,
  including detached HEADs. Skip entries explicitly marked `bare`, which have
  no checkout. For each other worktree HEAD use
  `git merge-base --is-ancestor <sha> <other-head>`. Status 1 clears that
  HEAD, status 0 rules out the fold, and any other status leaves eligibility
  unproved.
- The user has not said the work is pushed or shared, and has not asked for
  separate commits.

If a ref or worktree query fails, or any other worktree HEAD or its ancestry
cannot be established, the fold is ineligible. Use a separate commit.

New SHAs for later unpublished commits, and local notes that cite the old ones,
are no reason to skip an eligible fold: report the old and new SHAs so the
notes can follow. Folding a change that supersedes its target is this fold, not
a squash that needs consent; reword the target's message when it no longer
states what the commit does.

An ahead count against a base does not prove a commit is unpublished. Record the
pre-fold HEAD (`git rev-parse HEAD`), stage only the fix, pass steps 6–7, then:

- HEAD: run `git commit --amend --no-edit`; edit the message only if the fix
  changes what it states.
- Older commit: run `git commit --fixup=<sha>` and capture the fixup commit's
  SHA (`git rev-parse HEAD`), then `GIT_SEQUENCE_EDITOR=: git
  rebase -i --autosquash <sha>^` without `--autostash`; this needs a clean tree,
  no merge commit in `<sha>^..HEAD`, and a fix that depends on no later commit.
  The rebase gives the target a new SHA: find it by its subject or position,
  such as the first line of `git rev-list --reverse <sha>^..HEAD`, never by
  `<sha>`, which still names the unfolded commit, and inspect its message and
  combined patch there. Verify the final `HEAD^{tree}` equals the captured
  fixup commit's tree, and stop with both SHAs reported if it does not. If the
  rebase stops or fails, run `git rebase --abort`, verify HEAD is back at the
  fixup commit, and read its full stored message and patch with
  `git show -s --format=%B <fixup-sha>` and
  `git diff <fixup-sha>^ <fixup-sha>`. Re-run steps 6–7 and verify the fixup's
  fold eligibility before rewording it into an ordinary fix commit. Read the
  actual stored message and patch again after the amend. If eligibility is
  unproved, leave the recovered fixup intact and report its state.

Never disable signing or hooks to make a fold succeed; a failure means a new
commit. When the folded change needs a trailer the target's message lacks, amend
HEAD with `--trailer`; for an older target, add a new commit instead. Report the
pre-fold HEAD SHA so the reflog can recover it.

## Transport the message without corruption

Multi-line messages are where shell quoting silently mangles commits. Pick a
transport that preserves bytes:

```sh
# Heredoc — preferred for multi-line bodies.
# The SINGLE-QUOTED delimiter blocks $-expansion and backticks.
git commit -F - <<'EOF'
feat(scope): summary in imperative mood

Body paragraph explaining why the change exists and what it affects.
EOF

# Message file — equivalent, handy when the body is generated elsewhere.
git commit -F /tmp/commit_msg.txt

# Multiple -m — only for a few distinct SHORT paragraphs (each -m = one paragraph).
git commit -m 'fix(scope): summary' -m 'One-paragraph body.'
```

Pitfalls seen repeatedly:

- A single `-m` with embedded `\n` or raw newlines truncates or mangles the
  message. Use `-F`/heredoc for anything multi-line.
- Repeated `-m` flags for a bullet list split each bullet into its own
  paragraph, inserting blank lines between them. Keep bullets in one body block
  via `-F`/heredoc.
- A double-quoted heredoc delimiter (`<<EOF`) lets the shell expand `$VAR` and
  backticks inside the message. Single-quote it: `<<'EOF'`.
- Markdown code fences pasted into the message become literal bytes and
  contaminate the subject/body. Write the raw message; no fences.

Tooling tendency (from the data): Codex sessions leaned on multiple `-m` plus
`--trailer`; Claude Code sessions favored heredoc/`-F -` for the message body.
Both are fine for body transport. When the workflow adds or repairs an
authorship trailer, `--trailer` remains the required trailer transport, and the
stored message still gets verified afterward.

## Trailers: keep them a real footer

A trailer (`Co-Authored-By`, `Signed-off-by`) is only useful if git parses it as
a footer, not as body prose. For an agent-added or repaired authorship trailer,
the required transport is a `git commit ... --trailer` command:

```sh
git commit -m 'feat(scope): summary' --trailer 'Co-Authored-By: Name <email>'
git commit --amend --no-edit --trailer 'Co-Authored-By: Name <email>'
git commit -C "$old_commit" --trailer 'Co-Authored-By: Name <email>'
```

`--trailer` makes git place and format the footer correctly and is part of the
execution contract for authorship-trailer addition or repair. A footer block in
a heredoc, message file, or copied message text describes the stored message
shape; it is not a substitute transport when the workflow is adding or repairing
an authorship trailer.

Use `git interpret-trailers --parse` to verify stored messages. Do not use
`git interpret-trailers --trailer` to manufacture message text and then feed
that text into `git commit-tree -F`, a raw footer append, or a synthesized
message file. Those paths can produce a parseable footer while bypassing the
required `git commit --trailer` transport.

When you are inspecting or preserving an existing stored footer, the footer
shape still matters: a blank line after the prose, each trailer on its own
`Key: value` line, all last in the message.

Rules that prevent the common corruptions:

- **Exact token form.** It is `Co-Authored-By` (capital C/A/B, hyphenated) with
  the value `Name <email>` including angle brackets. `Co-authored` or a missing
  `<…>` is not recognized by git, `git blame`, or hosting platforms.
- **No stray `Key: value` ending the body.** A final single line like
  `Not verified: Windows paths` right before the trailers gets folded into the
  trailer block and corrupts parsing. End the body with bullets/prose and a
  blank line, then the trailers. If a user or repository rule requires a
  labeled section, make it a labeled block with bullets, not a one-liner:

  ```text
  Not verified:
  - Windows path handling (no Windows host).

  Co-Authored-By: Name <email>
  ```

- **Carry trailers forward when rewording.** `git commit --amend -m '…'`
  replaces the entire message, so it drops trailers already on the commit unless
  you re-add them. Use `--trailer` in the same command for any authorship
  trailer you are adding or repairing.
  `git commit --amend --no-edit` instead reuses the full stored message, trailers
  included, so they survive (and `--trailer` then only adds one):

  ```sh
  git commit --amend -m 'feat(scope): reworded summary' \
    --trailer 'Co-Authored-By: Name <email>'
  ```

- **Add trailers only when true.** Use `Co-Authored-By` for genuinely
  agent-authored or collaborative work; use `Signed-off-by` only when policy
  (e.g. DCO) requires it. Do not attach trailers reflexively to a trivial solo
  edit unless repo policy mandates it.

## Authorship trailer by agent and repo convention

Detect the repo's existing convention before committing and replicate it
exactly; a convention this phase newly adopts goes to the closing workflow's
carry-forward packet:

```sh
git log -5 --format='%H%n%B'   # see the precise trailer style already in history
```

Use the authorship trailer that matches the agent which actually authored the
commit, in that agent's exact form, and matching the repo's prior agent commits.
Two forms observed across sessions:

- Claude Code: `Co-Authored-By: Claude Opus 4.x (1M context) <noreply@anthropic.com>`
  — note the model name and the `(1M context)` qualifier and the anthropic.com
  no-reply address. Match the exact model string your environment specifies.
- Codex: `Co-Authored-By: Codex <noreply@openai.com>` — plain `Codex` and the
  openai.com no-reply address.

Pick the one for the agent that wrote the commit; do not invent a format, and do
not attribute the commit to an agent that did not write it.

## Repair an unpushed range without plumbing

Use this only for a simple, unpushed linear range. Do not rewrite pushed/shared
history, do not add duplicate trailers, and stop if a merge commit, conflict, or
metadata-preservation gap appears.

Before replay and again before repointing the original branch, apply the ref,
sharing, and worktree HEAD ancestry checks from Fold a fix or add a commit to
the oldest commit of the linear range. Exclude only the target branch and
worktree and the verified repair branch created by this run. A replay can
retain an unchanged prefix of the original range. If either check is inconclusive, stop.
Run the following fragments in steps. Verify the full staged patch before
each commit, and read each replacement's stored message and patch before
proceeding. Do not run the replay unattended.

```sh
git status -sb
if ! git diff --quiet || ! git diff --cached --quiet ||
   test -n "$(git ls-files --others --exclude-standard)"; then
  echo "range repair requires a clean worktree, clean index, and no untracked files" >&2
  exit 1
fi

current_branch=$(git branch --show-current)
git for-each-ref --format='%(upstream:short)' "refs/heads/$current_branch"
```

If no upstream is configured, do not rely on `@{upstream}`. Use a concrete base
the user or repository state supplies, such as `origin/main`, and verify it is
an ancestor before listing the range:

```sh
base=origin/main
old_head=$(git rev-parse HEAD)
if ! git merge-base --is-ancestor "$base" "$old_head"; then
  echo "base is not an ancestor of the old head: $base" >&2
  exit 1
fi
if ! old_commits=$(git rev-list --reverse "$base".."$old_head"); then
  echo "cannot enumerate the requested range" >&2
  exit 1
fi
printf '%s\n' "$old_commits"
```

Inspect existing parsed trailers before deciding which commits need the new
authorship trailer:

```sh
for old_commit in $old_commits; do
  printf '%s\n' "$old_commit"
  git show -s --format=%B "$old_commit" | git interpret-trailers --parse
done
```

When the requested rule is "add `Co-Authored-By: Codex <noreply@openai.com>` to
commits without any trailer", leave commits with any parsed trailer unchanged.
Do not add a second Codex trailer to a commit that already has one.

Use the successfully captured `old_commits` above. For an empty range,
finish without creating a repair branch or moving any ref.

Replay on a repair branch with porcelain commands, then replace the original
unpushed branch only after verification:

```sh
git switch -c trailer-repair "$base" || exit 1
```

For each SHA in `old_commits`, in order, set `old_commit` to that SHA.
Set `expected_source` and `expected_parent` to the captured base SHA first.
Then use the last verified original SHA and replacement SHA respectively.
Run these two steps separately for each commit. Stop on failed inspection,
changed inputs, or an unexplained difference.

```sh
: "${old_commit:?}" "${expected_source:?}" "${expected_parent:?}"
test "$(git branch --show-current)" = trailer-repair || exit 1
test "$(git rev-parse HEAD)" = "$expected_parent" || exit 1
test "$(git rev-parse "$old_commit^")" = "$expected_source" || exit 1
if ! git diff --quiet || ! git diff --cached --quiet; then
  echo "replay state is dirty before $old_commit" >&2
  exit 1
fi

if ! parents=$(git rev-list --parents -n 1 "$old_commit"); then
  echo "cannot inspect parents: $old_commit" >&2
  exit 1
fi
if printf '%s\n' "$parents" | grep -q ' .* '; then
  echo "merge commit requires a separate plan: $old_commit" >&2
  exit 1
fi

if ! git cherry-pick --no-commit "$old_commit"; then
  echo "cherry-pick failed; resolve through a separate plan: $old_commit" >&2
  exit 1
fi
git diff --cached --stat
git diff --cached --check || echo "Inspect existing whitespace without changing the patch" >&2
reviewed_tree=$(git write-tree) || exit 1
reviewed_head=$expected_parent
git diff --cached || exit 1
printf '%s\n' "$old_commit" "$reviewed_head" "$reviewed_tree"
```

Read the staged patch and reconcile it with the original patch and message.
For the separate commit step, supply `old_commit`, `reviewed_head` and
`reviewed_tree` from the recorded inspection even in a fresh shell. Repeat
inspection if the branch, HEAD, index or old commit has changed.

```sh
: "${old_commit:?}" "${reviewed_head:?}" "${reviewed_tree:?}"
test "$(git branch --show-current)" = trailer-repair || exit 1
test "$(git rev-parse HEAD)" = "$reviewed_head" || exit 1
test "$(git write-tree)" = "$reviewed_tree" || exit 1
message=$(git show -s --format=%B "$old_commit") || exit 1
trailers=$(printf '%s\n' "$message" | git interpret-trailers --parse) || exit 1
author_name=$(git show -s --format=%an "$old_commit") || exit 1
author_email=$(git show -s --format=%ae "$old_commit") || exit 1
author_date=$(git show -s --format=%aI "$old_commit") || exit 1
committer_name=$(git show -s --format=%cn "$old_commit") || exit 1
committer_email=$(git show -s --format=%ce "$old_commit") || exit 1
committer_date=$(git show -s --format=%cI "$old_commit") || exit 1

if test -z "$trailers"; then
  if ! GIT_COMMITTER_NAME="$committer_name" \
       GIT_COMMITTER_EMAIL="$committer_email" \
       GIT_COMMITTER_DATE="$committer_date" \
         git commit -C "$old_commit" \
           --author="$author_name <$author_email>" \
           --date="$author_date" \
           --trailer 'Co-Authored-By: Codex <noreply@openai.com>'; then
    echo "commit replay failed while adding trailer: $old_commit" >&2
    exit 1
  fi
else
  if ! GIT_COMMITTER_NAME="$committer_name" \
       GIT_COMMITTER_EMAIL="$committer_email" \
       GIT_COMMITTER_DATE="$committer_date" \
         git commit -C "$old_commit" \
           --author="$author_name <$author_email>" \
           --date="$author_date"; then
    echo "commit replay failed while preserving existing trailer state: $old_commit" >&2
    exit 1
  fi
fi
test "$(git rev-parse HEAD^)" = "$reviewed_head" || exit 1
test "$(git rev-parse 'HEAD^{tree}')" = "$reviewed_tree" || exit 1
git show -s --format=%B HEAD || exit 1
git show --format= --patch HEAD || exit 1
```

Read the replacement's stored message and patch before starting the next
commit. Resolve any mismatch before proceeding. Verify every original was
processed in order and the final source SHA equals the captured old HEAD
before moving the branch.

This preserves the tree changes through `git cherry-pick --no-commit`, reuses
the original message with `git commit -C`, preserves author and committer
metadata explicitly, and adds new Codex authorship trailers only through
`git commit ... --trailer`. If exact preservation and `--trailer` transport
conflict, stop and explain the conflict instead of falling back to
`git commit-tree`, `git interpret-trailers --trailer`, or raw footer editing.

Verify before moving the original branch name:

```sh
git range-diff "$base".."$old_head" "$base"..HEAD
if ! new_commits=$(git rev-list --reverse "$base"..HEAD); then
  echo "cannot enumerate the rewritten range" >&2
  exit 1
fi
for new_commit in $new_commits; do
  git show -s --format='%H%n%an <%ae> %aI%n%cn <%ce> %cI%n%B' "$new_commit"
  git show -s --format=%B "$new_commit" | git interpret-trailers --parse
done

if test "$(git rev-parse "$current_branch")" != "$old_head"; then
  echo "original branch moved; stop before repointing: $current_branch" >&2
  exit 1
fi
git branch -f "$current_branch" HEAD
git switch "$current_branch"
```

If the original branch moved, the range was not fully unpushed, or verification
shows duplicate trailers or metadata drift, stop before repointing the branch.

Recovery must also preserve live untracked and ignored files. Check for
path collisions against the target tree before any restore or branch move.
Never prescribe a hard reset as routine rollback. If safety is uncertain,
leave the worktrees intact and report the recovery refs.

## Dropping paths during a range rewrite

Use this only for the same simple, unpushed, linear range as the trailer
repair above with the same eligibility checks. A merge commit needs a separate
plan.

A range rewrite that must drop certain paths from history (not just repair
trailers) needs its own scope check per commit, or it can delete files that
have nothing to do with the commit currently being replayed.

The failure mode: computing the deletion list once from a whole-worktree
snapshot — `git status --porcelain -uall`, a recursive `find`, or any other
ambient view of "what untracked files currently exist" — and reusing that same
list, or a pattern match against it, on every iteration of the replay loop.
That list describes the state of the working directory *right now*, not the
paths that any particular historical commit actually carried. Applied inside a
loop across many commits, it deletes the same matching files repeatedly and
catches anything present at rewrite time, including files that were never part
of the commit being processed and were never tracked by git at all — which
means `rm` on them is unrecoverable.

Derive each step's scope from that commit's own tree, not its diff against the
parent. A path can sit unchanged in a commit's tree, inherited from an earlier
one, without appearing in that commit's parent-diff at all; if the requirement
is "this pathspec must not exist in the rewritten history," a diff-based check
(`git show`, `git diff-tree`) silently leaves those inherited, untouched copies
in place. Query `git ls-tree` recursively with the literal directory prefix
`docs/investigations/`, not the wildcard `docs/investigations/*`: `ls-tree`
does not expand that wildcard as a general Git pathspec. Check the command's
success before interpreting an empty output as absence; invalid trees, ranges,
or options are errors, not empty target sets.

Run the following preview in Bash from the repository root. `-z` keeps filenames
NUL-delimited in the per-commit files, and the NUL-aware loop preserves spaces
and newlines. The printed `%q` paths are shell-escaped for human inspection;
consume the NUL files, not the printed text, when applying the confirmed scope.

Split preview from execution into two separate passes with a hard stop between
them — a preview a script runs straight past in the same iteration is not a
gate:

```bash
# Pass 1: resolve and print every target across the whole range. Do not delete.
if ! old_commits=$(git rev-list --reverse "$base".."$old_head"); then
  echo "cannot enumerate the requested range" >&2
  exit 1
fi
rewrite_preview=$(mktemp -d "${TMPDIR:-/tmp}/rewrite-preview.XXXXXX") || exit 1
for old_commit in $old_commits; do
  if ! git ls-tree -r --name-only -z "$old_commit" -- 'docs/investigations/' \
      > "$rewrite_preview/$old_commit.paths"; then
    echo "cannot enumerate tree: $old_commit; preview incomplete" >&2
    exit 1
  fi
done
for old_commit in $old_commits; do
  while IFS= read -r -d '' path; do
    printf '%s\t%q\n' "$old_commit" "$path"
  done < "$rewrite_preview/$old_commit.paths"
done > "$rewrite_preview/targets.txt"
cat "$rewrite_preview/targets.txt" || exit 1
printf 'Preview files: %s\n' "$rewrite_preview"
# STOP: obtain explicit confirmation on this exact list before a separate pass 2.
```

Only after that confirmed stop does pass 2 touch anything, and only through
`git rm`, never a raw filesystem `rm`, on the path *inside the current replay's
index* (for example after `git cherry-pick --no-commit "$old_commit"`):

```sh
git rm -f -- "$path"
```

`git rm` is the by-construction safeguard: it refuses a path that is not
currently tracked in the index it is operating on, so an ambient untracked
file that happens to share a name cannot be silently caught by it the way a
blind `rm -f` on a glob match can. Never substitute a raw `rm`/`find -delete`
for this step merely because the target list "should" be correct — let git
itself reject anything outside the tracked scope.

A path with no git history at all is a distinct, higher-severity case: `git
log --all --full-history -- <path>` returning nothing means git can never
restore it if deleted. This still only bounds *some* of the risk — the check
proves no commit anywhere carries that pathname, not that a live untracked
file sitting at that path right now is safe to lose. Never treat a backup, or
the absence of one, as what authorizes a deletion: a backup only limits damage
after the fact. The actual authorization is the explicit per-path confirmation
from the stop above, required every time, regardless of whether a backup
exists — a confident pattern match against a glob is not a substitute for it.

## Always verify the stored message

The command you ran is not proof of what git stored. Confirm the actual artifact:

```sh
git show -s --format=%B HEAD        # full stored subject + body + footer
git log -1 --format=full           # author, committer, and message
git interpret-trailers --parse <<<"$(git show -s --format=%B HEAD)"  # did trailers parse?
git show --stat HEAD               # committed file set
```

If the stored message is wrong — trailer in the body, dropped footer, mangled
newlines — fix it with `git commit --amend` (re-including trailers) while the
commit is still eligible to fold, then verify again.

## Compact message rules

Every commit message prepared, inspected, amended, or repaired through this
skill must satisfy these minimums:

- Subject: `type(scope): outcome`, imperative, ≤72 chars, naming the behavior or
  contract that changed — not the editing act.
- Derive type from the dominant delivered behavior. Derive scope from the
  owning or shared contract, not file count or processing order. Ensure the
  outcome and body account for every material concern in the exact target patch.
- No placeholder commit commands. A `git commit` command is allowed only when
  every subject byte is final. Use supplied semantic intent even when it is
  broad; broad and concrete is better than a template. Paths and status output
  can identify type, scope, and file set, but they do not by themselves name the
  outcome. If no behavior or fix class is supplied, read the diff first or stop
  before `git commit`; in response-only command plans, show the
  `git diff -- <path>` or `git diff --cached <path>` inspection step and omit the
  commit command until a concrete subject can be written. A command block or
  heredoc whose subject contains angle-bracket text, unresolved-marker words, or
  instructions to fill the subject later is a shown placeholder command even if
  surrounding prose says not to execute it.
- A commit-message rule the user or repository writes, including one in the
  request, overrides the body shape below: its length limits and required
  sections bind, its allowance for subject-only messages applies only when
  subject and diff already carry the why, and within a limit the why comes
  first. Fill a required verification section only from evidence that exists;
  an unrecorded check is `not run`. Recent history's habits set subject and
  trailer style, not message content. The body rules below govern a message
  being composed or reworded; a fold, trailer repair, or other history edit
  keeps existing body text apart from the defect it fixes.
- Write a body whenever subject and diff do not carry why the change exists:
  the trigger or cause; each behavior bundled beyond the subject and why it was
  not split; a contract, migration, or stored-data effect; a constraint,
  non-goal, or accepted risk; an alternative a later reader would otherwise
  retry, stated as the reason it does not fit; an external ID such as an
  advisory or issue; what remains unverified. The why comes first; an
  unverified note never replaces it. Subject-only fits mechanical changes (lock
  bumps, generated syncs) and changes whose diff itself states the why, such as
  a changelog entry, code comment, or test names. Size follows content: usually
  one to three short paragraphs or a few grouped bullets. Cut file inventories,
  walkthroughs, helper or assertion lists, and restated diff. Do not collapse
  unrelated surfaces into one abstract paragraph that hides what changed.
- Routine verification (commands run, checks or suites passed, test counts,
  reviewer or model credits) is not message content under any heading or
  label, in prose, or in any language; it belongs in the workflow's report or
  PR. Test and review evidence a handoff carries proves readiness to commit; it
  is not message content. Verification enters a body only as a fact about this
  change: what was not or could not be verified; a measurement the commit's
  claim rests on, with its conditions and comparison, or an explicit absence
  such as `not measured` or `benchmark not durably recorded`; or a non-routine
  check that is itself the proof, such as a packaging build for a dependency
  bump, never a rerun of the usual suites. A regression shown failing before
  the fix is not body content by default. Credit a reviewer or model only in
  trailers the repository convention uses.
- The story of the work is not message content either: review rounds and what
  they found, who asked for, approved, or decided what, the order of attempts,
  and approaches tried and dropped belong in the workflow's report, a PR, or
  docs. State what stays true of the committed change instead, such as the
  constraint or reason itself.
- Keep durable references (issue IDs, error codes, commands the change affects,
  committed paths, SHAs); drop local-only provenance (private branch names,
  temp paths, session labels). In new or reworded messages, replace a removed
  machine-specific dependency's value with its function in both subject and
  body, even when the diff itself contains the removed value. Keep the useful
  repository anchors, why it changed, and measurement conditions that support
  any claim. Verify the stored subject and body under the existing history
  authority rules; discovering an older message with that value authorizes no
  history rewrite. Git-unmanaged local generated artifacts, ignored
  result files, temporary run output, local-only run IDs, and private
  tool-session records are not durable proof. Translate them into a durable
  outcome or an explicit absence status such as `raw local report not
  committed`, `benchmark not durably recorded`, or `not measured`, never into a
  check record.
