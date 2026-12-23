# R81 — BT.601 full-range native media chroma correctness (2026-12-23)

- Lab HEAD: `7d2fa88aac8a657a781acf2b8f78dec67359fc62`.
- Run: [51197676569](https://github.com/tims-SP/github-actions-lab/actions/runs/51197676569), attempt 1; media and persist jobs both completed successfully.
- Archived evidence commit: `3b7da7d33602197b0f1b998f74f317038ca643d3`.
- [Raw evidence and summary](../runs/51197676569-1/native-paired-r81-macos/summary.json); artifact ID 17608303893.
- Hosted Intel macOS virtual Metal, same runner, 64x32 NV12 full-range input. 15 phases per engine with varying non-neutral constant Cb/Cr per phase and spatially varying luma.

| Metric | Rune | GPUI |
| --- | ---: | ---: |
| Passing phases | 15/15 | 15/15 |
| Output pixels | 30,720 | 30,720 |
| Channels outside tolerance (RGB <=2, alpha exact) | 0 | 0 |
| Maximum error vs independent oracle | 1 | 1 |
| Phases with exact oracle agreement | 14 | 1 |

Paired comparison: all 15 phases have maximum channel difference <=1; phase 10 is identical. Total 61,440 output pixels and 245,760 output channel values. The persisted Python oracle, both stdout streams and CI media job log were checked. Independent re-read of the archived RGBA bytes for phases 0, 10 and 13 (six files, 12,288 output pixels) against a fresh BT.601 calculation reproduced reported maxima and zero out-of-tolerance channels. The other 12 phases are supported by CI oracle evidence, not independently re-read in this review.

## Scope and remaining acceptance

Q09 gains paired correctness evidence for the common native NV12 BT.601 SDR path, not additional paired performance measurements. Spatial chroma interpolation, additional matrices/ranges, HDR, actual physical GPU performance and zero-copy are not established. Do not extend this result to unsupported native formats or platforms. Avoid repeating R76–R81 media checks unless a concrete acceptance gap requires it; reconcile the full Q01–Q13 evidence matrix and prioritize unresolved consequential tests.

Latest-main push run completed; no latest-main workflow_dispatch or schedule runs found. Repository-wide queued/in-progress/requested/waiting/pending queries could not be retrieved in this review; no new CI was launched to avoid duplicating work. No third-party engine or Cavetto changes.
