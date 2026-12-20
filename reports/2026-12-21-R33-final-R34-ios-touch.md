# R33 final / R34 iOS simulator touch — 2026-12-21 (Asia/Shanghai)
## R33 macOS native evidence
[CI 50682019634](https://github.com/tims-SP/github-actions-lab/actions/runs/50682019634), main dbd876e678d95b855b3edf32fe74ee23315c6f72. Both native jobs and persistence succeeded; job logs and archived JSON/idle samples inspected. Archive commit bad32578bd4b58f891da6d5f0c93b7d74e43b00f.
| Observation | Rune | GPUI |
|---|---:|---:|
| First nonuniform window observed (ms) | 1202.654 | 2035.760 |
| Input pixel changes | 1113, 1113; roundtrip 0 | 2941 |
| Idle one-core CPU % | 0.012932 | 0.003332 |
| Last RSS bytes | 67584000 | 56606720 |
| Last RSS MiB | 64.45 | 53.98 |
| Idle sample duration s | 10.434 | 10.396 |

[Rune result](../runs/50682019634-1/native-macos-rune/result.json), [GPUI result](../runs/50682019634-1/native-macos-gpui/result.json), [Rune idle](../runs/50682019634-1/native-macos-rune/idle.json), [GPUI idle](../runs/50682019634-1/native-macos-gpui/idle.json). Both arm64 hosted runners, 3 logical cores/7 GiB. Captures had no errors. Actual system synthetic input and pixel delta, not exact text verification. Video metadata empty; actual physical rendering device unverified. Different official workloads, separate runners, single launch and polling-inclusive startup, not paired performance. Adds hosted macOS Q01/Q02 evidence, not complete gates.

## R34 iOS
Prior [Rune R3 screenshot](../runs/50508093002-1/verify-rune-ios-macos-15/simulator.png) and [GPUI R12 screenshot](../runs/50535861576-1/ios-recheck-gpui/simulator.png) visually inspected this round: both show the expected official example and Taps: 0, not just generic nonuniform screen. No input was asserted in those runs. R9 already verifies Rune Android emulator switch input; GPUI official Android host absent at pinned revision, not a new test failure.

Before new commit repository Actions queries returned zero queued and zero in-progress runs. New [Lab workflow](https://github.com/tims-SP/github-actions-lab/blob/cae74392321580c565ad905ec96272236131de22/.github/workflows/rune-gpui-ios-touch.yml) committed main cae74392321580c565ad905ec96272236131de22. Reuses verify.py, existing pinned build entrypoints and persistence; adds idb coordinate HID taps, screenshot regions derived from previously reviewed iPhone 16 Pro screenshots, stable baseline, two changes and Rune switch roundtrip oracle (GPUI counter region must not restore). Accessibility dumps optional; no exact counter/keyboard assertion. Explicit model and framebuffer-size guard, records failures. Homebrew idb version and toolchain compatibility, fixed geometry and simulator HID availability unverified; no upstream engine changes. First push-run lookup empty; do not claim it ran until Actions confirms. No duplicate dispatch. Q01–Q13 remain open.
