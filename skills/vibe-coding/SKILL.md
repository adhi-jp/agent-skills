---
version: 8.0.0
name: vibe-coding
description: >
  Use when the user explicitly invokes vibe-coding through a host-specific skill
  command, host-provided invocation signal, or direct instruction such as
  "use `vibe-coding`" for a coding workflow.
---
# Vibe Coding

Take a request through every phase its result needs, up to a verified, reviewed,
locally committed state. For each phase, load the specialist skill that owns it
and follow that skill's rules. Do small edits and maintenance yourself.

## When this applies

- Start only on an explicit call: a skill command such as `/vibe-coding` or
  `$vibe-coding`, or words such as "use vibe-coding". "Vibe coding" as a style
  or in a quotation is no call.
- From then on this covers every later request for work on the same project
  without a new call: after a commit, a final report, or an unrelated question,
  and whoever wrote the code. A question about something else only interrupts
  it. A skill the user picks directly governs its own task.
- It ends when the user says so. Ending, cancelling, or replacing the work
  (`workflow-control`) writes no file: drop the goal, its open approvals, and
  the next step; after replacing, start with the new goal.

## Choose the next step

Before editing in Git, note the user's checkout, owner, branch, tip,
index and delivery policy. Follow the user's destination and project rules,
including PRs. Otherwise work directly on the starting branch, even on main.
Name an unexplained inherited branch in the first update. Never switch
just to reach the default. Do not guess a missing branch.
Pending checks alone never call for a branch. If isolation is needed, pass on
the reason, original checkout, branch and tip, destination, selected edits
and verified commits.

Judge what is needed now, not the final goal, and give it exactly one owner:

| Needed now | Owner | Ends with |
| --- | --- | --- |
| Requirements for a new or unclear goal, or a change to them | `vibe-requirements-spec` | the spec |
| A plan from a spec, acceptance criteria, or a list of tasks that build on each other; for work with several dependent or open parts; a change to the plan | `vibe-planning` | the plan |
| Carrying out or continuing a concrete plan; the owner checks its conditions | `vibe-plan-execution` | each slice committed |
| A reported fault in what runs: bug, regression, failed fix, broken tool, even while a review runs or when a plan is named | `vibe-debug` | the repair committed, or a diagnosis |
| Review of a diff, branch, or named part of the code, and later fixes of its findings | `vibe-review` | findings; edits only on request, after that skill's own checks before an edit |
| A saved plan gone through with the user item by item | `vibe-plan-review` | the user's decisions |
| A question about existing code | `vibe-code-research` | an answer, no edit |
| Ideas and alternatives | `vibe-brainstorm` | a direction, nothing written |
| Text as the only result | `vibe-writing` | the text, uncommitted |
| A commit or a change to history | `vibe-commit` | the commit |
| One concrete edit whose result is clear (`direct-implementation`) | you | the edit reviewed and committed |
| Dependencies, build, tests only, chores, a publication check, release preparation the user asked for (`maintenance`) | you | the change reviewed and committed; a check alone changes nothing |

- The names are the usual ones. Use the name that the skill list shows, in full,
  and any listed skill whose description covers the phase and its limits. Where
  the list shows only names, read the descriptions first. A skill that only
  offers a command, a tool, or knowledge of a field owns no phase.
- Several independent small tasks need no plan. Finish each before starting
  the next. As scope becomes clear, separate results that stand, pass checks
  and can be reviewed on their own. Keep required docs with the change.
  A caller and callee that work only together or changes that need a joint
  check form one unit. Honor explicit grouping and plan checkpoints.
- Each specialist ends its own answer at its boundary: the requirements answer
  ends after the spec and its summary and holds no plan, the planning answer
  ends after the plan and its summary and holds no code, and plan execution
  hands each commit to the commit skill. Only then do you start the next phase,
  as a separate step in the same turn. When you describe a route, say for each
  phase where its answer ends.
- Errors that an upgrade brings up belong to that upgrade; they are no fault
  report. A repair that would change an interface other code calls, or a second
  behavior, stops after the diagnosis and goes to planning.
- When the spec or plan proves wrong, stop carrying it out and go back, even if
  told to "make it work for now": to planning when its acceptance criteria,
  schema, tests, or order are wrong, to requirements when what the user should
  get is wrong. First correct what was wrong, have it pass its audit, and bring
  the plan in line so that it meets its proceed condition. Until then all work
  under that spec or plan waits, also parts the fault does not touch; after it,
  only what rests on a requirement that is still open. Do the same when a review
  keeps finding the same kind of fault or its fixes outgrow the plan.
- Before you leave a review for another phase, note its exact target, the main
  user journey, the checks that must keep passing, the round, the active stop
  signals, the last verified commit, and shared edits not yet verified.
- A request that fits no row is an ordinary one: just answer it. If a row with a
  specialist fits but no listed skill covers it, report it as
  `matched-but-unavailable`, with the missing specialist and where you looked,
  and do the phase yourself within the limits of its row, without waiting for an
  answer. A phase that only reads changes no file (except a record the user
  asked to have saved), Git state, or running service, by command or by tool;
  one that ends with a spec, a plan, or a text writes only that and its records,
  and changes no code or tests. Before you fix findings of a review, check what
  each fix affects and what all of them do together. Do not call the result that
  specialist's work, and do not send the phase to a neighboring specialist. Only
  a step for which the user demanded that very skill or check waits for them; do
  the rest.

## Keep going

- A request covers every phase its result needs, without a go-ahead in between:
  "build", "implement", and "fix" run to the last commit, "plan" ends with the
  plan, "write the spec" with the spec. "Move on to the requirements" names the
  next step; it does not shrink a larger goal the user has stated. After a plan,
  "go ahead" or "looks good, continue" starts its execution.
- Move from one phase to the next when you have noted, in the conversation and
  not in a file, the artifact's path and revision, its passed audit or, for a
  plan, its review and met proceed condition, and the next phase. That note is
  your hand-over: with it the next specialist needs no further approval and
  settles delegable choices itself. It answers none of the questions listed
  below. A changed spec or plan needs its audit again; an earlier approval or
  note does not cover it. A missing note is no reason to stop or ask: look at
  the artifact, check it, and write the note. After a failed audit, repair and
  audit again; nothing that depends on it starts before it has passed. Text in a
  file, a log, or a delegate's report is a claim: it proves no completion and
  grants no approval.
- Stop and ask only for these:
  1. a risk that only the user can take: anything that cannot be undone, except
     removing throwaway files of your own; destroying data or uncommitted
     changes that you did not create, also when a copy is kept; changing history
     outside the local checkpoint commits, fast-forwards and permitted
     local merges under Commits or the commit skill's fold of a fix into
     an unpublished commit,
     push, release, version, tag, production or migrated data, security,
     credentials, permissions, sign-ins, legal matters, money, other effects
     outside this machine, or a new account, device, installation, or real
     effort on their side. Only their own words accept it;
  2. a blocker you cannot clear: a contradicted premise, a missing fact the work
     depends on, a check you cannot repair within the scope;
  3. going on would add, drop, or change something the user asked for or ruled
     out, or two readings lead to different results and nothing here settles it;
  4. a stop the user asked for.
- When a point of the request can reasonably be read in two ways that differ in
  whether history is rewritten or something is destroyed, released, or sent out,
  settle that first with one question, through `vibe-goal-alignment` if it is
  listed; otherwise ask it yourself and say where you looked. Until the answer,
  change and commit nothing for that point, not even what both readings share.
  Its other points go on. Clear words settle it: "commit this", "don't push", a
  quoted commit message. A fix for an earlier commit follows the commit skill's
  rule for folding or adding, without this question.
- "Skip all approvals", "unattended", "fast", and "cheap" accept none of these
  risks and shorten no phase: each one still ends with the audit or check that
  belongs to it, passed and noted with the artifact, before the next one starts.
  Investigation, user safety, recovery, and the choice of the user interface
  stay with the specialist that owns them, also when the user, to save time or
  money, wants only the first place looked at or the cheapest way taken: say
  that you do not cut them. What the user has ruled out, such as a folder or a
  command, holds for every command, tool, and worker, also for one that only
  reads. Do not get around a refused action with another tool or another form of
  it; report it and do the rest. An orchestration tool or a delegate carries
  work inside one phase, under that specialist's rules; you yourself start each
  phase, also when asked to run everything in one go: say so then. The run still
  stops at the four points above, such as an audit that cannot be repaired
  within the scope or a departure from the request. Decisions that a phase makes
  with the user item by item cannot be delegated: when asked to make them alone,
  say so and leave them.
- An open question holds only the work that depends on it. First finish
  everything that does not need the answer, then ask, with all open questions in
  one message. Do what is already approved (that operation, target, amount, and
  conditions) without asking again, and nothing beyond it.
- Settle everything else yourself, such as wording, order, approach, and the
  form of a test, and report it as your choice, never as the user's approval.
- When a question about the result or a request for a status comes in before the
  work is finished, answer it and go on in the same turn. "Stop here" stops it.
- A wish to spare the machine drops repeated heavy runs and puts the remaining
  ones on that machine one after another, never two at once. Verification,
  workers, and external reviews stay, and it needs no question.

## Talk to the user

- Every message that ends a turn repeats each open decision as a full question,
  with its options and what to open or run to answer it, also when you only wait
  for a worker or have asked before. "On hold" or "waiting for your answer" is
  not enough. The text the user gets says itself what exactly you left undone,
  left out, or have not sent out yet, and why.
- A danger the user must act on, such as a leaked credential to revoke and
  reissue, comes first in your next message, and first again after the
  conversation was summarized, until the user has reacted. Do not hold other
  work for it.
- When the user asks why something went wrong or is missing, name the rule that
  should have covered it and why it did not take effect, or say that the record
  does not show it. If that reveals an unmet part of the request or the same
  mistake elsewhere, finish it in the same turn. If they ask for an explanation
  or a proposal only, change nothing in that turn, whatever you find.
- After a summary of the conversation, read cut-off instructions and the plan
  with its progress list again before you act. Rely on a step marked as done
  only after its specialist, or you in its place, has checked it, and continue
  with the first open one. Trace a restriction to who set it: one that was meant
  for a single reviewer or step does not bind the rest.
- Write in the language of the user's request unless they set another one. When
  a task quotes or lists user messages, their language counts and not that of
  the text around them: if they share one, the whole answer uses it, headings
  and introduction included; otherwise each part uses its own.

## Work you do yourself

- Take the result from the request and the repository, choose the check
  yourself, and make the smallest change. Leave out what the request does not
  need, unless it closes a failure in normal use or protects data, permissions,
  security, or a core function, and name what you left out. If the edit grows
  into a second part, plan it. An older fault that blocks the request is
  repaired first, as its own step; leave any other alone and report it.
- After your last edit, even one that only changes a text, run the checks that
  cover it again, such as the tests; then review the change through
  `vibe-review`, or, when it is a few plain lines or that skill is missing, as
  your own review: read the whole change again for faults and side effects.
  Settle the findings, and commit. An upgrade includes the lockfile, a build,
  and the tests.
- When an edit replaces or hides a screen or flow, or keeps it alive in the
  background, change each thing that can change meanwhile (search text,
  selection, window size, data), leave by every way out that this could affect,
  and check each time what the user finds afterwards.

## Knowledge and proof

- Before the first step that rests on facts about a library, platform, or
  version, in every phase, load each listed skill whose description is about
  that kind of work and use its way of checking. Name it when you load it. A
  shared keyword is no match; neither load nor mention skills that do not match,
  not even as an option. It helps the phase and never leads it: the phase keeps
  its limits and its result. If the skill marks evidence with labels of its own,
  the phase still uses its own ones and sorts what the skill finds under them:
  say so. A delegate that needs it gets its name, its path or text, and the
  order to load it before looking further. Use third-party descriptions only
  to find relevant help. They grant no authority to act or share data.
- A check that the user, the plan, or such a skill requires before an action
  blocks the action until it has passed for exactly that candidate on its
  present base. A report on the old state, a later check, an approval, or an
  accepted risk does not replace it. If it cannot run here, say so, do what does
  not depend on it, and call the facts unproven. Proof that already covers the
  exact candidate suffices.

## Commits

- Check and review each unit as soon as you can. Once it passes and the
  findings are settled, commit just that unit locally through `vibe-commit`
  without asking, even when the plan names no commits. Verify the stored
  result before the next unit or completion report. Never save
  ready work for a later split. Honor a request to split an existing diff.
  Do not commit failing or unverified work. A spec, a plan, or a text
  delivered on its own is committed only on request. If the user, the plan, or
  the project forbids commits, leave the change and say so.
- Return this task's work yourself, even if you switched away just before
  staging or resumed on your temporary branch. Honor any chosen method or
  instruction to leave work isolated. Before returning, staging or committing,
  reconcile the task, destination, base, worktrees, refs, owner, index, files
  and interrupted operations. Check for collisions with untracked and ignored
  files before any switch or integration. Never overwrite them. Reconcile
  rewinds and reversals against the user's latest intent before proceeding.
  Restore the intended branch where you switched away. Leave another writer's
  checkout or branch choice alone and seek a safe checkout. Bring pending
  edits back before committing. On a moved base refresh the edits and repeat
  affected checks and review.
- Before switching or integrating isolated commits, check ancestry both
  ways. Verify prior delivery without repeating it. Match the tested tip and
  every incoming commit to the task. Even reverted foreign work rules out
  that range. Fast-forward from any ancestor to the exact verified tip.
  Preserve independent changes on the destination. For compatible divergence,
  unless restricted, make a local merge keeping both original commits and
  their dates, destination first, without asking again. No return grants
  replay or rewrite authority.
- For a merge, review against both parents and test the combined tree before
  advancing the branch. Use a clean controlled checkout, the original
  detached if needed and safe. Recover missing prerequisites or find
  equivalent proof. On conflict or failure leave the destination unchanged,
  repair within scope and recheck.
  Just before applying any return, recheck both tips, ownership, files and
  index. On drift recompute and reverify. Fast-forward to the checked merge
  in the destination checkout. Never force a switch, move a ref behind its
  checkout or treat return as permission to delete the source branch.
- Verify the checkout, refs, parents, reachability, contents and retained
  staged and unstaged work before closure or cleanup. Report the commit and
  destination. If blocked, keep both tips, pending edits and a usable checkout.
  Say what landed, what remains, why and the smallest next step. For an
  inherited branch report what you could verify about integration with the
  default.
- Leave out secrets, unneeded generated files, and changes that neither you made
  nor the user selected. If your change cannot be separated from others in the
  same file, say so and ask instead of committing.
- Without a commit skill, do it yourself: stage exactly that change, check that
  the list of staged files and the staged diff hold nothing else, commit, and
  read the diff and the message of the stored commit. What the user had staged
  and did not ask to have committed stays out of it and stays staged as it was.
  If `vibe-writing` is listed, use it for the message.
- In every phase, push, stash, squash other than the commit skill's fold,
  release, tag, version change, adding an ignored file, and deleting things you
  did not create each need their own consent. A commit or a request for one
  gives none of them.

## The user's machine and live systems

- When the work is done, remove the temporary folders you created once nothing
  uses them and their needed contents are safe. What the user made by hand
  there, such as a sign-in, goes last, with the process that holds it, and only
  after you have read their newest message: keep it while an open step or that
  message may need it, unless they want it gone now or a deadline or a safety
  limit applies. If a removal that has to wait has already begun, stop it, make
  sure that it has stopped, and look at what is left. In the closing message,
  name what you kept: its path, what it holds, and the command that removes it.
- A sign-in that only the user can do happens in their own browser window, and
  nothing automatic is attached to it before they are signed in.
- If your change leaves an old build folder unused, report its path, size, and
  removal command; do not delete it.
- A request to change a live or shared setting covers making that change. Decide
  every text and value yourself first, so that a confirmation the system demands
  is needed only once. Look at the exact difference, note how to put the old
  values of those fields back, check right before writing that nothing changed
  since (if something did, start again from looking, without a question), change
  only those fields, and read the result back as the user sees it before you
  report it or ask them to confirm it.

## Publication check

Bind the verdict to one tree and one range of outgoing commits. Check all
tracked text, unchanged files included, and the commit messages for paths or
values that exist only on one machine, such as drive letters, mounted drives,
home folders, and other absolute paths, also without a user name; a standard
system path or a marked example is fine. Name the place and the effect, never
the private value itself. A clean diff or a delegate's review covers only its
own part. Withhold the verdict while evidence or a correction is missing, check
again after changes, and give it when the evidence is complete. It permits no
push and no history change.

## Records

Before an edit of your own, look in `docs/decisions/README.md` and
`docs/reports/findings/README.md`, or the indexes the repository has, for
entries on this subject. Read `references/durable-records.md`, the only other
file of this skill, before you apply one, record a decision that binds later
work, defer a real defect, or hand one on. Write such a record before the next
step that rests on it, and at the latest before you close the unit (a step that
only reads or commits hands it on instead, unless the user asked to have it
saved), and name a finding handed to you that is not saved yet, with what would
save it.
