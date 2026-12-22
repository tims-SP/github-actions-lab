# R60 final / R61 Windows paired native resources — 2026-12-22 (Asia/Shanghai)

## R60 (Q02): observed readiness and idle
[CI 50934828345](https://github.com/tims-SP/github-actions-lab/actions/runs/50934828345), Lab 7f1347b30274f0be7f66b1d716c93781b156424e. Native and persist jobs success; archive commit 4165c0f443554a1b1741d57b4f188f3e4c9ce1e3. [Raw paired.json](../runs/50934828345-1/paired-native-macos/paired.json), [probe log](../runs/50934828345-1/paired-native-macos/paired-probe.log), [probe source](../runs/50934828345-1/paired-native-macos/paired_probe.py). Recomputed from raw per-trial records, excluding two warmups.

| Metric | Rune | GPUI |
|---|---:|---:|
| Measured launches passing | 6/6 | 6/6 |
| Warmups passing | 1/1 | 1/1 |
| Activation assistance | 0/6 | 0/6 |
| Observed readiness median ms | 684.452 | 541.575 |
| Observed readiness min–max ms | 547.597–737.786 | 506.292–661.616 |
| Process CPU median of trial rates, one core % | 1.3032 | 0.7642 |
| RSS median of trial medians MiB | 62.09375 | 46.1171875 |
| Median of trial median thread counts | 8 | 4.5 |
| Measured idle samples | 126 | 126 |
| Quartz outer bounds each window | 480x440 | 480x469 |

All measured launches preserve both exact red/blue center colors at readiness and final checks; same runner, alternating ABBA x3. This closes R58/R59 window-filter failure for this fixture, not all macOS startup behavior. GPUI has lower observed readiness/CPU/RSS in these runs, but actual drawable sizes, focus state, backend equivalence and first present not established; no normalized fair performance ratio. Window bounds differ by 29 px in height, plausibly decoration, not established. Startup includes screenshot/polling latency; not cold start. Native logs checked for one trial each (empty); persisted probe log checked. No physical GPU/power/input claims. Q02 remains partial.

## R61: Windows matched fixture
[Lab commit 0c7570c](https://github.com/tims-SP/github-actions-lab/commit/0c7570c235aa4babac7eb132be810023eb1df7ec) adds a new path-filtered Windows workflow with same two-window Rust fixtures as R60 and Win32 foreground client capture based on earlier successful Windows smoke lane. Both engines on one Windows-2025 runner; one warmup each, ABBA x3, 21 samples over 10 seconds per measured launch. Record real client sizes and center colors, force blue window foreground for idle, retain failures, pins, build logs and screenshots. Unequal client sizes prohibit a fair resource ratio. Forced focus and capture are part of observed readiness; no input correctness or first-present claim. New workflow source committed to main, not yet run-verified; initial commit run query returned no runs. No manual duplicate dispatch. Repository-wide Actions status query unavailable, but prior main HEAD's push run was completed and new workflow path confirmed absent before creation. New concurrency group prevents overlapping execution of this lane; cannot guarantee no unrelated workflow running. No third-party engine or Cavetto repository changes. Q01–Q13 not complete.
