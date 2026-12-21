# Drafting

Read this reference in full before classifying input or asking any question,
including in response-only mode. Read it on a resumed turn if the full text is
missing from context.

## Output Modes

Choose the output mode first:

- **Artifact (default):** write or update the spec file — also for ideas,
  tradeoffs, "what do we need to decide?", and "just start coding" on an
  underspecified goal.
- **Chat-only:** only when the user explicitly says chat only, no file, or do not
  write. Write nothing, and close by saying no spec file was written and naming
  the exact user action that would create or update one; name an existing spec
  path as the unchanged target.
- **No-write fallback:** when writing is unavailable, unsafe, or declined,
  including a current spec that exists but cannot be read. Return the spec
  content in chat with its intended path and say no file changed; this is not
  chat-only mode.
- **Response-only:** when the user asks to classify situations or only to record
  a finish or handoff. Answer in chat without writing or fully rendering a spec
  and without saying one was written, keep every named spec path, and never let
  one case's artifact stand for others.

A host- or runner-designated artifact-capture path receives the complete spec
first in artifact mode, but it is transport only: `Current spec path` and the
chat summary use the repository-relative path as plain inline code, never the
capture path, a sandbox absolute path, or a link to either. It authorizes no
write in the other modes.

After writing the spec, refer to its sections for the full checklist, proposed
defaults, and settled requirements. In the summary, name each blocker,
required check, or unknown with its impact. Keep any required provisional
first-slice example and complete current question visible, including the
applicable options and concrete losses. Keep required handoff evidence
complete, including artifact identity and audit outcome when applicable.
When a no-write fallback delivers the spec in chat, return the complete
artifact.

## Spec Template

```markdown
# [Goal or Feature Name] Requirements Spec

## Spec metadata
- Current spec path: [repository-relative path]
- Last updated: YYYY-MM-DD
- Requirement mode: adaptive|strict-four-choice|lightweight-four-choice|freestyle

## User goal

## Evidence and constraints
[Decision-affecting repository evidence with paths, facts from material the
user supplied or named with their source, and unverified facts marked as such.]

## Current requirements
### Confirmed requirements
### Proposed defaults
### Ideas or options
### Decisions needed
### Assumptions
### Out of scope

## Acceptance criteria

## Open risks and unknowns
```

Separate the minimal first useful slice from later enhancements. When a first version
is unstated, form the candidate slice during classification, before choosing
the next question. Record it as an option in any spec written. Give a
provisional example of what a user does and what observable result would
show the slice works, even while details are open. Show the slice alongside
the question the interview already needs. Before deferring a feature,
check whether an unresolved relationship or constraint would force a
redesign of the first slice. Ask about that dependency now even when the
feature can wait. Keep the slice provisional until settled under existing
decision rules. If its scope itself needs a decision, ask which concrete
outcome matters, without a separate confirmation of the proposal.
Preserve explicit user requirements, high-impact and human-risk decisions.
Record other choices under `Later decisions` with revisit triggers.
An option that merely contains all the others belongs to end-state ideas;
retain combinations the user actually states. `Can default` holds only choices
that stay valid whichever optional surfaces are selected. Write the spec in
the language `Document Language` selects; when updating a spec in another language, write its headings, metadata
labels, and new and touched text in the selected language, keeping the user's
own wording, product names, paths, and identifiers where useful.

## Explicit Interaction Modes

Apply the first-slice and costly-rework question filter in each mode, without
changing high-impact or human-risk requirements. Options must be distinct
viable alternatives rather than a peer that only contains all others.

- `adaptive`: capture concrete requirements directly. Ask one focused decision
  question only as needed. Label options only when distinct viable paths help.
- `strict-four-choice`: one visible decision question per turn with three or four
  labeled options (three when a fourth would be filler). Each option states the
  requirement it adopts, its benefit, drawback, risk or assumption, and when to
  choose it; include one mildly challenging option. Every option must be viable
  under its stated conditions — no strawman, duplicate, or option contradicting
  confirmed requirements or evidence, and none relying on an unverified outside
  safeguard (make the safeguard part of the option or drop it). Plain-text
  labeled options are fine; never require host choice UI.
- `lightweight-four-choice`: one main question per turn, usually about three in
  total; options state the adopted requirement, main benefit, and main drawback;
  lower-impact details become proposed defaults or assumptions.
- `freestyle`: organize the supplied requirements with minimal follow-up, still
  stopping on every case under `High-Impact Requirements`.

## High-Impact Requirements

- **Contradiction, false premise, or breaking change.** When evidence or the
  current spec contradicts a requested requirement, or it would break an
  existing spec, API, data contract, workflow, or safety property, say what is
  wrong or risky with the evidence, explain the impact, and propose close
  alternatives. Keep the last
  evidence-supported behavior; record the request as an unresolved decision and
  the contradiction under `Evidence and constraints`, never as a confirmed
  requirement, default, out-of-scope rule, or acceptance criterion. The stop
  still writes the spec in artifact mode.
- **Mutually exclusive constraints** (migration, compatibility, data
  preservation): list the viable interpretations — such as copy-on-read,
  one-time migration, dual reader, no migration — each with its adoption
  condition, tradeoff, and user-visible or data-safety consequence; keep
  compatibility and rollback or recovery as blocking decisions and do not pick
  one for the user.
- **Destructive no-safeguard requests.** Blanket risk consent does not confirm
  dropping confirmation, preview, undo, backup, retention, permission, or audit
  safeguards: show the concrete risks and safer alternatives, then ask directly
  whether the no-safeguard behavior should be a requirement.
- **Bulk writes, imports, migrations.** Classify preview or review-before-write
  as its own decision (a post-write summary does not replace it), plus partial
  failure, duplicates or conflicts, permissions, persistence, and rollback or
  recovery.
- **Billing, permission, security, account, recipient, or routing changes.**
  Cover who may change it, what it may target, validation, when a change takes
  effect (pending and future sends, retries or reminders, telling added or
  removed parties), and
  whether auditability is required; choices affecting access, recipients,
  compliance, or billing are blocking.
- **Notification channels.** Surface channel-specific consent or opt-in,
  provider setup, cost, and compliance uncertainties without inventing provider
  facts.
- **Broad UX goals.** Make the first slice coherent for the user — feedback,
  error and empty states, recovery, accessibility, preview or confirmation —
  not merely cheapest, and record deliberately omitted user-visible behavior
  with its consequence.
- **Acceptance ownership.** Label a criterion only a person can judge
  `human-only`: no automated test, model review, or coordinator inference closes
  it, the human verdict is recorded verbatim with its qualifications, and a
  failed verdict reopens the affected requirement. Show material human
  execution effort (setup, time, infrastructure) in the affected criterion, keep
  inferred support environments as assumptions, and reuse consent already given.
- **Stronger-guarantee confusion.** When a capability could be mistaken for a
  stronger guarantee, require a structural boundary — schema, namespace, type,
  validation, or permission — not a label alone.
