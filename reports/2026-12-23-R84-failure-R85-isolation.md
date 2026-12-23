# R84 failure and R85 isolation (2026-12-23)
 
R84 run: https://github.com/tims-SP/github-actions-lab/actions/runs/51246916343
Pinned Rune: 295c17c77be13f6477935de0b390af7b1debc760. Original Lab: 9951ff68e61a100bd350bef0fe4cd47cb8984ae1.
Build and evidence persistence succeeded; runtime job failed. Read archived frames.log and fixture source, and actual job log. Artifact 17626192950, sha256 389b2fd574f6e9fb3978ea75740e9e1529f9d375d49c3dc301451502c6fc8305 (metadata, not independently downloaded).

| Case | Result |
|---|---|
| 60 Hz roundtrip, explicit tween, click | PASS |
| 60 Hz midflight reverse, explicit tween, click | FAIL closing discontinuity |
| 120 Hz roundtrip | NOT RUN (fail-fast) |
| 120 Hz midflight reverse | NOT RUN (fail-fast) |

60 Hz reversal: step 7 [103.828125,72.390625,184.73438,136.17188], step 8 [21.5,20.9375,297.9375,218.5], max component jump 113.20312 pt vs original 8 pt limit. Both press events were delivered. 60 Hz roundtrip reached both endpoint rects. This is an observed discontinuity in the tested pinned configuration; exact root cause is not established. It is not a claim about every Rune curve, latest upstream, screen presentation or GPUI comparison.

Upstream pinned integration tests in crates/rune/tests/integration/matched.rs exercise midflight retargeting using default matched motion and rt.update. R85 separates these two factors (explicit 0.24 s tween/default, click/direct update) at 60/120 Hz and both scenarios, keeping endpoints and original discontinuity tolerance. Each case runs in its own process; logs and exit codes are saved even if other cases fail, and overall workflow fails for any failed case. No upstream source changes. Direct update is a diagnostic control, not an input test. Still virtual-time presented geometry, not physical refresh or paired performance.

R85 driver commit 749ba99ecfc24a86831acd7775d1b3573001456b; workflow commit 7b543cd392d24670e640ce1b16017ef795c8e27f; observed queued run https://github.com/tims-SP/github-actions-lab/actions/runs/51256009726. Prior to launching, all five checked active run statuses were zero on two checks. R85 compilation/results pending at this checkpoint. Q05 partial; Q01–Q13 overall not complete.
