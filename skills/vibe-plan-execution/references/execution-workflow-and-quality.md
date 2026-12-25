# Execution Workflow and Quality Reference

Read this when proving, reviewing, or closing a slice, and at binding when the
plan changes existing behavior.

## Proving The Slice

- Verify every current-slice behavior the plan's high-risk sections mark as
  preserved, changed, or selected.
- For paired gates (visibility, permission, unlock, feature flag, state
  transition), prove both the positive and the negative path before edge
  hardening.
- Add a test beyond the plan only for an open obligation: a plan criterion no
  planned or existing test covers, a required proof obligation, plan-named
  preserved behavior, or a reachable failure mode of the changed code,
  including the inverse order after an ordering or lifecycle change. A test
  added for an uncovered plan criterion is a visible plan-preserving
  correction, never a silent one. Add no tests for extra assurance, and never
  drop, narrow, or skip a planned test outside the Plan Deviation Gate; not
  rerunning one that already passed on identical inputs is no skip.
- When the bound plan changes behavior no consumer owns (Unpublished Behavior
  below), update or delete in place only the assertions that pinned the old
  behavior, keep a test's other assertions, delete a test only when it checks
  nothing else, and add no parity or old-shape test; a test that fails on
  behavior the plan does not change is a regression in the slice, not a test
  to rewrite.
- When the slice changes a user-facing artifact or command, exercise it as its
  user would (build or open it, run the command); layer-level tests do not
  replace that observation.

### Unpublished Behavior

<!-- shared-contract:begin unpublished-behavior source=shared/vibe-contract.md -->
**Only a consumer of the old behavior earns compatibility work; when the request or plan changes behavior no consumer owns, change it in place.**

- Consumers: a published release, tag, or package, a deployment, an external client, another repository, a user-ratified or repository rule, or data the user keeps from real use of any build, as the repository, plan, or user shows.
- Check tags, published packages, deployments, recorded rules, the plan, and the user's statements; with none showing a consumer, record that as `Local investigation`; keep the old behavior, reported as an assumption, only when a relevant source is unreadable.
- Once that check shows no consumer, these are non-consumers; shown consumer use outweighs unpublished provenance:
  - behavior only unpublished commits carry, including earlier slices of this work;
  - development or test data an unpublished build wrote;
  - a local tag or version bump nobody received, or a push alone; tags and pushes still count as published for history rewrites;
  - a constraint whose only source is an agent's brief, note, or earlier plan for this work, or a decision record or clause no user ratified.
- With no consumer, update or delete the tests that pinned the changed behavior; add no compatibility reader, alias, migration, old-data default, version or legacy marker, or old-versus-new parity test.
- Never treat a difference the request or plan did not ask for as a no-consumer change; it stays a regression.
- Never treat data no consumer keeps that stops loading as a data-loss, destructive, or data-migration consequence; report which data stops loading and from which builds as an assumption, and ask nothing about it.

Example: a command-line flag added three local commits ago is renamed without an alias, while a flag the published version accepts keeps working.

Exception: an approved spec, or the plan an execution phase is bound to, that names the old behavior as preserved still binds; follow it and report that no consumer was found.
<!-- shared-contract:end unpublished-behavior -->

## Post-Implementation Review Gate

Review the slice, once it is proven at the scope the review needs, against the
plan's acceptance criteria and non-goals; the review running is not a pass.

- Use review-only subagents when the host offers a verified delegated-review
  capability, delegation is authorized, and the plan and diff are safe to
  share; otherwise run the same perspectives yourself and say so. Never claim
  a delegated review that did not run.
- Always include `plan-contract compliance` (acceptance criteria, non-goals,
  slice boundaries, approved deviations, scope leakage). Add
  `correctness/regression risk` and `test/proof adequacy` when capacity allows;
  otherwise pick the more relevant one.
- When the slice adds or changes hot-path code — code that runs per frame,
  tick, request, or chunk, or per item of a loop whose length depends on user
  input — also check it for unnecessary repeated work: a copy, parse, read, or
  rebuild of data the same operation already holds, where no ownership,
  freshness, validation, or snapshot reason calls for a fresh one. Remove such
  repetition the slice introduces. An optional performance mechanism — a cache
  that outlives the operation, a new index, or a new API that code outside the
  slice must adopt — needs a measured benefit and must fit the plan's
  non-goals; name any you leave out in the report.
- Reviewers only report: they do not edit, ask the user, decide deviations,
  classify findings, or commit, and tests they run are not proof. Give them the
  checks already run with their results; a reviewer runs a check only if it is
  unrun or to test a hypothesis it states. Verify each delegated finding before
  relying on it, then classify every material finding
  as `corrected`, `rejected`, `deferred`, `blocked`, or `reversed`; record
  `deferred` and `blocked` findings in the findings report.
- A finding `rejected` or `deferred` because its case is rare first records
  what happens when the case occurs, traced from source or a runtime check;
  evidence that the case cannot occur is enough instead. Rarity alone never
  dismisses a data-loss, security, permission, or core-path consequence the
  slice's own code causes: correct it in the slice when the fix is
  plan-preserving. Record any other such finding in the findings report with
  its traced consequence, or `Unproven` and its fastest proof path. When you
  ask the user about or report a rare case, state its concrete trigger and
  estimated likelihood.
- A correction that changes control flow, ordering, lifecycle, concurrency,
  priority, timeout, fallback, or first-winner behavior is a new change: re-run
  at least the perspective that found the issue and check the inverse or
  symmetric failure mode before closing.
- Review the final diff after corrections, then verify the acceptance criteria
  yourself.

## Return From Isolation

Honor the destination, method, project policy, isolation instructions and
commit limits. Before acting, verify the task, target, base, both tips,
worktrees, writer, index and files. Inspect interrupted operations and prior
delivery. Before any switch or integration, protect untracked and ignored
files from incoming paths. Reconcile reversals with the user's latest intent.
Leave another writer's checkout untouched and seek a safe alternative.
Bring pending edits back to the actual destination before committing. A
same-named branch in a clone cannot substitute for it. Refresh pending edits
on a moved base and repeat affected checks and review. Keep any backup until
return is verified.

Before switching or integrating commits, check ancestry both ways and match
every incoming commit to the task and exact tested tip. Even reverted
foreign work excludes that range. Verify prior delivery against refs and
contents without duplicating it. From any ancestor fast-forward the
remaining verified range. For compatible divergence, unless restricted, make a
local merge preserving both histories and dates, destination tip first and
tested tip second. This needs no separate approval. A linear-history rule bars
it. No return grants cherry-pick, replay or rewrite authority.

For a merge, review the combined tree against both parents and run affected
checks before advancing the destination. Prefer a clean detached worktree.
If needed, use the clean original checkout detached under exclusive control
when safe or find equivalent proof. Recover missing prerequisites. On conflict
or failure keep the destination unchanged. If the task allows a fix, make
and verify it on the task side, then rebuild and recheck the candidate.

Restore the intended branch where this task switched away, including after
a failed detached check. Respect any later user choice. Recheck both tips,
ownership, index and files immediately before applying any return. Recompute
and reverify on drift. Fast-forward to a checked merge in the destination
checkout.

Verify refs, parents, reachability, exact contents and preserved user edits.
Keep source branches intact. Never force a switch or move a ref behind its
checkout. When blocked, preserve both tips, pending work and a usable checkout.
Report what landed, both tips, the obstacle and the smallest remaining step.

## Progress Ledger

After verifying delivery, remove the slice's disposable worktrees, clones,
scratch copies and private build roots once their needed contents are
preserved. Keep unreconciled work and roots still needed for scheduled
steps. A merely possible use can wait for a new root.

When the plan has an `Implementation progress` section, verify any `Completed`
claim before relying on it, and after verification and review update only the
current item's status and evidence. Mark an item `Completed` only when all its
planned work is delivered and its verification and review are recorded;
otherwise record `In progress` or `Blocked` with the missing proof or
undelivered work and its next step. Never change contract sections through
the ledger, and never create a ledger the plan lacks; carry progress in the
summary instead. Leave status edits out of implementation commits unless the
user or project explicitly requires them there. Report pending status edits.

## Checkpoint Report

Name the plan, slice, review mode, finding dispositions, deviations, blockers
and remaining steps. Separate suite status from acceptance coverage. For each
skipped check give the reason and residual risk. Show what passed before
each commit. Carry accepted assumptions forward as unverified with their
revisit triggers.

Give sizes and reasons for retained disposable roots. For other build roots
the slice orphaned or found unused, give the size and removal command for the
user's decision. Leave them untouched unless asked and continue the work.
