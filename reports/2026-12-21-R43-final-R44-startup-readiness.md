# R43 result and R44 startup-readiness diagnostic — 2026-12-21

R43: [run 50751081586](https://github.com/tims-SP/github-actions-lab/actions/runs/50751081586), native and persist jobs both successful; [raw data](../runs/50751081586-1/native-motion-repeat-linux). Lab SHA 49001dec0f3243bd98db4c9a4c9ebdaa61eb4145; raw archive commit 3302f3b886008fe647dba405e36d28787a399230. Eight result.json files read directly, no change to thresholds.

| Trial | Engine | Expand callback log observation (ms) | First changed screenshot end (ms) | Expand first within 2px (ms) | Contract first within 2px (ms) | Status |
|---|---|---:|---:|---:|---:|---|
| 1 | Rune | 1073.74 | 1105.56 | 1628.56 | 492.58 | pass |
| 2 | GPUI | 19.17 | 50.51 | 560.40 | 554.66 | pass |
| 3 | GPUI | 18.97 | 50.49 | 558.63 | 555.79 | pass |
| 4 | Rune | 19.02 | 50.52 | 523.31 | 492.21 | pass |
| 5 | GPUI | 19.04 | 50.51 | 554.35 | 553.93 | pass |
| 6 | Rune | 18.78 | 50.28 | 525.16 | 491.94 | pass |
| 7 | Rune | 19.05 | 50.50 | 522.92 | 490.48 | pass |
| 8 | GPUI | 18.46 | 49.91 | 553.72 | 561.22 | pass |

Rune trial 1 input command returned in 2.49 ms, width remained 40 px at 1073.64 ms; process CPU rose from 0.83 s before input to 1.90 s at that point (+1.07 CPU seconds). First changed frame at 1105.56 ms. No comparable long intermediate plateau in R43 (maximum 47.74 ms). Callback log observed late, so the first-input delay includes time before observable callback output, not merely spring interpolation/presentation after callback. High process CPU indicates active work during the delay, not proof of which thread or subsystem caused it. R41 mid-animation stall is not established to share this cause. Both engines pass existing 2-second functional gate; Rune responsiveness issue remains open. All data are software Vulkan/X11 observations, not physical GPU or frame-presentation measurements; press vs click API semantics differ.

R44: [run 50759847473](https://github.com/tims-SP/github-actions-lab/actions/runs/50759847473), Lab SHA 3b8d5ba49897edc08cd534401a9b57f2a9b2686f. Same fixture, threshold and screenshots; four separate Xvfb batches ABBA early / BAAB late / ABBA late / BAAB early, first input at 0.5 s or 2.5 s after initial valid screenshot (plus focus and pointer positioning). Four trials per engine per delay; each engine is first in one session per delay. Record launch-to-initial time, CPU at initial and after wait, elapsed time from initial to input. Purpose: test whether delay is associated with startup work and whether waiting changes it. Waiting is a diagnostic condition, not a fix or acceptance relaxation. R44 not yet validated. No engine or Cavetto changes. Continue Q01–Q13; avoid unlimited retries on one anomaly, retain negative evidence and proceed to remaining coverage after this diagnostic. No physical hardware results claimed.
