# R37 final / R38 matched native startup and idle
Date: 2026-12-21 (Asia/Shanghai). Pinned upstream versions unchanged.

## R37 Q10 native two-window functional result
[CI 50707654570](https://github.com/tims-SP/github-actions-lab/actions/runs/50707654570) completed successfully: both native jobs and persist. Input commit 580960ef43f2a6eac361a3aea29159a1bb453116; raw archive commit a839c91f836319d81053508157d999c78b2cebe3. Read both result.json files, run.json and all three job logs. [Raw evidence](../runs/50707654570-1).

Both engines created two distinct 320x240 X11 windows in one process on Xvfb/software Vulkan. The common Lab fixture uses public window APIs and independent state objects. Four actual mouse clicks alternated A/B/A/B. All ten window color observations per engine matched the expected RGB exactly (the assertion allows a tolerance of 25 per channel). Event sequence exactly matched four expected events.

| Observation | A RGB | B RGB | Rune | GPUI |
|---|---|---|---|---|
| baseline | 255,0,0 | 0,0,255 | pass | pass |
| click A | 0,255,0 | 0,0,255 | pass | pass |
| click B | 0,255,0 | 255,255,0 | pass | pass |
| click A | 255,0,0 | 255,255,0 | pass | pass |
| click B | 255,0,0 | 0,0,255 | pass | pass |

Events in each engine: A true, B true, A false, B false. Both windows remained visible and the process alive until probe cleanup. This demonstrates bounded same-process native window state/input isolation, not cross-app security, multiple embedded Surfaces, lifetime after window closure, or performance. Separate runners, no physical GPU. Q10 partial; native two-window fixture passes.

## R38 Q02 next experiment
[Lab commit 89c78b3](https://github.com/tims-SP/github-actions-lab/commit/89c78b3f8d293c1fea5a7cbf6054fc21e00aa16b), [CI 50714200183](https://github.com/tims-SP/github-actions-lab/actions/runs/50714200183), in progress at check. Reuse the two validated R37 fixtures and pins, but build both and run sequentially on one Linux runner / one Xvfb session. Keep binaries, clean disposable upstream build trees between builds, preserve both build logs and lockfiles. No upstream tracked changes.

One warm-up per engine, then ABBA order repeated three times (six measured process launches per engine). Readiness defined as observation of both expected center colors in two windows. Includes polling, moving windows and capture overhead; not pure first-present latency or cold boot. Idle: wait two seconds then 21 samples at 0.5s interval over ten seconds, process user+system CPU as percentage of one core, RSS and thread count. Verify final colors and process alive. Retain individual trial results, logs, screenshots and aggregate raw JSON, including failures. Compare only if the execution verifies equivalent load and valid observations. No hardware power or physical GPU inference. Build binary relocation, repeated window discovery, and probe execution remain unverified until CI runs. Existing Q02 distinct-example observations remain labeled non-paired.

Remaining acceptance scope unchanged from [R36 checkpoint](2026-12-21-R36-final-R37-native-multiwindow.md), except Q10 gains native two-window evidence. No changes to Cavetto or third-party engine repositories. No duplicate R37 launch.
