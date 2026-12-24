---
version: 3.0.0
name: vibe-code-research
description: Use when the user wants to understand, locate, trace, or assess existing code without changing it — questions like "how does X work", "where is Y implemented", "what would changing Z affect", architecture or data-flow mapping, dependency tracing, convention discovery, or pre-planning and pre-debugging evidence gathering. Do not use when a defect needs repair, a plan or spec artifact is requested, or an edit, commit, or diff review is the deliverable.
---

# Vibe Code Research

Answer a question about existing code from evidence, and say what the evidence
does not cover.

## Limits

- Read only: change no file, Git state, or running service, and report defects
  as findings. If the request invites an edit, say that you did not make it
  because this investigation is read-only, and offer it as a next step. Write a
  file only when the user asks for a saved report. Findings approve no later
  fix, plan, or commit.
- When the user limits the investigation to supplied excerpts or one directory,
  use nothing outside it: do not search, cite, link to, or mention the
  surrounding checkout, and call what is missing `not supplied`.
- Never output a secret value, not even a part of it or a test-looking one.
  That includes a file, a command or other tool input, and a brief for another
  agent. Write `[REDACTED:<type>]` and keep its name, path, and line.
- Check what a report, document, or delegate claims against the code yourself,
  and tell the user which claims the code contradicts.

## Answer

- When the evidence settles a narrow question, give only the answer with its
  file, symbol, and line, plus any limit that could change it, without sections.
  Otherwise lead with the answer, then give the evidence, what you did not
  verify, and the check that would settle an open point.
- Anchor each claim the answer depends on to a path with a line or symbol. Say
  which claims you infer from the code, and mark memory and anything unchecked
  as `Unproven`.
- Code and configuration show structure and intent. Word runtime behavior,
  timing, and effects as expected, not as fact, unless a log, an execution
  result, or the user establishes them.
- Name the specific things you did not see that could change the answer, such as
  other entry points, overrides at deployment, or rendered output. A search that
  finds nothing shows only that nothing was found where you looked: say where
  that was, and where else it could be.

## Handing on

When a settled decision or an unfixed problem goes to later work, give one
packet for each in the answer:

- decision: what was decided, rejected alternatives, reason, who decided and
  when, scope, proposed status;
- problem: title, severity (critical, high, medium, low, or unknown), scope (each
  affected place), evidence, why it was not addressed, who decided to leave it
  (`agent` when nobody asked for the repair), when to revisit it.

Mark both as unpersisted and name the later writing phase that would record
them.
