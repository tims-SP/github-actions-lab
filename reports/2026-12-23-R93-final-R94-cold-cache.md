# R93 final / R94 launch — 2026-12-23

## R93 Q08 image masonry correctness
Main R93 9b67dc7c8a68931e68718b931bdce37f8cd86e59; [run 51343387219](https://github.com/tims-SP/github-actions-lab/actions/runs/51343387219) paired and persist jobs both succeeded. Read 878 paired CI log lines and archived [summary](../runs/51343387219-1/rune-gpui-masonry-r90-linux/summary.json). Artifact 17667704642. Archive HEAD observed e989d9c1f063f202e1586fa2eb28b7571ada7b5b before this report. Both pinned, unmodified engines passed 7/7 offsets; 246,144 masked pixels per engine, 492,288 combined, zero max channel error and no bad pixels. 10,000 application-managed predecoded images, 10–13 visible per frame, 256x240 RGBA at 1x.

Additional independent check: fetched and base64-decoded all five unique Rune RGBA blobs, 307,200 pixels. A separate JS oracle reconstructed the full expected image using independent integer layout and color calculations, including previously excluded edges. Full-frame max channel error 0 and alpha errors 0 for all five. Directory listings show corresponding GPUI and Rune Git blob SHA and size identical at every stage; repeats stage 0/6 and 2/5 also have identical SHA. Thus all 14 archived frames (860,160 pixels counting both engines and repeats) are byte-identical to their respective verified blobs; no separate download of redundant identical blobs. This is stronger than the original masked oracle, not additional independent render trials.

| offset | visible | shared Git blob SHA |
|---:|---:|---|
| 0 | 10 | f430fbadfb132a3cc7b45091fb8be77241262168 |
| 37 | 13 | a4a24e298f891fe5af3b9b7db2719e47f1279851 |
| 179 | 13 | 82867a4a2fc087f3adf3a098d1418069e8ba757b |
| 1000 | 12 | 14fbf287fb5f3835031c58793c245249b7d0cf08 |
| 20000 | 12 | 1376af6694fe8319d0fb704003c06f906f6a7be7 |

R90–R92 driver failures retained. Do not repeat this fixed-offset fixture. No native masonry algorithm, native wheel, image decoding, physical GPU, latency, or throughput claim.

## Q08 existing R54 anchor evidence, no rerun
Re-read [R54 archived native-scroll.json](../runs/50869174190-1/native-dynamic-scroll-linux/native-scroll.json) and its fixture. The original center scan starts at screenshot y=52; list viewport starts at y=32. Using the first observed band and known row heights, the inferred top-row clipping offset is 24 px for Rune (top row 27, next row 28 starts y=48 both before/after expansion; row 27 height 40), and 8 px for GPUI (top row 14, first band ends y=56, height 32, begins y=24 both before/after). Both inferred anchors stay fixed in this archived scenario; different absolute scroll distances, no independent PNG re-decode, no general anchor guarantee. Q08 functional evidence advances; production timing still open.

## R94 Q02 cold-cache readiness
Repository-wide queued/in_progress/waiting/requested/pending counts all zero before launch. [Commit 163c15a](https://github.com/tims-SP/github-actions-lab/commit/163c15a3eadb3fc55364e03513e9b9e03bb46fbb) created a new Lab-only workflow, [run 51368607729](https://github.com/tims-SP/github-actions-lab/actions/runs/51368607729) observed queued. No duplicate manual dispatch. Reuses R38 native two-window color fixture, same pins and software Vulkan X11. Eight engine blocks in ABBA order repeated twice, cold then warm per block (16 launches total, four per engine per mode). Cold drops Linux page/dentry/inode caches with checked sudo return and fresh XDG_CACHE_HOME; warm uses same cache immediately afterwards. Archive before/after meminfo, visible window color assertions, observed readiness milliseconds, process resource snapshot and raw screenshots. This is cache-cleared process readiness, not reboot cold start, physical display first scanout or exact presentation latency; window polling, moves and capture contribute to observation time. Build and execution not yet confirmed. No upstream or Cavetto changes. Q01–Q13 whole-gate status remains partial; [R82 ledger](2026-12-23-R82-global-checkpoint.md) with later R83–R93 reports is the reference.