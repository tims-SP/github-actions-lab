# R50 final / R51 native window lifecycle — 2026-12-21 (Asia/Shanghai)

## R50 verified source inventory (Q13)
[CI 50821862284](https://github.com/tims-SP/github-actions-lab/actions/runs/50821862284), Lab 99dd350fbe58fc5b20ef6b40baf9d1dfe757555d. Inventory and persist jobs success; both logs checked, archive commit 54efb3ed0354248cbd90cd0aed606773cbf42d84. [Raw inventory](../runs/50821862284-1/source-audit-linux/), including [summary](../runs/50821862284-1/source-audit-linux/summary.json), manifest edges, workspace dependency declarations, file hashes and root documents. Pins unchanged: Rune 295c17c77be13f6477935de0b390af7b1debc760; GPUI 610ea4b8de1c6e887f03563f067278002f41256e.

| Metric | Rune | GPUI |
|---|---:|---:|
| Named top-level crate directories | 93 | 13 |
| Package manifests including nested | 95 | 14 |
| Tracked Rust files | 10493 | 281 |
| Physical Rust lines | 4522423 | 178316 |
| Nonblank Rust lines | 4190935 | 161441 |
| Largest file physical lines | 4539 | 10984 |
| Unsafe word mentions | 20952 | 1055 |
| Test attribute mentions | 30646 | 780 |
| Unique scoped internal non-dev dependency edges | 392 | 32 |
| Unique outside-scope non-dev dependency edges | 146 | 263 |
| Unique outside-scope dependency names | 22 | 139 |

Dependency counts independently calculated this round from both archived manifests and workspace declarations: resolve workspace aliases, use package name or alias, deduplicate source package/target package pairs, exclude dev-dependencies, include build, optional and target-specific declarations. No unresolved workspace alias. Outside-scope includes other workspace helper crates, not necessarily third party. This is a declaration graph, not a fully resolved feature/target dependency graph. Scope follows crate-name families; Rune includes extensive first-party codecs, GPU, windowing, text and other support crates, GPUI excludes non-prefixed Zed helpers. Source counts include tests/generated content/comments; not equivalent production LOC. The lexical unsafe/test counts do not measure soundness or coverage. The largest files are rune/src/runtime.rs and gpui/src/window.rs. R36 already reviewed actual R3 Clippy output; profiles differ (Rune 353 warning headers, GPUI 0), so not a normalized quality ranking. R50 adds reproducible per-file/manifest evidence, not a new lint run or final quality score. The maintenance tradeoff is more first-party subsystems vs more outside-scope dependencies, not a demonstrated superiority. Q13 remains partial (normalized lint/feature graph/API churn/maintenance and qualitative boundary review).

## R51 Q10 native close request
Before push, queried main/results heads and Actions queued and in-progress lists (both empty). New Lab workflow commit [63e1cc22](https://github.com/tims-SP/github-actions-lab/commit/63e1cc22e3300b063cc3f6023ba07c9d0450d75b), [CI 50833692442](https://github.com/tims-SP/github-actions-lab/actions/runs/50833692442) verified in_progress. Reuses R37 identical two-window fixtures, build and archive; X11 WM_DELETE_WINDOW normal client-message request (not forcible kill), check A advertises protocol and becomes non-visible, process remains alive, B stays blue and accepts two clicks with yellow/blue exact state and exact event sequence. Keeps four earlier isolation clicks and screenshots. Python Xlib dependency and close delivery are not yet run-verified. This checks visible lifetime, not full native resource release or final-window shutdown, cross-app permissions, reopen or hardware performance. No upstream or Cavetto repository changes, no duplicate dispatch.

## Consolidated evidence checkpoint, Q01–Q13 (not final)
This is an index of earlier archived report findings plus newly verified R50; not a fresh re-execution or independent recalculation of every old artifact. Initial queue.json is stale and must not be used as current evidence. All full gates remain partial under the original scope; bounded subtests have passes and negative evidence.

| Gate | Existing evidence (run directories) | Remaining decisive gap |
|---|---|---|
| Q01 | [Linux](../runs/50669538045-1), [Windows](../runs/50675692570-1), [macOS](../runs/50682019634-1), [iOS simulator HID](../runs/50694411498-1), [Rune Android emulator](../runs/50529759729-1), [Web R30](../runs/50662926890-1) GPUI passed, Rune original smoke failed | GPUI Android upstream host absent at pin, Rune Web failures, physical devices, exact input parity |
| Q02 | [R38 paired Linux](../runs/50714200183-1) six measured launches per engine, readiness and idle samples | matched other platforms, cold start, actual first present |
| Q03 | [R2](../runs/50505484210-1) 189/189 CPU headless, [R16/R17](2026-12-20-R17-final.md) geometry | native/production layout and presentation |
| Q04 | [R16/R17](2026-12-20-R17-final.md) 147/147 cached GPUI / explicit instant Rune; [R6](2026-12-20-R6-R8.md) default path first-frame failure retained | production adapter and mobile/Web, public default embed behavior |
| Q05 | [R13](../runs/50553547013-1) 36/36 CPU spring/retarget; [R41–44](2026-12-21-R44-final-R45-rounded-effects.md) native spring with intermittent Rune delay | Hero/Presence/interactive gestures, real presentation, delay root cause |
| Q06 | [R45–47](2026-12-21-R47-final-R48-sustained-renderer.md) rounded borders/rectangular clips/source-over, 756 R47 all-frame checks | rounded masks, blur, transforms, arbitrary blend, physical GPU |
| Q07 | [R8](../runs/50526383561-1) 30/30 line layout with multilingual width caveats, browser/native input observations | equivalent glyph/fallback/raster/caret correctness |
| Q08 | [R39](../runs/50721167570-1), [R40](../runs/50728089887-1) native fixed/variable row wheel tests | dynamic height changes and image waterfall |
| Q09 | [R7](../runs/50526111917-1) software Vulkan/readback, [R15](../runs/50564824960-1) shared-device offscreen targets | true media texture sharing/zero-copy, verified physical GPU |
| Q10 | [R15](../runs/50564824960-1) 18/18 offscreen target pairs; [R37](../runs/50707654570-1) native two-window isolation; R51 running | close/reopen/resource lifecycle, actual cross-app Surface integration and isolation |
| Q11 | [R18](../runs/50580699002-1) 2m frames per engine, [R36](../runs/50700794761-1) native 30min separate workloads; [R49](../runs/50810670088-1) 10min paced fixed load | actual present, physical-device power/thermal, production workload stability |
| Q12 | [R23](../runs/50618924527-1) real headless Cavetto Scene bridge, numeric selector workaround, named selectors fail | stable public API and production SpiderMonkey/Scene/Motion/Surface native path; no Cavetto modifications authorized |
| Q13 | [R3/R36](2026-12-21-R36-final-R37-native-multiwindow.md), R50 pinned inventory above | equivalent lint and resolved graphs, maintenance/API churn and architecture quality judgment |

No final aggregate score or migration approval. Hardware and unsupported-platform limitations cannot be replaced by compile/CPU/software-render evidence. Next work should target existing gaps rather than multiply already-passed microbenchmarks.