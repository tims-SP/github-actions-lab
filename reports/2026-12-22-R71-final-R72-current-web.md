# R71 final / R72 current Rune Web recheck — 2026-12-22

## R71 verified — Q04/Q05 transaction policy

[CI 51045616398](https://github.com/tims-SP/github-actions-lab/actions/runs/51045616398), Lab ca04a5f2944c29599fe812f5b99f327d18fbdd19; elapsed 5m49s, execution 157604523638 and persistence 157608167858 both success. Results head before this report 26b2479e7850b4b660459feb22366871df32b4e1. Read actual job log and [full raw samples](../runs/51045616398-1/rune-motion-policy-r71-linux/stdout.json), independently recomputed contiguous final target streak and first-frame flags from every trajectory (32 rows, 5760 samples); all match reported summaries, all final streaks >=5. Two fresh hosts per combination agreed. 32/32 settle, 16/16 explicit Tx::instant correct on first sample, 0/16 default convenience path first-frame target. 

| Mode | 60 Hz simulated stable from frame | 120 Hz simulated stable from frame |
|---|---:|---:|
| Default, normal motion, color only | 24 (400ms) | 47 (391.67ms) |
| Default, normal motion, color + geometry | 26 (433.33ms) | 52 (433.33ms) |
| Default, reduced motion, either patch | 11 (183.33ms) | 21 (175ms) |
| Explicit instant, either preference / patch | 1 (16.67ms) | 1 (8.33ms) |

Reduced-motion shortens the default transition but does not make it immediate. The historical R6 default-first-frame failure is therefore reproduced and explained as observed motion semantics in this fixture, not a renderer color arithmetic failure. Keep R6 negatives and R16/R17 explicit-instant paired evidence separately. Recommendation for Cavetto's ordinary non-animated Mutation publication: explicit instant; intentional animation is separate. This is not native display latency, no new GPUI pair, no production integration, no system preference behavior guarantee on physical hardware.

## R72 started — Q01/Q07 current upstream Web

The original pinned R30 remains a failed Rune browser smoke (touch momentum, mirror 1205 vs 1024, font/clock diagnostics); see [R30 final](2026-12-21-R30-final-R31-linux-native.md). Upstream Rune dev at 12:24 UTC was 7ee62db4ecedbcb62578929f35c9ead219e7549e; GitHub compare against the original 295c17c77be13f6477935de0b390af7b1debc760 reports 998 ahead, 0 behind. Reviewed current web-smoke.mjs / input / clock and web-build.sh, rust-toolchain.toml (1.99.1). Current test retains original momentum, sliding context, fonts and page clock assertions, adds CPU click page clock and changed canvas selector. That gives a meaningful reason to recheck rather than repeat the unchanged old failing revision. GPUI main 424843ec7fd80495be12ed3d7daaa4f4dbc4dacf diverged from its pinned commit (438 ahead, 14 behind per compare); these are repository-wide counts, not API quality metrics or equivalence.

[New Lab workflow commit 65cdc290](https://github.com/tims-SP/github-actions-lab/commit/65cdc2900f8097a8dcd66b58855a903b70bec3a9), [R72 CI 51057127504](https://github.com/tims-SP/github-actions-lab/actions/runs/51057127504) observed in_progress. Separate current Rune SHA hard-coded only in this workflow; original pins.json is untouched. Reuses R30 Chromium setup and unmodified current upstream smoke, two fresh full browser sessions, input-only diagnostic if any fail, retains source scripts, logs, screenshots, exit codes, build lock and actual upstream SHA. Artifact pins.json is the historical Lab baseline, while scope.json/upstream-sha.txt identify the actual current revision. No changes to third-party engines or Cavetto. Checked main and queued/in_progress/waiting/requested (all 0) before new commit, push-triggered run confirmed, no duplicate dispatch. Workflow has not yet been build/run verified. This is newer-version functionality, not a same-revision correction or a paired performance score; software WebGPU and simulated touch, not physical device.

## Ledger

[Q01–Q13 checkpoint](2026-12-22-R65-final-R66-scene-lifecycle.md), [R70](2026-12-22-R70-final-R71-motion-policy.md). Q04/Q05 now have isolated default/reduced/instant evidence and a concrete publication policy; Q01/Q07 recheck new version only. Full gates remain partial, no final migration recommendation. Physical mobile devices, GPUI Android host at baseline, production VM, native physical GPU/media sharing/power, advanced effects and Hero/Presence/interactive animation remain unresolved. Do not count build or single-engine smoke as paired performance.
