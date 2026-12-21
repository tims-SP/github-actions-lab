# R42 final / R43 event timing (2026-12-21)

## Evidence
- R42 [run 50742788866](https://github.com/tims-SP/github-actions-lab/actions/runs/50742788866) failed native assertion; both builds and persistence succeeded (16m35s total).
- [Raw JSON](../runs/50742788866-1/native-motion-repeat-linux/native-motion.json), [failed trial log](../runs/50742788866-1/native-motion-repeat-linux/rune/native-motion-01/native.log). Archive commit 8800b8325f272e7c3d8cb6756c9e7e2bcfc69c19.
- Same runner, Xvfb, software Vulkan; four fresh processes per engine, ABBA BAAB in one display session.

| Engine / trial | Status | Expand first within 2px ms | Contract first within 2px ms | max intermediate plateau ms (expand/contract) |
|---|---|---:|---:|---|
| Rune 1 | fail | not observed in 2s | not executed | not computed |
| GPUI 2 | pass | 555.78 | 554.32 | 0/0 |
| GPUI 3 | pass | 555.43 | 555.25 | 0/0 |
| Rune 4 | pass | 554.54 | 506.56 | 31.38/31.50 |
| GPUI 5 | pass | 556.14 | 556.50 | 0/0 |
| Rune 6 | pass | 539.84 | 491.64 | 31.48/0 |
| Rune 7 | pass | 523.96 | 493.14 | 0/0 |
| GPUI 8 | pass | 556.36 | 555.53 | 0/0 |

Rune trial 1: input command returned after 2.76 ms, first 33 captures remained at 40px, first change capture interval 1522.41–1555.18 ms (52px), last three widths 214/216/216px; largest interval between capture starts 52.41ms. Log contains LAB_EVENT true, but no timestamp. This is a second observed long animation response anomaly, not an exact reproduction of R41's intermediate plateau. No engine root cause established. Other three Rune trials and all GPUI trials passed. All completed trials except Rune 1 had both event markers and correct geometry.

## R43
[Commit](https://github.com/tims-SP/github-actions-lab/commit/49001dec0f3243bd98db4c9a4c9ebdaa61eb4145) / [run 50751081586](https://github.com/tims-SP/github-actions-lab/actions/runs/50751081586) confirmed in progress. Reuse existing workflow and fixtures; separate Xvfb for ABBA and BAAB, so each engine goes first once. Record event log observation time, first changed screenshot, sampled process CPU times, and diagnostic summaries before assertions. Preserve 2s gate and original functional assertions; both batches attempted even if first fails. Event observation time is sampled, not callback execution timestamp; shared machine/cache effects not fully controlled. No third-party engine or Cavetto changes. Q05 open; no physical GPU or presentation frame timing claim. Q01–Q13 not complete.
