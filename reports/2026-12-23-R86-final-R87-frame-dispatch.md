# R86 final / R87 zero-time frame correction (2026-12-23)

## Evidence
- R86 run: https://github.com/tims-SP/github-actions-lab/actions/runs/51265569174 ; paired job 158357734988 failed; persist job 158360449428 succeeded.
- Raw archive commit: 4f9e80e6d5e42a6c5520746cd855c2e759d5ab34; https://github.com/tims-SP/github-actions-lab/tree/bench/rune-gpui-results/runs/51265569174-1/rune-hero-r86-linux
- Reviewed 6561 CI log lines, archived cases.tsv, sample failure and exact archived driver. All eight state-update cells pass with reversal max_delta=0 pt (60/120 Hz, Tween/default, roundtrip/midflight). All eight pointer cells exit 101 on first opening press: observed callback count 0 vs expected 1 before next frame. No pointer reversal measurement was reached. Do not classify this as a motion or input engine defect yet.
- Pinned upstream press tests explicitly issue pointer events then frame(0.0) before asserting callback state: https://github.com/anomalyco/rune/blob/295c17c77be13f6477935de0b390af7b1debc760/crates/rune/src/runtime/input/pointer/press_tests.rs

## R87
Move callback-count assertions after the already-existing zero-time frame, for both opening and reversal. No threshold reduction, artificial state injection in pointer cells or animation settling. Hypothesis: R86 observed state before queued handlers ran. R87 preserves the 16 cells, existing 8 pt continuity / 1 pt endpoint thresholds, and logs both pre-frame and post-frame state. Compile and execution pending.
- Driver: d7a8b13b4c7299ec61e32a77e5e9a3b894e9a8e7
- Workflow: 342b113c44380329ea47a016e98e2cab7c4d5666
- Actual push-triggered run: https://github.com/tims-SP/github-actions-lab/actions/runs/51275778525 (in_progress when checked).
- Before submitting workflow, checked all five active run statuses twice: zero. No duplicate run; no edits to Cavetto or either upstream engine. Same pinned version. Single-engine headless virtual-time test, not paired GPUI performance nor physical device input/presentation.
- Q05 remains partial, overall Q01–Q13 acceptance incomplete. If R87 still fails, isolate initial press dispatch/hit testing independently of animation before further reversal claims. If successful, stop repeating the same Hero test and prioritize remaining acceptance gaps.
