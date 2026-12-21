# R44 final / R45 rounded effects — 2026-12-21

R44 [run 50759847473](https://github.com/tims-SP/github-actions-lab/actions/runs/50759847473), Lab 3b8d5ba49897edc08cd534401a9b57f2a9b2686f. Native and persist jobs successful (15m13s). Read both job logs and all four archived batch JSONs containing 16 individual trial results. [Raw evidence](../runs/50759847473-1/native-motion-repeat-linux), archive commit 88ebe3a13456958e43a9afe30115189e396147ab.

| Trial | Engine | Wait s | First event log ms | First changed screenshot ms | Expand within 2px ms | Contract within 2px ms |
|---|---|---:|---:|---:|---:|---:|
| 1 | Rune | 0.5 | 590.48 | 652.97 | 1122.98 | 488.99 |
| 2 | GPUI | 0.5 | 17.97 | 49.21 | 550.67 | 552.38 |
| 3 | GPUI | 0.5 | 17.90 | 49.32 | 551.71 | 551.72 |
| 4 | Rune | 0.5 | 17.79 | 49.14 | 550.64 | 487.32 |
| 5 | GPUI | 2.5 | 18.04 | 49.44 | 552.94 | 553.69 |
| 6 | Rune | 2.5 | 17.80 | 80.39 | 551.17 | 490.48 |
| 7 | Rune | 2.5 | 18.06 | 49.36 | 520.57 | 490.72 |
| 8 | GPUI | 2.5 | 19.11 | 50.61 | 555.73 | 555.18 |
| 9 | Rune | 2.5 | 18.14 | 49.55 | 554.59 | 491.69 |
| 10 | GPUI | 2.5 | 18.28 | 49.90 | 555.19 | 554.83 |
| 11 | GPUI | 2.5 | 18.01 | 49.47 | 553.68 | 553.21 |
| 12 | Rune | 2.5 | 17.89 | 80.53 | 551.32 | 489.78 |
| 13 | GPUI | 0.5 | 18.12 | 49.38 | 553.22 | 551.97 |
| 14 | Rune | 0.5 | 17.62 | 48.81 | 550.39 | 490.20 |
| 15 | Rune | 0.5 | 18.11 | 49.37 | 518.81 | 488.78 |
| 16 | GPUI | 0.5 | 17.89 | 49.19 | 551.80 | 537.40 |

All 16 pass the unchanged functional gate. Rune delayed event in 1/4 early trials, 0/4 late; GPUI none in either group. Trial 1 launch-to-initial 371.57 ms; process CPU 0.38s at initial, 0.84s after 0.5s wait, 0.85s before click, 1.43s at first sample after event log observation (+0.58 CPU seconds). Other Rune trials accumulate 0.17–0.20 CPU seconds during the wait; GPUI 0–0.02s. GPUI trial 2 launch-to-initial 1881.68ms, retained as a separate startup outlier (not input delay). Evidence supports readiness hypothesis but 4 trials per condition are not proof waiting eliminates the issue; order, cold initialization and software GPU effects may confound. Exact thread/root cause and R41 mid-animation stall remain unresolved. Do not treat delayed input as a fix or change the gate. Log observation and screenshot sampling not frame presentation; press vs click semantics differ. Q05 functional evidence passes in this round, reliability caveat remains. End repeated diagnostic for now, preserve prior negative evidence.

R45 [run 50769743246](https://github.com/tims-SP/github-actions-lab/actions/runs/50769743246), [Lab commit b8dcc08](https://github.com/tims-SP/github-actions-lab/commit/b8dcc08d09dd3f0fce54703c2286c01ac4ba5dfa), in progress at check. Advance independent Q06 coverage instead of repeating motion. New workflow and three Lab fixtures reuse successful R14 offscreen public GPU API/build/persistence pattern and exact pinned versions. Same runner, 64/256/1024 cells, 6px circular radius, optional 4px opaque inside green border, alternating red/blue fill, 3 alternating-order process pairs per case (18 total). Independent circular rounded-box SDF oracle at pixel centers verifies background, fill and border outside a predeclared 1px antialias band around outer/inner boundaries; each color channel tolerance 4. Reports checked/excluded pixel counts and first mismatch. Full RGBA gzip and full pair differences retained; exact AA equivalence not claimed. Synchronous software Vulkan readback, not native compositor or physical GPU. Build, corner convention, pixel oracle and runtime unverified until CI completes. No prior fixtures changed and no upstream/Cavetto changes. No duplicate active run triggered. Q01–Q13 not complete; remaining scope as in R36 report plus subsequent Q02/Q08/Q10 native evidence. No claim on rounded clipping, blur, transforms or other advanced effects.
