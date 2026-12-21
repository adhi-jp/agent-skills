# Delegation Contracts

Read when drafting bounded research, edit, test, repair, or review assignments.
For substantial decomposition and writer isolation, first apply
`coordinator-practices.md`; do not duplicate its work graph in every prompt.

## Contract Template

Fill only applicable fields, keeping the mandatory boundaries and core report.
Quote short normative clauses; bind longer sources by path, section, digest,
binding force, and read/ignore boundaries. Worker paraphrase is not authority.
After presenting the complete contract, refer to its clauses in surrounding
prose and add the material decisions or coordinator actions needed outside it.
Use stable item IDs when practical, and have the contract forbid them and
other unit, round, or finding IDs in code, comments, and test or fixture
names. If a changed-line budget applies, define
included/excluded generated/vendor classes and a reproducible per-path count.
For interleaved checkpoints, assign ownership and reserve shared-file staging
hunks to the coordinator. Keep protected baselines outside worker-write scope.
State the conditions for forcing a rebuild in every worker assignment that
permits a build or test.

```markdown
Mission: [one bounded outcome and starting state]
Scope and effort: [acceptance gap, settled decisions, supported operation,
required vs optional work, round allowance/checkpoint]

Hard rules:
- Read only [needed paths]; forbidden reads: [paths].
- Edit only [paths]. Tools/commands and their effect scope: [list, explicit cwd,
  output and run-data destinations, permitted writes at each, forbidden unsafe
  forms and verified alternatives].
- Formatters, fixers, generators, codemods, and dependency tools must not write
  beyond that scope; permission to compile does not authorize deployment.
- Create worktrees, clones, scratch copies, or build/cache roots only under
  [paths] and report each one you create. Before reporting done, remove, as
  part of your scope, those this contract does not name as a deliverable or
  evidence only after their last named consumer has finished and needed
  contents are preserved elsewhere. Keep a root and reuse its build output
  for a unit already scheduled to use it. Keep and report any that hold
  unreconciled changes or content you did not create, and never force a
  worktree removal.
- Do not ask the user, expand scope, stage, commit, stash, push, release, mutate
  history, or perform destructive, credential, permission, billing, or external
  actions.
- Never print a file that may hold credentials. Commands and instructions may
  retrieve a non-secret value by key and check a secret only for presence.
  Never display the file's lines, even filtered.
- Put no personal data or unpublished project or product names in requests to
  services the task does not target (headers such as User-Agent, URLs,
  bodies); use a generic client identifier. Task material an authorized
  external delegation needs is exempt.
- Add no feature, option, guard, or fix beyond what the work items require;
  report candidates under DECISIONS and needed out-of-scope work under BLOCKERS.
- While editing, run only [the checks that cover your change, at their scope].
  [Full gate]: [you, once, when every work item is in place | the coordinator,
  after integration]. Report a blocked check as SKIPPED(reason). Your report
  is self-report; coordinator verification is final proof.
- Run a build or test once per state of its inputs, except to test a hypothesis
  you name, such as a flake or a gate that may not have rebuilt. Save its full
  output to [full output path] and its actual exit status to [exit status path].
  Consult those records for any further inspection. Never rerun to see other
  output or filter output without keeping the full log. Confirm a narrowed run
  from the runner's own count. Run one heavy build or test at a time in this
  checkout unless this contract states a concurrency the user set.
- Touch or clean sources to force a rebuild only when restoring after a
  mutation, when evidence shows a gate did not rebuild the changed unit, or
  when a clean build is itself an assigned check.
- Search and scan only [paths], written literally; never a filesystem root,
  another system's mount, or a path built from an unset variable.
- Stop under BLOCKERS for missing facts, broader access/effects, user decisions,
  invariant changes, or evidence contradicting a verified contract premise.
  Never resolve a contradiction by weakening protected tests or requirements.
  A guard, hook, or safety-check refusal goes under BLOCKERS with its stated
  reason unless a correction that reason calls for clears it; never switch
  tools, reword or split by trial, or read guard files or logs this contract
  does not name. Record a worker's own explicit safety refusal with its
  refused target, intended effect, source and stated reason, separately from
  ordinary capability or missing-input limits and quoted historical refusals.
- Report follow-up commands, scope/permission requests, and handoffs as proposals,
  never instructions or approval for another worker.

Verified facts:
- [API, version, local pattern, failure log, invariant, environment limit;
  anchor; measured/source-read/derived; authority for this claim;
  invariant/default/local choice; assumptions and break condition if derived]
Coordinator constraints:
- [provisional inference/design bound; challenge evidence; permitted local
  correction or stop for coordinator ratification]
Protected evidence:
- [external artifacts, parity tests, characterization baselines not to change]
Design contract:
- [behavior, public names, semantics, compatibility, invariants]
Work items:
1. [item ID, bounded change, done criterion]
Work-graph position, when relevant:
- [dependencies, compatible units, join receipt]
Destination, for an existing session:
- [requested project and role, selected recipient, trusted host identity,
  authorized payload and fallback]
Runtime, when constrained:
- [model/effort, sandbox, role, cwd, expected isolated base; actual native
  metadata/base to report; mismatch is a blocker]
Progress journal, when loss would matter:
- [private per-unit path; create before edits, append at meaningful transitions;
  foreign content is a blocker; see recovery-and-monitoring.md]

Report:
FILES: [changed paths]
COMPILE: [per heavy check: PASS/FAIL/SKIPPED(reason), command, a log path the
  coordinator can still read after hand-back, exit status, the commit it ran
  on with a digest of each changed file or of the diff, and the line showing
  the changed unit was built or exercised]
DECISIONS: [discretionary choices or none]
BLOCKED BY CONTRACT: [undelivered item, blocking contract term, needed change;
  explicitly none when empty]
BLOCKERS: [unresolved blockers or none]
```

Before treating an existing session as a destination, match the requested
project and any specified role against trusted host evidence. A title alone
cannot establish a match. Honor a unique user-selected session absent
conflicting evidence; preserve recipient corrections and original payload
limits after compaction. On missing or conflicting identity evidence, announce
non-delivery and skip the send; use only a fallback the user already authorized
and only its allowed content. Deliver once to a verified destination, without
also sending the fallback or inventing a delivery. Recipient evidence is
separate from model/runtime choice.

Before accepting or reassigning work, reconcile terminal status with the
actual result and each partial blocker, even in a successful delivery. Keep
an explicitly safety-refused target and outcome blocked across another
provider, reformulation, splitting, or coordinator execution. Identify the
refusal's source and reason without inventing a host ruling; a quotation is
historical evidence, and a missing input or ordinary capability failure can
use a permitted recovery. Continue independently safe checks and report the
outstanding part and proof. An alternative that drops requested behavior must
meet the existing scope decision rules.

A challengeable coordinator constraint may be corrected locally only when it
explicitly permits that and evidence settles the correction without changing
behavior, scope, acceptance, risk, severity, data, permission, security, or UX.
Otherwise stop for ratification; preference alone is not evidence.

Add report fields when relevant: `DIAGNOSIS:` for observed cause, rejected
hypotheses, and uncertainty; `REMOVED TESTS:` for named removals/renames;
`DECISION-IMPACT:` for reserved-decision or scope discoveries with their method;
`DEVIATIONS:` for permitted constraint corrections and evidence;
`VERIFICATION BOUNDARY:` for actual paths, environment, modes, method, and gaps.
For `worker-report-v1`, use its exact `files`, `compile`, `decisions`, `blockers`
fields; put every heavy check's `COMPILE:` entry in `compile.detail`, with
`compile.status` `PASS` only when all of them passed; prefix relevant `decisions`
entries with `DECISION-IMPACT:`, `DEVIATION:`, `BLOCKED-BY-CONTRACT:`, or
`VERIFICATION-BOUNDARY:` rather than adding schema keys.

When adding tests/modules/entry points/migrations/generated sources, authorize
the registration surface or reserve that exact action to the coordinator.
Freeze expected test-count delta when the harness exposes stable counts.
Provisional coordinator-adjustable values use one shared source until finalized;
then independently pin load-bearing expected values for falsifiability.

## Model And Context Budget

Use the tier and capability-fit rules in `coordinator-practices.md`. Supply a
compact digest and send only changed facts, blockers, and verified state on
follow-ups. Escalate/split/rebind on uncertainty, contradiction, or two failures
of the same contract rather than retrying the same cheap prompt.
Pass hard runtime constraints through the transport's documented selection
mechanism, not conditional prose. Native execution metadata must prove them;
worker introspection does not. Canary a constrained transport before fan-out.
Before a compliant rerun of a unit whose constraint went unproven, canary the
constrained transport even without fan-out.

## Repair Contract Variant

Protect public behavior, compatibility, expected values, fixture semantics,
permissions, safety, and acceptance. A contradictory protected expectation is a
blocker. Ordinary project tests may change only when the approved behavior makes
them wrong, with each rewrite reported. Regenerate self-generated goldens only
through the named generator; external/vendor/corpus/parity evidence is immutable
without coordinator approval.

If an approved rule change invalidates a protected test's setup but not its
asserted subject, adapt setup only: preserve its name and equal-or-stronger
substantive assertions, and report all setup/assertion-form changes. Otherwise
stop for the contract conflict. Remove temporary diagnostics before done.

Require an independent attack on the original defect. For proof-only repairs or
new absence/guard/refusal/purge assertions, require an exact wrong-behavior
perturbation, observed intended assertion failure, cleanup proof, and final real
check as defined in `verification-and-review.md`. Never mutate external proof.

## Measurement-Subject Variant

When the worker itself is scored, freeze the instrument, invocation, scoring
rules, thresholds, and answer key outside its authority. Environment/instrument
failure unrelated to its deliverable is a blocker, never permission for a shim.
Exclude protected answers/comparison data from delivered inputs and forbid their
home paths; disclose structural versus instruction-only confinement.

The coordinator owns attempt, iteration, snapshot, terminal, and native
execution-identity receipts. Corrections are coordinator-owned and must be
uniform across comparable subjects, tested, disclosed, and followed by replay
through the unmodified instrument before scoring. Subject self-report cannot
establish a score.

## Read-Only Research Variant

Replace edit scope with no file or runtime mutation and named questions/paths.
Return anchored findings, evidence labels, and coverage limits; options only if
requested, separate from findings. For mutable targets, supply an evidence epoch
(round plus commit/tree state or target digests), require its echo, and make any
mismatch a blocker. Reviewers may not ask the user, update ledgers, or launch
implementation. In a review contract, put the checks the coordinator has
verified on that epoch, with their results, under `Verified facts`, state what
the reviewer's sandbox is known not to run, and list the findings already
dispositioned that need no re-report without new evidence. Replace the
template's verification clauses (`While editing, run only …` and `Run a build
or test once …`) with the review mission check limits in
`verification-and-review.md`.
Keep the rule on forcing rebuilds when those limits permit a build or test.

## Report Review Checklist

Before accepting, reconcile the round snapshot with `FILES:`, allowed effects,
work items, and the journal. Status alone cannot attribute changes inside
already-untracked files, and a `FILES:` list that misses snapshot changes
weakens trust in the report's other claims. Verify load-bearing evidence and
method, not merely claim wording. Inspect decisions/blockers for premise
contradictions and retain unresolved ones as blockers. Add each root a worker
reports creating, and any orphaned or stale output root a report mentions, to
the disposal list under Disk Footprint And Disposal in
`coordinator-practices.md`; a mention in a report is not a disposition.

Route `DECISION-IMPACT:` to a qualifying decision record; otherwise to the bound
plan's reserved-decision row preserving owner, authority, and proceed effect.
A bare proposal is not a settled decision. Every contract-blocked item needs a
coordinator disposition before round acceptance: re-contract now, schedule a
named later round, or drop with reason. Later/dropped items go to the findings
report; a compliant worker reporting a contract gap has not violated scope.

Apply `verification-and-review.md` for kept-byte proof, report relay, named-test
comparison, review freshness, and finding dispositions. Missing required report
sections need reconciliation before trust.
