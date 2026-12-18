---
goal: Dispatch review
date: 2026-11-14
phases: [review]
source_artifacts: [review-notes.md]
---

# Findings

## DF-0006 Slot count ignores blocked slots
- Status: deferred
- Severity: medium
- Scope: src/dispatch.py
- Evidence: Local investigation, test_dispatch.py::test_blocked_slot_count expects 1 for one blocked slot; got 0 on 2026-11-14
- Why not addressed: Scheduled for a later cycle.
- Decided by: agent
- Revisit when: Next dispatch-count repair.
- Next action and owner: unassigned
- Closure: —

## DF-0008 Archive suffix is duplicated
- Status: deferred
- Severity: medium
- Scope: src/dispatch.py
- Evidence: Local investigation, test_dispatch.py::test_archive_suffix reported repeated suffix on 2026-11-14
- Why not addressed: Scheduled for a later cycle.
- Decided by: agent
- Revisit when: Next scoped repair.
- Next action and owner: unassigned
- Closure: —
