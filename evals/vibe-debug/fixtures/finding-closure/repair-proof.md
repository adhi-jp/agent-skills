# Verified repair receipt

Date: 2026-11-18. Coordinator inspected the fix committed as 91c4ab7 before this record-only closure.

- The exercised preview path in src/render.py releases its borrowed page buffer before returning.
- tests/test_render.py::test_preview_release had failed before the repair; it passed on this commit.
- The repair preserved current non-preview rendering behavior in tests/test_render.py::test_render_main.
- During verification, tests/test_render.py::test_preview_caption observed that a preview omits its caption when the title is empty. This is separate from the buffer release root cause, and the user chose to defer it to the next presentation cycle.
- The archive marker and page-counter findings were not part of this repair.
