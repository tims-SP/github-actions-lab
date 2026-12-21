# R45 final / R46 rectangular clipping — 2026-12-21

R45 [run 50769743246](https://github.com/tims-SP/github-actions-lab/actions/runs/50769743246), Lab b8dcc08d09dd3f0fce54703c2286c01ac4ba5dfa, both paired and persist jobs successful (6m45s). Read both job logs and all 18 archived pair records. [Raw data](../runs/50769743246-1/rounded-pair-linux), archive commit 8e1b66e0e22b505828e95e49133c7b15f70feb1a. Same Intel Xeon 6975P-C 4 logical CPU Linux runner, llvmpipe software Vulkan; 3 process pairs per case, 21 timed frames per process. All 18 pairs and both engines' independent non-edge oracles pass with zero mismatched pixels and zero maximum channel delta on checked pixels. Only final frame per process undergoes full pixel oracle, not all 756 timed frames. Full RGBA retained in gzip.

| Cells | Mode | Rune ms | GPUI ms | Rune lower elapsed % | Full diff >4 % | Checked pixels/frame | AA excluded |
|---:|---|---:|---:|---:|---:|---:|---:|
| 64 | round | 1.352 | 1.370 | 1.3 | 0.293 | 238848 | 23296 |
| 64 | round-border | 1.406 | 1.495 | 5.9 | 0.000 | 211456 | 50688 |
| 256 | round | 1.555 | 1.620 | 4.0 | 1.172 | 218112 | 44032 |
| 256 | round-border | 1.691 | 1.728 | 2.2 | 0.000 | 174080 | 88064 |
| 1024 | round | 2.216 | 2.578 | 14.0 | 4.688 | 184320 | 77824 |
| 1024 | round-border | 2.350 | 2.603 | 9.7 | 0.000 | 139264 | 122880 |

Times are median of three per-process medians (build + synchronous render/readback), not physical GPU or native FPS. Full difference is diagnostic; for rounded fills it rises with primitive count while non-edge pixels agree, and rounded borders agree within 4/255 throughout. R45 supports rounded fill and border correctness, not rounded clipping. At 1024 border cells only 139264 of 262144 pixels are in the oracle outside the AA bands. No assertion of exact antialias equivalence. Node 20 deprecation warnings do not affect the observed successful job outcome. No comparison of build times because cache state differs.

R46 [run 50780025210](https://github.com/tims-SP/github-actions-lab/actions/runs/50780025210), [Lab dc3f014](https://github.com/tims-SP/github-actions-lab/commit/dc3f01437a73a97c4a48562f7d61710589b5ccee), in progress when checked. Q06: add static and alternating integer rectangular content masks with opaque overlapping quads and painter order, on the same 64/256/1024-cell workloads. Two primitives per cell, 18 process pairs, 21 timed frames each. Independent full-image oracle checks background, base and clipped overlay, all 262144 pixels, channel tolerance 4/255; archive first mismatch, full raw images, timings and logs. Rune pinned Instance.clip documentation explicitly uses x0,y0,x1,y1; GPUI uses ContentMask bounds. Reuse R45 build/persist infrastructure, only four new Lab files in atomic commit. New driver compile and actual output are not yet verified; not rounded mask, alpha blending, transform, blur or native compositor. No upstream or Cavetto modifications. No duplicate dispatch of R45 or R46.

Q01–Q13 remain incomplete. Prior R44 negative animation evidence retained; remaining physical GPU/device/power limitations unchanged. The rectangular mask test is a distinct missing capability, not a repetition of the rounded primitive test.
