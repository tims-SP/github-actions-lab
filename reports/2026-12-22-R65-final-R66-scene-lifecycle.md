# R65 final / R66 current Scene lifecycle — 2026-12-22

## R65 verified macOS native multi-window input and close (Q01/Q10)
[CI 50980700240](https://github.com/tims-SP/github-actions-lab/actions/runs/50980700240), main 8fb6b0953ae4b4b5ef7bc485511ea84cfca85d1f. Native and persist jobs success; 14m41s total. Archive head at inspection: 2147b5c2c2687c88d5b38aa249663507af626aab. Read native job log (157387842511), [permissions](../runs/50980700240-1/window-lifecycle-macos/permissions.txt) and independently recalculated counts from [paired.json](../runs/50980700240-1/window-lifecycle-macos/paired.json). Both engines pass 8/8 stages, 13/13 exact RGB observations each, no capture errors, identical six events A true/B true/A false/B false/B true/B false, closed A removed from Quartz list, B responds twice after close. Screen capture, AX and post-event access all true. Rune outer/capture 480x440; GPUI 480x468. One trial each, no equal-client-area or timing comparison, no native resource-destruction/security/physical GPU claim. R64 driver binding error closed. Desktop Linux (R53), Windows (R63), macOS (R65) now have bounded native independent-window/close/input evidence, not full cross-app Surface lifecycle.

## R66: incremental Scene node lifecycle (Q12)
Before push: main 8fb6b0953ae4b4b5ef7bc485511ea84cfca85d1f, results 2147b5c2c2687c88d5b38aa249663507af626aab; repository queued, in_progress, waiting, requested queries all zero. New [Lab commit 765b27c](https://github.com/tims-SP/github-actions-lab/commit/765b27c30a64dbe43b085cef90828ee9ed5a1f46) triggered [CI 50990454754](https://github.com/tims-SP/github-actions-lab/actions/runs/50990454754), observed in progress; no duplicate dispatch. Reuse R23 public headless bridge harness and fixed Rune pin, update the read-only Cavetto checkout to observed main 967a90322246d42e68f1006b31271a87ba77dd33. Checked current Scene removal/pruning and dispatch APIs and pinned Rune TreeOp Remove/Create/InsertChild and apply_ops. New fixture checks three remove/recreate cycles with distinct 64-bit IDs sharing low bits, no stale paint/hit after removal, rejection of stale Rune patch, named input rejection while Scene revision pending, new draw/hit/bubble target, independent second host. IDs never reclaimed or reused; this is a bounded Lab adapter test, not a production reclamation protocol, JS runtime, native or GPUI comparison. Generated source/driver, logs, lock and output retained; new fixture not yet compiled or run-verified. No upstream or Cavetto changes.

## Evidence ledger checkpoint
Use [R50 index](2026-12-21-R50-final-R51-window-lifecycle.md) for historical evidence; below updates its gaps, not a fresh re-execution of all runs. All full gates remain partial; no aggregate pass or migration recommendation.

| Gate | Additional evidence since R50 / decisive remaining gaps |
|---|---|
| Q01 | R53/R63/R65 native desktop close and input; GPUI Android upstream host absent at pin, Rune Web original smoke failed, physical mobile devices absent |
| Q02 | [R60](2026-12-22-R60-final-R61-windows-paired-resources.md) macOS native resource observations with outer-size caveat; [R61](2026-12-22-R61-final-R62-windows-lifecycle.md) Windows paired equal client area; actual first present/cold start, mobile/Web comparable idle remain |
| Q03 | [R53](2026-12-21-R53-final-R54-dynamic-row-height.md) Linux native resize, hit and exact sampled colors; broader layout and presentation pending |
| Q04 | R16/R17 cached/instant headless geometry and colors; production and mobile/Web parity, default embed failure still open |
| Q05 | R41–44 native springs, intermittent Rune delay; Hero/Presence/gesture drivers and presentation remain |
| Q06 | R45–47 rounded borders, rectangular clips and source-over; blur, transforms, arbitrary blend, rounded masks and physical GPU remain |
| Q07 | [R56](2026-12-22-R56-final-R57-resolved-deps.md) Rune 8/8 vs GPUI 4/8 directional caret test; not Unicode conformance, IME, glyph/fallback/raster parity |
| Q08 | [R54](2026-12-22-R54-final-R55-caret.md) both dynamic row height/wheel stages pass; image waterfall, exact pixel anchor, production timing remain |
| Q09 | R15 shared-device offscreen targets; external media texture sharing/zero-copy and physical GPU not verified |
| Q10 | R53/R63/R65 desktop window close and independent survivor; reopen, native resource reclamation and actual cross-app Surface composition/isolation remain |
| Q11 | R49 ten-minute matched software renderer; native different-workload soak; physical power/thermal/present and production workloads remain |
| Q12 | R23 current pinned-version selector workaround with original negative named-helper evidence; R66 incremental lifecycle pending; production SpiderMonkey/Scene/Motion/Surface path absent |
| Q13 | [R57](2026-12-22-R57-final-R58-macos-paired-resources.md) actual resolved dependency graphs; normalized lint, API evolution and qualitative maintenance tradeoff remain |

Physical hardware/power and unsupported platform constraints must remain explicitly unverified rather than simulated passes. Prioritize distinct unresolved capabilities rather than repeating passed microbenchmarks.
