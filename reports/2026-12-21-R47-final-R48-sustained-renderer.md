# 2026-12-21 — R47 final / R48 sustained renderer
## R47 verified
Run [50790398143](https://github.com/tims-SP/github-actions-lab/actions/runs/50790398143), source a51d242b0a49d97fdd884fe4f035d2db32f94fb5, archive 694d18d5fae59f5923140ebd60f68e6b546a5dd7. Both paired and persist jobs succeeded (6m50s total). Read paired job log and all 18 pair summaries.
- 18/18 pairs passed; 756 timed frames across engines; 198,180,864 checked pixels, zero exceeding independent oracle tolerance 4/255, maximum observed oracle channel error 1/255, zero pair differences exceeding 4/255. Each frame covers opaque background/base and both individual and overlapping clipped translucent layers; alternating painter order exercised.
- Intel Xeon 6975P-C, four logical CPUs, Linux software Vulkan. Source-over on opaque target, not arbitrary blend modes or transparent target alpha. Build + render + synchronous readback; no real display FPS or hardware GPU inference.
- Median of three per-process median times (ms):
| quads | order | Rune | GPUI |
|---:|---|---:|---:|
|192|fixed|2.719633|1.860498|
|192|alternating|2.722876|1.810733|
|768|fixed|3.130963|2.334545|
|768|alternating|3.150739|2.337383|
|3072|fixed|4.803368|4.896587|
|3072|alternating|4.682107|4.882427|
GPUI faster 13/18 process pairs. Rune lower grouped median at 3072 quads. No claim of statistical significance.
## R48 started
Commit f063b2ebd931c602318ca0f069228aed40d36675, run [50800303382](https://github.com/tims-SP/github-actions-lab/actions/runs/50800303382) observed in progress. Q11 prioritized to avoid unbounded single-effect additions. Reuses R47 scene at 256 cells / 768 quads, 3600 timed frames per process paced at 60 Hz target, two processes per engine in reversed order, process RSS, CPU and threads every 0.5 s, p50/p99/max work time, count above 16.67ms. Full-frame hashes per parity and independent oracle on 14 sampled frames per process; bounded 14 MiB raw retention rather than retaining every frame. Hash consistency is not an independent oracle for every frame; hashing/logging/pacing overhead outside render timing, but included in process resource measurements. Not actual presentation FPS, power, long-duration production soak, or physical GPU. New code not yet validated by CI. No third-party or Cavetto changes.
## Remaining
Q01–Q13 not fully closed. R48 short sustained workload is only partial Q11 evidence. Physical hardware, mobile real input, effect gaps, media and Cavetto integration need separate evidence/explicit limits. No repeat of completed R47.
