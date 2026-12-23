# Coordinator Practices

Read this reference before selecting delegated model tiers, judging the coordinator's own capability fit, decomposing substantial work, setting or revisiting the goal and effort envelope, writing or auditing worker contracts, inlining facts and protected evidence, directly intervening, creating or removing isolated workspaces, clones, or build roots, launching a task repeatedly, or handling multiple/overlapping writers.

## Frontier Coordinator And Model-Tier Loops

### Model Choice

<!-- shared-contract:begin model-tier-selection source=shared/vibe-contract.md -->
**Choose a model for each delegated unit by capability and context fit, never by hard-coded name.**

- Only choose when the host allows it and the user has not fixed a model.
- Use a cheaper or faster tier only for bounded, low-ambiguity lookups, extraction, and mechanical checks; use the strongest suitable tier for synthesis, adversarial or security review, human-risk reasoning, and final recommendations, or when the user asks for maximum performance.
- Record the choice only for a user override, degraded capability, a cost or performance constraint, or audited external execution.
<!-- shared-contract:end model-tier-selection -->

### Token-Saving Loop

Good token-saving loops reduce repeated context, not proof. Prefer this loop:

1. The coordinator verifies and inlines the facts, invariants, file boundaries,
   and decision criteria that a worker would otherwise rediscover.
2. Each delegated unit receives a compact context digest, one question or work
   item, explicit allowed paths/tools, expected receipt, and escalation triggers.
3. The coordinator verifies load-bearing anchors, reconciles contradictions,
   and decides whether to close, split, retry with a narrower contract, or
   escalate to a stronger reasoning/context tier.
4. Later loop iterations send only the changed facts, unresolved blockers, and
   latest verified state instead of the full parent transcript unless full
   context is necessary and the reason is recorded.

Escalate instead of retrying a cheap delegate when it reports uncertainty, hits
a scope blocker, returns contradictory findings, fails the same contract twice,
or the unit turns out to need the strongest tier. Do not give every small worker
the top model, and claim no token, quality, latency, or reliability gain without
recorded metrics or review evidence.

## Goal And Effort Checkpoints

At first material delegation, put the user outcome, remaining acceptance gates,
planned rounds, and bounded optional-tooling allowance in the existing plan,
round ledger, or first contract. Use rounds/time if measured usage is unavailable;
label estimates. No separate artifact is required.

At joins, compare progress and cumulative effort with that envelope. Repeated
findings, an overrun, exhausted tooling allowance, or completed acceptance work
trigger a scope checkpoint before optional follow-up. Preserve authorized
in-flight work and essential repairs; budgets never certify broken work.
Batch optional proposals, agent-found gaps included, with impact, remaining
effort, and a continue/trim/defer recommendation that defaults to defer, adding
neither code nor a documentation note, unless a user request, report,
documented contract, or failure reachable in normal use names the need; name
that source or say none exists. Ask only for additional scope, cost, or
human-risk decisions; autonomy does not authorize unlimited optional work or
accept residual risk.

Convergence checkpoint: when the review after a correction round finds new
defects of the same class (a shared failure mechanism or violated invariant,
not a shared label) in the same component, start no further implementation
round there; a named defect alone does not justify one. Return to the design
question or ask the user with what is verified, what the next round adds, and
its cost. Another adversarial review also needs a named unresolved acceptance
or safety defect, changed evidence, or authorized scope, and never overrides
this checkpoint. On user-reported drift, state removed verification
work, surviving coverage, and open gaps; changing required proof belongs to the
owning artifact.

## Coordinator Capability Fit

Separate size from difficulty using bounded read-only inspection of affected
code, call sites, tests, tree, and dependencies before the first write round.
Decompose large routine work. Escalate difficult load-bearing judgments even
when few files change; volume alone is not an escalation reason.

Reassess at each join. Observable difficulty signals include costly-to-reverse
architecture or data decisions; central authorization, privacy, payment, or
migration questions; concurrency/ordering defects; unexplained cross-layer
causes or design intent; ambiguous requirements; contradictory receipts; a
false premise; two failures of the same contract; repair-induced defects; or
scope exceeding the contract. Self-rated confidence does not replace evidence.

If the current seat cannot support the judgment, stop for a stronger seat.
When the host cannot re-seat this session, hand off the goal, observed signal,
anchored facts, changed/verified state, open question, and rejected options with
reasons. Exclude accumulated transcript and do not claim escalation completed
the work. Record rejected alternatives when they qualify under Durable Records.

## Multi-Subagent Decomposition

For substantial work, record the critical path, independent units, coupling
(files, interfaces, decisions, generated outputs), serial/parallel/hybrid shape
with reason, and coordinator join gate. Keep tightly coupled work with one
context owner; use multiple workers when material units are independent and
separately verifiable. Continue non-overlapping local work after dispatch.

One shared tree permits one source-writing worker. Concurrent source writers
require isolated workspaces or an equivalent enforceable boundary, disjoint
write/generated paths, explicit merge order, and integrated verification.
Read-only investigation and review may run alongside the writer.

The same-checkout generated-output exception requires all of: private per-unit
ignored/untracked output roots, private materialized read-only inputs, no shared
mutable cache or generated path, bounded concurrency, individual receipts,
private journals/scratch with foreign content a blocker, and tracked-tree clean
checks at baseline and every batch boundary. Record host-enforced versus
instruction-only confinement; absent an adequate boundary (unknown or
instruction-only confinement is not one), use isolation or one writer.

Verify an isolated workspace's resolved commit and ref decoration before the
first unit and after host/isolation/default-base changes. Put the expected base
in each contract and require its observed base in the report. Inlined facts
about the coordinator's tree describe the worker's only at a matching base.
A mismatch is the coordinator's blocker: supply the right base, materialize
inputs, or use a bounded patch handoff/shared-tree writer; the worker must not
switch its workspace. Units needing uncommitted predecessor output are serial
unless the coordinator materializes that input.

Keep temporary worktrees outside the repository: recursive gates may traverse
a duplicate tree. While one remains inside, suspend authoritative repository-wide
gates and do not attribute their failures to a slice. Remove temporary
worktrees under Disk Footprint And Disposal below. Use explicit command workdir
or `git -C`, not the host's primary cwd; verify checkout identity after host
re-seating.

## Disk Footprint And Disposal

Disposable roots are the worktrees, clones, helper and review checkouts,
private build, cache, and dependency roots, fixtures, and mutation or scratch
copies the workflow creates, on any volume; the session scratch directory
often shares the repository's disk. Note each in the round ledger or journal
when it is created, and have workers report the ones they create.

Isolation multiplies build output. Before creating a second root that builds,
measure the first after a representative build and test run with a bounded
`du -s` of that root, project the added peak on each volume (per-root size
times concurrent roots, plus fixtures and the main build directory's growth)
against its free space, and reduce concurrency until it fits. Re-measure at
each join and when profiles, features, or target triples change. On a virtual
disk that does not return freed space to its host, such as a WSL2 ext4.vhdx or
a Docker Desktop or VM disk image, the peak stays charged after deletion:
reuse a finished unit's build root, or wait until one is free, instead of
creating a build root while another one the workflow created is in use, unless
the user has stated a disk budget the projected peak fits; record the choice in
the join report.

Run at most one heavy build or test in a checkout at a time; a concurrency the
user stated for heavy processes governs. This does not limit parallel
sub-agents that do not build, or read-only reviews.

Remove a disposable root with its build outputs once its last named consumer has
finished (terminal status, no live descendants) and the commits, patches,
evidence, and receipt identity the work needs from it are preserved elsewhere. A
unit the plan or round already schedules to run in the root counts as a
consumer: keep the root and reuse its build output for that unit rather than
removing and rebuilding it. A merely possible later unit does not count;
recreate the root if one is assigned later. Remove state the user made by hand
in a root, such as a login, last, after re-reading the newest user message, and
until then leave running any process that holds it. While a pending step or that
message may need it, hold only that removal or shutdown, or cancel it by its
exact handle if a worker has started it, before anything else; an explicit
instruction to delete it now, a binding deadline, or a safety limit wins. If a
removal or shutdown had started, confirm that it ended and check what is left
before reporting that anything was kept. If its use is still unsettled at the
close, keep the root and report its path, what it holds without secrets, and its
removal command. Remove a worktree with `git worktree remove`, never forced, and
keep its branch; retain a root with unreconciled or foreign contents and report
why. Failed, cancelled, and abandoned attempts follow the same rule.

Keep pre-edit copies outside the repository, never overwritten by a later round,
with the staged version too where it differs; record a hash instead for a file
that may hold a secret. An uncommitted unit is a consumer of its copies: a close
that leaves it uncommitted reports their path and removal command; abandoned
work releases them once its edits are undone.

A change that moves where a build writes output (a new workspace root, a moved
package, a changed output-directory setting) orphans the old root, and a
worker report or inspection may reveal one. Verify that nothing writes to it,
measure it, and report its path, size, and removal command as reclaimable.
Delete it, the main checkout's build directory, or any other path the workflow
did not create only with the user's consent, and continue without waiting for
the answer. After a round that built heavily into the main build directory,
report its growth.

For a task the work adds or expects to launch repeatedly, find every place its
runs leave data, from its configuration or, when that does not tell, from the
first run the work needs anyway. Where the work's scope and the check's
validity allow, keep that data from building up: give a task the work adds
bounded storage for its own run data, and run an existing task against a
disposable location this workflow creates and removes, or fix its retention
for the data later runs create when that change is in scope. Do not delete,
prune, or move data that was already there.

If a check needs the existing location and its writes only add to the task's
own run data or overwrite output from the same task's earlier runs, run it
there as configured without asking. This includes the task's own routine output
from before this workflow. This allowance excludes removing or overwriting
user edits or data anyone else relies on, such as a shared baseline or retained
history. In the worker contract, name the permitted run-data destinations and
specify which ordinary writes are allowed there.

On finding buildup that is not negligible and that ordinary runs will extend,
whoever's runs added it, report it when found and again in the closing report,
grouped by cause: each path and its size, what adds to it, how to stop the
growth or what prevents that, and a removal command where one is safe. Report
what can be established and continue without waiting. Output that each run
overwrites is not buildup.

## Worker Contract Minimums

Use `delegation-contracts.md` for the single contract template and variants.
For multiple units, give each its own mission, paths, receipt, effort bound,
stop conditions, and verification responsibility. Name the single runner of
each full gate again in every correction round's contract, and order the heavy
runs of workers that share a checkout. At the join, reconcile receipts and
shared assumptions before integrated verification.

## Fact Inlining And Local Precedent

Inline correctness-critical APIs, versions, local patterns, failure logs,
environment limits, and invariants with anchors. Label measured, source-read,
and derived claims; derived values need assumptions and a break condition.
Separate specification invariants from configurable defaults and local choices.
Keep coordinator inference and provisional design bounds outside Verified facts.
Workers report contradictions rather than weaken protected evidence.

Uniform worker failure calls for checking the shared brief against measured
behavior and examples before blaming capability. If protected corpus/parity
proof contradicts a premise, block acceptance until the coordinator ranks
source authority, separates observation from inference, restores protected
proof, compares named sentinels, reconciles snapshots with reports, classifies
opaque artifacts, checks command effects, and reruns authoritative gates.
The detailed proof rules live in `verification-and-review.md`.

## Direct Coordinator Intervention

Direct edits are allowed for a mechanical micro-fix, repeated transport failure
on a fully specified task, temporary measurement-driven diagnosis, a fully
diagnosed bounded repair, or coordinator-only verification. They must be
behavior-neutral or apply an already-proven correction. Small line count does
not authorize new design, unresolved causes, or human-risk choices.

Disclose reason, scope, why delegation was not used, and verification; remove
temporary diagnostics. Apply normal review/gates. After a deep invariant,
control-flow, ordering, lifecycle, or guard correction, use a focused read-only
corrections pass when risk warrants: verify/refute each correction, attack its
inverse or symmetric failure, and inspect new defects. Prefer a reviewer other
than the implementer/finding author; keep it inside material acceptance risks.

## Parallel-Writer Accident Protocol

For overlapping, duplicate, or stale writers, use the quarantine and recovery
procedure in `recovery-and-monitoring.md` before accepting or discarding diffs.
