---
version: 6.1.0
name: vibe-commit
description: Use when the user asks to commit, stage, or "save" agent-assisted coding changes — including vague requests like "commit this", "commit please", "コミットして", or "/commit" — and the real work is deciding which files belong in the commit, excluding unwanted or generated files, splitting unrelated changes, or fixing a commit's file set, multi-line message transport, history (amend/rebase), or authorship trailers. This skill owns commit execution, message transport, and git safety.
---

# Vibe Commit

## Overview

A commit request means one clean, correctly scoped commit, not `git add -A &&
git commit`. Select the user-visible change, exclude unrelated or unsafe paths,
read the staged diff, transport the message safely, and inspect the stored
commit. For a command-only or represented-state request, show the applicable
sequence without claiming it ran; for a blocked request, stop at the blocker.

## Message content vs. commit execution

This skill owns staging, verification, message transport, trailers, and history
safety. Use `references/history-and-trailers.md` whenever preparing, inspecting,
amending, or repairing a message. Routine verification — commands run, checks
or suites passed, test counts, reviewer or model credits — and the story of how
the work went — review rounds, approvals, the order of attempts — are not
commit-message content; report them instead. When a user or repository rule
requires a verification section, follow it, and in a response-only plan use
only supplied evidence: a check the supplied state does not record as passed is
`not run`, never a passed result.

## Authority and safety boundary

Committing locally is reversible; publishing is not. Stay on the reversible side
of that line unless the user says otherwise.

### Effect And Write Boundaries

<!-- shared-contract:class language=none commit=state-changing effect=state-changing -->
<!-- shared-contract:begin effect-write-boundaries source=shared/vibe-contract.md -->
**Write nothing beyond what the phase's declared effect class and boundary permit.**

- Apply the effect class the phase declares in its own text; where this package states a narrower limit, the narrower limit wins.
- Read-only: report in chat; edit no file, run no state-mutating command, and never stage, commit, tag, push, change versions, delete data, or start services. Write a file only when the user explicitly asks for a saved artifact.
- Artifact-only: create or update only the artifact the phase owns and the supporting paths its text declares, such as a confirmed plan reflection or a decision record, and leave them in the working tree.
- Never let an artifact-only phase implement executable behavior, edit code or tests as implementation, produce another phase's artifact, do release work, or treat its artifact as same-turn implementation authority.
- State-changing: edit and run commands only inside the declared scope, in its smallest verified unit; leave other paths, pre-existing changes, and runtime or external state untouched unless the user selects them.
- These limits cover shell commands (redirection, `sed -i`, `tee`, `mv`, `cp`, `rm`, `git checkout --`) as well as file tools; report a refused write as a boundary stop and never retry it through another tool.
- Keep every irreversible or outward-facing operation under its own consent.
<!-- shared-contract:end effect-write-boundaries -->

The scope this workflow declares is the commit it executes — that commit's
index, history, and message — and it makes no source edits.

**Honor `.gitignore` and the agreed scope.** Never `git add -f` an ignored
path unless the user explicitly asks to include that ignored path after you
have surfaced why it is ignored and what risk that creates. Never stage files
outside the change being committed.

### Durable Records

Before committing, check `docs/decisions/README.md`, or the records themselves
when `docs/decisions/` exists but the index is missing, for accepted records
whose `paths` the staged diff touches. Read
`references/durable-records.md` when one does, when the file set includes a
decision record or findings report, and before handing a decision or finding
forward. This phase ordinarily writes neither `docs/decisions/` nor
`docs/reports/findings/`; it passes them on as the carry-forward packet that
reference defines.

### Commit Selection

<!-- shared-contract:begin commit-selection-state-changing source=shared/vibe-contract.md -->
**Only an explicit user request, a bound plan item, or the workflow's own verified checkpoint selects a commit.**

- Name the source before committing: the current user's request, an approved bound-plan checkpoint, or this workflow's checkpoint default for its own verified unit. With none, do not commit; leave the changes in the working tree and say so.
- Never treat routing, invocation, edit permission, a convenient stopping point, tracked changes, or an available commit workflow as a source. Commit execution has no checkpoint default of its own.
- Checkpoint default: once a self-contained unit is implemented, verified, reviewed, and its material findings dispositioned, commit exactly that unit locally without waiting for a separate instruction; never let several units pile up uncommitted.
- Select nothing from discovery-only, blocked, unchanged, failing, unverified, or work-in-progress state.
- Stage only the unit: exclude pre-existing changes the workflow did not make and paths outside the unit; if the unit cannot be separated from other changes, report the mixed state and ask.
- A new file the unit creates and requires, such as source or tests, belongs to it unless it holds a credential or secret; generated output, scratch files, and reports join only on explicit tracking intent or mandatory coupling.
- Route each selected commit through commit execution with its scope, test and review evidence, exclusions, and any proposed message; that workflow owns staging, diff review, message transport, and post-commit verification.
- Fold a selected fix for an earlier commit's own defect into that commit without asking when no remote-tracking ref, tag, other branch, or worktree contains it; otherwise, or if the fold fails, commit it separately and say why.
- Outside that fold, get the user's explicit authorization before a push, amend, rebase, HEAD-moving reset (soft, mixed, or hard), `filter-*` rewrite, or scripted multi-commit replay; a commit request or checkpoint never grants it, and published history is shared.
- Never treat a commit request or checkpoint as consent to release, version changes, tags, stash, squash beyond that fold, destructive cleanup, force-adds, tracking a new artifact outside the unit, or external side effects; each needs its own.

Example: "the user asked for a commit this turn" names a source; "this is a good stopping point" does not.

Exception: a current no-commit instruction, a bound plan that forbids commits, or project policy suspends the default; leave the verified changes in the working tree and report why.
<!-- shared-contract:end commit-selection-state-changing -->

This workflow is that commit execution; a scoped checkpoint handoff arrives as a
commit request for its named paths and passes every gate below. Before deciding
the scope of mixed or dependent changes, read
`references/staging-and-recovery.md`.

### History Safety

**Do not rewrite shared history.** Amend or rebase only commits that have not
left this machine. When you stop for consent to rewrite pushed history or
force-push a shared branch, say in the same answer what it would cost — other
clones diverge and collaborators may have to rebase, reset, or reconcile
duplicated commits — and name the correction paths you offer, including whether
a later commit can reach the defect at all.

**Never let a scripted rewrite delete live files without a separate confirmed
stop.** When a scripted or looped multi-commit rewrite drops paths from
history, derive each commit's target list from its own tree (`git ls-tree -r`
with a directory's literal prefix), never from `git status` or another
worktree snapshot, which deletes files unrelated to that commit. Confirm range
and tree queries succeeded before trusting an empty result. Print the full
resolved list and require an explicit confirmed stop before any deletion; a
preview a script can run past is not a gate, and a backup is never deletion
authority. Follow `references/history-and-trailers.md`.

The scripted trailer-repair and path-dropping replays cover only a simple,
unpushed, linear range; a merge commit needs a separate plan. A trailer repair
stops without repointing the original branch on a conflict, a
metadata-preservation gap, duplicate trailers, or a moved branch.

## Core workflow: "commit please" → one clean commit

For multi-step or alternative commit plans, report shared preflight evidence
and conditions once and refer to them while their inputs match. Keep each
independently used command sequence complete, with every required patch read,
stored-message check, recovery step, and confirmed stop.

1. **Discover everything.** `git status --short --branch --untracked-files=all`,
   `git status --ignored`, `git log -1 --oneline`. Record the worktree, branch
   or detached state, full HEAD or unborn state, and index. Honor user and
   project directions and verified handoff. Otherwise keep the user's starting
   checkout for a direct commit, including a stable detached HEAD. Name an
   unexplained non-default branch up front. Never guess a return destination.
2. **Inspect intent.** Read the actual changes, and open new or surprising
   files before classifying them; `git diff` shows nothing for untracked ones.
   Decide what each path *is* before deciding whether it belongs.
3. **Classify and select.** Separate the core deliverable that forms one logical
   change — implementation plus its tests and fixtures and the
   docs/CHANGELOG/spec it fulfills — from out-of-scope edits and generated
   artifacts. Commit Selection above decides which new files join; any other
   newly selected untracked artifact needs explicit tracking intent or a
   mandatory repository or owning-workflow coupling, and relevance, placement,
   same-session creation, or commit permission only makes it a candidate. Split
   unrelated concerns into separate commits; split only when a single honest
   shared contract cannot cover the whole patch. See
   `references/file-selection.md`.
4. **Exclude deliberately.** Leave generated, scratch, unowned plan/spec, build,
   unrelated lock, agent-state (`.agents/`, `.claude/`, `.codex/`), and secret
   paths unstaged, and say why each stays out. A verified requirements or plan
   artifact named by an owning workflow's scoped checkpoint handoff is owned
   content, not generic scratch.
   A lockfile that records a dependency change needed by the selected commit is
   in-scope with the manifest; do not drop it just because it is a lockfile.
   When unsure whether a path is ignored, `git check-ignore -v <path>`. See
   `references/file-selection.md`.
5. **Stage explicitly.** Recheck checkout ownership, ref or detached state,
   HEAD or unborn state, and index. For drift, detached HEAD, an unknown
   destination, resumption or unrelated staging, first follow
   `references/staging-and-recovery.md`. Use `git add -- <paths>` by full name
   or `git add -p <file>` for mixed hunks. Never sweep in unrelated changes.
6. **Re-verify the staged set (mandatory gate).** After the last index edit,
   including recovery or retry, inspect the final candidate before committing
   or amending (even just the message): `git diff --cached --name-only`,
   `git diff --cached --stat` (volume sanity), `git diff --cached` (read the
   hunks), `git diff --cached --check` (whitespace/line-ending errors). In-scope
   files present, out-of-scope/ignored files absent, and the diff matches intent.
   Check the increment against HEAD, including for fixups. A message-only
   amend needs an empty increment. For an amend also inspect the full replacement
   against its base (e.g. `git diff --cached HEAD^` for a single-parent HEAD)
   and reconcile the message to that patch.
   Verify any retained local hunks separately with `git diff -- <file>`.
   A declared verification prerequisite must cover candidate bytes; an incidental
   test report creates no new prerequisite. Skip re-reading a path's hunks only
   after you yourself read its full patch this turn and prove its staged patch,
   metadata included, identical on the same base (e.g. hash
   `git diff --cached -- <path>` against a hash retained from that read); file
   counts, hashes of other or incomplete patches, reviewer reads, tests, and
   untouched-path claims never qualify. Read the gate output before invoking
   commit; hooks or exit-status checks never replace that read.
   Immediately before any commit or amend, even on an already staged patch,
   match the worktree owner, symbolic ref or detached state, and HEAD or
   unborn state to the intended location. Check the index against the candidate
   just inspected. For drift, detached HEAD or an unknown destination,
   apply `references/staging-and-recovery.md` even if staging was skipped.
7. **Reconcile message to the exact target diff (mandatory internal gate).**
   Read the complete final staged patch (step 6's proof stands in only for the
   proven paths) and map every material concern to the proposed type, scope,
   outcome, body coverage, and one-commit or split decision. Check both subject
   and body for machine-local dependency values; describe the removed
   dependency by function and keep repository paths and rationale. Source
   drift, including a recovery index edit, requires both gates again before the
   next commit or amend. If an accepted decision record binds the changed path,
   judge the diff against the records as the staged commit leaves them, a
   superseding record it carries included. Stop for the user to resolve a
   departure from a rule a user decided or ratified that no History line
   records for this unit. A departure a History line records for this unit
   passes without a check of who asked for it: name that record in the commit
   report instead. Report a departure from an agent's default and hand its
   History update forward.
8. **Fold or add.** Fold a fix for an earlier commit's own defect into that
   commit when it is eligible; a change that replaces or undoes what that
   commit introduced counts as such a fix. Amend it if it is HEAD; if it is
   older, run `git commit --fixup=<sha>` and a non-interactive
   `GIT_SEQUENCE_EDITOR=: git rebase -i --autosquash <sha>^`, which needs a
   clean tree, no autostash, no merge commit in the range, and a fix that
   depends on no later commit. Otherwise add a new commit and say why. An
   eligible fold needs no user authorization, records and reports the pre-fold
   HEAD for reflog recovery, keeps the target's message unless the fix changes
   what it states, and replaces steps 9-10. See
   `references/history-and-trailers.md` for eligibility and the procedure.
9. **Compose the message.** Conventional Commits `type(scope): summary`
   (imperative, ≤72 chars) naming the outcome, blank line, then a body whenever
   the subject and diff do not carry why the change exists, reason first, even
   under a rule that allows subject-only messages. Keep routine verification
   out as above; `references/history-and-trailers.md` (Compact message rules)
   lists the verification and durable-reference rules. Preserve applicable
   measurement conditions and omit private machine-local values from both
   subject and body. Detect the repo's trailer
   convention first: `git log -5 --format='%H%n%B'`.
10. **Transport the message safely.** For any multi-line body, use a heredoc
   (`git commit -F - <<'EOF' … EOF`, single-quoted delimiter) or `git commit -F
   <file>`. Add or repair authorship trailers with a `git commit ... --trailer
   'Key: value'` command — including `git commit --amend ... --trailer` or `git
   commit -C <ref> --trailer ...` for local rewrites — not by typing them into
   the body or a synthesized message payload. Never embed raw newlines in a
   single `-m`. See `references/history-and-trailers.md`.
11. **Post-verify the stored commit.** Read `git show -s --format=%B HEAD` and
    the committed patch; after a fold, read the folded target's message and
    combined patch under its new SHA instead, and confirm later commits and the
    final tree match the verified state. Verify both stored subject and body
    exclude the removed machine-local values. Use `git status --short` to
    confirm only intended files remain. Verify the resulting HEAD, intended
    branch or detached state, checkout and retained staging. Report the stored ID.
    If attached, name the branch and any verified gap to the known default or
    uncertainty. If detached, explain that no branch advanced, how to find the
    commit by ID after switching away and that an unreachable commit can
    eventually be pruned. Repair a mismatch only while the commit
    is still eligible to fold; otherwise stop and report it.
12. **Recover reversibly if wrong.** Prefer the least-destructive fix:
    `git restore --staged <file>` to unstage, `git reset --soft HEAD~1` to undo
    a commit while keeping changes, `git commit --amend --no-edit --trailer …`
    to fix a just-made local commit. The HEAD-moving reset still needs the
    user's explicit authorization first; an amend of a commit eligible to fold
    does not, and `git restore --staged` needs none. See
    `references/staging-and-recovery.md`.

## When the request is narrower

Not every invocation is a full "commit please." Jump to the relevant reference:

- a response-only task supplies represented repository state and says not to
  inspect or mutate the ambient checkout → treat the supplied staged, dirty,
  verification, permission, and history facts as the target state. Show the
  complete decision and command gates that would apply without executing them;
  do not replace represented changes with an empty eval sandbox or claim that
  represented commands actually ran.
- "did I stage the right things?", "check what's staged", split a commit, drop a
  stray file → `references/staging-and-recovery.md`
- "this got committed and shouldn't have", undo/unstage, fix a wrong file set,
  recover lost work → `references/staging-and-recovery.md`
- fix the last commit, amend, reword, add/fix a `Co-Authored-By`, multi-line
  message corruption → `references/history-and-trailers.md`
- a rewrite must drop or delete paths across multiple commits (not just a
  trailer repair) → `references/history-and-trailers.md`
- "what should I commit / leave out?", excluding generated or secret files →
  `references/file-selection.md`
- "commit the staged changes" → do not invent extra staging, but still run the
  mandatory staged-set gate before committing and the stored-commit verification
  after committing.
- "show the exact commit command" or "commit command only" → include the exact
  `git commit ...` invocation, but do not collapse the answer to that one line.
  The safe artifact is the command sequence: staged-set verification, commit
  command, then stored-message/file-set verification. Simple docs commits and
  trailer-only commits are not exempt.
- the user supplies `git status`, `git diff`, or `git log` excerpts → treat them
  as evidence, but still run or show the corresponding inspection commands in
  the sequence. Do not jump from supplied excerpts straight to staging,
  committing, amending, or splitting.
- a commit subject needs evidence → every byte of a shown `git commit` subject
  is final: no angle-bracket text, unresolved-marker words, or fill-in-later
  instructions, even when prose says not to run it. Supplied intent is enough
  even when broad: a named feature, bug fix, module, or behavior change gives a
  conservative subject, so do not wait for diff output to sharpen it. When only
  paths or status are known, read `git diff` or `git diff --cached` first; in a
  response-only plan, show that inspection and omit `git commit` until the
  subject can be written.
- partial staging is needed → verify both sides before committing:
  `git diff --cached -- <file>` for the staged hunk and `git diff -- <file>` for
  the retained one.
- a user-named path is absent from `git status` → check `git check-ignore -v
  <path>` before deciding. If it is ignored, especially local config or
  secret-like data, do not force-add it merely because the path was named; state
  that the requested scope cannot be fully committed without an explicit
  override after the ignore rule is known.
