# R40 final / R41 native spring click
Date: 2026-12-21. Upstream pins unchanged.

## R40 variable-height native list, Q08
[CI 50728089887](https://github.com/tims-SP/github-actions-lab/actions/runs/50728089887) success, 13m55s, native and persist jobs success. Inspected both job logs, all four stages in [raw JSON](../runs/50728089887-1/native-variable-scroll-linux/native-scroll.json), and the workflow oracle. Archive commit 54499ae1b946e254508ada57d32576d2cf38b316. Input 0edb452442f97569c681c675bae0509903b58f28. Same Linux runner, X11/Xvfb/software Vulkan, 320x400 viewport, 10,000 rows, heights 16/24/32/40/48/56 px.

| Engine | stage | reported top index | complete interior bands | cumulative builder calls | cumulative unique indices |
|---|---|---:|---:|---:|---:|
| Rune | initial | 0 | 9 | 42 | 21 |
| Rune | down1 | 27 | 9 | 67 | 46 |
| Rune | down2 | 53 | 10 | 92 | 71 |
| Rune | return | 0 | 9 | 137 | 71 |
| GPUI | initial | 0 | 9 | 47 | 23 |
| GPUI | down1 | 14 | 8 | 155 | 36 |
| GPUI | down2 | 27 | 9 | 265 | 50 |
| GPUI | return | 0 | 9 | 744 | 50 |

Both PASS: each stage sequence_ok; within each engine initial/return scan identical; all complete interior bands within height tolerance 2px, RGB tolerance 25. Bounded unique row construction for this trajectory only. Rune known heights vs GPUI lazy measurement; different callback semantics and scroll distances; no performance ranking or exact absolute-row/pixel parity. No dynamic height mutation, masonry, physical GPU or touch fling claim. Inspected pinned recursive tree filenames for both engines: no dedicated masonry/virtual_grid filename found; Rune perf-monitor waterfall is not evidence of a virtualized masonry widget. This is not proof of API absence. Masonry remains unverified.

## R41 native spring animation Q05
[Lab commit 98d3e5b](https://github.com/tims-SP/github-actions-lab/commit/98d3e5b9a766140e46785ec7866b086c35cb93c6), [CI 50735125630](https://github.com/tims-SP/github-actions-lab/actions/runs/50735125630) confirmed in_progress. Checked main/results heads and active statuses (in_progress/queued/waiting/requested/pending all zero before commit). Reused R40 native workflow and public spring APIs already exercised in motion_rune.rs/motion_gpui.rs plus R37 native click pattern. Both new native fixtures render a centered red bar 40 -> 220 -> 40 px, real X11 clicks, spring config based on prior CPU test; check exact event order, multiple distinct intermediate widths, contiguous red pixels on middle scan line and last three samples within 2px of target. Save capture begin/end time, screenshots, logs and fixture/lock even on failure. The new fixture has not been compiled or run yet; hit target, transaction scheduling, animation clock and screenshot sampling are unverified. No FPS/presentation timing or equal-work ranking, no Hero/Presence/gesture claim. No modifications to tracked third-party engine or Cavetto. No duplicate workflow launched.

Remaining Q01–Q13 as in prior reports; Q08 variable-height native functional gap now has evidence. Physical device/power/GPU and integration limits remain. No global acceptance or migration approval.
