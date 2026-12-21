# R58 final / R59 macOS window-discovery diagnostics
Date: 2026-12-22 Asia/Shanghai. Upstream pins unchanged.

## R58 Q02
[CI 50914283843](https://github.com/tims-SP/github-actions-lab/actions/runs/50914283843): native failed, persist succeeded, 27m42s. Lab SHA 0b75ab2f9806afbc9720a5dfdb041ca1f6cd7214; archive SHA 067af3633a1d12b61e97d3c0c958ddc9df464ce5. [Raw archive](../runs/50914283843-1/paired-native-macos). Read native job log, paired.json, probe and Rune trial log. Both release builds succeeded. Hosted arm64 macOS runner, 3 logical CPUs, 7 GiB RAM. GPUI 6/6 measured launches and warmup passed, 126 measured idle samples; Rune 0/6 and warmup failed the 60s two-PID-owned-window readiness assertion, no resource samples. No captures or capture errors in Rune results; trial-2 log empty. This is not evidence of an app crash, renderer failure, or 60s intrinsic startup. The probe only records windows after two onscreen layer-zero windows meet its geometry filter; it does not distinguish no windows, hidden windows, wrong geometry, or a count mismatch.

GPUI single-engine observations, min / median / max (not paired performance):
- ready_ms: 447.883 / 610.566 / 743.556
- cpu_pct: 0.720 / 0.754 / 0.845
- rss_mib: 45.859 / 46.172 / 46.359
Readiness includes capture and polling; CPU is process percentage of one core; RSS is process memory, not unique or system cost. No cold start, physical GPU, power or input validation.

## R59
[Lab SHA 6a9d038](https://github.com/tims-SP/github-actions-lab/commit/6a9d038809031f4dc9d9a2b5f05f9384d750e2f3), [CI 50924813210](https://github.com/tims-SP/github-actions-lab/actions/runs/50924813210), in progress. Before commit main and results checked and repository Actions in_progress/queued/waiting/requested lists all empty. Same fixture, geometry/color assertions, pins and ABBA order retained. Every second record all PID-owned Quartz windows including offscreen, layer, bounds, title, alpha, candidate IDs, app activation policy/state, RSS and thread count. One activation attempt after five seconds without readiness for either engine (recorded explicitly; do not pool assisted and unassisted readiness). On timeout attempt screenshots of layer-zero owned windows. Do not substitute diagnostics for successful measured trials. New probe not yet validated by CI. No upstream or Cavetto modifications. Q02 macOS paired comparison remains open; no new full Q01-Q13 acceptance claimed.
