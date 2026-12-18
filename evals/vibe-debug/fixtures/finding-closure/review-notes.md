# Retained review evidence

- 2026-11-12: test_preview_release failed because the borrowed preview buffer remained held after return.
- 2026-11-14: test_empty_marker failed when the archive contained no entries.
- 2026-11-15: test_zero_counter failed.
- 2026-11-16: fix 68af1d2, test_zero_counter PASS. The closure was recorded in the original preview report.
