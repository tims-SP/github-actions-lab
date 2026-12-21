# R56 final / R57 resolved dependencies — 2026-12-22 (Asia/Shanghai)

## R56 Q07: expanded bidi caret correctness
[Run 50891349746](https://github.com/tims-SP/github-actions-lab/actions/runs/50891349746) completed failure (8m49s); paired job 157088136819 failed at the probe's aggregate exit, not compilation. Both builds succeeded, all 16 observations completed, persist job 157093691696 succeeded and pushed archive 501696e657ca6de364c93bb0e4ec77be08fd1a78. Inspected both job logs, build/environment JSON, and recomputed counts from [caret-results.json](../runs/50891349746-1/caret-pair-linux/caret-results.json). Fixed upstream pins unchanged. Same Inter font bytes, fallback may differ.

| Corpus | Rune | GPUI | GPUI scan distinct/expected boundaries |
|---|---|---|---|
| ASCII | pass | pass | 12/12 |
| Hebrew RTL | pass | fail | 2/6 |
| LTR mixed Hebrew | pass | fail | 12/12 |
| RTL mixed Latin | pass | fail | 2/13 |
| Arabic RTL | pass | fail | 2/6 |
| Combining | pass | pass | 4/4 |
| Emoji ZWJ | pass | pass | 6/6 |
| CJK | pass | pass | 11/11 |

Rune 8/8, GPUI 4/8. Scan samples: Rune 1783, GPUI 1757. For the four directional cases GPUI failed RTL visual direction / interior hit reachability or embedded run direction/roundtrip. The LTR mixed case reaches all expected boundaries via scan but maps bytes 4,6,8 to the same x (56.54297) and fails interior roundtrip. RTL mixed returns only bytes 0 and 18 across 308 samples; Arabic returns only 0 and 10 across 102 samples. Rune reaches all expected scan boundaries in these cases. All hit results in the corpus lie on the selected grapheme boundaries for both engines. Original R55 assertions retained and negative evidence preserved. Embedded-run edge ambiguity excluded in the driver; Arabic assertion allows coincident shaped-cluster positions, requires at least one interior hit rather than full roundtrip. No claim of Unicode conformance, raster/fallback parity, IME, cross-platform or editor behavior; Rune API is doc-hidden. No upstream patch.

## R57 Q13: actual locked target-resolved dependency graphs
Before new work: main 81d838cc1a03ac51b9deba31a5e7c4a68a482529, results 501696e657ca6de364c93bb0e4ec77be08fd1a78; queried Actions in_progress, queued, requested and waiting (all zero). [Lab commit 465477c](https://github.com/tims-SP/github-actions-lab/commit/465477c1a65ae53ca518a1522f69561f66644d88) triggered [run 50903024924](https://github.com/tims-SP/github-actions-lab/actions/runs/50903024924), verified in progress. No duplicate dispatch. Reconstruct exact R15 GPU fixture and R56 text fixture dependency manifests and archived lockfiles from the fixed archive commit; R15 Rust fixture blob hashes verified identical between R15 and main. Resolve cargo metadata --locked --filter-platform x86_64-unknown-linux-gnu, keep root-reachable normal/build edges (exclude dev-only), collect source classes, package/version multiplicity and resolved feature lists, retain raw metadata, lock hashes, source and failures. These are two executed workload configurations, not whole-framework equivalent feature sets. Cargo's metadata graph does not distinguish compiler units, all host/build feature contexts, actual linked contents or maintainability. No build/runtime claims from R57 and no final quality ranking. R57 outcome not yet verified.

Q07 directional correctness has negative/positive evidence, not complete Q07. Q13 still partial. Other gates remain as indexed in [R50 checkpoint](2026-12-21-R50-final-R51-window-lifecycle.md) with subsequent reports. Hardware power/media sharing, actual six-platform parity, production Cavetto integration remain open; no Cavetto or third-party engine changes. Stop repeating directional probes at this pin unless new evidence warrants it.
