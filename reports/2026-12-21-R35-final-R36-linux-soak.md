# R35 final / R36 native Linux soak

Date: 2026-12-21 (Asia/Shanghai). Pinned upstream unchanged.

## R35: simulator HID repair verified

Run [50694411498](https://github.com/tims-SP/github-actions-lab/actions/runs/50694411498), Lab b3d2541adb12eb236d01d5eae90a187be40dc655; both matrix jobs and persist completed successfully. Logs confirm Xcode 26.0.1 for the HID step. Raw evidence archived at [runs/50694411498-1](../runs/50694411498-1), commit f99acb538a01d162712a66f9cf91bd2aa59399b3.

| Observation | Rune | GPUI |
|---|---:|---:|
| Simulator framebuffer | 1206 x 2622 | 1206 x 2622 |
| Baseline changed pixels (central region) | 0 | 0 |
| First tap changed pixels (button region) | 10844 | 4737 |
| Second tap changed pixels (button region) | 10844 | 3648 |
| Roundtrip changed pixels (button region) | 0 | 2216 |
| simctl launch command ms | 2244.71 | 1458.84 |

Both passed the existing assertions. Rune accessibility output after first tap reports Lights on, Taps: 1, switch value on. GPUI accessibility output exposes application and a text area; pixel changes show input response but are not an exact business-state oracle. Different official workloads and independent simulators; launch command duration is not first visible frame and is not a paired ranking. Device cross-compile is not physical-device run. No hardware GPU or power evidence.

## R36: extend verified Linux native probe

Main commit [aecd807](https://github.com/tims-SP/github-actions-lab/commit/aecd8075845f62bfe7bd4ce32aea22c9c48cbc43) extends the existing Linux native workflow with a 30-minute session, 60 input cycles, process CPU/RSS/thread samples and screenshot/pixel assertions, retaining the existing short probe. This supplements the headless stability lane (R18); not a replacement. The scope is distinct official apps under Xvfb/software Vulkan, not a matched performance comparison, physical energy measurement or proof of no leak. Raw JSONL samples/cycles and screenshots are retained even on assertion failure by the existing archive job. New probe has not yet executed; first query for push run returned no runs; check actual Actions before rerunning. No upstream or Cavetto changes.

Q01/Q02 partial; Q11 new driver pending execution. Q01–Q13 not fully accepted.
