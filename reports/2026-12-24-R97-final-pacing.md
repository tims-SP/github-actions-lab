# R97 final — native reopen pacing (2026-12-24 Asia/Shanghai)

[Run 51406381041](https://github.com/tims-SP/github-actions-lab/actions/runs/51406381041) native and persist succeeded. Main 640712c57ee3ca38fd240f93af139b9a65748984; archive ref before report be199cb812effc1ec0d4da3ccb1d0a4dbf3ef240. Read 6,739 native log split lines and independently verified all four archived result JSON files: 48/48 lifecycle cycles, 352 exact color observations (max channel error 0), persistent B identity, distinct reopened A ID and cumulative four-event sequence. No independent PNG decode.

| Trial | Pacing | Baseline RSS | Peak sampled cycle RSS | Final closed RSS | +30s RSS | +30s PSS | +30s USS | Threads | FDs | RSS decrease during final idle |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | no_checkpoint | 187.36 | 331.78 | 319.47 | 144.45 | 137.39 | 135.83 | 15 | 9 | 175.02 |
| 2 | checkpoint | 156.58 | 156.78 | 134.63 | 134.48 | 127.58 | 126.06 | 15 | 9 | 0.14 |
| 3 | checkpoint | 159.81 | 291.21 | 147.10 | 147.10 | 140.12 | 138.58 | 15 | 9 | 0.00 |
| 4 | no_checkpoint | 158.91 | 324.16 | 295.03 | 141.20 | 134.26 | 132.76 | 15 | 9 | 153.83 |

Memory values MiB. Baseline two windows; final one window. Source files:
- [trial-1-no_checkpoint](../runs/51406381041-1/window-reopen-r97-linux-rune/trial-1-no_checkpoint/result.json)
- [trial-2-checkpoint](../runs/51406381041-1/window-reopen-r97-linux-rune/trial-2-checkpoint/result.json)
- [trial-3-checkpoint](../runs/51406381041-1/window-reopen-r97-linux-rune/trial-3-checkpoint/result.json)
- [trial-4-no_checkpoint](../runs/51406381041-1/window-reopen-r97-linux-rune/trial-4-no_checkpoint/result.json)

Both no-checkpoint trials reproduce substantial short-term memory retention, but final 30-second idle brings all four trials to 134–148 MiB RSS. Intermediate pauses decrease final immediate RSS in both checkpoint trials, although trial 3 also exhibits a high transient cycle sample. This supports timing-dependent retention in this fixture, not a proven allocator/driver mechanism or general absence of leaks. Fresh processes, same runner, Xvfb and software Vulkan, two trials per condition. Rune only, no cross-engine performance claim. Q10 bounded lifecycle functional pass; Q11 bounded retention recovery evidence; physical GPU, power, longer/different workloads remain open. No upstream/Cavetto changes. No additional pacing round justified by these data. Q01–Q13 not yet fully accepted.
