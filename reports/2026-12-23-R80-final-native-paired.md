# R80 final — same-host native media readback, 2026-12-23

[CI 51186141011](https://github.com/tims-SP/github-actions-lab/actions/runs/51186141011) media job 158093035775 and persist job 158119137530 both succeeded. Lab main a2857563de773352b29df429daf97e44777a38bf, archive 01f768931b2deeabed370ff7f4936979903cce7f. [Raw results](../runs/51186141011-1/native-paired-r80-macos/), summary and actual media log checked. Recomputed each group median from all eight archived stdout.jsonl files, excluding first three phases; 120 total frame observations, 96 timed samples, zero reported channels beyond tolerance, Rune max error 0, GPUI max error 1. Driver independently checked each final image before compression; this review recomputed raw timing and error counters, not an independent decompression of each RGBA file.

| Resolution | AB/BA round | Rune p50 ms | GPUI p50 ms |
|---|---:|---:|---:|
| 64x32 | 0 | 6.452863 | 3.140297 |
| 64x32 | 1 | 2.9770725 | 3.0062295 |
| 1920x1080 | 0 | 46.734550 | 37.0320945 |
| 1920x1080 | 1 | 56.269445 | 35.619119 |

Median of two process medians at 1080p: Rune 51.5019975 ms, GPUI 36.32560675 ms; GPUI 29.47% lower elapsed time in this specific benchmark, and lower in both orders. Small workload has a large order/process variation, no consistent winner. Two repetitions do not establish statistical significance.

Same Intel hosted macOS, Apple Paravirtual Metal GPU, full-range NV12 with neutral chroma. Timing covers import, scene/target setup, render and synchronous CPU RGBA readback after source buffer construction. Not GPU-only, decode, presentation, physical device, zero-copy, or sustained playback throughput. Q09 gains paired API-path performance and correctness evidence; remains partial (physical GPU, true external resource sharing/zero-copy, non-neutral color and other platforms). No need to repeat the identical R80 workload.

See [R65 ledger](2026-12-22-R65-final-R66-scene-lifecycle.md), [R71](2026-12-22-R71-final-R72-current-web.md), [R75/R76](2026-12-23-R75-final-R76-native-video.md), [R77](2026-12-23-R77-final-native-pixels.md), [R78/R79](2026-12-23-R78-final-R79-gpui-native-pixels.md) and [R79/R80](2026-12-23-R79-final-R80-native-paired.md). queue.json is an older registry, not current evidence. Full Q01–Q13 gates not closed. No upstream or Cavetto changes.
