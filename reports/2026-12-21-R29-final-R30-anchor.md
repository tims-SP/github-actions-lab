# R29 final / R30 diagnostic anchor repair — 2026-12-20 UTC (2026-12-21 CST)

## Observed run
[R29 50656446498](https://github.com/tims-SP/github-actions-lab/actions/runs/50656446498), lab SHA `0d879832fe531bfc6ca08a652228d4c018c059a3`. GitHub jobs: Rune failure, GPUI success, persist success. Results archive commit `187f477e0d0f670955d7721df66fd30363c30c4f`. [Raw files](../runs/50656446498-1/).

- GPUI original upstream test passed for the second consecutive round (R28/R29). [Exit 0](../runs/50656446498-1/web-proof-gpui/upstream-test-exit.txt), [log](../runs/50656446498-1/web-proof-gpui/canvas-fallback.log), [result](../runs/50656446498-1/web-proof-gpui/result.json). Prior intermittent failures are not erased; no causal stability proof.
- Rune original full smoke failed at [sliding context length assertion](../runs/50656446498-1/web-proof-rune/web-smoke.log), line 268. The preceding momentum assertion therefore passed in this run, but it was not consistently reproducible across runs. The full smoke still fails.
- [Rune input-only log](../runs/50656446498-1/web-proof-rune/input-only/run.log) reports 12 input regressions passed, then a timeout at line 339 (image-route font resource wait); there is also a browser fetch error. No complete input-only success; no root cause established for font wait, mirror or fetch error.
- [Rune job log](https://github.com/tims-SP/github-actions-lab/actions/runs/50656446498/job/156309336128) shows the Lab Python diagnostic generator stopped on its uniqueness assertion: the earlier insertion for LAB_FONT_ONLY created a second occurrence of the exact font-wait anchor. No independent diagnostic executed. This is a Lab driver defect, not an upstream defect.

## R30
Main commit [13f7629](https://github.com/tims-SP/github-actions-lab/commit/13f7629a7ad2389d2f2fecbdc43d740226dbed2c) changes only the Lab workflow. Distinguish the inserted standalone font wait by explicitly passing its existing 30 s timeout and report anchor occurrence count on failure. No assertion is relaxed. Before committing, replayed all 10 literal replacement operations against the pinned upstream source in a static check; each matched exactly once. Actual Python execution, Node syntax check and browser outcomes still require CI. [R30 run 50662926890](https://github.com/tims-SP/github-actions-lab/actions/runs/50662926890) observed queued after the push. R29 was complete before push; no separate duplicate dispatch.

## Boundary
No upstream engine or Cavetto source changes. Chromium software GPU and different official workloads: functional evidence only, not paired performance or physical-device evidence. Prior Q01–Q13 scope and evidence retained; not all accepted. Do not treat the diagnostic patch or queued CI as a passing run.