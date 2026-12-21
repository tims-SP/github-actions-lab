# R55 final / R56 bidi diagnostics (Q07)
Audit date: 2026-12-22 (Asia/Shanghai).

## R55 observed results
Run [50880556337](https://github.com/tims-SP/github-actions-lab/actions/runs/50880556337) failed the paired job; persist succeeded (archive commit cb6f021). Both builds and all 12 corpus probes produced results. See [raw summary](../runs/50880556337-1/caret-pair-linux/caret-results.json) and per-engine JSONL files in the same directory.
- Rune 6/6, GPUI 5/6 according to the original assertions; 11/12 overall, not a fully passing pair. ASCII, combining marks, emoji ZWJ and CJK passed for both; mixed bidi only passed the original boundary/finite checks, not comprehensive caret correctness.
- Pure Hebrew RTL: Rune caret x decreases from 68.58984 to 0, and all six UTF-8 boundaries round-trip. GPUI byte 10 maps to x=65.448 instead of the left edge, with byte offsets 2/4/6/8 returning hit 0 at their reported caret positions.
- Raw scan distribution (0.5 px): GPUI RTL 132 samples, hit 0 101 times and hit 10 31 times; Rune RTL 139 samples and all six boundaries reached (counts 17,30,24,23,29,16).
- Mixed bidi ABC אבג XYZ: GPUI offsets 4/6/8 all map to x=56.54297, hit=8. Rune internal offsets 6/8 have x=80.30859/66.43359 and round-trip correctly. Both reach every boundary in scan data; original checks do not detect this geometry discrepancy.
- All original sampled hit indices are valid UTF-8 and expected grapheme boundaries. This does not establish all caret positions are correct. Font fallback may differ; neither raster quality nor native editor/IME behavior is tested.

## Source diagnosis
Pinned GPUI [line_layout.rs](https://github.com/zed-industries/zed/blob/610ea4b8de1c6e887f03563f067278002f41256e/crates/gpui/src/text_system/line_layout.rs) was read. closest_index_for_x walks stored runs/glyphs assuming increasing x; x_for_index returns the first glyph with index >= requested index and falls back to line width. This matches the observed RTL/mixed failure and is not a Lab compile failure. Do not modify the upstream engine, mask the failed assertions, or infer other platform/editor behavior. Rune pinned 295c17c77be13f6477935de0b390af7b1debc760; GPUI pinned 610ea4b8de1c6e887f03563f067278002f41256e.

## R56
Lab commit [81d838c](https://github.com/tims-SP/github-actions-lab/commit/81d838cc1a03ac51b9deba31a5e7c4a68a482529), [run 50891349746](https://github.com/tims-SP/github-actions-lab/actions/runs/50891349746) queued when checked. Reuse the same driver and pins. Add Arabic and RTL-base mixed Hebrew/Latin cases, embedded-run internal caret direction/round-trip/scan coverage (exclude ambiguous run edges), full scan boundary coverage for ASCII and pure Hebrew, and raw distinct scan hits plus pinned GPUI layout implementation in the evidence. Existing failing assertions remain; not a claim that the upstream defect has been fixed. No performance comparison. New probes not yet verified. No third-party or Cavetto modifications.
