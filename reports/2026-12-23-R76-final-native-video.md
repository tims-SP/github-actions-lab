# R76 final: native media import on hosted macOS Intel
Run: https://github.com/tims-SP/github-actions-lab/actions/runs/51135553752 (media and persist both success).
Lab pin: 3e52e1d946578f9fde9767f8568c006fda79a2a0; archived evidence: 912fc456ed3637483e1abd60fd9f5568421c6e4d.
Raw: [stdout.jsonl](../runs/51135553752-1/rune-native-video-r76-macos/stdout.jsonl), [summary](../runs/51135553752-1/rune-native-video-r76-macos/summary.json), [fixture](../runs/51135553752-1/rune-native-video-r76-macos/bench.rs), [adapter](../runs/51135553752-1/rune-native-video-r76-macos/stderr.log).
Five workloads, seven measured repeats of 30 frames plus one warmup repeat each: 1,050 measured frames; zero GPU timestamp samples. Unmodified pinned Rune upstream video-tiles bench; native CVPixelBuffer pool, prepare, draw, submit and completion wait. Exit 0. Apple Paravirtual device, Metal, reported 64 MB VRAM. CPU submission p50 across repeats (ms):
| workload | median of repeat p50 |
|---|---:|
| 1x1080p | 0.196742 |
| 4x1080p | 0.219657 |
| 9x1080p | 0.290866 |
| 1x4K | 0.174754 |
| 1x5K | 0.182079 |
Q09 partial pass for native import/submission/completion on this virtual adapter only. The CPU timer ends before the completion wait; 60 Hz is pacing target, not observed throughput or physical display refresh. No pixel oracle, real decoder, physical GPU, verified zero-copy, GPUI matched workload, or ARM64 result. Do not infer those from exit 0. Next meaningful gate is native CVPixelBuffer versus byte-upload pixel oracle on the same adapter, including new-frame changes; keep correctness separate from R76 timing.
