# Route Selection Reference

Read this before performing a router-owned row, before publishing or changing a
live setting, when no commit-execution specialist is visible, and whenever a
commit turn prepares or inspects commit-message wording. Classification itself
is the table and tie-breaks in `SKILL.md`.

## Direct Implementation

Establish the surface, the acceptance, and the verification from the request or
local evidence before editing. When the surface is clear but acceptance or
verification is not, ask that one question, unless the answer would open a
second surface; then the work is planning. Make the smallest change that meets
the acceptance, adding no feature, option, guard, or fix it does not require
unless it closes a failure reachable in normal use or prevents data loss, a
security or permission breach, or a broken core path; run the verification; when
the edit hides, replaces, or keeps alive an existing screen or flow, take each
way back once after changing what can change meanwhile (search, item, size,
data); report the result, naming any addition you left out; create no spec or
plan. If the edit reveals a defect in existing behavior, a second surface, or an
unsettled acceptance, stop, report it, and classify the next turn to the row
that owns it. Read the decision and open-findings indexes before editing, and
write any qualifying decision record or findings entry before the row closes.

## Maintenance

Work under the repository's own policy: a dependency update includes its
lockfile and the verification that the tree still builds and tests; a build
repair fixes the build and nothing else; a test-only edit changes tests and
their fixtures only; a chore stays within the paths the request names; release
preparation happens only on the user's explicit request, and each release,
version, tag, or push action inside it stays separately consent-bound.
Reader-visible coupling the repository requires, such as a changelog or README
line, is part of the unit. A defect the edit reveals makes the next turn
`debug-and-repair`. Read both indexes before the edit, and write any qualifying
decision record or findings entry before the unit closes.

For a repository publication-readiness judgment, bind the verdict to the exact
candidate tree and outgoing commit range. The release coordinator checks all
tracked text in that tree, including unchanged scripts, instructions and docs,
and separately inspects outgoing commit subjects and bodies. Check Windows
drive, mounted-drive and POSIX paths even without a username. Classify by
whether another checkout can use the location under the documented platform
contract: a tracked or build-required path can still depend on one machine.
Keep justified standard platform locations, portable variables and clearly
illustrative examples. Report affected repository locations and consequences
without echoing private values. Distinguish missing coverage from no matches,
and recheck changed evidence before relying on the verdict.

Keep delegated review inside its frozen target. A clean release diff proves
only that scope, not the candidate tree or outgoing history; the release
coordinator owns the broader checks. Any unresolved machine-local dependency
or missing necessary evidence prevents an unconditional clean verdict. Apply
the user's release condition: withhold readiness and conditional publication
while necessary evidence or corrections remain, and permit the clean verdict
on complete corrected evidence. Editing, publication and history operations
retain their separate authority. Do not expand an ordinary commit or diff
review to a repository audit.

## Disposable And Orphaned Roots

In both edit rows, removing the clones, scratch copies, and private build roots
the edit created, once nothing needs them and their needed contents are
preserved, is part of the row's scope and is not destructive cleanup; keep one
whose contents are unreconciled and report why. Remove state the user made by
hand there, such as a login, last, after re-reading the newest user message, and
until then leave running any process that holds it. While a pending step or that
message may need it, hold only that removal or shutdown, or stop it if it has
started, before anything else; an explicit instruction to delete it now, a
binding deadline, or a safety limit wins. If a removal or shutdown had started,
confirm that it ended and check what is left before reporting that anything was
kept. If its use is still unsettled at the close, keep it and report its path,
what it holds without secrets, and its removal command. When the edit moves
where a build writes output, such as adding a workspace root or moving a package
or its output directory, report the old output root with its size and removal
command for the user's deletion decision and continue; never delete it or the
main build directory unasked.

## Live Settings

Before publishing or changing a live setting, read the current state, confirm
the target's identity, compare every field the user will see with neighboring
entries, and finish review, so one approval normally suffices. Prepare a
rollback of only the fields you change. For shared settings, use a dry run and,
right before writing, check by hash that nothing changed since the read; if
something did, start again from the read, rollback included. Make the narrowest
change, then read the result back from the side the user sees. This adds no
question and replaces no consent rule.

## Workflow Control

`cancel workflow` clears live routing state; `replace workflow` clears it and
starts the new goal as a new workflow. A specialist finish gate closes the
requested work, not session activation. An unrelated top-level skill, mode,
request about another project, or no-work question is an ordinary interruption;
a later same-project work request gets a fresh route without another invocation
unless the user ended the workflow. A directly chosen skill or mode governs
its own request and related follow-ups. A stale-context clarification asks
one question and routes nothing until it is
answered. At the finish gate, report an unpersisted carry-forward packet as
unpersisted, with the one action that would persist it. This row writes
nothing.

## Commit Execution

When a commit turn needs message wording and `vibe-writing` is visible, it is
auxiliary authority for the message only: subject wording, body value,
verification wording, durable references, trailers as content, and multi-line
transport shape. History authority stays with the commit workflow, project
rules, and explicit user consent.

When no commit-execution specialist is visible, report
`matched-but-unavailable` and run the commit under the commit-selection
contract yourself, without waiting for the user to choose to proceed, with the
same file-set, message, and post-commit checks, taking message guidance from a
visible `vibe-writing`, or otherwise from repository commit rules, recent local
history, and any supplied checkpoint message. A skill that offers only a commit
command may help execute that fallback; it is never the primary route.

For an automatic fold in this fallback, check the target's own defect,
the commit-selection ref exclusions and ancestry of other worktree HEADs.
Shared work, a separate-commit instruction or uncertain eligibility requires a separate
commit. Record the original HEAD. For older targets also require a linear
replay, no dependency on later commits, no missing required trailer and a
clean tree after the fixup. Abort a failed replay and verify recovery to the
fixup before rewording it as a separate commit. Stop on uncertain recovery
or a final tree differing from the fixup tree after replay. Check the stored
message and combined patch at the new target and report the original and
replacement SHAs.
