# R72 final / R73 isolated Web diagnostics — 2026-12-22

## R72 actual evidence (Q01/Q07)
[CI 51057127504](https://github.com/tims-SP/github-actions-lab/actions/runs/51057127504), Lab 65cdc2900f8097a8dcd66b58855a903b70bec3a9; current Rune 7ee62db4ecedbcb62578929f35c9ead219e7549e. Started 12:26:36 UTC, updated 12:36:52 UTC, 10m16s. Browser job 157643736413 failed, persistence 157650474365 succeeded. Read raw job log and independently opened [archived run](../runs/51057127504-1/web-current-r72-rune) at archive head f36232137dfb2002bd9804a093dcc6e731cae985. Chrome 158.0.8127.88, Playwright 1.57.0, software GPU.

| Check | Evidence |
|---|---|
| WASM release build | succeeded; web-files lists app_bg.wasm 24,493,815 bytes |
| Full unchanged upstream smoke | 0/2, both exit 1 at web-smoke.mjs:253: touch release continues momentum |
| Initial GPU submit, canvas 1170x2280, idle submit/rAF counts unchanged, nonuniform screenshot | preceding assertions reached and passed in both full runs; no latency claim |
| Dedicated upstream input regression group | printed inputRegressions:passed with 12 named checks in input-only attempt |
| JPEG/PNG decode, 2x image cursor, cursor reset | preceding assertions reached before font timeout in input-only attempt, not independently logged |
| Full Inter faces | input-only timed out at line 339, despite all three font files being in the output listing; request timing/count/status not established |
| Page clock and CPU click clock | not reached |
| Full input-only script | exit 1, not an overall pass; also reported Failed to fetch and 404; attribution unresolved |

The newer upstream revision still reproduces the original R30 momentum failure. No proof this is an engine bug rather than a software-GPU/timing/test-harness interaction. Keep all R30 and R72 negatives; input-regression group is bounded evidence, not physical IME or paired performance. Do not infer sliding-context pass: full runs terminated before that check.

## R73 launched
Checked main/results and all four active Actions states (queued/in_progress/waiting/requested) twice, zero before push. Atomic fast-forward [Lab commit 4efbbd7](https://github.com/tims-SP/github-actions-lab/commit/4efbbd7f296658e1830af05f1a291d9ed0375cf0) with a Lab-only diagnostic driver and workflow. [CI 51069209256](https://github.com/tims-SP/github-actions-lab/actions/runs/51069209256) observed in_progress; no duplicate dispatch. Same current Rune SHA, unchanged application, upstream helper imports; original Lab pins unchanged. Six independent fresh browser processes: momentum (original coordinates/wait threshold with CDP dispatch times, input event trace, submit/rAF counts, before/after screenshots), input regression helper, image decode/cursor, full font resource count/status, upstream page clock, upstream CPU click clock. HTTP request/status and browser observations retained per mode; all modes run even if another fails. Font and image assertions remain separate, no weakening the original full smoke. Clock helpers remain unchanged, diagnostics are not identical workloads and are not paired performance. The new driver has not yet been compiled/run verified; CI checks Node syntax. The workflow summary scope string mistakenly says "original R73 full failure" due to a text replacement; it means R72, and the error is metadata only. No additional push to avoid triggering a duplicate run. No third-party or Cavetto changes.

## Ledger
[Q01–Q13 checkpoint](2026-12-22-R65-final-R66-scene-lifecycle.md), [R71](2026-12-22-R71-final-R72-current-web.md). Q01/Q07 current-version partial input and rendering evidence, full browser still negative. R73 targets previously masked failures and clock tests. All full gates remain partial. Physical mobile devices, GPU/power/media sharing, production runtime integration and advanced effects/animation remain unresolved; no final migration recommendation.
