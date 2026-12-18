# Dispatch record requirements

Requirement mode: freestyle

## Confirmed requirements
- R1. A display label can change only before the dispatch record is sealed, and only by its owner while online.
- R2. Sealing freezes the destination identifier and dispatched quantity.
- R3. The dashboard displays the original dispatch timestamp in UTC.

## Proposed defaults
- None.

## Ideas or options
- Bulk label editing is a proposal awaiting a later decision.

## Decisions needed
- Later decision: whether to support bulk label editing.

## Assumptions
- The existing owner check identifies the record owner.

## Out of scope
- Changing a sealed record's destination or quantity.

## Acceptance criteria
- A1. Opening the label editor on a sealed record shows read-only text with no save action (see [confirmed requirements](#confirmed-requirements)).
- A2. A label submitted through the edit endpoint after sealing is rejected, including when the caller owns the record and is online.
- A3. A non-owner or an offline caller cannot change a display label.
- A4. A sealed record rejects changes to the destination identifier and quantity.
- A5. The dashboard displays the original timestamp in UTC.

## Evidence and constraints
- The existing owner check and online-write rule apply to all label changes.

## Open risks and unknowns
- Bulk editing remains undecided and is outside the current slice.
