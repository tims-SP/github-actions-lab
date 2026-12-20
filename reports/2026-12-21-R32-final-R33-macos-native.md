# R32 final / R33 macOS native — 2026-12-21 (Asia/Shanghai)

## R32 Windows evidence
[Run 50675692570](https://github.com/tims-SP/github-actions-lab/actions/runs/50675692570), main a8a172a1a1711d86e909ea8b096e9bc3030a1667. Both matrix jobs and persist succeeded. Job logs inspected (release builds, artifact upload, results push). Archive commit 815375df7b36eceeda404dd37f1ce013a222f9d3; [directory](../runs/50675692570-1/).

| Observation | Rune | GPUI |
|---|---:|---:|
| Example | hello switch | input |
| Win32 client size | 420x400 | 300x300 |
| First nonuniform window observed (ms) | 360 | 375 |
| First capture colors | 141 | 282 |
| Input changed pixels | 1165 / 1165; round-trip 0 | 2791 |
| 10-second idle process CPU % of one core | 0 | 0.468048 |
| Last process RSS bytes | 42065920 | 37666816 |
| Last process RSS MiB | 40.12 | 35.92 |

[Rune result](../runs/50675692570-1/native-windows-rune/result.json), [GPUI result](../runs/50675692570-1/native-windows-gpui/result.json), [Rune samples](../runs/50675692570-1/native-windows-rune/idle.json), [GPUI samples](../runs/50675692570-1/native-windows-gpui/idle.json). Both hosted Windows 2025 environments report Microsoft Hyper-V Video and Intel Xeon Platinum 8573C, 4 logical processors. The display metadata does not prove a physical GPU or actual rendering adapter. Rune CPU delta was zero at sampling resolution, not proof of absolute zero CPU usage. GPUI input oracle only verifies visual change, not exact text contents. Each separate runner executes a different official example, one launch, 11 samples; startup is polling/capture-inclusive. Do not use these observations for paired performance ranking. Q01 Windows hosted native functional subitems and Q02 exploratory resources now have actual evidence, not complete Q01/Q02 passes.

## R33 macOS
Before the new commit, queried queued and in_progress workflow runs (both zero). New Lab-only [workflow](https://github.com/tims-SP/github-actions-lab/blob/dbd876e678d95b855b3edf32fe74ee23315c6f72/.github/workflows/rune-gpui-macos-native.yml) committed to main dbd876e678d95b855b3edf32fe74ee23315c6f72. Push triggered [50682019634](https://github.com/tims-SP/github-actions-lab/actions/runs/50682019634), verified in_progress. No duplicate dispatch.

Reuses pinned official hello/input examples, locked builds, artifact and optimistic results-branch persistence. Uses macos-15, captures OS/display/CPU/session and permission preflights, PID-owned Quartz windows, screenshots, foreground activation, Quartz synthetic mouse/keyboard events and image-delta checks; collects 11 process CPU/RSS samples. CI syntax-checks probe before execution. Probe is not yet run-verified; screen capture/accessibility/event permissions, graphics/Metal and hosted interactive session availability, window geometry and pixel-delta assertions are open. Capture or input failure requires diagnosis before any engine-defect claim. Different official workloads and hosted system, no physical GPU or paired performance claim. No upstream or Cavetto changes. Q01–Q13 remain open.
