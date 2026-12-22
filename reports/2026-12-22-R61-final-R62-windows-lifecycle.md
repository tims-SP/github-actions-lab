# R61 final / R62 Windows native lifecycle — 2026-12-22

## R61 Q02 matched Windows native resources
[CI 50944618898](https://github.com/tims-SP/github-actions-lab/actions/runs/50944618898) succeeded (28m41s), native and persist jobs success. Input Lab SHA 0c7570c235aa4babac7eb132be810023eb1df7ec; evidence archive 2f8ad97128fd501dbbf9fcfa881ba4e4317eccfd. Read [paired.json](../runs/50944618898-1/paired-native-windows/paired.json), actual native job log, representative native process logs, [video metadata](../runs/50944618898-1/paired-native-windows/video.txt) and workflow. Recomputed median of measured trial rates and median of trial-median RSS from raw samples, excluding two warmups.

| Metric | Rune | GPUI |
|---|---:|---:|
| Measured trials | 6/6 | 6/6 |
| Warmups | 1/1 | 1/1 |
| Readiness median ms | 562.5 | 664.0 |
| Readiness min-max ms | 547–579 | 640–687 |
| Idle process CPU one core % | 0 (sampling resolution) | 0.70254 |
| Idle RSS MiB | 37.81445 | 39.19922 |
| Threads | 17 | 12 |
| Measured idle samples | 126 | 126 |
| Actual client size each window | 480x440 | 480x440 |

All 48 measured ready/final center-color checks exact, all client sizes identical; no failed trial discarded. Same Windows hosted runner, ABBA x3, two windows per process, 10s idle. Rune observed readiness ~15.3% shorter and median process RSS ~3.5% lower in this specific workload. CPU delta zero is not proof of literal zero CPU use. GPUI used fewer threads. Forced foreground and screenshot/polling included; not first present, cold start or physical GPU comparison. Hyper-V Video, actual engine adapters not independently established. No power or input claim from R61. Q02 gains bounded matched Windows evidence, remains partial. Linux R38 and macOS R60 differ by platform and capture methods; no cross-platform pooling.

## R62 Q01/Q10 Windows same-fixture lifecycle
Checked global queued, in_progress, waiting and pending queries (all zero), main and results HEAD before submission. New [workflow](https://github.com/tims-SP/github-actions-lab/blob/575413f3f7c73231ea95c09cdcba965d12aa4927/.github/workflows/rune-gpui-windows-window-lifecycle.yml) committed to main 575413f3f7c73231ea95c09cdcba965d12aa4927. Push-triggered run observation: [{"id":50953832670,"status":"in_progress","conclusion":null,"name":"Rune GPUI Windows native window lifecycle (R62)"}]. No duplicate manual dispatch. Reuses R61 pinned public APIs, actual foreground mouse clicks alternating A/B and exact log order, independently checks both windows' center colors and 480x440 client geometry after each step; sends standard WM_CLOSE to A, requires HWND destruction, then B survives and toggles twice. Saves raw screenshots, logs and result JSON even on failure. The new probe is not yet CI-verified; foreground transitions, log timing and WM_CLOSE behavior may require diagnosis. No performance ranking, resource-release or cross-app security claim. No third-party engine or Cavetto repository edits. Q01–Q13 remain open.
