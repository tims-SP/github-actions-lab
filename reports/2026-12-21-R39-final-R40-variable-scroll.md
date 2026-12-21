# R39 final / R40 variable-height native wheel input
Date: 2026-12-21 (Asia/Shanghai). Upstream pins unchanged.

## R39 Q08 native fixed-row wheel result

[CI 50721167570](https://github.com/tims-SP/github-actions-lab/actions/runs/50721167570) completed success, native and persist jobs success; archive commit 50973d0c38748caefa77d913ba40eac6e5f111f1, input f1ee8242a59d6962844c743a5a3c1b27afae6c92. Read both job logs, [native-scroll.json](../runs/50721167570-1/native-scroll-linux/native-scroll.json) and workflow oracle. Both Release builds and actual X11 input assertions passed. Same Linux runner, Xvfb/software Vulkan; 10,000 rows of 20 px, 320x400 viewport. Two groups of 8 down-wheel events and 40 up-wheel events; wait 2.5 s per stage. Both initial and return center-column color scans identical within each engine; all stages have correctly ordered full interior color bands (tolerance 25 per RGB channel and 2 px per full band).

| Engine | Stage | Reported row range (end exclusive) | Full bands | Cumulative row builder calls | Cumulative unique built row indices |
|---|---|---|---:|---:|---:|
| Rune | initial | 0..20 | 16 | 70 | 35 |
| Rune | down1 | 48..68 | 16 | 118 | 80 |
| Rune | down2 | 96..116 | 16 | 169 | 128 |
| Rune | return | 0..20 | 16 | 257 | 129 |
| GPUI | initial | 0..20 | 16 | 66 | 20 |
| GPUI | down1 | 31..52 | 17 | 250 | 52 |
| GPUI | down2 | 62..83 | 17 | 433 | 83 |
| GPUI | return | 0..20 | 16 | 1327 | 83 |

Maximum logged range width 21 both. Rune reports visible rows via on_visible_rows, GPUI logs uniform_list render ranges; these are not guaranteed identical semantics. Bounded unique construction is confirmed for this trajectory, not lifetime allocations. Row builder counts and event-to-scroll distances are not comparable performance measurements: different scroll distances, overscan/cache policy and callback semantics. The oracle checks an interior vertical scan, not full-pixel parity or exact screenshot-to-absolute-row correlation. No physical GPU, real device, fling, variable-height, or masonry claim.

## R40 next Q08 evidence

[Lab commit 0edb452](https://github.com/tims-SP/github-actions-lab/commit/0edb452442f97569c681c675bae0509903b58f28); [CI 50728089887](https://github.com/tims-SP/github-actions-lab/actions/runs/50728089887) confirmed in_progress. Checked repository active states (in_progress, queued, waiting, requested, pending all zero before submission), main/results heads, and pinned public APIs:
- Rune [virtual_row_heights / version](https://github.com/anomalyco/rune/blob/295c17c77be13f6477935de0b390af7b1debc760/crates/rune-el/src/el/virtual_rows/builders.rs)
- GPUI [list / ListState / logical_scroll_top](https://github.com/zed-industries/zed/blob/610ea4b8de1c6e887f03563f067278002f41256e/crates/gpui/src/elements/list.rs)

Reused successful R39 native workflow with a new 10,000-row fixture, repeating row heights 16/24/32/40/48/56 px encoded by six distinct colors. Rune supplies known heights and stable height version; GPUI uses its variable-height list with lazy measurement and one viewport overdraw. No timing ranking or identical internal work claim. New probe checks each complete interior band against its expected height and color order (at least seven full bands; all interior bands must match), top-index progression and return, initial/return scan equality, and bounded unique row construction; saves screenshots, stage JSON, logs, fixture/lock and pins. Rune top is from visible callback, GPUI top from logical_scroll_top during view render. New fixture compile, scrolling behavior and pixel/log assumptions are unverified until CI completes. No changes to tracked third-party code or Cavetto. Only a Lab workflow added, push-triggered once.

Remaining Q01–Q13 scope from [R36 checkpoint](2026-12-21-R36-final-R37-native-multiwindow.md), [R37 checkpoint](2026-12-21-R37-final-R38-paired-native-resources.md), [R38 checkpoint](2026-12-21-R38-final-R39-native-scroll.md) still applies. Fixed-row real scrolling now evidenced; variable-height and waterfall not yet passed. No global pass or migration recommendation.
