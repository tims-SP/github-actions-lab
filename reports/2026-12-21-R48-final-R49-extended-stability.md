# R48 final / R49 extended stability — 2026-12-21

R48 source: f063b2ebd931c602318ca0f069228aed40d36675. Run https://github.com/tims-SP/github-actions-lab/actions/runs/50800303382 completed successfully (paired and persist). Original evidence: [samples and traces](../runs/50800303382-1/sustain-pair-linux/), archived at 307b4d27ee276b1327b743d7e87ffbd4cc3c9275. Intel Xeon 6975P-C, four logical CPUs, Linux, software Vulkan, 512x512, 768 quads, alternating alpha order; ABBA (GPUI/Rune/Rune/GPUI), 3600 timed frames per process.

| Engine | Rep | Frames | P50 ms | P99 ms | Max ms | >16.67 ms | Wall s | Early RSS MiB | Late RSS MiB | CPU s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| gpui | 0 | 3600 | 2.386 | 2.739 | 3.286 | 0 | 60.94 | 112.21 | 122.21 | 21.74 |
| rune | 0 | 3600 | 3.309 | 3.835 | 5.621 | 0 | 62.43 | 166.68 | 178.68 | 38.50 |
| rune | 1 | 3600 | 3.304 | 3.748 | 4.262 | 0 | 60.93 | 121.05 | 131.05 | 37.71 |
| gpui | 1 | 3600 | 2.390 | 2.655 | 4.628 | 0 | 60.94 | 105.70 | 115.70 | 21.28 |

All four processes pass. 14,400 timed frames have exactly two parity hashes, identical across engines and repeats; 56 independent sampled images (14,680,064 pixels) have zero pixels beyond 4/255 and maximum channel delta 1. No measured build+render+readback interval exceeded 16.67 ms. This is not a presentation deadline measure: pacing, hashing, stdout, scheduling and oracle retention overhead are outside timed sections. CPU time is the last process sample, not energy; RSS is sampled, not precise peak. GPUI has lower timed P50/P99 in both repeats and lower last-sampled CPU time. Only two repeats per engine; no statistical significance claim.

Important confound: the R48 Rust fixtures accumulate fourteen 1 MiB sampled images in a Vec until exit. All RSS increases (10–12 MiB) are consistent with that evidence buffer; they cannot establish engine leakage. Rune also has a substantial inter-process RSS difference; its cause is unverified.

R49 changes only Lab drivers: [commit](https://github.com/tims-SP/github-actions-lab/commit/4c4c778ff956353f76c5648458edf517243b6bb9), [run](https://github.com/tims-SP/github-actions-lab/actions/runs/50810670088) confirmed queued. Same pinned public APIs, workload, ABBA order, now 36,000 timed frames per process / 144,000 total, target ten minutes per process. Stream oracle samples to disk rather than accumulate in application memory; sample paired parity every 3600 frames and final two frames, check cross-engine parity hashes; record completion intervals, P99, max and count >33.33 ms, plus 60-second RSS windows. Completion intervals remain headless readback observations, not display presentation. New drivers not yet built/run. No upstream or Cavetto changes. No duplicate run of R48. R49 is a bounded extension of Q11, not a claim of long-term physical-device stability or power validation.

Remaining: physical GPU/power, native presentation and platform-specific evidence remain separate; Q01–Q13 are not closed. Do not infer missing or unsupported capabilities from this workload.
