# R57 final / R58 matched macOS native resources — 2026-12-22 (Asia/Shanghai)

## R57 resolved dependency evidence (Q13)
[CI 50903024924](https://github.com/tims-SP/github-actions-lab/actions/runs/50903024924) completed successfully (audit and persist), head 465477c1a65ae53ca518a1522f69561f66644d88, archive commit 70ab54030a8671fc116d1b70edc1f81f954405. Both job logs checked. [Raw evidence](../runs/50903024924-1/resolved-deps-linux/), [summary](../runs/50903024924-1/resolved-deps-linux/summary.json), four archived graphs, Cargo.lock, Cargo.toml, metadata, enabled features and logs. Recounted package and edge arrays from each reachable.json independently; counts agree.

| Fixture | Engine | Reachable packages (excl root) | Path | Registry | Git | Edges | Multi-version package names |
|---|---|---:|---:|---:|---:|---:|---:|
| R15 GPU | Rune | 45 | 42 | 3 | 0 | 244 | 0 |
| R15 GPU | GPUI | 363 | 14 | 340 | 9 | 862 | 12 |
| R56 text | Rune | 39 | 36 | 3 | 0 | 209 | 0 |
| R56 text | GPUI | 322 | 13 | 300 | 9 | 781 | 12 |

Exact archived fixture lockfiles and pinned framework revisions, cargo metadata --locked --filter-platform x86_64-unknown-linux-gnu; root reachable non-dev dependency graph, including build dependencies. GPUI has 8.07x GPU and 8.26x text package counts for these configurations; Rune implements more first-party subsystems, so fewer packages/dependency sources do not imply lower complexity, safer code, smaller binaries, or faster builds. These are not equivalent feature-minimal profiles, compiler-unit graphs, runtime loaded modules or a performance test. Q13 evidence strengthened, normalized quality and maintenance judgment remain partial.

## Scheduled verification re-run: avoid misclassifying old configuration failures
[50879914768](https://github.com/tims-SP/github-actions-lab/actions/runs/50879914768) at the same upstream pins has five failed verification lanes, eleven successful verification lanes, persist successful. Reviewed failed job logs and archived verification.json for all five lanes, detailed upstream text logs on all three OSes, Linux media/embed/GPU/integration/public-api logs and GPUI simulator log. The legacy verification profile repeats R3; R4 already investigated (see main experiments/rune-gpui/r3-diagnosis.md and r4-diagnosis.md).
* Rune text lib failed 16 Linux, 16 macOS, 19 Windows; release-gauge configuration already investigated in R4 (Linux/macOS passed with release gauges enabled; Windows residual failures). Do not count the repeated legacy failures as new defects without matching features.
* Linux Rune media P3 thumbnail 1 failed, embed host 4 failed, shader archive 1 failed, integration 61 failed, public API 1 failed. R4's more targeted results remain the relevant diagnostic evidence; no repeated identical retry.
* GPUI iOS sim build E0463 missing core; explicit pinned RUSTUP_TOOLCHAIN workaround already verified in R4 and subsequent real simulator input tests. Device-check succeeded in the scheduled lane. Do not turn this legacy script failure into a new platform regression.
* GPUI Android success is an unsupported-at-pin record, web lanes compile-only. Upstream performance suites do not qualify as paired benchmarks.
No broad workflow edits/redispatch this round, since the independent R4 evidence is already preserved and a broad push would repeat unrelated workloads.

## R58 Q02 same-runner macOS startup and idle
Main commit [0b75ab2f](https://github.com/tims-SP/github-actions-lab/commit/0b75ab2f9806afbc9720a5dfdb041ca1f6cd7214), [CI 50914283843](https://github.com/tims-SP/github-actions-lab/actions/runs/50914283843) confirmed in_progress; macOS setup completed and first build running. Before push main and four active run states checked, no active runs. New workflow reuses R38's identical two-window Rust fixtures and sequential pinned builds with original tracked source unchanged; adapts observation to PID-owned Quartz windows using the previously exercised native macOS screencapture method. One excluded warmup per engine, six measured fresh process launches each in ABBA order, readiness requires both expected red/blue center colors and final capture validates same window IDs and colors. Idle after 2s settle, 21 samples at 500ms intervals, process CPU/RSS/threads. Raw screenshot, process logs and partial failure JSON archived via existing persist pattern. This fills a material gap: R33 used different upstream examples, R38 was Linux only. No comparison across Linux vs macOS readiness polling procedures; no cold boot, scanout, hardware GPU verification, power or input claim. Driver not yet run-validated. No third-party tracked code or Cavetto repo changed. Q01–Q13 remain incomplete; physical-device constraints unchanged.
